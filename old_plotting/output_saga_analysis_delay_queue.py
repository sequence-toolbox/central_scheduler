import os
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt

from output_saga_analysis_common import read_data

# data parameters
DATA_DIR = 'output_saga_cluster'
max_queue_size = 10000
target_topologies = ['bottleneck', 'caveman', 'star', 'grid']

# plotting parameters
colors = mpl.color_sequences['tab10']
output_dir = 'output_saga_cluster_analysis'


meta_df, data_dfs = read_data(DATA_DIR, max_queue_size)

# compute cdf of reservation delay for each priority
# make separated plots for each topology, as well as topology-combined plots
queue_sizes = [100, 1000, 10000]
unique_topologies = meta_df['topology'].unique()
for topo in target_topologies:
    assert topo in unique_topologies
output_dir_combined = os.path.join(output_dir, 'queue_delay_scaling', 'combined')
os.makedirs(output_dir_combined, exist_ok=True)

# combined figure
fig_combined_cdf, axs_combined_cdf = plt.subplots(len(queue_sizes), 1, sharex=True)

for i, target_topo in enumerate(target_topologies):
    for j, target_queue_size in enumerate(queue_sizes):
        target_idx = int(meta_df[(meta_df.topology == target_topo) & (meta_df.queue_size == target_queue_size)]['df_idx'].item())
        target_df = data_dfs[target_idx]
        target_df = target_df.drop_duplicates(subset='identity')  # remove duplicate reservations

        delay_values = target_df['delayed'].sort_values().reset_index(drop=True)
        delay_values /= 1e12  # convert to seconds
        cdf = np.linspace(1 / len(delay_values), 1, len(delay_values))
        # add to combined figures
        axs_combined_cdf[j].plot(delay_values, cdf, color=colors[i % len(colors)],
                                 label=target_topo.title())

for i, queue_size in enumerate(queue_sizes):
    axs_combined_cdf[i].set_ylabel(f'CDF')
    axs_combined_cdf[i].set_title(f'Queue Size {queue_size}')
axs_combined_cdf[-1].set_xlabel('Reservation Delay (s)')
axs_combined_cdf[0].legend()
axs_combined_cdf[-1].set_xscale('log')
fig_combined_cdf.tight_layout()
fig_combined_cdf.savefig(os.path.join(output_dir_combined, f'cdf_combined.pdf'))
