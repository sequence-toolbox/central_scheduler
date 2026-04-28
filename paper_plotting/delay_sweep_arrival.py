import os
import subprocess
import pandas as pd
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt

from output_saga_analysis_common import read_data_only_filename

# data parameters
DATA_DIR = 'output_cluster_sweep_distribution'
target_topologies = ['bottleneck', 'caveman', 'star', 'grid']

# plotting parameters
cmap_name = 'viridis'
cmap = plt.get_cmap(cmap_name)
plt.rcParams.update()
plt.style.use('ieee.mplstyle')
try:
    latex_v = subprocess.run(['latex', '-v'])
except FileNotFoundError:
    # add latex path to PATH
    os.environ['PATH'] += ':/Library/TeX/texbin'
output_dir = os.path.join('paper_plotting', 'output_figures')
os.makedirs(output_dir, exist_ok=True)


meta_df = read_data_only_filename(DATA_DIR)

# compute cdf of reservation delay for each priority
# make separated plots for each topology, as well as topology-combined plots
target_queue_size = 10000
target_distribution = 'poisson'
unique_priorities = [0, 1, 2]
unique_topologies = meta_df['topology'].unique()
for topo in target_topologies:
    assert topo in unique_topologies
unique_means = meta_df['distribution_mean'].dropna().unique()
output_dir_topo = os.path.join(output_dir, 'sweep_arrival_separated_by_topo')
os.makedirs(output_dir_topo, exist_ok=True)


for i, target_topo in enumerate(target_topologies):
    fig, axs = plt.subplots(len(unique_priorities), 1, sharex=True, layout='compressed')

    matching_entry_idxs = ((meta_df.topology == target_topo) &
                           (meta_df.queue_size == target_queue_size) &
                           (meta_df.arrival_distribution == target_distribution) &
                           (meta_df.distribution_mean.isin(unique_means)))
    matching_entries = meta_df[matching_entry_idxs]
    unique_means = np.sort(matching_entries['distribution_mean'].unique())

    norm = plt.Normalize(vmin=min(unique_means), vmax=max(unique_means))

    for j, target_mean in enumerate(unique_means):
        target_filename_idx = ((meta_df.topology == target_topo) &
                               (meta_df.queue_size == target_queue_size) &
                               (meta_df.distribution_mean == target_mean))
        filename = meta_df[target_filename_idx]['filename'].reset_index(drop=True)[0]
        target_df = pd.read_csv(filename)
        target_df = target_df.drop_duplicates(subset='identity')  # remove duplicate reservations
        assert len(target_df) == target_queue_size

        for k, priority in enumerate(unique_priorities):
            idxs = target_df['priority'] == priority
            delay_values = target_df[idxs]['delayed'].sort_values().reset_index(drop=True)
            delay_values /= 1e12  # convert to seconds
            # cdf = delay_values.cumsum() / delay_values.sum()
            cdf = np.linspace(1 / len(delay_values), 1, len(delay_values))

            # add to separated figure
            color = cmap(norm(target_mean))
            axs[k].plot(delay_values, cdf, color=color)

    axs[-1].set_xlabel('Reservation Delay (s)')
    for j, priority in enumerate(unique_priorities):
        axs[j].set_ylabel('CDF\n' + rf'($p$ = {priority})')
    fig.colorbar(mpl.cm.ScalarMappable(norm=norm, cmap=cmap),
                 ax=axs,
                 label=r'Request Arrival Rate ($\lambda$)')
    # fig.tight_layout()
    fig.savefig(os.path.join(output_dir_topo, f'{target_topo}_queue_size_{target_queue_size}.pdf'))

