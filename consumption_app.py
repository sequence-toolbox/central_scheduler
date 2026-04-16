from __future__ import annotations

import numpy as np
from matplotlib.pylab import std

from collections import defaultdict
from typing import TYPE_CHECKING


from sequence.topology.node import QuantumRouter
from sequence.network_management.reservation import Reservation
from sequence.resource_management.memory_manager import MemoryInfo

from sequence.kernel.event import Event
from sequence.kernel.process import Process
from sequence.utils import log


class ConsumeApp:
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
        self.node: QuantumRouter = node
        self.node.set_app(self)
        self.responder: str = ""
        self.start_t: int = -1
        self.end_t: int = -1
        self.memo_size: int = 0
        self.fidelity: float = 0
        self.reservation_result: bool = False
        self.memory_counter: int = 0
        self.path: list[str] = []
        self.memo_to_reservation: dict[int, Reservation] = {}
        self.name: str = f"{self.node.name}.ConsumeApp"
        self.entanglement_timestamps = defaultdict(list)
        self.entanglement_fidelities = defaultdict(list)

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
            self.schedule_reservation(reservation)
            log.logger.info(f"{self.node.name}, reservation successful: {reservation}")
        else:
            log.logger.info(f"{self.node.name}, reservation failed: {reservation}")

    def get_other_reservation(self, reservation: Reservation) -> None:
        """Method to add the approved reservation that is requested by other nodes. The responder will call this method

        Args:
            reservation (Reservation): reservation that uses the node of an application as the responder

        Side Effects:
            Will add calls to `add_memo_reservation_map` and `remove_memo_reservation_map` methods.
        """
        self.schedule_reservation(reservation)

    def add_memo_reservation_map(self, index: int, reservation: Reservation) -> None:
        """Maps memory index to the corresponding reservation.

        Args:
            index (int): Memory index
            reservation (Reservation): Reservation that index should map to.
        """
        self.memo_to_reservation[index] = reservation

    def remove_memo_reservation_map(self, index: int) -> None:
        """Function to remove mapping from self.memo_to_reservation.

        When a reservation ends, it should be removed from mapping by this method.

        Args:
            index (int): The memory index to remove.
        """
        self.memo_to_reservation.pop(index)

    def expire_as_initiator(self, reservation: Reservation):
        for node in reservation.path:
            if node == reservation.initiator:
                self.node.resource_manager.expire_rules_by_reservation(reservation)
            elif node == reservation.responder:
                continue
            else:
                self.node.resource_manager.expire_remote_rules(node, reservation)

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
            if not info.fidelity >= reservation.fidelity:
                log.logger.info(f'Failed to deliver pair. Fidelity was {info.fidelity}, requested {reservation.fidelity}')
            if info.remote_node == reservation.initiator and info.fidelity >= reservation.fidelity: # Responder
                self.entanglement_timestamps[reservation].append((self.node.timeline.now(), info.fidelity))
                #self.entanglement_fidelities[reservation].append(info.fidelity)
                self.node.resource_manager.update(None, info.memory, "RAW")
                if len(self.entanglement_timestamps[reservation]) == reservation.entanglement_number:
                    self.node.resource_manager.expire_rules_by_reservation(reservation)
            elif info.remote_node == reservation.responder and info.fidelity >= reservation.fidelity: # Initiator
                self.entanglement_timestamps[reservation].append((self.node.timeline.now(), info.fidelity))
                #self.entanglement_fidelities[reservation].append(info.fidelity)
                log.logger.info(f'{self.node.name} generated entanglement: PAIR #: {len(self.entanglement_timestamps[reservation])}')
                self.node.resource_manager.update(None, info.memory, "RAW")
                if len(self.entanglement_timestamps[reservation]) == reservation.entanglement_number:
                    self.expire_as_initiator(reservation)

    def get_throughput(self) -> float:
        return self.memory_counter / (self.end_t - self.start_t) * 1e12

    def schedule_reservation(self, reservation: Reservation) -> None:
        """Calling the `add_memo_reservation_map` and `remove_memo_reservation_map` methods at the
           reservation's start_time and end_time for all timecards (memory) involved in the reservation.

           Called by the initiator and the responder when reservation is approved.

        Args:
            reservation (Reservation): reservation to schedule
        """
        if reservation.initiator == self.node.name:
            self.path = reservation.path

        for card in self.node.network_manager.get_timecards():
            if reservation in card.reservations:
                process = Process(self, "add_memo_reservation_map", [card.memory_index, reservation])
                event = Event(reservation.start_time, process)
                self.node.timeline.schedule(event)
                process = Process(self, "remove_memo_reservation_map", [card.memory_index])
                event = Event(reservation.end_time, process)
                self.node.timeline.schedule(event)

    def set_name(self, name: str):
        self.name = name

    def __str__(self) -> str:
        return self.name


    def get_app_data(self):
        data: list = []
        for reservation, pairs in self.entanglement_timestamps.items():
            if pairs:
                timestamps, fidelities = map(list, zip(*pairs))
                served_pairs = len(timestamps)
                throughput: float = len(timestamps) / (reservation.end_time - reservation.start_time) * 1e12
                completion_time: int = timestamps[-1]
                reserved_time: int = reservation.end_time - reservation.start_time
                fulfilled = len(timestamps) == reservation.entanglement_number
                path_length = len(reservation.path)
                first_pair: float = timestamps[0]
                avg_fidelity = np.mean(fidelities) if fidelities else 0.0
                std_fidelity = np.std(fidelities) if fidelities else 0.0
                durations: list = [n-c for c, n in zip(timestamps, timestamps[1:])]
                avg_duration= np.mean(durations) if durations else 0.0
                std_duration= np.std(durations) if durations else 0.0
                data.append([self.node.name, reservation.identity, reservation.initiator, reservation.responder,
                             reservation.priority, reservation.start_time, reservation.end_time, reserved_time,
                             reservation.entanglement_number, served_pairs, throughput, completion_time, fulfilled,
                             path_length, first_pair, avg_fidelity, std_fidelity, avg_duration, std_duration])
        return data
