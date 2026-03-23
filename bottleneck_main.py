import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import matplotlib.patches as mpatches
from sequence.utils import log

from traffic_matrix import TrafficMatrix
from sequence.topology.router_net_topo import RouterNetTopo
from sequence.entanglement_management.swapping import EntanglementSwappingA, EntanglementSwappingB
from sequence.entanglement_management.generation import EntanglementGenerationB, EntanglementGenerationA
from sequence.constants import BELL_DIAGONAL_STATE_FORMALISM, SINGLE_HERALDED
from sequence.kernel.quantum_manager import QuantumManager as qm
from sequence.network_management.network_manager import NetworkManager as nm

from request_app import RequestAppTimeToServe
from topology import CentralTopology
from saga_network_manager import CentralNetworkManager

# Experiment Constants
qc_freq = 1e11

EntanglementGenerationB.set_global_type(SINGLE_HERALDED)
EntanglementGenerationA.set_global_type(SINGLE_HERALDED)
EntanglementSwappingA.set_formalism(BELL_DIAGONAL_STATE_FORMALISM)
EntanglementSwappingB.set_formalism(BELL_DIAGONAL_STATE_FORMALISM)

nm_type = 'saga'

nm.set_global_type(nm_type)

if nm_type == 'saga':
    topo = CentralTopology('config/bottleneck.json')
else:
    topo = RouterNetTopo('config/bottleneck_distributed.json')

qm.set_global_manager_formalism(BELL_DIAGONAL_STATE_FORMALISM)
tl = topo.get_timeline()


name_to_apps = {}
for router in topo.get_nodes_by_type(topo.QUANTUM_ROUTER):
    app = RequestAppTimeToServe(router)
    name_to_apps[router.name] = app

# set quantum channel parameters
for qc in topo.get_qchannels():
    qc.frequency = qc_freq

routers = [router for router in topo.get_nodes_by_type(topo.QUANTUM_ROUTER)]
n_nodes = len(routers)

M_traffic = TrafficMatrix(n_nodes)
M_traffic.generate_poisson()
request_queue = M_traffic.make_request_queue(1000, 0.1, 2, 1, 1000)
logging=True
if logging:
    log.set_logger(__name__, tl, 'output.log')
    log.set_logger_level('INFO')
    for x in ["timeline", "resource_manager", "single_heralded", "network_manager", "saga_network_manager", 'rule_manager', 'generation_base', 'request_app']:
        log.track_module(x)
tl.stop_time = request_queue[-1][4]
tl.init()
for request in request_queue:
    id, src_name, dst_name, start_time, end_time, memo_size, fidelity, entanglement_number = request
    app: RequestAppTimeToServe = name_to_apps[src_name]
    app.start(dst_name, start_time, end_time, memo_size, fidelity, entanglement_number, id)

tl.run()
all_results = []
for name, app in name_to_apps.items():
    tts = app.get_tts()
    tp = app.get_throughputs()
    fids = app.get_fidelities()
    for res in tts:
        all_results.append({
            'initiator': res.initiator,
            'responder': res.responder,
            'start_time': res.start_time,
            'end_time': res.end_time,
            'tts': tts[res] * 1e-12,
            'throughput': tp[res],
            'mean_fidelity': np.mean(fids[res]),
            'pairs': len(fids[res])
        })

all_results.sort(key=lambda x: x['start_time'])

df = pd.DataFrame(all_results)
df['start_s'] = df['start_time'] * 1e-12
df['end_s'] = df['end_time'] * 1e-12
df.to_csv('central_2_bottleneck.csv')
