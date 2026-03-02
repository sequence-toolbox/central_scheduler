import copy
from typing import cast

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
        match msg.msg_type:
            case NetworkManagerMsgType.REQUEST: # REQUEST ONLY COMES FROM INITIATORS
                # Validate, update timecards, then handle
                reservation, timecards = cast(PayloadType, msg.payload)
                if reservation.initiator != src:
                    raise Exception(f'Received unexpected REQUEST from {src} with initiator {reservation.initiator}')
                elif reservation.initiator == reservation.responder:
                    raise Exception(f'Invalid reservation, initiator is the responder.')

                self.network_timecards[src] = timecards
                self.handle_request(src, reservation)

            case NetworkManagerMsgType.HEARTBEAT:
                self.handle_heartbeat(src, msg)

            case _:
                raise Exception(f'Received unexpected message: {msg.msg_type} from {src}')


    def schedule(self, reservation: Reservation) -> bool:
        # Ensure there is no path on this
        if reservation.path:
            raise Exception(f'Received unexpected reservation with path: {reservation.path}')

        initiator_timecard = self.network_timecards[reservation.initiator]
        responder_timecard = self.network_timecards[reservation.responder]

        return initiator_timecard == responder_timecard # Temporary bool result

    def generate_path(self, reservation: Reservation) -> list[str]:
        path = []
        return path

    def handle_request(self, src: str, reservation: Reservation) -> None:
        # Attempt to complete the schedule request
        schedule_result = self.schedule(reservation)
        if schedule_result:
            # Get the path and transmit to both ends
            path = self.generate_path(reservation)

            # Deep copy when passing back reservation to ensure nodes dont have premature access to path class attr
            approved_reservation: Reservation = copy.deepcopy(reservation)
            approved_reservation.path = path


            initiator_payload = (approved_reservation, self.network_timecards[reservation.initiator])
            responder_payload = (approved_reservation, self.network_timecards[reservation.responder])

            initiator_approve_msg = NetworkManagerMessage(NetworkManagerMsgType.APPROVE, receiver=reservation.initiator, payload=initiator_payload)
            responder_approve_msg = NetworkManagerMessage(NetworkManagerMsgType.APPROVE, receiver=reservation.responder, payload=responder_payload)

            self.send_message(reservation.initiator, initiator_approve_msg)
            self.send_message(reservation.responder, responder_approve_msg)

        else:
            initiator_timecard = self.network_timecards.get(reservation.initiator)
            reject_request_msg = NetworkManagerMessage(NetworkManagerMsgType.REJECT, receiver=src, payload=initiator_timecard)
            self.send_message(reservation.initiator, reject_request_msg)






        pass

    def handle_heartbeat(self, src: str, msg) -> None:
        timecards: HeartbeatType = msg.payload
        self.network_timecards[src] = timecards


