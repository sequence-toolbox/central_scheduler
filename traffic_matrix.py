from bisect import bisect_left
import random
from itertools import accumulate

import numpy as np
from sequence.constants import SECOND


class TrafficMatrix:
    def __init__(self, nodes: int):
        self.nodes = nodes
        self.matrix = np.zeros(shape=(nodes,nodes))

    def generate_poisson(self, lam: float=1.0) -> None:
        self.matrix = np.random.poisson(lam=lam, size=(self.nodes, self.nodes))
        np.fill_diagonal(self.matrix, 0) # Remove self-loops

    def to_traffic_pattern(self) -> tuple[list, list]:
        mask = self.matrix > 0
        initiators, responders = np.where(mask)

        src_dst: list = list(zip(initiators, responders))
        traffic_counts: list = self.matrix[mask].tolist()
        total = sum(traffic_counts)

        probs = [count / total for count in traffic_counts] if total > 0 else []

        return src_dst, probs

    def make_request_queue(self, n_requests: int, request_period: float, arrival_rate: float, memo_size: int, fidelity: float, entanglement_number: int, seed: int=0):
        src_dst, probs = self.to_traffic_pattern()
        prob_cdf = list(accumulate(probs))
        np.random.seed(seed)

        requests_queue = []
        curr_time = 0.2 #[s] This is the start time.

        for request_id in range(n_requests):
            index = bisect_left(prob_cdf, np.random.uniform(0,1))
            index = min(index, len(src_dst) - 1)
            src, dst = src_dst[index]
            start_time = curr_time
            end_time = curr_time + request_period
            priority = int(np.random.uniform(0, 15))

            request = (request_id, f'router_{src}', f'router_{dst}',
                       round(start_time*SECOND), round(end_time*SECOND),
                       memo_size, fidelity, entanglement_number, priority)
            requests_queue.append(request)
            curr_time += np.random.exponential(1.0 / arrival_rate) # Exp inter-arrival time.
        return requests_queue