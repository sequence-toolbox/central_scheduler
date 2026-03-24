from sequence.constants import SECOND
from sequence.utils.config_generator import router_name_func, generate_nodes, generate_classical, bsm_name_func
import argparse
import json
from topology import CentralTopology as Topology


def main(size_x, size_y, memo_size, qc_length, qc_attn, cc_delay, output_dir, output, stop, formalism, node_template, central):
    output_dict = {}
    output_dict[Topology.ALL_TEMPLATES] = node_template

    # network info
    cc_delay_ps = cc_delay * 1e9
    controller_delay = cc_delay_ps
    to_bsm_dist: float = qc_length * 1000 / 2  # Convert to m, set to middle

    # generate routers
    router_names = [router_name_func(f'{x}_{y}') for x in range(size_x) for y in range(size_y)]
    nodes: list[dict] = generate_nodes(router_names, memo_size, node_template)
    output_dict[Topology.ALL_NODE] = nodes

    # generate links
    all_links = []
    for x in range(size_x):
        for y in range(size_y):
            if x != size_x:
                all_links.append((router_name_func(f'{x}_{y}'), router_name_func(f'{x+1}_{y}')))
            if y != size_y:
                all_links.append((router_name_func(f'{x}_{y}'), router_name_func(f'{x}_{y+1}')))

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

    output_dir.mkdir(exist_ok=True)
    with open(output_dir / output, 'w') as f:
        json.dump(output_dict, f)
