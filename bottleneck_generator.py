from sequence.constants import SECOND
from sequence.utils.config_generator import router_name_func, generate_nodes, generate_classical, final_config
import argparse
import json
from topology import CentralTopology as Topology
from pathlib import Path

def main(left_degree, right_degree, bottleneck_size, endnode_size, qc_length, qc_attn, cc_delay, output, directory, stop,formalism, node_template, central):
    if bottleneck_size is None:
        bottleneck_size = max(left_degree, right_degree) # Set bottleneck memo size to max degree

    output_dict = {}
    output_dict[Topology.ALL_TEMPLATES] = node_template

    # Get the network size
    net_size = left_degree + right_degree + 2
    to_bsm_dist: float = qc_length * 1000 / 2 # Convert to m, set to middle
    delay_ps = cc_delay * 1e9 # Convert ms -> ps
    controller_delay = delay_ps

    # Get the router names
    router_names = [router_name_func(i) for i in range(net_size)]
    bottleneck_left_name = f'router_{left_degree}'
    bottleneck_right_name = f'router_{left_degree+1}'

    nodes: list[dict] = generate_nodes(router_names, endnode_size, 'perfect_router')
    for node in nodes:
        if node[Topology.NAME] == bottleneck_left_name or node[Topology.NAME] == bottleneck_right_name:
            node[Topology.MEMO_ARRAY_SIZE] = bottleneck_size

    links = []  # [(left node, bsm, right node), ...]
    qlinks = [] # Quantum channels
    clinks = [] # Classical channels

    bsm_names = []

    # Left side of the BN
    for i in range(left_degree):
        bsm_name = f'BSM_{i}_{left_degree}'
        bsm_names.append(bsm_name)
        links.append((router_names[i], bsm_name, bottleneck_left_name))

    # Bottleneck
    bn_bsm = f'BSM_{left_degree}_{left_degree + 1}' # BSM for the bottleneck nodes
    bsm_names.append(bn_bsm)
    links.append((router_names[left_degree], bn_bsm, router_names[left_degree + 1]))

    # Right side of the BN
    for i in range(left_degree + 2, left_degree + right_degree+2):
        bsm_name=f'BSM_{left_degree + 1}_{i}'
        bsm_names.append(bsm_name)
        links.append((bottleneck_right_name, bsm_name, router_names[i]))

    # Generate the BSM nodes
    bsm_nodes = [{Topology.NAME: bsm_name, Topology.TYPE: Topology.BSM_NODE, Topology.SEED: i, Topology.TEMPLATE: 'perfect_bsm'} for i, bsm_name in enumerate(bsm_names)]

    # Generate the central controller
    if central:
        controller_name = 'central'
        controller_node = {Topology.NAME: controller_name, Topology.TYPE: Topology.CONTROLLER, Topology.SEED: 0}

    for left_node_name, bsm_name, right_node_name in links:
        # BSM QLINKs
        qlinks.append({Topology.SRC: left_node_name, Topology.DST: bsm_name, Topology.DISTANCE: to_bsm_dist, Topology.ATTENUATION: qc_attn})
        qlinks.append({Topology.SRC: right_node_name, Topology.DST: bsm_name, Topology.DISTANCE: to_bsm_dist, Topology.ATTENUATION:qc_attn})

        # Classical Links to node to BSM
        clinks.append({Topology.SRC: left_node_name, Topology.DST: bsm_name, Topology.DISTANCE: to_bsm_dist, Topology.DELAY: delay_ps})
        clinks.append({Topology.SRC: right_node_name, Topology.DST: bsm_name, Topology.DISTANCE: to_bsm_dist, Topology.DELAY: delay_ps})

        # Classical Links from BSM to node
        clinks.append({Topology.SRC: bsm_name, Topology.DST: left_node_name, Topology.DISTANCE: to_bsm_dist, Topology.DELAY: delay_ps})
        clinks.append({Topology.SRC: bsm_name, Topology.DST: right_node_name, Topology.DISTANCE: to_bsm_dist, Topology.DELAY: delay_ps})

    if central:
        for router_name in router_names:
            clinks.append({Topology.SRC: router_name, Topology.DST: controller_name, Topology.DISTANCE: qc_length * 1000, Topology.DELAY: controller_delay})
            clinks.append({Topology.SRC: controller_name, Topology.DST: router_name, Topology.DISTANCE: qc_length * 1000, Topology.DELAY: controller_delay})

    if central:
        output_dict[Topology.ALL_NODE] = nodes + bsm_nodes + [controller_node]
    else:
        output_dict[Topology.ALL_NODE] = nodes + bsm_nodes

    output_dict[Topology.ALL_Q_CHANNEL] = qlinks

    router_clinks = generate_classical(router_names, cc_delay)
    clinks += router_clinks
    output_dict[Topology.ALL_C_CHANNEL] = clinks
    output_dict[Topology.STOP_TIME] = int(stop * SECOND) if stop != float('inf') else int(1e18)
    output_dict[Topology.FORMALISM] = formalism

    output_dir = Path(directory)
    output_dir.mkdir(exist_ok=True)

    with open(output_dir/output, 'w') as f:
        json.dump(output_dict, f)


if __name__ == '__main__':
    parser = argparse.ArgumentParser('BottleneckTopology', 'Generate a JSON for the Bottleneck topology')
    parser.add_argument('--left_degree', '-ld', type=int, help='Number of nodes on the left end-node of the bottleneck', required=True)
    parser.add_argument('--right_degree', '-rd', type=int, help='Number of nodes on the right end-node of the bottleneck', required=True)
    parser.add_argument('--bottleneck_node_size', '-bs', type=int, help='Number of memories on the bottleneck nodes.')
    parser.add_argument('--endnode_size', '-es', type=int, help='Number of memories on the end nodes.', default=2)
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

    main(args.left_degree, args.right_degree, args.bottleneck_node_size, args.endnode_size,
         args.qc_length, args.qc_attn, args.cc_delay, args.out, args.directory, args.stop, args.formalism, template, args.central)