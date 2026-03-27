from typing import cast

from sequence.kernel.event import Event
from sequence.kernel.process import Process
from sequence.network_management.memory_timecard import MemoryTimeCard
from sequence.network_management.network_manager import NetworkManager, NetworkManagerMessage
from sequence.network_management.reservation import Reservation
from sequence.topology.node import QuantumRouter
from sequence.utils import log
from message_types import NetworkManagerMsgType

HEARTBEAT_INTERVAL = 1e10  # ps

type PayloadType = tuple[Reservation, list[MemoryTimeCard]]


@NetworkManager.register('saga')
class SagaNetworkManager(NetworkManager):
    def __init__(self, owner: QuantumRouter, memory_array_name: str, component_templates: dict={}):
        super().__init__(owner, memory_array_name)
        self.routing_protocol = None

    def init(self):
        self.heartbeat()

    def _schedule_heartbeat(self):
        proc = Process(self, 'heartbeat', [])
        event = Event(self.owner.timeline.now() + HEARTBEAT_INTERVAL, proc, self.owner.timeline.schedule_counter)
        self.owner.timeline.schedule(event)

    def received_message(self, src: str, msg: NetworkManagerMessage):
        """We expect a path in the reservation here."""
        if src != 'central':  # Ensure that only central sent the message
            raise Exception(f'Received unexpected message {msg.msg_type} from {src}')
        log.logger.info(f'{self.owner.name} network manager received message from {src}: {msg}')
        match msg.msg_type:
            case NetworkManagerMsgType.APPROVE:  # Initiator got approval
                reservation, timecards = cast(PayloadType, msg.payload)
                self.timecards = timecards
                self.generate_rules(reservation)  # Trigger rule generation with the RM
                if reservation.initiator == self.owner.name:
                    self.owner.get_reservation_result(reservation, True)  # Deliver the result to the Node

            case NetworkManagerMsgType.INFORM:  # Responder got told to fulfill a request
                reservation, timecards = cast(PayloadType, msg.payload)
                self.timecards = timecards
                self.generate_rules(reservation)

                if reservation.responder == self.owner.name:
                    self.owner.get_other_reservation(reservation)

            case NetworkManagerMsgType.REJECT:  # Rejection from controller; only to be sent to the initiator
                reservation, timecards = cast(PayloadType, msg.payload)
                if reservation.initiator == self.owner.name:
                    self.timecards = timecards
                    self.owner.get_reservation_result(reservation, False)
                elif reservation.responder == self.owner.name:
                    raise Exception('Received REJECT from controller when responder.')

            case _:
                raise Exception(f'Received unexpected message {msg.msg_type} from {src}')

    """def request(self, responder, start_time, end_time, memory_size, target_fidelity, entanglement_number=1, identity=0):
        
        res = Reservation(self.owner.name, responder, start_time, end_time, memory_size, target_fidelity,
                          entanglement_number, identity)
        log.logger.info(f'Got reservation request: {res}')
        timecards: list[MemoryTimeCard] = self.get_timecards()
        payload: PayloadType = (res, timecards)
        out_msg = NetworkManagerMessage(NetworkManagerMsgType.REQUEST, 'central', payload)

        self.push('central', out_msg)"""

    def request(self, responder, start_time, end_time, memory_size, target_fidelity, entanglement_number=1, identity=0):
        pass


    def heartbeat(self):
        """Periodically push the timecards to the central controller. Provides heartbeat functionality."""
        timecards = self.get_timecards()
        heartbeat = NetworkManagerMessage(NetworkManagerMsgType.HEARTBEAT, 'central', timecards)
        self.push('central', heartbeat)
        self._schedule_heartbeat()

