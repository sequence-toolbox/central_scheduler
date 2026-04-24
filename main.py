import json
import os
import time
import multiprocessing

import numpy as np
import pandas as pd
import itertools
from sequence.constants import BELL_DIAGONAL_STATE_FORMALISM, SINGLE_HERALDED
from sequence.entanglement_management.generation import EntanglementGenerationB, EntanglementGenerationA
from sequence.entanglement_management.swapping import EntanglementSwappingA, EntanglementSwappingB
from sequence.kernel.event import Event
from sequence.kernel.process import Process
from sequence.kernel.quantum_manager import QuantumManager as qm
from sequence.network_management.network_manager import NetworkManager as nm
from sequence.network_management.reservation import Reservation
from sequence.topology.node import Node
from sequence.utils import log

from central_controller import CentralController
from consumption_app import ConsumeApp
from fat_tree_generator import main as ft_gen
from saga_network_manager import SagaNetworkManager
from star_generator import main as star_gen
from bottleneck_generator import main as bottleneck_gen
from bcube_generator import main as bcube_gen
from caveman_generator import main as caveman_gen
from grid_generator import main as grid_gen
from topology import CentralTopology
from traffic_matrix import TrafficMatrix


def get_nodes(config_file: str) -> list:
    """Return a list of node names given a SeQUeNCe config."""
    with open(f'config/{config_file}', 'r') as f:
        config = json.load(f)
    nodes = [n['name'] for n in config['nodes'] if n['type'] == 'QuantumRouter']
    return nodes


