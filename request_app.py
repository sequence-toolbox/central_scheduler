from __future__ import annotations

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
        self.delivered_pairs: list[dict] = []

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
                self.memory_counter += 1
                log.logger.info(f"Successfully generated entanglement. Counter is at {self.memory_counter}.")
                self.delivered_pairs.append({'reservation': reservation,
                                             'pair_number': self.memory_counter,
                                             'timestamp': self.node.timeline.now(),
                                             'fidelity': info.fidelity})
                self.node.resource_manager.update(None, info.memory, "RAW")

    def _group_by_reservation(self) -> dict[Reservation, list[dict]]:
        groups = defaultdict(list)
        for pair in self.delivered_pairs:
            groups[pair['reservation']].append(pair)
        return groups

    def get_tts(self) -> dict[Reservation, float]:
        """TTS per reservation: first entanglement arrival - reservation start."""
        result = {}
        for res, pairs in self._group_by_reservation().items():
            first_ts = min(p['timestamp'] for p in pairs)
            result[res] = first_ts - res.start_time
        return result

    def get_throughputs(self) -> dict[Reservation, float]:
        """Pairs per second per reservation."""
        result = {}
        for res, pairs in self._group_by_reservation().items():
            duration = (res.end_time - res.start_time) * 1e-12
            result[res] = len(pairs) / duration if duration > 0 else 0
        return result

    def get_latency(self) -> dict[Reservation, float]:
        """Mean inter-arrival time per reservation."""
        result = {}
        for res, pairs in self._group_by_reservation().items():
            timestamps = sorted(p['timestamp'] for p in pairs)
            if len(timestamps) < 2:
                result[res] = timestamps[0] - res.start_time if timestamps else 0
            else:
                inter_arrivals = [t2 - t1 for t1, t2 in zip(timestamps, timestamps[1:])]
                result[res] = np.mean(inter_arrivals)
        return result

    def get_fidelities(self) -> dict[Reservation, list[float]]:
        """Fidelities per reservation."""
        return {res: [p['fidelity'] for p in pairs]
                for res, pairs in self._group_by_reservation().items()}

    def get_time_to_target(self, target: int) -> dict[Reservation, float]:
        """Time from reservation start to the target-th pair."""
        result = {}
        for res, pairs in self._group_by_reservation().items():
            timestamps = sorted(p['timestamp'] for p in pairs)
            if len(timestamps) >= target:
                result[res] = timestamps[target - 1] - res.start_time
            else:
                result[res] = -1
        return result