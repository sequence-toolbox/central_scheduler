from __future__ import annotations

from collections import defaultdict

from debugpy.common.json import default
from typing import TYPE_CHECKING

from sequence.app.request_app import RequestApp
from sequence.constants import SECOND
from sequence.topology.node import QuantumRouter

from sequence.network_management.reservation import Reservation
from sequence.resource_management.memory_manager import MemoryInfo

from sequence.kernel.event import Event
from sequence.kernel.process import Process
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
        self.delivered_pairs: list[dict] = []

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
                self.memory_counter += 1
                log.logger.info(f"Successfully generated entanglement. Counter is at {self.memory_counter}.")
                self.delivered_pairs.append({'reservation': reservation,
                                             'pair_number': self.memory_counter,
                                             'timestamp': self.node.timeline.now(),
                                             'fidelity': info.fidelity})
                self.node.resource_manager.update(None, info.memory, "RAW")

    def get_time_to_target(self, target: int) -> float:
        if len(self.delivered_pairs) >= target:
            target_pair_time = self.delivered_pairs[target - 1]['timestamp']
            return target_pair_time - self.start_t
        else:
            return -1

    def get_delivered_fidelities(self) -> list[float]:
        return [pair['fidelity'] for pair in self.delivered_pairs]

    def get_latency(self) -> list[float]:
        if not self.delivered_pairs:
            return []
        latency = [self.delivered_pairs[0]['timestamp'] - self.start_t]
        for prev, curr in zip(self.delivered_pairs, self.delivered_pairs[1:]):
            latency.append(curr['timestamp'] - prev['timestamp'])
        return latency

