import argparse
import json

import networkx as nx

from config_generator import generate_config


def build_graph(size_x: int, size_y: int) -> nx.Graph:
    G = nx.grid_2d_graph(size_x, size_y)
    for node in G.nodes:
        G.nodes[node]['node_type'] = 'processing'
    return G


def main(size_x, size_y, qc_length, qc_attn, cc_delay, out, directory, stop, formalism, node_template, central):
    g = build_graph(size_x, size_y)
    graph_to_name = generate_config(g, qc_length, qc_attn, cc_delay, out, directory, stop, formalism, node_template, central)
    return g, graph_to_name


if __name__ == '__main__':
    parser = argparse.ArgumentParser('GridTopology', 'Generate a JSON for the Grid topology')
    parser.add_argument('--size_x', '-sx', type=int, help='Number of routers in the x-direction', required=True)
    parser.add_argument('--size_y', '-sy', type=int, help='Number of routers in the y-direction', required=True)
    parser.add_argument('--qc_length', '-ql', type=float, help='Distance of the quantum link between nodes (km)', required=True)
    parser.add_argument('--qc_attn', '-qa', type=float, help='Attenuation of the link (dB/m)', default=0.0002)
    parser.add_argument('--cc_delay', '-cd', type=float, help='Const. delay of the classical channel (ms)', default='1')
    parser.add_argument('--out', '-o', type=str, help='Name of the output file', default='output_grid.json')
    parser.add_argument('--directory', '-d', type=str, help='Directory to save the output', default='tmp')
    parser.add_argument('--stop', '-s', type=float, help='Stop time of the simulation (s)', default=float('inf'))
    parser.add_argument('--formalism', '-f', type=str, help='Formalism of the simulation', default='bell_diagonal')
    parser.add_argument('--central', action='store_true', help='Enable central flag')

    args = parser.parse_args()

    with open('template.json', 'r') as f:
        template = json.load(f)

    main(args.size_x, args.size_y, args.qc_length, args.qc_attn, args.cc_delay,
         args.out, args.directory, args.stop, args.formalism, template, args.central)
