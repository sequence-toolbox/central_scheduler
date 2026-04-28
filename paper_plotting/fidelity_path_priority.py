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
max_path_to_include = 4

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
# 1 column for path separation, 1 column for priority separation
fig_combined_cdf, axs_combined_cdf = plt.subplots(3, 2, sharex=True)
fig_combined_hist, axs_combined_hist = plt.subplots(3, 2, sharex=True)
bins = np.linspace(0.5, 1, 50)

for i, target_topo in enumerate(target_topologies):
    target_idx = ((meta_df.topology == target_topo) &
                  (meta_df.queue_size == target_queue_size) &
                  (meta_df.arrival_distribution == target_distribution) &
                  (meta_df.distribution_mean == target_arrival_rate))
    target_file = meta_df[target_idx]['filename'].reset_index(drop=True)[0]
    target_df = pd.read_csv(target_file)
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
        if path_length == 2:
            label = '1 Hop'
        else:
            label = f'{path_length-1} Hops'
        axs_combined_cdf[j, 0].text(0.05, 0.9, label,
                                    ha='left', va='top', transform=axs_combined_cdf[j, 0].transAxes)
        axs_combined_hist[j, 0].text(0.05, 0.9, label,
                                     ha='left', va='top', transform=axs_combined_hist[j, 0].transAxes)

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
        label = rf'$p$ = {priority}'
        axs_combined_cdf[j, 1].text(0.05, 0.9, label,
                                    ha='left', va='top', transform=axs_combined_cdf[j, 1].transAxes)
        axs_combined_hist[j, 1].text(0.05, 0.9, label,
                                     ha='left', va='top', transform=axs_combined_hist[j, 1].transAxes)

axs_combined_cdf[2, 0].set_xlabel('Fidelity')
axs_combined_cdf[2, 1].set_xlabel('Fidelity')
lines, labels = axs_combined_cdf[0, 1].get_legend_handles_labels()
fig_combined_cdf.legend(lines, labels, loc='lower center', bbox_to_anchor=(0.5, 0.95), ncol=len(target_topologies))
fig_combined_cdf.tight_layout()
fig_combined_cdf.savefig(os.path.join(output_dir, f'pair_fidelity_cdf.pdf'))

axs_combined_hist[2, 0].set_xlabel('Fidelity')
axs_combined_hist[2, 1].set_xlabel('Fidelity')
axs_combined_hist[0, 0].set_ylabel('Density')
axs_combined_hist[1, 0].set_ylabel('Density')
axs_combined_hist[2, 0].set_ylabel('Density')
lines, labels = axs_combined_hist[0, 1].get_legend_handles_labels()
fig_combined_hist.legend(lines, labels, loc='lower center', bbox_to_anchor=(0.5, 0.95), ncol=len(target_topologies))
fig_combined_hist.tight_layout()
fig_combined_hist.savefig(os.path.join(output_dir, f'pair_fidelity_hist.pdf'))
