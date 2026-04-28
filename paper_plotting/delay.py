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
target_queue_size = 10000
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
unique_topologies = meta_df['topology'].unique()
for topo in target_topologies:
    assert topo in unique_topologies

# combined figure
fig_combined_cdf, axs_combined_cdf = plt.subplots(3, 1, sharex=True)

for i, target_topo in enumerate(target_topologies):
    # target_idx = int(meta_df[(meta_df.topology == target_topo) & (meta_df.queue_size == target_queue_size)]['df_idx'].item())
    target_idx = ((meta_df.topology == target_topo) &
                  (meta_df.queue_size == target_queue_size) &
                  (meta_df.arrival_distribution == target_distribution) &
                  (meta_df.distribution_mean == target_arrival_rate))
    target_file = meta_df[target_idx]['filename'].reset_index(drop=True)[0]
    target_df = pd.read_csv(target_file)
    target_df = target_df.drop_duplicates(subset='identity')  # remove duplicate reservations
    unique_priority = np.sort(target_df['priority'].unique())

    for j, priority in enumerate(unique_priority):
        idxs = target_df['priority'] == priority
        delay_values = target_df[idxs]['delayed'].sort_values().reset_index(drop=True)
        delay_values /= 1e12  # convert to seconds
        # cdf = delay_values.cumsum() / delay_values.sum()
        cdf = np.linspace(1 / len(delay_values), 1, len(delay_values))

        # add to combined figures
        axs_combined_cdf[j].plot(delay_values, cdf, color=colors[i % len(colors)],
                                 label=target_topo.title())

for i, priority in enumerate(unique_priority):
    axs_combined_cdf[i].set_ylabel(f'CDF\n' + rf'($p$ = {priority})')
# # axs_combined_cdf[0].legend()
lines, labels = axs_combined_cdf[0].get_legend_handles_labels()
fig_combined_cdf.legend(lines, labels, loc='lower center', bbox_to_anchor=(0.5, 0.95), ncol=len(target_topologies))
axs_combined_cdf[-1].set_xlabel('Reservation Delay (s)')
fig_combined_cdf.tight_layout()
fig_combined_cdf.savefig(os.path.join(output_dir, f'cdf_queue_size_10000.pdf'))

