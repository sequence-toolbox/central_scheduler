from __future__ import annotations
import time

from collections import defaultdict

import numpy as np
from sequence.app.request_app import RequestApp
from sequence.topology.node import QuantumRouter
from sequence.network_management.reservation import Reservation
from sequence.resource_management.memory_manager import MemoryInfo
from sequence.utils import log


class RequestAppTimeToServe(RequestApp):
    """Code for the request application.

        This application will create a request for entanglement.
        If the request is accepted, the network will start to serve the request
        at the start time of the request and end at the end time of the request.
        Otherwise, the app do nothing.
        The information about the request is defined in the arguments of the start function.

        Attributes:
            node (QuantumRouter): Node that code is attached to.
            responder (str): name of the responder node
            start_t (int): the start time of request (ps)
            end_t (int): the end time of request (ps)
            memo_size (int): the size of memory used for the request
            fidelity (float): the target fidelity of the entanglement
            reservation_result (bool): if network approves the request
            memory_counter (int): number of successfully received memories
            path (list[str]): the path of flow denoted by a list of node names
            memo_to_reserve (dict[int, Reservation]): mapping of memory index to corresponding reservation.
            name (str): the name of the app
    """

    def __init__(self, node: QuantumRouter):
        super().__init__(node)
        self.entanglement_timestamps = defaultdict(list)
        self.success_timestamps = {}
        self.rejections = []

    def get_reservation_result(self, reservation: Reservation, result: bool) -> None:
        """Method to receive reservation result from network manager.

        The initiator will call this method once received a response from the responder.

        Args:
            reservation (Reservation): reservation that has been completed.
            result (bool): result of the request (approved/rejected).

        Side Effects:
            May schedule a start/retry event based on reservation result.
        """
        self.reservation_result = result
        if result:
            self.success_timestamps[reservation] = self.node.timeline.now()
            self.schedule_reservation(reservation)
            log.logger.info(f"{self.node.name}, reservation successful: {reservation}")
        else:
            self.rejections.append((reservation.initiator, reservation.responder, reservation.start_time, self.node.timeline.now(), reservation.identity))
            log.logger.info(f"{self.node.name}, reservation failed: {reservation}")


    def start(self, responder: str, start_t: int, end_t: int, memo_size: int, fidelity: float, entanglement_number: int = 1, id: int = 0):
        assert 0 < fidelity <= 1
        assert 0 <= start_t <= end_t
        assert 0 < memo_size
        self.responder = responder
        self.start_t = start_t
        self.end_t = end_t
        self.memo_size = memo_size
        self.fidelity = fidelity
        self.entanglement_number = entanglement_number
        self.id = id

        self.node.reserve_net_resource(responder, start_t, end_t, memo_size, fidelity, entanglement_number, id)


    def get_memory(self, info: MemoryInfo) -> None:
        """Method to receive entangled memories.

        Will check if the received memory is qualified.
        If it's a qualified memory, the application sets memory to RAW state
        and release back to resource manager.
        The counter of entanglement memories, 'memory_counter', is added.
        Otherwise, the application does not modify the state of memory and
        release back to the resource manager.

        Args:
            info (MemoryInfo): info on the qualified entangled memory.
        """

        if info.state != "ENTANGLED":
            return

        if info.index in self.memo_to_reservation:
            reservation = self.memo_to_reservation[info.index]
            if info.remote_node == reservation.initiator and info.fidelity >= reservation.fidelity:
                self.node.resource_manager.update(None, info.memory, "RAW")
            elif info.remote_node == reservation.responder and info.fidelity >= reservation.fidelity:
                self.entanglement_timestamps[reservation].append(self.node.timeline.now())
                log.logger.info(f"Node {self.node.name} successfully generated entanglement. This is {len(self.entanglement_timestamps[reservation])}")
                self.node.resource_manager.update(None, info.memory, "RAW")


    def get_tts(self):
        """Gets the time to serve reservation from request to first pair"""
        tts = []
        for reservation, timestamps in self.entanglement_timestamps.items():
            if timestamps:
                request_time = reservation.start_time - 1e10 # This is the delay
                tts.append((reservation.initiator, reservation.responder, reservation.start_time, len(self.entanglement_timestamps), timestamps[0]-request_time))
        return tts

    def get_schedule_time(self):
        """Gets the time to schedule a reservation"""
        schedule = []
        for reservation, timestamps in self.success_timestamps.items():
            if timestamps:
                request_time = reservation.start_time - 1e10 # This is the delay
                schedule.append((reservation.initiator, reservation.responder, reservation.start_time, timestamps - request_time, len(reservation.path)))
        return schedule

    def remove_memo_reservation_map(self, index: int) -> None:
        """Function to remove mapping from self.memo_to_reservation.

        When a reservation ends, it should be removed from mapping by this method.

        Args:
            index (int): The memory index to remove.
        """
        try:
            self.memo_to_reservation.pop(index)
        except KeyError as e:
            raise KeyError(f'Something is wrong with removing mapping to memo {e}. {self.memo_to_reservation}')

    def get_rejections(self):
        return self.rejections
