from sequence.entanglement_management.swapping import EntanglementSwappingA, EntanglementSwappingB
from sequence.entanglement_management.generation import EntanglementGenerationB, EntanglementGenerationA
from sequence.gui.simulator_bindings import QuantumRouter
from sequence.constants import BELL_DIAGONAL_STATE_FORMALISM, SINGLE_HERALDED
from sequence.kernel.quantum_manager import QuantumManager as qm
from sequence.network_management.network_manager import NetworkManager as nm

from request_app import RequestAppTimeToServe
from topology import CentralTopology
from saga_network_manager import CentralNetworkManager
import time
import os
from sequence.utils import log


def main():
    prep_time = int(1e12)
    collect_time = 10e12

    EntanglementGenerationB.set_global_type(SINGLE_HERALDED)
    EntanglementGenerationA.set_global_type(SINGLE_HERALDED)
    EntanglementSwappingA.set_formalism(BELL_DIAGONAL_STATE_FORMALISM)
    EntanglementSwappingB.set_formalism(BELL_DIAGONAL_STATE_FORMALISM)

    nm.set_global_type('saga')

    topo = CentralTopology('config/linear_11.json')
    qm.set_global_manager_formalism(BELL_DIAGONAL_STATE_FORMALISM)

    tl = topo.get_timeline()
    tl.stop_time = prep_time + collect_time

    routers: list[QuantumRouter] = topo.get_nodes_by_type(CentralTopology.QUANTUM_ROUTER)
    bsm_nodes = topo.get_nodes_by_type(CentralTopology.BSM_NODE)

    base_seed = int(time.time_ns()) % (2 ** 20) + os.getpid()
    for j, node in enumerate(routers + bsm_nodes):
        node.set_seed(base_seed * 1000 + j)

    name_to_apps = {}
    for router in routers:
        app = RequestAppTimeToServe(router)
        name_to_apps[router.name] = app

    # initialize and start app
    tl.init()

    start_app: RequestAppTimeToServe = name_to_apps['router_0']
    start_app.start('router_10', prep_time, prep_time + collect_time, 1, 1)

    tl.run()

    print('Throughput: ', start_app.get_throughput())
    print('Latency: ', start_app.get_latency())


if __name__ == '__main__':
    main()