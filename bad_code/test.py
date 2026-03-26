from sequence.app.request_app import RequestApp
import matplotlib.pyplot as plt
import pandas as pd
from sequence.topology.router_net_topo import RouterNetTopo
from sequence.entanglement_management.swapping import EntanglementSwappingA, EntanglementSwappingB
from sequence.entanglement_management.generation import EntanglementGenerationB, EntanglementGenerationA
from sequence.constants import BELL_DIAGONAL_STATE_FORMALISM, SINGLE_HERALDED
from sequence.kernel.quantum_manager import QuantumManager as qm
from sequence.network_management.network_manager import NetworkManager as nm
from sequence.utils import log

from request_app import RequestAppTimeToServe
from topology import CentralTopology
from saga_network_manager import CentralNetworkManager

# Experiment Constants
prep_time = int(1e12)
collect_time = int(50e12)
qc_freq = 1e11

EntanglementGenerationB.set_global_type(SINGLE_HERALDED)
EntanglementGenerationA.set_global_type(SINGLE_HERALDED)
EntanglementSwappingA.set_formalism(BELL_DIAGONAL_STATE_FORMALISM)
EntanglementSwappingB.set_formalism(BELL_DIAGONAL_STATE_FORMALISM)

topo = None

nm.set_global_type('saga')
topo = CentralTopology(f'config/linear_10.json')

qm.set_global_manager_formalism(BELL_DIAGONAL_STATE_FORMALISM)
tl = topo.get_timeline()
tl.stop_time = prep_time + collect_time

log.set_logger(__name__, tl, 'output.log')
log.set_logger_level('INFO')
for x in ["timeline", "single_heralded", "network_manager", 'rule_manager', 'generation_base', 'request_app', 'reservation', 'resource_manager', 'generation_base', 'single_heralded']:
    log.track_module(x)

name_to_apps = {}
for router in topo.get_nodes_by_type(topo.QUANTUM_ROUTER):
    app = RequestApp(router)
    name_to_apps[router.name] = app

# set quantum channel parameters
for qc in topo.get_qchannels():
    qc.frequency = qc_freq

tl.init()
start_app: RequestApp = name_to_apps['router_0']
start_app.start(f'router_9', prep_time, prep_time + collect_time, 1, 1)

tl.run()

print(f'Throughput: {start_app.get_throughput()}')