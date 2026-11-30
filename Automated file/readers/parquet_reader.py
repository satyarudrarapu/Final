import pandas as pd
from readers.common import post_process

def read_parquet(file_path):
    df = pd.read_parquet(file_path)
    return post_process(df, ".parquet")
