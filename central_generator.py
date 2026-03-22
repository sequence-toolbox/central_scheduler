"""This module generates JSON config files for networks in a linear configuration.

Help information may also be obtained using the `-h` flag.

Args:
    linear_size (int): number of nodes in the graph.
    memo_size (int): number of memories per node.
    qc_length (float): distance between nodes (in km).
    qc_atten (float): quantum channel attenuation (in dB/m).
    cc_delay (float): classical channel delay (in ms).

Optional Args:
    -d --directory (str): name of the output directory (default tmp)
    -o --output (str): name of the output file (default out.json).
    -s --stop (float): simulation stop time (in s) (default infinity).
    -p --parallel: sets simulation as parallel and requires addition args:
        server ip (str): IP address of quantum manager server.
        server port (int): port quantum manager server is attached to.
        num. processes (int): number of processes to use for simulation.
        sync/async (bool): denotes if timelines should be synchronous (true) or not (false).
        lookahead (int): simulation lookahead time for timelines (in ps).
    -n --nodes (str): path to csv file providing process information for nodes.
"""

import argparse
import json
import os
from sequence.utils.config_generator import add_default_args, generate_nodes, generate_classical, final_config, router_name_func
from sequence.topology.topology import Topology
from sequence.topology.router_net_topo import RouterNetTopo
from sequence.constants import MILLISECOND


parser = argparse.ArgumentParser()
parser.add_argument('linear_size', type=int, help='number of network nodes')
parser = add_default_args(parser)
args = parser.parse_args()

output_dict = {}

# 0. templates
output_dict[Topology.ALL_TEMPLATES] = \
    {
        "perfect_router": {
            "MemoryArray": {
                "frequency": 200000000.0,
                "coherence_time": -1,
                "efficiency": 1,
                "fidelity": 1,
            }
        },
        "perfect_bsm": {
            "encoding_type": "single_heralded",
            "SingleHeraldedBSM": {
                "detectors": [
                    {
                        "efficiency": 1,
                        "dark_count": 0,
                        "time_resolution": 6,
                        "count_rate": 100000000000.0
                    },
                    {
                        "efficiency": 1,
                        "dark_count": 0,
                        "time_resolution": 6,
                        "count_rate": 100000000000.0
                    }
                ]
            }
        }
    }

router_names = [router_name_func(i) for i in range(args.linear_size)]
nodes = generate_nodes(router_names, args.memo_size, template='perfect_router')



# 1.1 generate bsm nodes
bsm_names = ["BSM_{}_{}".format(i, i + 1) for i in range(args.linear_size - 1)]
bsm_nodes = [{Topology.NAME: bsm_name,
              Topology.TYPE: RouterNetTopo.BSM_NODE,
              Topology.SEED: i, Topology.TEMPLATE: 'perfect_bsm'}
             for i, bsm_name in enumerate(bsm_names)]
nodes += bsm_nodes

# 1.2 generate the controller node
controller_name = "central"
controller_node = {Topology.NAME: controller_name,
                    Topology.TYPE: RouterNetTopo.CONTROLLER,
                    Topology.SEED: 0}
nodes.insert(0, controller_node)

output_dict[Topology.ALL_NODE] = nodes

# 2. generate quantum links, classical with bsm nodes
qchannels = []
cchannels = []
for i, bsm_name in enumerate(bsm_names):
    # qchannels
    qchannels.append({Topology.SRC: router_names[i],
                      Topology.DST: bsm_name,
                      Topology.DISTANCE: args.qc_length * 1000 / 2,
                      Topology.ATTENUATION: args.qc_atten})
    qchannels.append({Topology.SRC: router_names[i + 1],
                      Topology.DST: bsm_name,
                      Topology.DISTANCE: args.qc_length * 1000 / 2,
                      Topology.ATTENUATION: args.qc_atten})
    # cchannels
    for node in [router_names[i], router_names[i + 1]]:
        cchannels.append({Topology.SRC: bsm_name,
                          Topology.DST: node,
                          Topology.DISTANCE: args.qc_length * 1000 / 2,
                          Topology.DELAY: args.cc_delay * MILLISECOND})
        cchannels.append({Topology.SRC: node,
                          Topology.DST: bsm_name,
                          Topology.DISTANCE: args.qc_length * 1000 / 2,
                          Topology.DELAY: args.cc_delay * MILLISECOND})
output_dict[Topology.ALL_Q_CHANNEL] = qchannels

# 2.1 generate classical links
router_cchannels = generate_classical(router_names, args.cc_delay)
cchannels += router_cchannels

# 2.2 generate controller-to-router classical links
controller2router_cchannels = []
for router_name in router_names:
    controller2router_cchannels.append({Topology.SRC: controller_name,
                                        Topology.DST: router_name,
                                        Topology.DISTANCE: args.qc_length * 1000,
                                        Topology.DELAY: args.cc_delay * MILLISECOND})
    controller2router_cchannels.append({Topology.SRC: router_name,
                                        Topology.DST: controller_name,
                                        Topology.DISTANCE: args.qc_length * 1000,
                                        Topology.DELAY: args.cc_delay * MILLISECOND})
cchannels += controller2router_cchannels

output_dict[Topology.ALL_C_CHANNEL] = cchannels


# 3. write other config options to output dictionary
final_config(output_dict, args)

# write final json
path = os.path.join(args.directory, args.output)
output_file = open(path, 'w')
json.dump(output_dict, output_file, indent=4)


# python config/config_generator_line.py 2 10 10 0.0002 1 -d config -o line_2.json -s 10
# python config/config_generator_line.py 5 10 1 0.0002 1 -d config -o line_5.json -s 10