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
min_time_to_serve = 0
max_time_to_serve = 0.15


meta_df, data_dfs = read_data(DATA_DIR, max_queue_size)

# compute cdf of reservation delay for each priority
# make topology-combined plots
target_queue_size = 10000
max_path_to_include = 4
unique_topologies = meta_df['topology'].unique()
for topo in target_topologies:
    assert topo in unique_topologies
output_dir_combined = os.path.join(output_dir, 'fidelity_analysis', 'combined', f'queue_size_{target_queue_size}')
os.makedirs(output_dir_combined, exist_ok=True)

# combined figure
# 1 column for path separation, 1 column for priority separation
fig_combined_cdf, axs_combined_cdf = plt.subplots(3, 2, sharex=True)
fig_combined_hist, axs_combined_hist = plt.subplots(3, 2, sharex=True)
bins = np.linspace(0.5, 1, 100)

for i, target_topo in enumerate(target_topologies):
    target_idx = int(meta_df[(meta_df.topology == target_topo) & (meta_df.queue_size == target_queue_size)]['df_idx'].item())
    target_df = data_dfs[target_idx]
    target_df = target_df.drop_duplicates(subset='identity')  # remove duplicate reservations
    unique_priority = np.sort(target_df['priority'].unique())
    fidelity = target_df['avg_fidelity']

    # iterate through path lengths
    # start from path length 2 (2 adjacent nodes)
    for j, path_length in enumerate(range(2, max_path_to_include + 1)):
        idxs = target_df['path_length'] == path_length
        fidelity_values = fidelity[idxs].sort_values().reset_index(drop=True)
        if fidelity_values.empty:
            continue
        cdf = np.linspace(1 / len(fidelity_values), 1, len(fidelity_values))

        # add to combined figures
        axs_combined_cdf[j, 0].plot(fidelity_values, cdf, color=colors[i % len(colors)],
                                 label=target_topo.title())
        axs_combined_hist[j, 0].hist(fidelity_values, bins=bins,
                                  weights=np.ones(len(fidelity_values)) / len(fidelity_values),
                                  alpha=0.5, color=colors[i % len(colors)],
                                  label=target_topo.title())
        axs_combined_cdf[j, 0].set_title(f'Path Length {path_length}')
        axs_combined_hist[j, 0].set_title(f'Path Length {path_length}')

    for j, priority in enumerate(unique_priority):
        idxs = target_df['priority'] == priority
        fidelity_values = fidelity[idxs].sort_values().reset_index(drop=True)
        cdf = np.linspace(1 / len(fidelity_values), 1, len(fidelity_values))

        # add to combined figures
        axs_combined_cdf[j, 1].plot(fidelity_values, cdf, color=colors[i % len(colors)],
                                 label=target_topo.title())
        axs_combined_hist[j, 1].hist(fidelity_values, bins=bins, weights=np.ones(len(fidelity_values)) / len(fidelity_values),
                                  alpha=0.5, color=colors[i % len(colors)],
                                  label=target_topo.title())
        axs_combined_cdf[j, 1].set_title(f'Priority {priority}')
        axs_combined_hist[j, 1].set_title(f'Priority {priority}')

axs_combined_cdf[2, 0].set_xlabel('Fidelity')
axs_combined_cdf[2, 1].set_xlabel('Fidelity')
axs_combined_cdf[0, 1].legend()
fig_combined_cdf.tight_layout()
fig_combined_cdf.savefig(os.path.join(output_dir_combined, f'cdf_queue_size_{target_queue_size}.pdf'))

axs_combined_hist[2, 0].set_xlabel('Fidelity')
axs_combined_hist[2, 1].set_xlabel('Fidelity')
axs_combined_hist[0, 0].set_ylabel('Density')
axs_combined_hist[1, 0].set_ylabel('Density')
axs_combined_hist[2, 0].set_ylabel('Density')
handles, labels = axs_combined_hist[0, 1].get_legend_handles_labels()
axs_combined_hist[0, 0].legend(handles, labels)
fig_combined_hist.tight_layout()
fig_combined_hist.savefig(os.path.join(output_dir_combined, f'hist_queue_size_{target_queue_size}.pdf'))
