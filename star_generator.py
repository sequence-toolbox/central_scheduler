import argparse
import json
from pathlib import Path

from sequence.constants import SECOND
from sequence.utils.config_generator import router_name_func, generate_nodes, bsm_name_func, generate_classical

from topology import CentralTopology as Topology

def main(network_size, qc_length, qc_attn, delay, output_file, output_directory, stop_time, formalism, node_template, central):
    output_dict = {}
    output_dict[Topology.ALL_TEMPLATES] = node_template

    # Network Info
    cc_delay_ps = delay * 1e9
    controller_delay = cc_delay_ps
    to_bsm_dist: float = qc_length * 1000 / 2 # Convert to meters, get middle
    leaf_degree = 1
    internal_node_degree = network_size

    # Generate the routers
    router_names = [router_name_func(i) for i in range(network_size)]
    nodes: list[dict] = generate_nodes(router_names, leaf_degree, 'perfect_router', measurement_fidelity=0.995, gate_fidelity=0.99)
    for node in nodes:
        print(node['name'])
        if node['name'] == 'router_0':
            node[Topology.MEMO_ARRAY_SIZE] = internal_node_degree


    # Generate the BSM nodes
    bsm_names = [bsm_name_func(0, j + 1) for j in range(network_size-1)]
    bsm_nodes = [{Topology.NAME: bsm_name, Topology.TYPE: Topology.BSM_NODE, Topology.SEED: i, Topology.TEMPLATE: 'perfect_bsm'} for i, bsm_name in enumerate(bsm_names)]
    print(f'BSM: {bsm_nodes}')

    # Generate the central controller
    if central:
        controller_name = 'central'
        controller_node = {Topology.NAME: controller_name, Topology.TYPE: Topology.CONTROLLER, Topology.SEED: 0}

    # Generate the links
    links = []
    qlinks = []
    clinks = []

    for i in range(network_size - 1):
        links.append((router_name_func(0), bsm_name_func(0, i + 1), router_name_func(i + 1)))

    for left, bsm, right in links:
        # Quantum Links (Node -> BSM <- Node)
        qlinks.append({Topology.SRC: left, Topology.DST: bsm, Topology.DISTANCE: to_bsm_dist, Topology.ATTENUATION: qc_attn})
        qlinks.append({Topology.SRC: right, Topology.DST: bsm, Topology.DISTANCE: to_bsm_dist, Topology.ATTENUATION: qc_attn})

        # Classical Links (Node <-> BSM <-> Node)
        clinks.append({Topology.SRC: left, Topology.DST: bsm, Topology.DISTANCE: to_bsm_dist, Topology.DELAY: cc_delay_ps})
        clinks.append({Topology.SRC: right, Topology.DST: bsm, Topology.DISTANCE: to_bsm_dist, Topology.DELAY: cc_delay_ps})
        clinks.append({Topology.SRC: bsm, Topology.DST: left, Topology.DISTANCE: to_bsm_dist, Topology.DELAY: cc_delay_ps})
        clinks.append({Topology.SRC: bsm, Topology.DST: right, Topology.DISTANCE: to_bsm_dist, Topology.DELAY: cc_delay_ps})

    if central:
        for router_name in router_names:
            clinks.append({Topology.SRC: router_name, Topology.DST: controller_name, Topology.DISTANCE: qc_length*1000, Topology.DELAY: controller_delay})
            clinks.append(
                {Topology.SRC: controller_name, Topology.DST: router_name, Topology.DISTANCE: qc_length * 1000, Topology.DELAY: controller_delay})

    if central:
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


if __name__ == '__main__':
    parser = argparse.ArgumentParser('BottleneckTopology', 'Generate a JSON for the Bottleneck topology')
    parser.add_argument('--network_size', '-ns', type=int, help='Number of nodes in the network', required=True)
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

    main(args.network_size, args.qc_length, args.qc_attn, args.cc_delay, args.out, args.directory, args.stop, args.formalism, template, args.central)
