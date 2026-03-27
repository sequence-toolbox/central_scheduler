from central_controller import CentralController
import json

from networkx import config
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import matplotlib.patches as mpatches
from sequence.topology.node import QuantumRouter, Node
from sequence.utils import log
from consumption_app import ConsumeApp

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
    print(f'Running: {nm.get_global_type()}')

    if nm_type == 'saga':
        topo = CentralTopology(f'config/{config_file}_saga.json')
    else:
        topo = RouterNetTopo(f'config/{config_file}_distributed.json')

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
        log.set_logger_level('DEBUG')
        for x in ['timeline', 'saga_network_manager', 'network_manager', 'central_controller', 'consumption_app', 'resource_manager']:
            log.track_module(x)
    tl.stop_time = 50e12
    tl.init()

    central_controller: CentralController = topo.get_nodes_by_type('Controller')[0]
    process = Process(central_controller, 'start', [request_queue])
    event = Event(2e10, process)
    central_controller.timeline.schedule(event)


    tl.run()
    tts_results = []
    schedule_time_results = []
    for name, app in name_to_apps.items():
        for initiator, responder, start_time, end_time, time_to_serve in app.get_tts():
            tts_results.append({'initiator': initiator, 'responder': responder, 'pair': f'({initiator},{responder})',
                            'start_time': start_time, 'end_time': end_time, 'tts': time_to_serve})

    df = pd.DataFrame(tts_results).sort_values('start_time')

    df.to_csv(f'{nm_type}_output_tts.csv', index=False)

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
    request_queue = M_traffic.make_request_queue(5, 1, 1, 1, 100)

    saga_df_tts = run_simulation('saga', request_queue, config_name, logging=True)

if __name__ == '__main__':
    main()