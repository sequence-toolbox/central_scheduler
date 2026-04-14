import os
import glob
import pandas as pd


def read_data(data_directory, max_queue_size=10000):
    data_files = glob.glob(f'{data_directory}/*.csv')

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

    return meta_df, data_dfs
