import os
import re

def clean_column_name(name):
    name = re.sub(r"[^0-9a-zA-Z_]", "_", str(name).strip())
    if name and name[0].isdigit():
        name = "col_" + name
    return name

def remove_duplicate_column_names(df):
    seen   = {}
    result = []
    for col in df.columns:
        col = str(col).strip()
        if col in seen:
            seen[col] = seen[col] + 1
            result.append(col + "_" + str(seen[col]))
        else:
            seen[col] = 0
            result.append(col)
    df.columns = result
    return df


def resolve_table_name(file_name, feed):
    mode = feed.get("table_name_mode", "filename").lower()

    if mode == "fixed":
        return feed["table_name"]

    base_name  = os.path.splitext(file_name)[0]
    table_name = re.sub(r"[^0-9a-zA-Z_]", "_", base_name).lower()
    return table_name
