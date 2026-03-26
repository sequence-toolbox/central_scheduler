import json

from networkx import config
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import matplotlib.patches as mpatches
from sequence.topology.node import QuantumRouter, Node
from sequence.utils import log

from traffic_matrix import TrafficMatrix
from sequence.topology.router_net_topo import RouterNetTopo
from sequence.entanglement_management.swapping import EntanglementSwappingA, EntanglementSwappingB
from sequence.entanglement_management.generation import EntanglementGenerationB, EntanglementGenerationA
from sequence.constants import BELL_DIAGONAL_STATE_FORMALISM, SINGLE_HERALDED
from sequence.kernel.quantum_manager import QuantumManager as qm
from sequence.network_management.network_manager import NetworkManager as nm
from sequence.kernel.process import Process
from sequence.kernel.event import Event
from request_app import RequestAppTimeToServe
from topology import CentralTopology
from saga_network_manager import SagaNetworkManager

def get_router_count(config_path):
    with open(config_path, 'r') as f:
        config = json.load(f)
    n_nodes = len([n for n in config['nodes'] if n['type'] == 'QuantumRouter'])
    return n_nodes

def run_simulation(nm_type, request_queue, config_file, logging=False):
    qc_freq = 1e11
    EntanglementGenerationB.set_global_type(SINGLE_HERALDED)
    EntanglementGenerationA.set_global_type(SINGLE_HERALDED)
    EntanglementSwappingA.set_formalism(BELL_DIAGONAL_STATE_FORMALISM)
    EntanglementSwappingB.set_formalism(BELL_DIAGONAL_STATE_FORMALISM)

    nm.set_global_type(nm_type)
    print(nm.get_global_type())

    if nm_type == 'saga':
        topo = CentralTopology(f'config/{config_file}_saga.json')
    else:
        topo = RouterNetTopo(f'config/{config_file}_distributed.json')

    qm.set_global_manager_formalism(BELL_DIAGONAL_STATE_FORMALISM)
    tl = topo.get_timeline()

    name_to_apps = {}
    routers: list[Node] = topo.get_nodes_by_type(topo.QUANTUM_ROUTER)
    for router in routers:
        app = RequestAppTimeToServe(router)
        name_to_apps[router.name] = app

    # set quantum channel parameters
    for qc in topo.get_qchannels():
        qc.frequency = qc_freq

    if logging:
        log.set_logger(__name__, tl, f'output_{nm_type}.log')
        log.set_logger_level('INFO')
        for x in ['timeline', 'saga_network_manager', 'network_manager', 'central_controller', 'request_app']:
            log.track_module(x)
    tl.stop_time = request_queue[-1][4]
    tl.init()
    for request in request_queue:
        id, src_name, dst_name, start_time, end_time, memo_size, fidelity, entanglement_number = request
        app: RequestAppTimeToServe = name_to_apps[src_name]
        #app.start(dst_name, start_time, end_time, memo_size, fidelity, entanglement_number, id)
        #delay = app.node.get_generator().uniform(0, 1)
        delay = start_time - 1e10

        process = Process(app, 'start', [dst_name, start_time, end_time, memo_size, fidelity, entanglement_number, id])
        event = Event(app.node.timeline.now() + delay, process)
        app.node.timeline.schedule(event)


    tl.run()
    results = []
    for name, app in name_to_apps.items():
        for initiator, responder, start_time, end_time, time_to_serve in app.get_tts():
            results.append({'initiator': initiator, 'responder': responder, 'pair': f'({initiator},{responder})',
                            'start_time': start_time, 'end_time': end_time, 'tts': time_to_serve})

    df = pd.DataFrame(results).sort_values('start_time')
    df.to_csv(f'{nm_type}_output.csv', index=False)
    tl.stop()
    return df


def main():
    config_name = 'bottleneck_10'

    saga_router_count = get_router_count(f'config/{config_name}_saga.json')
    distributed_router_count = get_router_count(f'config/{config_name}_distributed.json')

    if saga_router_count != distributed_router_count:
        raise Exception('Config files do not have machine number of quantum routers')
    else:
        n_nodes = saga_router_count

    M_traffic = TrafficMatrix(n_nodes)
    M_traffic.generate_poisson(lam=5)
    request_queue = M_traffic.make_request_queue(100, 1, 1, 1, 100)

    saga_df = run_simulation('saga', request_queue, config_name, logging=True)
    distributed_df = run_simulation('distributed', request_queue, config_name, logging=True)

    plt.plot(saga_df["start_time"] * 1e-9, saga_df["tts"] * 1e-9, marker='o', markersize=3, label='Saga')
    plt.plot(distributed_df["start_time"] * 1e-9, distributed_df["tts"] * 1e-9, marker='x', markersize=3, label='Distributed')
    plt.xlabel("Reservation Start Time (ms)")
    plt.ylabel("Scheduling Latency (ms)")
    plt.tight_layout()
    plt.legend()
    #plt.savefig("tts.pdf", dpi=300, bbox_inches='tight')
    plt.show()

    plt.hist(distributed_df["tts"] / 1e9, bins=20, color='gray', edgecolor='black', alpha=0.7, label='Distributed')
    plt.axvline(saga_df["tts"].mean() / 1e9, color='black', linestyle='--', linewidth=1.5, label='Central')
    plt.xlabel("Scheduling Latency (ms)")
    plt.ylabel("Count")
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.show()

if __name__ == '__main__':
    main()