from central_controller import CentralController
import json

import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import matplotlib.patches as mpatches
from sequence.topology.node import QuantumRouter, Node
from sequence.utils import log
from consumption_app import ConsumeApp

from traffic_matrix import TrafficMatrix
from sequence.entanglement_management.swapping import EntanglementSwappingA, EntanglementSwappingB
from sequence.entanglement_management.generation import EntanglementGenerationB, EntanglementGenerationA
from sequence.constants import BELL_DIAGONAL_STATE_FORMALISM, SINGLE_HERALDED
from sequence.kernel.quantum_manager import QuantumManager as qm
from sequence.network_management.network_manager import NetworkManager as nm
from sequence.kernel.process import Process
from sequence.kernel.event import Event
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
    print(f'Running: {nm.get_global_type()}')

    topo = CentralTopology(f'config/{config_file}_saga.json')

    qm.set_global_manager_formalism(BELL_DIAGONAL_STATE_FORMALISM)
    tl = topo.get_timeline()

    name_to_apps = {}
    routers: list[Node] = topo.get_nodes_by_type(topo.QUANTUM_ROUTER)
    for router in routers:
        app = ConsumeApp(router)
        name_to_apps[router.name] = app

    # set quantum channel parameters
    for qc in topo.get_qchannels():
        qc.frequency = qc_freq

    if logging:
        log.set_logger(__name__, tl, f'output_{nm_type}.log')
        log.set_logger_level('INFO')
        for x in ['timeline', 'saga_network_manager', 'network_manager', 'central_controller', 'consumption_app', 'resource_manager', 'single_heralded', 'swapping', 'swapping_bds']:
            log.track_module(x)
    tl.stop_time = 500e12
    tl.init()

    central_controller: CentralController = topo.get_nodes_by_type('Controller')[0]
    process = Process(central_controller, 'start', [request_queue])
    event = Event(2e10, process)
    central_controller.timeline.schedule(event)


    tl.run()
    results = []
    for name, app in name_to_apps.items():
        result = app.get_app_data()
        if result:
            for node, identity, initiator, responder, priority, start_time, end_time, reserved_time, requested_pairs, served_pairs, throughput, completion_time, fulfilled, path_length, first_pair in result:
                results.append({'node': node, 'identity': identity, 'initiator': initiator, 'responder': responder, 'priority': priority,
                                'start_time': start_time, 'end_time': end_time, 'reserved_time': reserved_time, 'requested_pairs': requested_pairs, 'served_pairs': served_pairs, 'throughput': throughput, 'completion_time': completion_time, 'fulfilled': fulfilled, 'path_length': path_length, 'first_pair': first_pair})

    df = pd.DataFrame(results)
    df['retries'] = df['identity'].map(
        lambda i: central_controller.rejected_reservations.get(i, (0, []))[0]
    )

    df['failing_nodes'] = df['identity'].map(
        lambda i: central_controller.rejected_reservations.get(i, (0, None))[1]
    )

    original_start_times = {r[0]: r[3] for r in request_queue}
    df['original_start_time'] = df['identity'].map(original_start_times)
    df['delayed'] = df['start_time'] - df['original_start_time']

    df.sort_values('start_time', ascending=True, inplace=True)
    df.to_csv(f'{nm_type}_output.csv', index=False)

    tl.stop()

    return df


def main():
    config_name = 'bottleneck_10'

    saga_router_count = get_router_count(f'config/{config_name}_saga.json')

    n_nodes = saga_router_count

    M_traffic = TrafficMatrix(n_nodes)
    M_traffic.generate_poisson(lam=5)
    request_queue = M_traffic.make_request_queue(20, 1, 5,1, 1, 20)


    df = run_simulation('saga', request_queue, config_name, logging=True)

if __name__ == '__main__':
    main()