from sequence.gui.simulator_bindings import QuantumRouter
from sequence.app.request_app import RequestApp
from sequence.constants import SECOND, BELL_DIAGONAL_STATE_FORMALISM
from sequence.kernel.quantum_manager import QuantumManager as qm
from sequence.network_management.network_manager import NetworkManager as nm
from topology import CentralTopology
from saga_network_manager import CentralNetworkManager
import time
import os


def main():
    prep_time = int(1e12)
    collect_time = 35e12
    app_node_name = "router_0"
    other_node_name = "router_1"

    qm.set_global_manager_formalism(BELL_DIAGONAL_STATE_FORMALISM)
    nm.set_global_type('saga')

    topo = CentralTopology('line_2.json')
    topo.update_stop_time(10 * SECOND)



    tl = topo.get_timeline()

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

    app_start.start(other_node_name, prep_time, prep_time + collect_time, 2, 1)

    tl.run()

    print(app_start.get_throughput())


if __name__ == '__main__':
    main()