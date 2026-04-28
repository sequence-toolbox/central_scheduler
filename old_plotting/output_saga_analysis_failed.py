import os
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt

from output_saga_analysis_common import read_data


# data parameters
DATA_DIR = 'output_saga_cluster'
max_queue_size = 10000
stop_time = 1000  # unit: s
target_topologies = ['bottleneck', 'caveman', 'star', 'grid']

# plotting parameters
colors = mpl.color_sequences['tab10']
output_dir = 'output_saga_cluster_analysis'
bar_width = 0.25


meta_df, data_dfs = read_data(DATA_DIR, max_queue_size)

# compute failure amount for each priority and topology
# make only topology-combined plots for this plot type
target_queue_size = 10000
unique_topologies = meta_df['topology'].unique()
for topo in target_topologies:
    assert topo in unique_topologies
output_dir_combined = os.path.join(output_dir, 'failed_analysis', 'combined')
os.makedirs(output_dir_combined, exist_ok=True)

# combined figure
fig, ax = plt.subplots()
failed_amount = []
for i, target_topo in enumerate(target_topologies):
    target_idx = int(meta_df[(meta_df.topology == target_topo) & (meta_df.queue_size == target_queue_size)]['df_idx'].item())
    target_df = data_dfs[target_idx]
    target_df = target_df.drop_duplicates(subset='identity')  # remove duplicate reservations
    unique_priority = np.sort(target_df['priority'].unique())

    by_priority = []
    for j, priority in enumerate(unique_priority):
        idxs = target_df['priority'] == priority
        num_failed = target_df[idxs]['failed'].sum()
        by_priority.append(num_failed)
    failed_amount.append(by_priority)

failed_arr = np.array(failed_amount).astype(float)
failed_arr /= target_queue_size  # convert to fraction
num_priority = len(unique_priority)
x_centers = np.arange(len(unique_topologies))
for priority in range(num_priority):
    x_pos = x_centers + (priority - (num_priority - 1) / 2) * bar_width
    ax.bar(x_pos, failed_arr[:, priority],
           width=bar_width, color=colors[priority % len(colors)], edgecolor='k',
           label=f'Priority {priority}')
ax.set_xticks(x_centers)
ax.set_xticklabels(unique_topologies)
ax.set_xlabel('Topology')
ax.set_ylabel('Fraction of Requests Failed')
ax.set_title(f'Request Failure Rate for Queue Size {target_queue_size}')
ax.legend()

fig.tight_layout()
fig.savefig(os.path.join(output_dir_combined, f'failed_percent_queue_size_{target_queue_size}.pdf'))
