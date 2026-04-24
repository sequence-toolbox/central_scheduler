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
# make separated plots for each topology, as well as topology-combined plots
target_queue_size = 10000
max_path_to_include = 4
unique_topologies = meta_df['topology'].unique()
for topo in target_topologies:
    assert topo in unique_topologies
output_dir_topo = os.path.join(output_dir, 'pair_analysis_path', 'separated_by_topo', f'queue_size_{target_queue_size}')
os.makedirs(output_dir_topo, exist_ok=True)
output_dir_combined = os.path.join(output_dir, 'pair_analysis_path', 'combined', f'queue_size_{target_queue_size}')
os.makedirs(output_dir_combined, exist_ok=True)

# combined figure
fig_combined_cdf, axs_combined_cdf = plt.subplots(max_path_to_include-1, 1, sharex=True)
fig_combined_hist, axs_combined_hist = plt.subplots(max_path_to_include-1, 1, sharex=True)

for i, target_topo in enumerate(target_topologies):
    target_idx = int(meta_df[(meta_df.topology == target_topo) & (meta_df.queue_size == target_queue_size)]['df_idx'].item())
    target_df = data_dfs[target_idx]
    target_df = target_df.drop_duplicates(subset='identity')  # remove duplicate reservations

    fig, axs = plt.subplots(2, 1, sharex=True)
    time_to_serve = target_df['first_pair'] - target_df['start_time']
    min_time = time_to_serve.min()
    max_time = time_to_serve.max()
    bins = np.linspace(min_time / 1e12, max_time / 1e12, 50)

    # iterate through path lengths
    # start from path length 2 (2 adjacent nodes)
    for j, path_length in enumerate(range(2, max_path_to_include+1)):
        idxs = target_df['path_length'] == path_length
        time_to_serve_values = time_to_serve[idxs].sort_values().reset_index(drop=True)
        time_to_serve_values /= 1e12  # convert to seconds
        # cdf = time_to_serve_values.cumsum() / time_to_serve_values.sum()
        cdf = np.linspace(1 / len(time_to_serve_values), 1, len(time_to_serve_values))

        # add to separated figure
        axs[0].hist(time_to_serve_values, bins=bins, alpha=0.5, color=colors[j % len(colors)],
                    label=f'Path Length {path_length}')
        axs[1].plot(time_to_serve_values, cdf, color=colors[j % len(colors)],
                    label=f'Path Length {path_length}')

        # add to combined figures
        axs_combined_cdf[j].plot(time_to_serve_values, cdf, color=colors[i % len(colors)],
                                 label=f'{target_topo}')
        axs_combined_hist[j].hist(time_to_serve_values, bins=bins, alpha=0.5, color=colors[i % len(colors)],
                                  label=f'{target_topo}')

    axs[1].set_xlabel('Time to Serve (s)')
    axs[0].set_ylabel('Count')
    axs[1].set_ylabel('CDF')
    axs[0].legend()
    axs[1].legend()
    axs[1].set_xlim(min_time_to_serve, max_time_to_serve)
    fig.suptitle(f'Time to Serve for {target_topo} Topology with Queue Size {target_queue_size}')
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir_topo, f'{target_topo}_queue_size_{target_queue_size}.pdf'))

for i, path_length in enumerate(range(2, max_path_to_include+1)):
    axs_combined_cdf[i].set_ylabel(f'CDF for Path Length {path_length}')
axs_combined_cdf[-1].set_xlabel('Time to Serve (s)')
axs_combined_cdf[0].legend()
fig_combined_cdf.tight_layout()
fig_combined_cdf.savefig(os.path.join(output_dir_combined, f'cdf_queue_size_{target_queue_size}.pdf'))

for i, path_length in enumerate(range(2, max_path_to_include+1)):
    axs_combined_hist[i].set_ylabel(f'Count for Path Length {path_length}')
axs_combined_hist[-1].set_xlabel('Time to Serve (s)')
axs_combined_hist[0].legend()
fig_combined_hist.tight_layout()
fig_combined_hist.savefig(os.path.join(output_dir_combined, f'hist_queue_size_{target_queue_size}.pdf'))

# for i, priority in enumerate(unique_priority):
#     axs_combined_cdf[i].set_ylabel(f'CDF for Priority {priority}')
# axs_combined_cdf[-1].set_xlabel('Time to Serve (s)')
# axs_combined_cdf[0].legend()
# fig_combined_cdf.tight_layout()
# fig_combined_cdf.savefig(os.path.join(output_dir_combined, f'cdf_queue_size_{target_queue_size}.pdf'))
#
# for i, priority in enumerate(unique_priority):
#     axs_combined_hist[i].set_ylabel(f'Count for Priority {priority}')
# axs_combined_hist[-1].set_xlabel('Time to Serve (s)')
# axs_combined_hist[0].legend()
# fig_combined_hist.tight_layout()
# fig_combined_hist.savefig(os.path.join(output_dir_combined, f'hist_queue_size_{target_queue_size}.pdf'))
