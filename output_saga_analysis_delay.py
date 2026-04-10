import os
import glob
import pandas as pd
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt

# data parameters
DATA_DIR = 'output_saga_cluster'
max_queue_size = 10000

# plotting parameters
colors = mpl.color_sequences['tab10']
output_dir = 'output_saga_cluster_analysis'


data_files = glob.glob(f'{DATA_DIR}/*.csv')

# read relevant data from each file
meta_df = pd.DataFrame({'topology': [], 'queue_size': [], 'arrival_distribution': [], 'df_idx': []})
data_dfs = []
for i, file in enumerate(data_files):
    print(f'Processing file {i+1}/{len(data_files)}: {file}')
    file_basename = os.path.splitext(os.path.basename(file))[0]
    file_parts = file_basename.split('_')

    # read data from filename
    topology = file_parts[1:-2]
    if len(topology) == 1:
        topology = topology[0]
    else:
        topology = '_'.join(topology)
    queue_size = int(file_parts[-2])
    arrival_distribution = file_parts[-1]

    # read data from file if small enough
    if queue_size <= max_queue_size:
        df = pd.read_csv(file)
        data_dfs.append(df)
    else:
        print(f'\tSkipping file due to queue size {queue_size} greater than {max_queue_size}')
        data_dfs.append(pd.DataFrame())

    new_row = pd.DataFrame({'topology': [topology],
                            'queue_size': [queue_size],
                            'arrival_distribution': [arrival_distribution],
                            'df_idx': [i]})
    meta_df = pd.concat([meta_df, new_row])

meta_df.reset_index(drop=True, inplace=True)


# compute cdf of reservation delay for each priority
# make separated plots for each topology, as well as topology-combined plots
target_queue_size = 100
unique_topologies = meta_df['topology'].unique()
output_dir_topo = os.path.join(output_dir, 'separated_by_topo', f'queue_size_{target_queue_size}')
os.makedirs(output_dir_topo, exist_ok=True)
output_dir_combined = os.path.join(output_dir, 'combined', f'queue_size_{target_queue_size}')
os.makedirs(output_dir_combined, exist_ok=True)

# combined figure
fig_combined_cdf, axs_combined_cdf = plt.subplots(3, 1, sharex=True)
fig_combined_hist, axs_combined_hist = plt.subplots(3, 1, sharex=True)

for i, target_topo in enumerate(unique_topologies):
    target_idx = int(meta_df[(meta_df.topology == target_topo) & (meta_df.queue_size == target_queue_size)]['df_idx'].item())
    target_df = data_dfs[target_idx]

    fig, axs = plt.subplots(2, 1, sharex=True)
    unique_priority = np.sort(target_df['priority'].unique())
    min_delay = target_df['delayed'].min()
    max_delay = target_df['delayed'].max()
    bins = np.linspace(min_delay/1e12, max_delay/1e12, 50)

    for j, priority in enumerate(unique_priority):
        idxs = target_df['priority'] == priority
        delay_values = target_df[idxs]['delayed'].sort_values().reset_index(drop=True)
        delay_values /= 1e12  # convert to seconds
        cdf = delay_values.cumsum() / delay_values.sum()

        # add to separated figure
        axs[0].hist(delay_values, bins=bins, alpha=0.5, color=colors[j % len(colors)],
                    label=f'Priority {priority}')
        axs[1].plot(delay_values, cdf, color=colors[j % len(colors)],
                    label=f'Priority {priority}')

        # add to combined figures
        axs_combined_cdf[j].plot(delay_values, cdf, color=colors[i % len(colors)],
                                 label=f'{target_topo}')
        axs_combined_hist[j].hist(delay_values, bins=bins, alpha=0.5, color=colors[i % len(colors)],
                                  label=f'{target_topo}')

    axs[1].set_xlabel('Reservation Delay (s)')
    axs[0].set_ylabel('Count')
    axs[1].set_ylabel('CDF')
    axs[0].legend()
    axs[1].legend()
    fig.suptitle(f'Reservation Delay for {target_topo} Topology with Queue Size {target_queue_size}')
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir_topo, f'{target_topo}_queue_size_{target_queue_size}.pdf'))

for i, priority in enumerate(unique_priority):
    axs_combined_cdf[i].set_ylabel(f'CDF for Priority {priority}')
axs_combined_cdf[-1].set_xlabel('Reservation Delay (s)')
axs_combined_cdf[0].legend()
fig_combined_cdf.tight_layout()
fig_combined_cdf.savefig(os.path.join(output_dir_combined, f'cdf_queue_size_{target_queue_size}.pdf'))

for i, priority in enumerate(unique_priority):
    axs_combined_hist[i].set_ylabel(f'Count for Priority {priority}')
axs_combined_hist[-1].set_xlabel('Reservation Delay (s)')
axs_combined_hist[0].legend()
fig_combined_hist.tight_layout()
fig_combined_hist.savefig(os.path.join(output_dir_combined, f'hist_queue_size_{target_queue_size}.pdf'))
