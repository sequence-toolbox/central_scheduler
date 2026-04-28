import os
import glob
import pandas as pd


def parse_filename(filename):
    file_basename = os.path.splitext(os.path.basename(filename))[0]
    parts = file_basename.split('_')
    topology = parts[1]

    # special case for fat tree (two words) topology
    if topology == 'fat':
        topology = 'fat_tree'
        queue_size = int(parts[3])
        arrival_distribution = parts[4]
        if len(parts) == 5:
            distribution_mean = None
        elif len(parts) == 6:
            distribution_mean = float(parts[5])
        else:
            raise ValueError(f'Invalid filename format: {filename}')
    else:
        queue_size = int(parts[2])
        arrival_distribution = parts[3]
        if len(parts) == 4:
            distribution_mean = None
        elif len(parts) == 5:
            distribution_mean = float(parts[4])
        else:
            raise ValueError(f'Invalid filename format: {filename}')

    return topology, queue_size, arrival_distribution, distribution_mean


def read_data(data_directory, max_queue_size=10000):
    data_files = glob.glob(f'{data_directory}/output_*.csv')

    meta_df = pd.DataFrame({'topology': [], 'queue_size': [], 'arrival_distribution': [], 'distribution_mean': [], 'df_idx': []})
    data_dfs = []
    for i, file in enumerate(data_files):
        print(f'Processing file {i+1}/{len(data_files)}: {file}')
        topology, queue_size, arrival_distribution, distribution_mean = parse_filename(file)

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
                                'distribution_mean': [distribution_mean],
                                'df_idx': [i]})
        meta_df = pd.concat([meta_df, new_row])

    meta_df.reset_index(drop=True, inplace=True)

    return meta_df, data_dfs


def read_data_only_filename(data_directory):
    data_files = glob.glob(f'{data_directory}/*.csv')

    meta_df = pd.DataFrame(
        {'topology': [], 'queue_size': [], 'arrival_distribution': [], 'distribution_mean': [], 'filename': []})

    for file in data_files:
        topology, queue_size, arrival_distribution, distribution_mean = parse_filename(file)
        new_row = pd.DataFrame({'topology': [topology],
                                'queue_size': [queue_size],
                                'arrival_distribution': [arrival_distribution],
                                'distribution_mean': [distribution_mean],
                                'filename': file})
        meta_df = pd.concat([meta_df, new_row])

    meta_df.reset_index(drop=True, inplace=True)
    return meta_df
