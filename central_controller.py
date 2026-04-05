import copy
from collections import defaultdict

from networkx import dijkstra_path
from networkx.classes import Graph
from sequence.kernel.event import Event
from sequence.kernel.process import Process
from sequence.kernel.timeline import Timeline
from sequence.message import Message
from sequence.network_management.memory_timecard import MemoryTimeCard
from sequence.network_management.network_manager import NetworkManagerMessage
from sequence.network_management.reservation import Reservation
from sequence.topology.node import ClassicalNode
from sequence.utils import log
from heapq import heappush, heappop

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
        self.request_queue = []
        self.rejected_reservations = defaultdict(lambda: (0, [])) # identity -> (retry_count, [failed_nodes])
        self.failed_reservations: list[Reservation] = []

    def start(self, request_queue):
        for traffic_request in request_queue:
            id, src_name, dst_name, start_time, end_time, memo_size, fidelity, entanglement_number, priority = traffic_request
            reservation = Reservation(src_name, dst_name, start_time, end_time, memo_size, fidelity,
                          entanglement_number, id, priority)

            request = (reservation.priority, reservation.start_time, reservation)
            heappush(self.request_queue, request)

        self.process_queue()

    def process_queue(self):
        approved = []

        while self.request_queue:
            request: tuple[int, int, Reservation] = heappop(self.request_queue)
            _, _, reservation = request
            result = self.schedule_reservation(reservation)
            if result:
                approved.append(result)

        for reservation in approved:
            process = Process(self, 'send_approval', [reservation])
            event = Event(reservation.start_time - 5e10, process)
            self.timeline.schedule(event)
            log.logger.info(f'Sending approvals for reservation {reservation}')


    def schedule_reservation(self, reservation: Reservation) -> None | Reservation:
        """
        Attempts to schedule a reservation.
        Returns None if scheduling fails. Return the approved reservation with path appended if succeeded.
        """
        if reservation.path:
            raise Exception(f'Received unexpected reservation with path: {reservation.path}')

        # Generate a path
        path = self.generate_path(reservation)

        # Schedule all nodes in the path
        scheduled = []
        for node in path:
            if self._schedule(node, reservation):
                scheduled.append(node)
            else:
                for prior in scheduled:
                    self._rollback(prior, reservation)
                self.requeue(reservation, node)
                return None

        assert len(scheduled) == len(path)

        approved_reservation = Reservation(reservation.initiator, reservation.responder, reservation.start_time,
                                           reservation.end_time, reservation.memory_size, reservation.fidelity, reservation.entanglement_number, reservation.identity, reservation.priority)
        approved_reservation.path = path
        approved_cpy = copy.deepcopy(approved_reservation)
        return approved_cpy


    def send_approval(self, reservation: Reservation) -> None:
        """
        Scheduled by process_queue. Send approvals to all nodes in the chain.
        """
        for node in reservation.path:
            payload = (reservation, self.network_timecards[node])
            if node == reservation.initiator:
                outbound_msg = NetworkManagerMessage(NetworkManagerMsgType.APPROVE, receiver='network_manager', payload=payload)
            else:
                outbound_msg = NetworkManagerMessage(NetworkManagerMsgType.INFORM, receiver='network_manager', payload=payload)
            self.send_message(node, outbound_msg)


    def requeue(self, reservation: Reservation, node: str) -> None:
        """Greedy Re-queuing"""
        log.logger.info(f'Rejected Reservation: {reservation}. Re-queueing...')

        retry_count, failed_nodes = self.rejected_reservations[reservation.identity]
        failed_nodes.append(node)
        self.rejected_reservations[reservation.identity] = (retry_count + 1, failed_nodes)

        if retry_count >= 5:
            self.failed_reservations.append(reservation)
            return

        backoff_delay = reservation.end_time - reservation.start_time # 1 Timeslot
        backoff_delay = (reservation.priority + 1) * backoff_delay # Priority scaled timeslot
        #backoff_delay = min((2 ** retry_count)*1e12, self.timeline.stop_time) # Exponential backoff 2^t * 1e12
        reservation.start_time = reservation.start_time + backoff_delay
        reservation.end_time = reservation.end_time + backoff_delay

        if reservation.path:
            raise Exception('Path should be empty')

        if reservation.start_time >= self.timeline.stop_time:
            self.failed_reservations.append(reservation)
            return

        heappush(self.request_queue, (reservation.priority, reservation.start_time, reservation))


    def receive_message(self, src: str, msg: Message) -> None:
        msg = copy.deepcopy(msg)
        match msg.msg_type:
            case NetworkManagerMsgType.HEARTBEAT:
                log.logger.debug(f'Received heartbeat from {src}')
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
            if timecard.add(reservation): # Mutates the timecard obj
                counter -= 1
                timecards.append(timecard)
            if counter == 0:  # attempt reservation succeeded: enough memory (timecard)
                log.logger.info(f'Schedule reservation attempt on node {node} succeeded: {reservation}')
                break

        if counter > 0:  # attempt reservation failed: not enough memory (timecard)
            log.logger.info(f'Schedule reservation attempt on node {node} failed: {reservation}')
            for timecard in timecards:
                timecard.remove(reservation)  # Mutate the timecard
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


    def _rollback(self, node: str, reservation: Reservation) -> None:
        for timecard in self.network_timecards[node]:
            timecard.remove(reservation)


    def handle_heartbeat(self, src: str, msg) -> None:
        timecards: HeartbeatType = msg.payload
        self.network_timecards[src] = timecards

    def get_rejected(self) -> list[tuple]:
        return [(identity, count, failed_nodes) for identity, (count, failed_nodes) in self.rejected_reservations.items()]

    def get_failed(self):
        return self.failed_reservations
