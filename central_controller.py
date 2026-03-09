import copy
import pickle
from typing import cast

from networkx import dijkstra_path
from networkx.classes import Graph
from sequence.kernel.timeline import Timeline
from sequence.message import Message
from sequence.network_management.memory_timecard import MemoryTimeCard
from sequence.network_management.network_manager import NetworkManagerMessage
from sequence.network_management.reservation import Reservation
from sequence.topology.node import ClassicalNode

from message_types import NetworkManagerMsgType

type PayloadType = tuple[Reservation, list[MemoryTimeCard]]
type HeartbeatType = list[MemoryTimeCard]

class CentralController(ClassicalNode):
    """
    Central controller node.
    Parent class provides the following methods: set_seed, get_generator, assign_cchannel, send_message, change_timeline
    Parent class provides the following class attrs: owner, cchannels, protocols, generator, components
    """

    def __init__(self, name: str, timeline: Timeline):
        super().__init__(name, timeline)
        self.graph: Graph | None = None
        self.network_timecards: dict[str, list[MemoryTimeCard]] = {}


    def receive_message(self, src: str, msg: Message) -> None:
        msg = copy.deepcopy(msg)
        match msg.msg_type:
            case NetworkManagerMsgType.REQUEST: # REQUEST ONLY COMES FROM INITIATORS
                # Validate, update timecards, then handle
                reservation, timecards = cast(PayloadType, msg.payload)
                if self.timeline.now() >= reservation.start_time:
                    raise Exception(f'Reservation scheduled in the past. {self.timeline.now() - reservation.start_time}s ago.')

                if reservation.initiator != src:
                    raise Exception(f'Received unexpected REQUEST from {src} with initiator {reservation.initiator}')
                elif reservation.initiator == reservation.responder:
                    raise Exception(f'Invalid reservation, initiator is the responder.')

                self.network_timecards[src] = timecards # Deep copy on request ingress
                self.handle_request(src, reservation)

            case NetworkManagerMsgType.HEARTBEAT:
                self.handle_heartbeat(src, msg)

            case _:
                raise Exception(f'Received unexpected message: {msg.msg_type} from {src}')


    def _schedule(self, node: str, reservation: Reservation) -> bool:
        """Method to attempt a reservation request. If an attempt succeeded, return True; otherwise, return False.

        Args:
            reservation (Reservation): reservation to approve or reject.

        Returns:
            bool: if reservation can be met or not.
        """

        if node in [reservation.initiator, reservation.responder]:
            counter = reservation.memory_size
        else:  # e.g., entanglement swapping nodes need twice the amount of memory
            counter = reservation.memory_size * 2
        timecards = []
        for timecard in self.network_timecards[node]:
            if timecard.add(reservation):
                counter -= 1
                timecards.append(timecard)
            if counter == 0:  # attempt reservation succeeded: enough memory (timecard)
                break

        if counter > 0:  # attempt reservation failed: not enough memory (timecard)
            for timecard in timecards:
                timecard.remove(reservation)  # remove reservation from the timecard that have added the reservation
            return False
        return True

    def generate_path(self, reservation: Reservation) -> list[str]:
        src: str = reservation.initiator
        dst: str = reservation.responder
        if src == dst:
            path = [src, dst]
        elif dst > src:
            path = dijkstra_path(self.graph, src, dst)
        else:
            path = dijkstra_path(self.graph, dst, src)[::-1]
        return path

    def _send_reject(self, src, reservation: Reservation) -> None:
        timecard = self.network_timecards.get(reservation.initiator)
        payload = (reservation, timecard)
        reject_request_msg = NetworkManagerMessage(NetworkManagerMsgType.REJECT, receiver=src, payload=payload)
        self.send_message(reservation.initiator, reject_request_msg)

    def _rollback(self, node: str, reservation: Reservation) -> None:
        for timecard in self.network_timecards[node]:
            timecard.remove(reservation)


    def handle_request(self, src: str, reservation: Reservation) -> None:
        if reservation.path:
            raise Exception(f'Received unexpected reservation with path: {reservation.path}')

        initiator_approve = self._schedule(reservation.initiator, reservation)
        if not initiator_approve: # Fast fail
            self._send_reject(src, reservation)
            return

        responder_approve = self._schedule(reservation.responder, reservation) # Init schedule true here
        if not responder_approve:
            self._rollback(reservation.initiator, reservation)
            self._send_reject(src, reservation)
            return

        # Get the path and transmit to both ends
        path = self.generate_path(reservation)

        approved_reservation = Reservation(reservation.initiator, reservation.responder, reservation.start_time, reservation.end_time, reservation.memory_size, reservation.fidelity, reservation.identity)
        approved_reservation.path = path

        approved_res_pkl = pickle.dumps(approved_reservation)

        initiator_payload = (approved_res_pkl, self.network_timecards[reservation.initiator])
        responder_payload = (approved_res_pkl, self.network_timecards[reservation.responder])

        initiator_approve_msg = NetworkManagerMessage(NetworkManagerMsgType.APPROVE, receiver=reservation.initiator, payload=initiator_payload)
        responder_approve_msg = NetworkManagerMessage(NetworkManagerMsgType.INFORM, receiver=reservation.responder, payload=responder_payload)

        self.send_message(reservation.initiator, initiator_approve_msg)
        self.send_message(reservation.responder, responder_approve_msg)



    def handle_heartbeat(self, src: str, msg) -> None:
        timecards: HeartbeatType = msg.payload
        self.network_timecards[src] = timecards



