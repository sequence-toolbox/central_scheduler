"""Generate quantum network with quantum routers customized to add a central controller"""


import json

from networkx import Graph
from sequence.constants import SPEED_OF_LIGHT, MICROSECOND
from sequence.topology.node import QuantumRouter, BSMNode
from sequence.topology.router_net_topo import RouterNetTopo
from sequence.topology.topology import Topology as Topo

from central_controller import CentralController as Controller


class CentralTopology(RouterNetTopo):
    def __init__(self, conf_file_name: str):
        self.graph = None  # the graph of the network
        self.encoding_type = None
        super().__init__(conf_file_name)

    def _load(self, filename: str):
        """Load the config file"""
        with open(filename, 'r') as fh:
            config = json.load(fh)

        self._get_templates(config)
        self._add_qconnections(config)
        self._add_timeline(config)
        self._map_bsm_routers(config)
        self._add_nodes(config)
        self._add_bsm_node_to_router()
        self._add_qchannels(config)
        self._add_cchannels(config)
        self._add_cconnections(config)
        self._generate_forwarding_table(config)

        self._inform_controller_topology() # Addition


    def _add_timeline(self, config: dict) -> None:
        super()._add_timeline(config)

    def _add_nodes(self, config: dict):
        for node in config[Topo.ALL_NODE]:
            seed = node[Topo.SEED]
            node_type = node[Topo.TYPE]
            name = node[Topo.NAME]
            template_name = node.get(Topo.TEMPLATE, None)
            template = self.templates.get(template_name, {})

            if node_type == self.BSM_NODE:
                others = self.bsm_to_router_map[name]
                node_obj = BSMNode(name, self.tl, others, component_templates=template, seed=seed)
            elif node_type == self.QUANTUM_ROUTER:
                memo_size = node.get(self.MEMO_ARRAY_SIZE, 0)
                node_obj = QuantumRouter(name, self.tl, memo_size, seed, component_templates=template, meas_fid=0.995, gate_fid=0.99)
            elif node_type == self.CONTROLLER:
                node_obj = Controller(name, self.tl)
            else:
                raise ValueError("Unknown type of node '{}'".format(node_type))

            node_obj.set_seed(seed)
            self.nodes[node_type].append(node_obj)

    def _generate_forwarding_table(self, config: dict):
        """For static routing.
           Also updating the classical communication delay

        Args:
            config (dict): the config file
        """

        all_paths = {}  # (src, dst) -> (length: float, hop: int, path: tuple), only quantum channels

        graph = Graph()
        for node in config[Topo.ALL_NODE]:
            if node[Topo.TYPE] == self.QUANTUM_ROUTER:
                graph.add_node(node[Topo.NAME])

        costs = {}
        for qc in self.qchannels:
            # update all_paths
            router, bsm = qc.sender.name, qc.receiver
            all_paths[(router, bsm)] = (qc.distance, 0, (router, bsm))
            all_paths[(bsm, router)] = (qc.distance, 0, (bsm, router))

            if bsm not in costs:
                costs[bsm] = [router, qc.distance]
            else:
                costs[bsm] = [router] + costs[bsm]
                costs[bsm][-1] += qc.distance

        graph.add_weighted_edges_from(costs.values())
        self.graph = graph

        def classical_delay(distance: float, hop_count: int) -> int:
            """Model the classical delay as a function of distance and hop count
            """
            return int(1e9)
            #return int(distance / SPEED_OF_LIGHT + hop_count * 20 * MICROSECOND + 100 * MICROSECOND)

        for cc in self.cchannels:
            src = cc.sender.name
            dst = cc.receiver
            if (src, dst) in all_paths:  # BSM - quantum router, quantum router - quantum router
                length, hop_count, path = all_paths[(src, dst)]
                cc.delay = classical_delay(length, hop_count)
                cc.distance = length  # not important
            else:  # controller - quantum_router
                length = cc.distance
                hop_count = 0
                cc.delay = classical_delay(length, hop_count)

    def update_stop_time(self, stop_time: int) -> None:
        """Update the stop time

        Args:
            stop_time (int): time in picoseconds
        """
        self.tl.stop_time = stop_time

    def _inform_controller_topology(self):
        """Inform the controller the topology
        """
        if self.graph:
            controller_list: list[Controller] = self.nodes[self.CONTROLLER]
            assert len(controller_list) == 1, 'There should be one and only one controller'
            controller: Controller = controller_list[0]
            controller.graph = self.graph