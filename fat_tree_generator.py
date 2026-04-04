import argparse
import json
import networkx as nx
from itertools import product, repeat
import matplotlib.pyplot as plt
from pathlib import Path

from sequence.constants import SECOND
from sequence.topology.node import BSMNode
from sequence.utils.config_generator import router_name_func, generate_nodes, bsm_name_func, generate_classical

from topology import CentralTopology as Topology

def build_graph(k: int, n: int):
    G = nx.Graph()

    # Processing Nodes: p for all p in {0,1,...,k-1)^n
    nodes = list(product(range(k), repeat=n))
    G.add_nodes_from(nodes, node_type='processing')
    print(f'Nodes: {nodes}')
    assert len(nodes) == k**n


    # Switches: (w,l) for all w in {0,1,...,k-1}^(n-1) and l in {0,1,...,n-1}
    switches = [(w, l) for l in range(n) for w in product(range(k), repeat=n-1)]
    print(f'Switches: {switches}')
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

def main(k, n, qc_length, qc_attn, delay, output_file, output_directory, stop_time, formalism, node_template, central):
    """Build the k-ary n-tree graph, then convert to sequence config."""
    output_dict = {}
    output_dict[Topology.ALL_TEMPLATES] = node_template

    cc_delay_ps = delay * 1e9
    controller_delay = cc_delay_ps
    to_bsm_dist: float = qc_length * 1000 / 2  # Convert to meters, get middle

    g = build_graph(k, n)

    router_names = [router_name_func(i) for i in range(len(g.nodes))]
    nodes: list[dict] = generate_nodes(router_names, 1, 'perfect_router', measurement_fidelity=0.995, gate_fidelity=0.99)
    graph_to_name = {graph_node: router_names[i] for i, graph_node in enumerate(g.nodes)}
    for sequence_node, graph_node in zip(nodes, g.nodes):
        sequence_node[Topology.MEMO_ARRAY_SIZE] = g.degree(graph_node)
        print(f"{sequence_node['name']}: {g.nodes[graph_node]['node_type']}, "
              f"degree={g.degree(graph_node)}, memo={sequence_node[Topology.MEMO_ARRAY_SIZE]}")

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
        bsm_nodes.append({Topology.NAME: bsm_name, Topology.TYPE: Topology.BSM_NODE, Topology.SEED: i, Topology.TEMPLATE: 'perfect_bsm'})

        # Quantum Links (Node -> BSM <- Node)
        qlinks.append({Topology.SRC: left_name, Topology.DST: bsm_name, Topology.DISTANCE: to_bsm_dist, Topology.ATTENUATION: qc_attn})
        qlinks.append({Topology.SRC: right_name, Topology.DST: bsm_name, Topology.DISTANCE: to_bsm_dist, Topology.ATTENUATION: qc_attn})

        # Classical Links (Node <-> BSM <-> Node)
        clinks.append({Topology.SRC: left_name, Topology.DST: bsm_name, Topology.DISTANCE: to_bsm_dist, Topology.DELAY: cc_delay_ps})
        clinks.append({Topology.SRC: bsm_name, Topology.DST: left_name, Topology.DISTANCE: to_bsm_dist, Topology.DELAY: cc_delay_ps})
        clinks.append({Topology.SRC: right_name, Topology.DST: bsm_name, Topology.DISTANCE: to_bsm_dist, Topology.DELAY: cc_delay_ps})
        clinks.append({Topology.SRC: bsm_name, Topology.DST: right_name, Topology.DISTANCE: to_bsm_dist, Topology.DELAY: cc_delay_ps})

    if central:
        for router in router_names:
            clinks.append({Topology.SRC: controller_name, Topology.DST: router, Topology.DISTANCE: qc_length*1000, Topology.DELAY: controller_delay})
            clinks.append({Topology.SRC: router, Topology.DST: controller_name, Topology.DISTANCE: qc_length*1000, Topology.DELAY: controller_delay})
        output_dict[Topology.ALL_NODE] = nodes + bsm_nodes + [controller_node]
    else:
        output_dict[Topology.ALL_NODE] = nodes + bsm_nodes

    output_dict[Topology.ALL_Q_CHANNEL] = qlinks
    router_clinks = generate_classical(router_names, delay)
    clinks += router_clinks
    output_dict[Topology.ALL_C_CHANNEL] = clinks
    output_dict[Topology.STOP_TIME] = int(stop_time * SECOND) if stop_time != float('inf') else int(1e18)
    output_dict[Topology.FORMALISM] = formalism

    output_dir = Path(output_directory)
    output_dir.mkdir(exist_ok=True)

    with open(output_dir / output_file, 'w') as f:
        json.dump(output_dict, f)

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
