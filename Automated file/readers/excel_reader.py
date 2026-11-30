import pandas as pd
from readers.common import post_process

def read_excel(file_path):
    df = pd.read_excel(file_path)
    extension = ".xlsx"  
    return post_process(df, extension)
