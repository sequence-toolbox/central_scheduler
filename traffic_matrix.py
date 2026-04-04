from PIL.Image import init
from bisect import bisect_left
from itertools import accumulate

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
        print(f'Processing nodes: {names}')
        switches = [graph_to_name[n] for n, d in g.nodes(data=True) if d.get('node_type') == 'switch']
        print(f'Switch Nodes: {switches}')


        return cls(names)

    def generate_poisson(self, lam: float=1.0) -> None:
        self.matrix = np.random.poisson(lam=lam, size=(self.nodes, self.nodes))
        np.fill_diagonal(self.matrix, 0) # Remove self-loops

    def to_traffic_pattern(self) -> tuple[list, list]:
        mask = self.matrix > 0
        initiators, responders = np.where(mask)

        src_dst: list = [(self.router_names[i], self.router_names[j]) for i, j in zip(initiators, responders)]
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
            priority = int(np.random.uniform(0, 3))

            request = (request_id, src, dst,
                       round(start_time*SECOND), round(end_time*SECOND),
                       memo_size, fidelity, entanglement_number, priority)
            requests_queue.append(request)
            curr_time += np.random.exponential(1.0 / arrival_rate) # Exp inter-arrival time.
        return requests_queue

    def plot_traffic_matrix(self, title: str = 'Traffic Matrix'):
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(max(6, self.nodes * 0.6), max(5, self.nodes * 0.5)))
        im = ax.imshow(self.matrix, cmap='Blues')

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

        fig.colorbar(im, ax=ax, label='Request Count')
        plt.tight_layout()
        plt.show()