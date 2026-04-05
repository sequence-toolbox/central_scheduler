import argparse
import json
from itertools import product

import networkx as nx

from config_generator import generate_config


def build_graph(k: int, n: int):
    G = nx.Graph()

    # Processing Nodes: p for all p in {0,1,...,k-1)^n
    nodes = list(product(range(k), repeat=n))
    G.add_nodes_from(nodes, node_type='processing')
    #print(f'Nodes: {nodes}')
    assert len(nodes) == k**n

    # Switches: (w,l) for all w in {0,1,...,k-1}^(n-1) and l in {0,1,...,n-1}
    switches = [(w, l) for l in range(n) for w in product(range(k), repeat=n-1)]
    #print(f'Switches: {switches}')
    G.add_nodes_from(switches, node_type='switch')
    assert len(switches) == n * k ** (n-1)

    # Create Switch -> Switch edges
    for l in range(n-1):
        for w in product(range(k), repeat=n-1):
            for w_l in range(k):
                w_prime = list(w)
                w_prime[l] = w_l
                G.add_edge((w,l), (tuple(w_prime), l+1))

    # Create Switch -> Node edges
    for w in product(range(k), repeat=n-1):
        for p_last in range(k):
            node = w + (p_last,)
            G.add_edge((w, n-1), node)
    assert G.number_of_edges() == n * k ** n

    return G

def main(k, n, qc_length, qc_attn, cc_delay, output_file, output_directory, stop_time, formalism, node_template, central):
    """Build the k-ary n-tree graph, then convert to sequence config."""

    g = build_graph(k, n)

    graph_to_name = generate_config(g, qc_length, qc_attn, cc_delay, output_file, output_directory, stop_time, formalism, node_template, central)

    return g, graph_to_name



if __name__ == '__main__':
    parser = argparse.ArgumentParser('FatTree', 'Generate a JSON for the Fat Tree (k-ary n-tree) topology')
    parser.add_argument('--k', '-k', type=int, help='Number of switches in a layer (k)', required=True)
    parser.add_argument('--n', '-n', type=int, help='Number of layers (n)', required=True)
    parser.add_argument('--qc_length', '-ql', type=float, help='Distance of the quantum link between nodes (km)', required=True)
    parser.add_argument('--qc_attn', '-qa', type=float, help='Attenuation of the link (dB/m)', default=0.0002)
    parser.add_argument('--cc_delay', '-cd', type=float, help='Const. delay of the classical channel (ms)', default='1')
    parser.add_argument('--out', '-o', type=str, help='Name of the output file', default='output.json')
    parser.add_argument('--directory', '-d', type=str, help='Directory to save the output', default='tmp')
    parser.add_argument('--stop', '-s', type=float, help='Stop time of the simulation (s)', default=float('inf'))
    parser.add_argument('--formalism', '-f', type=str, help='Formalism of the simulation', default='bell_diagonal')
    parser.add_argument('--central', action='store_true', help='Enable central flag')
    args = parser.parse_args()

    with open('template.json', 'r') as f:
        template = json.load(f)

    main(args.k, args.n, args.qc_length, args.qc_attn, args.cc_delay, args.out, args.directory, args.stop, args.formalism, template, args.central)
