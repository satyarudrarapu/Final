import pandas as pd
from readers.common import post_process

def read_csv(file_path):
    df = pd.read_csv(file_path, low_memory=False)
    return post_process(df, ".csv")
