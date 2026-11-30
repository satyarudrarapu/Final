from utils.helpers import clean_column_name, remove_duplicate_column_names
from processing.flatten import parse_json_strings, expand_nested_columns

def post_process(df, extension):
    df.columns = [clean_column_name(col) for col in df.columns]
    df = remove_duplicate_column_names(df)

    if extension in (".csv", ".xlsx", ".xls"):
        df = parse_json_strings(df)

    df = expand_nested_columns(df)

    return df
