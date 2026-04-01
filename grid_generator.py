from sequence.constants import SECOND
from sequence.utils.config_generator import router_name_func, generate_nodes, generate_classical, bsm_name_func
import argparse
import json
from topology import CentralTopology as Topology
from pathlib import Path


def main(size_x, size_y, memo_size, qc_length, qc_attn, cc_delay, out, directory, stop, formalism, node_template, central):
    output_dict = {}
    output_dict[Topology.ALL_TEMPLATES] = node_template

    # network info
    cc_delay_ps = cc_delay * 1e9
    controller_delay = cc_delay_ps
    to_bsm_dist: float = qc_length * 1000 / 2  # Convert to m, set to middle

    # generate routers
    net_size = size_x * size_y
    router_names = [router_name_func(i) for i in range(net_size)]
    #router_names = [router_name_func(f'{x}_{y}') for x in range(size_x) for y in range(size_y)]
    nodes: list[dict] = generate_nodes(router_names, memo_size, 'perfect_router')
    output_dict[Topology.ALL_NODE] = nodes

    # generate links
    all_links = []
    print(f'Size x: {size_x}')
    print(f'Net Size: {net_size}')
    for i in range(net_size):
        across = i+1
        down = i + size_x
        if across < net_size and (i+1) % size_x != 0:
            print(f'Link {i} -> {across}')
            all_links.append((router_name_func(i), router_name_func(across)))
        if down < net_size:
            print(f'Link {i} -> {down}')
            all_links.append((router_name_func(i), router_name_func(down)))
    assert len(all_links) == size_x * (size_y - 1) + size_y * (size_x - 1)

    # generate cchannels, qchannels, bsm_nodes from links
    cchannels = []
    qchannels = []
    for i, (node1, node2) in enumerate(all_links):
        # add bsm node
        bsm_name = bsm_name_func(node1, node2)
        bsm_node = {Topology.NAME: bsm_name,
                    Topology.TYPE: Topology.BSM_NODE,
                    Topology.SEED: i}
        nodes.append(bsm_node)

        # add qchannels
        qchannels.append({Topology.SRC: node1,
                          Topology.DST: bsm_name,
                          Topology.DISTANCE: to_bsm_dist,
                          Topology.ATTENUATION: qc_attn})
        qchannels.append({Topology.SRC: node2,
                          Topology.DST: bsm_name,
                          Topology.DISTANCE: to_bsm_dist,
                          Topology.ATTENUATION: qc_attn})

        # add cchannels
        cchannels.append({Topology.SRC: bsm_name,
                          Topology.DST: node1,
                          Topology.DISTANCE: to_bsm_dist,
                          Topology.DELAY: cc_delay_ps})
        cchannels.append({Topology.SRC: bsm_name,
                          Topology.DST: node2,
                          Topology.DISTANCE: to_bsm_dist,
                          Topology.DELAY: cc_delay_ps})

    # generate router-router classical channels
    cchannels += generate_classical(router_names, cc_delay)

    # Generate the central controller
    if central:
        controller_name = 'central'
        controller_node = {Topology.NAME: controller_name,
                           Topology.TYPE: Topology.CONTROLLER,
                           Topology.SEED: 0}
        nodes.append(controller_node)
        for router_name in router_names:
            cchannels.append({Topology.SRC: router_name,
                              Topology.DST: controller_name,
                              Topology.DISTANCE: qc_length * 1000,
                              Topology.DELAY: controller_delay})
            cchannels.append({Topology.SRC: controller_name,
                              Topology.DST: router_name,
                              Topology.DISTANCE: qc_length * 1000,
                              Topology.DELAY: controller_delay})

    # write to output dict
    output_dict[Topology.ALL_Q_CHANNEL] = qchannels
    output_dict[Topology.ALL_C_CHANNEL] = cchannels
    output_dict[Topology.STOP_TIME] = int(stop * SECOND) if stop != float('inf') else int(1e18)
    output_dict[Topology.FORMALISM] = formalism

    output_dir = Path(directory)
    output_dir.mkdir(exist_ok=True)
    with open(output_dir / out, 'w') as f:
        json.dump(output_dict, f, indent=4)

if __name__ == '__main__':
    parser = argparse.ArgumentParser('GridTopology', 'Generate a JSON for the Grid topology')
    parser.add_argument('--size_x', '-sx', type=int, help='Number of routers in the x-direction', required=True)
    parser.add_argument('--size_y', '-sy', type=int, help='Number of routers in the y-direction', required=True)
    parser.add_argument('--memo_size', '-ms', type=int, help='Number of memories per router', required=True)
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

    main(args.size_x, args.size_y, args.memo_size, args.qc_length, args.qc_attn, args.cc_delay,
         args.out, args.directory, args.stop, args.formalism, template, args.central)
