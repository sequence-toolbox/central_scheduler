import matplotlib.pyplot as plt
import pandas as pd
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
prep_time = int(1e12)
collect_time = int(50e12)
qc_freq = 1e11

rows = []
for i in range(2,11):
    for mode in ['saga', 'distributed']:
        print(f'Running {mode}: with {i} nodes')
        EntanglementGenerationB.set_global_type(SINGLE_HERALDED)
        EntanglementGenerationA.set_global_type(SINGLE_HERALDED)
        EntanglementSwappingA.set_formalism(BELL_DIAGONAL_STATE_FORMALISM)
        EntanglementSwappingB.set_formalism(BELL_DIAGONAL_STATE_FORMALISM)

        topo = None
        if mode == 'saga':
            nm.set_global_type('saga')
            topo = CentralTopology(f'config/linear_{i}.json')
        elif mode == 'distributed':
            nm.set_global_type('distributed')
            topo = RouterNetTopo(f'config/distributed_linear_{i}.json')
        else:
            raise Exception('Something is very wrong')

        qm.set_global_manager_formalism(BELL_DIAGONAL_STATE_FORMALISM)
        tl = topo.get_timeline()
        tl.stop_time = prep_time + collect_time

        """log.set_logger(__name__, tl, 'output.log')
        log.set_logger_level('INFO')
        for x in ["timeline", "resource_manager", "single_heralded", "network_manager", "saga_network_manager", 'rule_manager', 'generation_base', 'request_app']:
            log.track_module(x)"""

        name_to_apps = {}
        for router in topo.get_nodes_by_type(topo.QUANTUM_ROUTER):
            app = RequestAppTimeToServe(router)
            name_to_apps[router.name] = app

        # set quantum channel parameters
        for qc in topo.get_qchannels():
            qc.frequency = qc_freq

        tl.init()
        start_app: RequestAppTimeToServe = name_to_apps['router_0']
        start_app.start(f'router_{i-1}', prep_time, prep_time + collect_time, 1, 1)

        tl.run()

        tts = start_app.get_latency()
        tts = tts*1e-12

        result = {'throughput': start_app.get_throughput(), 'tts': tts,
                  't1000': start_app.get_time_to_target(1000) * 1e-12, 'mode': mode, 'nodes': i}

        rows.append(result)

        print(f'Time to 1000: {start_app.get_time_to_target(1000) * 1e-12}')
        print(f'Throughput: {start_app.get_throughput()}')
        print(f'TTS: {tts}')

df = pd.DataFrame(rows)
df.to_csv('output.csv', index=False)

fig, ax = plt.subplots()
for mode, group in df.groupby('mode'):
    group = group.sort_values('nodes')
    ax.plot(group['nodes'], group['throughput'], marker='o', label=str(mode).capitalize())

ax.set_xlabel('Number of nodes')
ax.set_ylabel('Throughput [pairs/sec]')
ax.legend()
plt.savefig('throughput_vs_nodes.png', dpi=150, bbox_inches='tight')
plt.show()

fig, ax = plt.subplots()
for mode, group in df.groupby('mode'):
    group = group.sort_values('nodes')
    ax.plot(group['nodes'], group['tts'], marker='o', label=str(mode).capitalize())

ax.set_xlabel('Number of nodes')
ax.set_ylabel('Time to Serve [s]')
ax.legend()
plt.savefig('time_to_serve.png', dpi=150, bbox_inches='tight')
plt.show()

fig, ax = plt.subplots()
for mode, group in df.groupby('mode'):
    group = group.sort_values('nodes')
    ax.plot(group['nodes'], group['t1000'], marker='o', label=str(mode).capitalize())

ax.set_xlabel('Number of nodes')
ax.set_ylabel('Time to 1000 Pairs [s]')
ax.legend()
plt.savefig('time_to_serve.png', dpi=150, bbox_inches='tight')
plt.show()