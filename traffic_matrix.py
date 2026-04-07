from bisect import bisect_left
from itertools import accumulate
import matplotlib.pyplot as plt

import numpy as np
from sequence.constants import SECOND


class TrafficMatrix:
    def __init__(self, router_names: list[str]):
        self.router_names = router_names
        self.nodes = len(router_names)
        self.matrix = np.zeros(shape=(self.nodes,self.nodes))

    @classmethod
    def from_graph(cls, g, graph_to_name: dict):
        names = [graph_to_name[n] for n, d in g.nodes(data=True) if d.get('node_type') == 'processing']
        return cls(names)

    def generate_poisson(self, lam: float=1.0, seed: int=1) -> None:
        rng = np.random.default_rng(seed)
        self.matrix = rng.poisson(lam=lam, size=(self.nodes, self.nodes))
        np.fill_diagonal(self.matrix, 0) # Remove self-loops

    def to_traffic_pattern(self) -> tuple[list, list]:
        mask = self.matrix > 0
        initiators, responders = np.where(mask)

        src_dst: list = [(self.router_names[i], self.router_names[j]) for i, j in zip(initiators, responders)]
        traffic_counts: list = self.matrix[mask].tolist()
        total = sum(traffic_counts)

        probs = [count / total for count in traffic_counts] if total > 0 else []

        return src_dst, probs

    def make_reservation_queue(self, arrival_distribution, n_reservation: int, reservation_period: float, arrival_rate: float, memo_size: int, fidelity: float, entanglement_number: int, seed: int=0):
        rng = np.random.default_rng(seed)
        src_dst, probs = self.to_traffic_pattern()
        prob_cdf = list(accumulate(probs))

        reservation_queue = []
        curr_time = 0.2 #[s] This is the start time.

        for reservation_id in range(n_reservation):
            index = bisect_left(prob_cdf, rng.uniform(0,1))
            index = min(index, len(src_dst) - 1)
            src, dst = src_dst[index]
            start_time = curr_time
            end_time = curr_time + reservation_period
            priority = int(rng.uniform(0, 3))

            reservation = (reservation_id, src, dst,
                       round(start_time*SECOND), round(end_time*SECOND),
                       memo_size, fidelity, entanglement_number, priority)
            reservation_queue.append(reservation)
            if arrival_distribution == 'poisson':
                curr_time += rng.exponential(1.0 / arrival_rate) # Exp inter-arrival time.
            elif arrival_distribution == 'bernoulli':
                curr_time += rng.geometric(arrival_rate)
        return reservation_queue

    def plot_traffic_matrix(self, title: str = 'Traffic Matrix', name='output'):
        fig, ax = plt.subplots(figsize=(max(6, self.nodes * 0.6), max(5, self.nodes * 0.5)))
        im = ax.imshow(self.matrix, cmap='Purples')

        ax.set_xticks(range(self.nodes))
        ax.set_yticks(range(self.nodes))
        ax.set_xticklabels(self.router_names, rotation=45, ha='right')
        ax.set_yticklabels(self.router_names)
        ax.set_xlabel('Destination')
        ax.set_ylabel('Source')
        ax.set_title(title)

        # Annotate cells with counts
        for i in range(self.nodes):
            for j in range(self.nodes):
                val = int(self.matrix[i, j])
                if val > 0:
                    ax.text(j, i, str(val), ha='center', va='center',
                            color='white' if val > self.matrix.max() / 2 else 'black')

        fig.colorbar(im, ax=ax, label='Reservation Count')
        plt.tight_layout()
        plt.savefig(f'output/{name}.pdf', dpi=600)