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
target_distribution = 'poisson'
target_arrival_rate = 53

# plotting parameters
colors = mpl.color_sequences['tab10']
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
queue_sizes = [100, 1000, 10000]
unique_topologies = meta_df['topology'].unique()
for topo in target_topologies:
    assert topo in unique_topologies

# combined figure
fig_combined_cdf, axs_combined_cdf = plt.subplots(len(queue_sizes), 1, sharex=True)

for i, target_topo in enumerate(target_topologies):
    for j, target_queue_size in enumerate(queue_sizes):
        target_idx = ((meta_df.topology == target_topo) &
                      (meta_df.queue_size == target_queue_size) &
                      (meta_df.arrival_distribution == target_distribution) &
                      (meta_df.distribution_mean == target_arrival_rate))
        target_file = meta_df[target_idx]['filename'].reset_index(drop=True)[0]
        target_df = pd.read_csv(target_file)
        target_df = target_df.drop_duplicates(subset='identity')  # remove duplicate reservations

        delay_values = target_df['delayed'].sort_values().reset_index(drop=True)
        delay_values /= 1e12  # convert to seconds
        cdf = np.linspace(1 / len(delay_values), 1, len(delay_values))
        # add to combined figures
        axs_combined_cdf[j].plot(delay_values, cdf, color=colors[i % len(colors)],
                                 label=target_topo.title())

for i, queue_size in enumerate(queue_sizes):
    axs_combined_cdf[i].set_ylabel('CDF\n' + rf'($n_o$ = {queue_size})')
# axs_combined_cdf[0].legend()
lines, labels = axs_combined_cdf[0].get_legend_handles_labels()
fig_combined_cdf.legend(lines, labels, loc='lower center', bbox_to_anchor=(0.5, 0.95), ncol=len(target_topologies))
axs_combined_cdf[-1].set_xlabel('Reservation Delay (s)')
axs_combined_cdf[-1].set_xscale('log')
fig_combined_cdf.tight_layout()
fig_combined_cdf.savefig(os.path.join(output_dir, f'queue_size_change.pdf'))