def run_simulation(reservation_queue, config_file, stop_time, logging=False):
    qc_freq = 1e11
    EntanglementGenerationB.set_global_type(SINGLE_HERALDED)
    EntanglementGenerationA.set_global_type(SINGLE_HERALDED)
    EntanglementSwappingA.set_formalism(BELL_DIAGONAL_STATE_FORMALISM)
    EntanglementSwappingB.set_formalism(BELL_DIAGONAL_STATE_FORMALISM)


    nm.register('saga', SagaNetworkManager)
    nm.set_global_type('saga')
    topo = CentralTopology(f'config/{config_file}')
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
        log.set_logger(__name__, tl, f'output.log')
        log.set_logger_level('INFO')
        for x in ['timeline', 'saga_network_manager', 'network_manager', 'central_controller', 'consumption_app',
                  'resource_manager', 'single_heralded', 'swapping', 'swapping_bds']:
            log.track_module(x)
    tl.stop_time = stop_time
    bsm_nodes = topo.get_nodes_by_type(topo.BSM_NODE)
    base_seed = int(time.time_ns()) % (2 ** 20) + os.getpid()
    for j, node in enumerate(routers + bsm_nodes):
        node.set_seed(base_seed * 1000 + j)

    tl.init()

    # Schedule the central controller to process roughly after the nodes give their heartbeat.
    central_controller: CentralController = topo.get_nodes_by_type('Controller')[0]
    process = Process(central_controller, 'start', [reservation_queue])
    event = Event(2e10, process)
    central_controller.timeline.schedule(event)

    tl.run()

    # Get the results
    results = []
    for name, app in name_to_apps.items():
        result = app.get_app_data()
        if result:
            for (node, identity, initiator, responder, priority, start_time, end_time, reserved_time, requested_pairs,
                 served_pairs, throughput, completion_time, fulfilled, path_length, first_pair, avg_fidelity,
                 std_fidelity, avg_duration, std_duration) in result:
                results.append({'node': node, 'identity': identity, 'initiator': initiator, 'responder': responder,
                                'priority': priority,
                                'start_time': start_time, 'end_time': end_time, 'reserved_time': reserved_time,
                                'requested_pairs': requested_pairs, 'served_pairs': served_pairs,
                                'throughput': throughput,
                                'completion_time': completion_time, 'fulfilled': fulfilled, 'path_length': path_length,
                                'first_pair': first_pair, 'avg_fidelity': avg_fidelity, 'std_fidelity': std_fidelity,
                                'avg_duration': avg_duration, 'std_duration': std_duration, 'failed': False})

    df = pd.DataFrame(results)
    try:
        df['retries'] = df['identity'].map(
            lambda i: central_controller.rejected_reservations.get(i, (0, []))[0]
        )

        df['failing_nodes'] = df['identity'].map(
            lambda i: central_controller.rejected_reservations.get(i, (0, None))[1]
        )

        original_start_times = {r[0]: r[3] for r in reservation_queue}
        df['original_start_time'] = df['identity'].map(original_start_times)
        df['delayed'] = df['start_time'] - df['original_start_time']

        df.sort_values('start_time', ascending=True, inplace=True)
    except Exception as e:
        print(f'There is likely no pairs generated: {e}')

    delivered_res_ids = set(df['identity']) if not df.empty else set()
    rejected_reservations = central_controller.get_rejected()
    rejected_ids = set([r[0] for r in rejected_reservations])

    # Reservations that were rejected and never delivered. (Too many retries caused the reservation to happen after end time)
    failed_ids = rejected_ids - delivered_res_ids
    assert failed_ids.isdisjoint(delivered_res_ids)

    #print(f'NUM Failed: {len(failed_ids)}')
    #print(f'NUM Delivered: {len(delivered_res_ids)}')
    #print(f'Total Reservations: {len(failed_ids) + len(delivered_res_ids)}')
    queue_ids = set([r[0] for r in reservation_queue])
    missing_ids = queue_ids - (delivered_res_ids | failed_ids) # Approved and never delivered (Success on schedule, but never delivered a pair)
    #print(f'Missing {len(missing_ids)} reservations')

    unfulfilled_ids = missing_ids | failed_ids

    queue_lut = {r[0]: r for r in reservation_queue}
    approved_lut = {r.identity: r for r in central_controller.approved_reservations}
    unfulfilled_rows = []
    for ident in unfulfilled_ids:
        _, _, _, res_start_time, *_ = queue_lut.get(ident)
        scheduled_res: Reservation = approved_lut.get(ident)
        retry_count, failed_nodes = central_controller.rejected_reservations.get(ident, (0, []))
        unfulfilled_rows.append({
            'node': scheduled_res.initiator,
            'identity': ident,
            'initiator': scheduled_res.initiator,
            'responder': scheduled_res.responder,
            'priority': scheduled_res.priority,
            'start_time': scheduled_res.start_time,
            'end_time': scheduled_res.end_time,
            'original_start_time': res_start_time,
            'delayed': scheduled_res.start_time - res_start_time,
            'reserved_time': scheduled_res.end_time - scheduled_res.start_time,
            'path_length': len(scheduled_res.path),
            'requested_pairs': scheduled_res.entanglement_number,
            'served_pairs': 0,
            'fulfilled': False,
            'failed': True,
            'retries': retry_count,
            'failing_nodes': failed_nodes,
        })

    if unfulfilled_rows:
        df = pd.concat([df, pd.DataFrame(unfulfilled_rows)], ignore_index=True)

    assert(df['identity'].nunique() == len(reservation_queue)) # Assert the number of unique id's is the len of reservation queue
    return df


