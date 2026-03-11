from tornado.routing import Router
from sequence.topology.router_net_topo import RouterNetTopo
from sequence.entanglement_management.generation import EntanglementGenerationB, EntanglementGenerationA
from sequence.gui.simulator_bindings import QuantumRouter
from sequence.app.request_app import RequestApp
from sequence.constants import BELL_DIAGONAL_STATE_FORMALISM, SINGLE_HERALDED
from sequence.kernel.quantum_manager import QuantumManager as qm
from sequence.network_management.network_manager import NetworkManager as nm
from topology import CentralTopology
from saga_network_manager import CentralNetworkManager
import time
import os
from sequence.utils import log


def main():
    prep_time = int(1e12)
    collect_time = 10e12
    app_node_name = "router_0"
    other_node_name = "router_1"

    EntanglementGenerationB.set_global_type(SINGLE_HERALDED)
    EntanglementGenerationA.set_global_type(SINGLE_HERALDED)

    nm.set_global_type('distributed')

    topo = RouterNetTopo('eg_config.json')
    qm.set_global_manager_formalism(BELL_DIAGONAL_STATE_FORMALISM)

    tl = topo.get_timeline()
    tl.stop_time = prep_time + collect_time

    routers: list[QuantumRouter] = topo.get_nodes_by_type(CentralTopology.QUANTUM_ROUTER)
    bsm_nodes = topo.get_nodes_by_type(CentralTopology.BSM_NODE)

    base_seed = int(time.time_ns()) % (2 ** 20) + os.getpid()
    for j, node in enumerate(routers + bsm_nodes):
        node.set_seed(base_seed * 1000 + j)

    # Find nodes
    start_node = None
    end_node = None
    for node in routers:
        if node.name == app_node_name:
            start_node = node
        elif node.name == other_node_name:
            end_node = node
    if not start_node or not end_node:
        raise ValueError(f"Could not find required nodes")


    # Establishing the apps
    app_start = RequestApp(start_node)
    RequestApp(end_node)

    # initialize and start app
    tl.init()

    log.set_logger(__name__, tl, 'output.log')
    log.set_logger_level('DEBUG')
    for i in ["timeline", "request_app", "single_heralded"]:
        log.track_module(i)

    app_start.start(other_node_name, prep_time, prep_time + collect_time, 1, 1)

    tl.run()

    print(app_start.get_throughput())


if __name__ == '__main__':
    main()