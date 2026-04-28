from sequence.constants import SECOND
from sequence.utils.config_generator import router_name_func, generate_nodes, generate_classical, final_config, \
    bsm_name_func
import argparse
import json
import os
from topology import CentralTopology as Topology
from pathlib import Path
import networkx as nx
import matplotlib.pyplot as plt

def build_graph(left_degree: int, right_degree: int):
    G = nx.Graph()
    left_nodes = list(range(left_degree))
    bn_left = left_degree
    bn_right = left_degree + 1
    right_nodes = list(range(right_degree + 2, left_degree + right_degree + 2))

    G.add_nodes_from(left_nodes, node_type='processing')
    G.add_node(bn_left, node_type='switch')
    G.add_node(bn_right, node_type='switch')
    G.add_nodes_from(right_nodes, node_type='processing')

    for node in left_nodes:
        G.add_edge(node, bn_left)

    for node in right_nodes:
        G.add_edge(node, bn_right)

    G.add_edge(bn_left, bn_right) # Bottleneck Edge

    return G


def plot_graph(G, output_directory, output_file):
    pos = nx.spring_layout(G, seed=0)

    fig, ax = plt.subplots(figsize=(8, 8))
    nx.draw_networkx_edges(G, pos, ax=ax)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=600)
    ax.set_axis_off()
    fig.tight_layout()

    os.makedirs(output_directory, exist_ok=True)
    base = os.path.splitext(os.path.basename(output_file))[0]
    pdf_path = os.path.join(output_directory, base + '.pdf')
    fig.savefig('bottleneck.pdf', dpi=600, format='pdf', bbox_inches='tight')

    plt.show()
    plt.close(fig)


def main(left_degree, right_degree, qc_length, qc_attn, cc_delay, output_file, output_directory, stop_time, formalism, node_template, central, plot=False):
    """Build the bottleneck graph, then convert to a sequence config."""
    output_dict = {}
    output_dict[Topology.ALL_TEMPLATES] = node_template

    # Get the network size
    cc_delay_ps = cc_delay * 1e9  # Convert ms -> ps
    controller_delay = cc_delay_ps
    to_bsm_dist: float = qc_length * 1000 / 2 # Convert to m, set to middle

    g = build_graph(left_degree, right_degree)

    # Get the router names
    router_names = [router_name_func(i) for i in range(len(g.nodes))]
    nodes: list[dict] = generate_nodes(router_names, 1, 'perfect_router', measurement_fidelity=0.995, gate_fidelity=0.99)
    graph_to_name = {graph_node: router_names[i] for i, graph_node in enumerate(g.nodes)}
    for sequence_node, graph_node in zip(nodes, g.nodes):
        sequence_node[Topology.MEMO_ARRAY_SIZE] = g.degree(graph_node)

    # Create the central controller
    if central:
        controller_name = 'central'
        controller_node = {Topology.NAME: controller_name, Topology.TYPE: Topology.CONTROLLER, Topology.SEED: 0}

    bsm_nodes = []
    qlinks = []
    clinks = []
    for i, (left, right) in enumerate(g.edges()):
        left_name = graph_to_name[left]
        right_name = graph_to_name[right]
        bsm_name = bsm_name_func(left_name, right_name)
        bsm_nodes.append({Topology.NAME: bsm_name, Topology.TYPE: Topology.BSM_NODE, Topology.SEED: i,
                          Topology.TEMPLATE: 'perfect_bsm'})

        # Quantum Links (Node -> BSM <- Node)
        qlinks.append({Topology.SRC: left_name, Topology.DST: bsm_name, Topology.DISTANCE: to_bsm_dist,
                       Topology.ATTENUATION: qc_attn})
        qlinks.append({Topology.SRC: right_name, Topology.DST: bsm_name, Topology.DISTANCE: to_bsm_dist,
                       Topology.ATTENUATION: qc_attn})

        # Classical Links (Node <-> BSM <-> Node)
        clinks.append({Topology.SRC: left_name, Topology.DST: bsm_name, Topology.DISTANCE: to_bsm_dist,
                       Topology.DELAY: cc_delay_ps})
        clinks.append({Topology.SRC: bsm_name, Topology.DST: left_name, Topology.DISTANCE: to_bsm_dist,
                       Topology.DELAY: cc_delay_ps})
        clinks.append({Topology.SRC: right_name, Topology.DST: bsm_name, Topology.DISTANCE: to_bsm_dist,
                       Topology.DELAY: cc_delay_ps})
        clinks.append({Topology.SRC: bsm_name, Topology.DST: right_name, Topology.DISTANCE: to_bsm_dist,
                       Topology.DELAY: cc_delay_ps})

    if central:
        for router in router_names:
            clinks.append({Topology.SRC: controller_name, Topology.DST: router, Topology.DISTANCE: qc_length * 1000,
                           Topology.DELAY: controller_delay})
            clinks.append({Topology.SRC: router, Topology.DST: controller_name, Topology.DISTANCE: qc_length * 1000,
                           Topology.DELAY: controller_delay})
        output_dict[Topology.ALL_NODE] = nodes + bsm_nodes + [controller_node]
    else:
        output_dict[Topology.ALL_NODE] = nodes + bsm_nodes

    output_dict[Topology.ALL_Q_CHANNEL] = qlinks
    router_clinks = generate_classical(router_names, cc_delay)
    clinks += router_clinks
    output_dict[Topology.ALL_C_CHANNEL] = clinks
    output_dict[Topology.STOP_TIME] = int(stop_time * SECOND) if stop_time != float('inf') else int(1e18)
    output_dict[Topology.FORMALISM] = formalism

    output_dir = Path(output_directory)
    output_dir.mkdir(exist_ok=True)

    with open(output_dir / output_file, 'w') as f:
        json.dump(output_dict, f)

    if plot:
        plot_graph(g, output_directory, output_file)

    return g, graph_to_name


if __name__ == '__main__':
    parser = argparse.ArgumentParser('BottleneckTopology', 'Generate a JSON for the Bottleneck topology')
    parser.add_argument('--left_degree', '-ld', type=int, help='Number of nodes on the left end-node of the bottleneck', required=True)
    parser.add_argument('--right_degree', '-rd', type=int, help='Number of nodes on the right end-node of the bottleneck', required=True)
    parser.add_argument('--qc_length', '-ql', type=float, help='Distance of the quantum link between nodes (km)', required=True)
    parser.add_argument('--qc_attn', '-qa', type=float, help='Attenuation of the link (dB/m)', default=0.0002)
    parser.add_argument('--cc_delay', '-cd', type=float, help='Const. delay of the classical channel (ms)', default='1')
    parser.add_argument('--out', '-o', type=str, help='Name of the output file', default='output.json')
    parser.add_argument('--directory', '-d', type=str, help='Directory to save the output', default='tmp')
    parser.add_argument('--stop', '-s', type=float, help='Stop time of the simulation (s)', default=float('inf'))
    parser.add_argument('--formalism', '-f', type=str, help='Formalism of the simulation', default='bell_diagonal')
    parser.add_argument('--central', action='store_true', help='Enable central flag')
    parser.add_argument('--plot', action='store_true', help='Plot the topology and save a high-DPI PDF')
    args = parser.parse_args()

    with open('template.json', 'r') as f:
        template = json.load(f)

    main(args.left_degree, args.right_degree, args.qc_length, args.qc_attn, args.cc_delay, args.out, args.directory, args.stop, args.formalism, template, args.central, args.plot)