def main(topology: str, queue_size: int, arrival_distribution: str, arrival_rate: float=50):
    with open('template.json', 'r') as f:
        template = json.load(f)

    match topology:
        case 'bottleneck':
            config_file = 'bottleneck_4.json'
            g, g_to_name = bottleneck_gen(12, 13, 10,0.0002,1, config_file, 'config', 1000e12, 'bell_diagonal', template, True)
            M_traffic = TrafficMatrix.from_graph(g, g_to_name)
            M_traffic.generate_poisson(lam=5, seed=3)
            M_traffic.plot_traffic_matrix(f'Asymmetric Bottleneck, res={queue_size}', name='bottleneck_asym')

        case 'bottlenecksym':
            config_file = 'bottleneck_20.json'
            g, g_to_name = bottleneck_gen(15, 15, 10, 0.0002, 1, config_file, 'config', 1000e12, 'bell_diagonal',
                                          template, True)
            M_traffic = TrafficMatrix.from_graph(g, g_to_name)
            M_traffic.generate_poisson(lam=5, seed=3)
            M_traffic.plot_traffic_matrix(f'Bottleneck 15, res={queue_size}', name='bottleneck15')

        case 'grid':
            config_file = 'grid_25.json'
            g, g_to_name = grid_gen(5, 5, 10, 0.0002,1, config_file, 'config', 1000e12, 'bell_diagonal', template, True)
            M_traffic = TrafficMatrix.from_graph(g, g_to_name)
            M_traffic.generate_poisson(lam=5, seed=3)
            M_traffic.plot_traffic_matrix(title=f'5x5 Grid, res={queue_size}', name='grid_25')

        case 'fat_tree':
            config_file = 'fat_tree_5_2.json'
            g, g_to_name = ft_gen(5,2, 10, 0.0002, 1, config_file, 'config', 1000e12, 'bell_diagonal', template, True)
            M_traffic = TrafficMatrix.from_graph(g, g_to_name)
            M_traffic.generate_poisson(lam=5, seed=3)
            M_traffic.plot_traffic_matrix(title=f'Fat Tree k=5, n=2, res={queue_size}', name='fat_tree52')

        case 'star':
            config_file = 'star_20.json'
            g, g_to_name = star_gen(25, 10, 0.0002, 1, config_file, 'config', 1000e12, 'bell_diagonal', template, True)
            M_traffic = TrafficMatrix.from_graph(g, g_to_name)
            M_traffic.generate_poisson(lam=5, seed=3)
            M_traffic.plot_traffic_matrix(title=f'Star 25, res={queue_size}', name='star20')

        case 'bcube':
            config_file = 'bcube_1_5.json'
            g, g_to_name = bcube_gen(1, 5, 10, 0.0002, 1, config_file, 'config', 1000e12, 'bell_diagonal', template, True)
            M_traffic = TrafficMatrix.from_graph(g, g_to_name)
            M_traffic.generate_poisson(lam=5, seed=3)
            M_traffic.plot_traffic_matrix(title=f'BCube k=1 n=5, res={queue_size}', name='bcube25')

        case 'caveman':
            config_file = 'caveman_5_5.json'
            g, g_to_name = caveman_gen(5,5, 10, 0.0002, 1, config_file, 'config', 1000e12, 'bell_diagonal', template, True)
            M_traffic = TrafficMatrix.from_graph(g, g_to_name)
            M_traffic.generate_poisson(lam=5, seed=3)
            M_traffic.plot_traffic_matrix(title=f'Caveman l=5 k=5, res={queue_size}', name='caveman55')

        case _:
            config_file = ''
            M_traffic = TrafficMatrix(['router_x'])


    reservation_queue = M_traffic.make_reservation_queue(arrival_distribution, queue_size, 1, arrival_rate, 1, 0.6, 100, seed=5)

    df = run_simulation(reservation_queue, config_file, 50000e12, logging=False)

    df.to_csv(f'output/output_{topology}_{queue_size}_{arrival_distribution}_{arrival_rate}.csv', index=False)


if __name__ == '__main__':
    topologies = ['bottleneck_sym', 'bottleneck']
    queue_sizes = [10, 100, 1000, 10000]
    run_parallel = True

    arrival_rates = {
        'poisson': list(np.linspace(1, 100, 20, dtype=int)),
        'bernoulli': list(np.linspace(0.05, 1, 20))
    }

    for arrival_distribution, rates in arrival_rates.items():
        for arrival_rate in rates:
            for queue_size in queue_sizes:
                if run_parallel:
                    with multiprocessing.Pool(processes=multiprocessing.cpu_count()) as pool:
                        pool.starmap(main, itertools.product(topologies, [queue_size], [arrival_distribution], [arrival_rate]))
                else:
                    for topology in topologies:
                        main(topology=topology, queue_size=queue_size, arrival_distribution=arrival_distribution, arrival_rate=arrival_rate)
