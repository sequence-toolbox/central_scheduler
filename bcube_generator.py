"""
BCube Topology
C. Guo et al., “BCube: a high performance, server-centric network architecture for modular data centers,”
SIGCOMM Comput. Commun. Rev., vol. 39, no. 4, pp. 63–74, Aug. 2009, doi: 10.1145/1594977.1592577.
"""
import argparse
import json
from itertools import product
import networkx as nx

from config_generator import generate_config

def build_graph(k: int, n: int):
    """
    Create a BCube graph.
    :param k: Number of levels
    :param n: Number of BCubes.
    :return: NetworkX Graph
    """
    G = nx.Graph()
    assert k >= 1

    # Create the servers addressed by {0,...,n-1}^k+1
    servers: list[tuple] = list(product(range(n), repeat=k+1))
    G.add_nodes_from(servers, node_type='processing', subset=0)

    # Create the switches addressed by {(l,w): l in [0,...,k], s in {0,...,n-1}^k}
    switches = [(l, s) for l in range(k+1) for s in product(range(n), repeat=k)]
    for l, s in sorted(switches):
        G.add_node((l, s), node_type='switch', subset=l + 1)

    for l, s in switches:
        for i in range(n): # There are n-ports on each switch
            index = len(s) - l
            server = s[:index] + (i, ) + s[index:]
            G.add_edge((l,s), server)
    return G

def main(k, n, qc_length, qc_attn, cc_delay, output_file, output_directory, stop_time, formalism, node_template, central):
    g = build_graph(k, n)

    graph_to_name = generate_config(g, qc_length, qc_attn, cc_delay, output_file, output_directory, stop_time,
                                    formalism, node_template, central)

    return g, graph_to_name


if __name__ == '__main__':
    parser = argparse.ArgumentParser('BCube', 'Generate a JSON for the BCube Topology (nBCube_k)')
    parser.add_argument('--k', '-k', type=int, help='Number of layers', required=True)
    parser.add_argument('--n', '-n', type=int, help='Number of BCubes', required=True)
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
