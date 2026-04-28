import os
import subprocess
import pandas as pd
import ast
import matplotlib.pyplot as plt
import networkx as nx
from sequence.utils.config_generator import router_name_func

from output_saga_analysis_common import read_data_only_filename


# data parameters
DATA_DIR = 'output_cluster_sweep_distribution'
NETWOKR_DIR = 'graph_info'
target_topologies = ['bottleneck', 'caveman', 'star', 'grid']
target_queue_size = 10000
target_distribution = 'poisson'
target_arrival_rate = 53

# plotting parameters
cmap_name = 'viridis'
cmap = plt.get_cmap(cmap_name)
plt.style.use('ieee.mplstyle')
try:
    latex_v = subprocess.run(['latex', '-v'])
except FileNotFoundError:
    # add latex path to PATH
    os.environ['PATH'] += ':/Library/TeX/texbin'
output_dir = os.path.join('paper_plotting', 'output_figures', 'network_congestion')
os.makedirs(output_dir, exist_ok=True)


meta_df = read_data_only_filename(DATA_DIR)
unique_topologies = meta_df['topology'].unique()
for topo in target_topologies:
    assert topo in unique_topologies

for i, target_topo in enumerate(target_topologies):
    print(f'Plotting {target_topo} ({i+1}/{len(target_topologies)})')
    target_idx = ((meta_df.topology == target_topo) &
                  (meta_df.queue_size == target_queue_size) &
                  (meta_df.arrival_distribution == target_distribution) &
                  (meta_df.distribution_mean == target_arrival_rate))
    target_file = meta_df[target_idx]['filename'].reset_index(drop=True)[0]
    target_df = pd.read_csv(target_file)
    target_df = target_df.drop_duplicates(subset='identity')  # remove duplicate reservations

    # get network file and router names
    try:
        network_file = os.path.join(NETWOKR_DIR, target_topo + '.graphml')
        network = nx.read_graphml(network_file)
    except FileNotFoundError:
        network_file = os.path.join(NETWOKR_DIR, target_topo + '.gml')
        network = nx.read_gml(network_file)
    router_names = [router_name_func(i) for i in range(len(network.nodes))]
    graph_to_name = {graph_node: router_names[i] for i, graph_node in enumerate(network.nodes)}

    # get failing nodes
    failing_nodes = target_df['failing_nodes']
    name_to_fail_count = {name: 0 for name in router_names}
    for node_list_str in failing_nodes:
        if type(node_list_str) is str:
            node_list = ast.literal_eval(node_list_str)
            for node_name in node_list:
                name_to_fail_count[node_name] += 1
    max_fail_count = max(name_to_fail_count.values())
    graph_to_fail_rate = {node: name_to_fail_count[graph_to_name[node]]/max_fail_count for node in network.nodes}

    # plot network
    fig, ax = plt.subplots()
    values = [graph_to_fail_rate[node] for node in network.nodes()]
    vmin = 0
    vmax = 1

    match target_topo:
        case 'bottlenecksym':
            pos = nx.spring_layout(network, seed=0)
        case 'bottleneck':
            pos = nx.spring_layout(network, seed=0)
        case 'caveman':
            pos = nx.spring_layout(network, seed=0)
        case 'star':
            # n = network.number_of_nodes() - 1
            # pos = nx.shell_layout(network, nlist=[[0], list(range(1, n + 1))])
            inner_ring = ['0']
            outer_ring = [str(i) for i in range(1, network.number_of_nodes())]
            pos = nx.shell_layout(network, nlist=[inner_ring, outer_ring])
        case 'grid':
            pos = {n: ast.literal_eval(n) for n in network.nodes}
        case _:
            raise ValueError(f'Unknown topology: {target_topo}')

    for node in network.nodes():
        assert node in pos, f'Node {node} not in position dictionary'

    nx.draw(network, pos=pos, cmap=cmap, node_color=values, ax=ax, node_size=60)
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin=vmin, vmax=vmax))
    sm.set_array([])
    cbar = plt.colorbar(sm, ax=ax, label='Number of Conflicts (Normalized)')

    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, f'{target_topo}_network_congestion.pdf'))
