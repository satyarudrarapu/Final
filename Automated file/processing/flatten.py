import json
import numpy as np
import pandas as pd

def flatten_one_record(record, parent_key=""):
    flat_dict = {}

    for key, value in record.items():
        new_key = (parent_key + "." + key) if parent_key else key

        if isinstance(value, dict):
            flat_dict.update(flatten_one_record(value, parent_key=new_key))

        elif isinstance(value, list):
            if value and all(isinstance(item, dict) for item in value):
                for index, item in enumerate(value):
                    flat_dict.update(
                        flatten_one_record(item, parent_key=new_key + "." + str(index))
                    )
            else:
                flat_dict[new_key] = json.dumps(value, ensure_ascii=False)

        else:
            flat_dict[new_key] = value

    return flat_dict


def parse_json_strings(df):
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].astype(object)

    for col in df.columns:
        new_values = list(df[col])
        changed    = False

        for i in range(len(new_values)):
            cell = new_values[i]
            if isinstance(cell, str):
                stripped = cell.strip()
                if stripped.startswith("{") or stripped.startswith("["):
                    try:
                        parsed = json.loads(stripped)
                        if isinstance(parsed, (dict, list)):
                            new_values[i] = parsed
                            changed = True
                    except Exception:
                        pass
        if changed:
            df[col] = pd.array(new_values, dtype=object)

    return df


def expand_nested_columns(df):
    
    still_changing = True
    passes_done    = 0

    while still_changing and passes_done < 5:
        still_changing = False
        passes_done    = passes_done + 1
        columns_to_expand = []

        for col in df.columns:
            non_null_values = df[col].dropna()
            if non_null_values.empty:
                continue
            first_value = non_null_values.iloc[0]
            if isinstance(first_value, dict):
                columns_to_expand.append((col, "dict"))
            elif isinstance(first_value, (list, np.ndarray)):
                columns_to_expand.append((col, "list"))

        for col, col_type in columns_to_expand:
            try:
                if col_type == "dict":
                    expanded = pd.json_normalize(
                        df[col].apply(lambda x: x if isinstance(x, dict) else {})
                    )
                    expanded.columns = [col + "." + c for c in expanded.columns]
                    df = pd.concat(
                        [df.drop(columns=[col]).reset_index(drop=True),
                         expanded.reset_index(drop=True)],
                        axis=1
                    )
                    still_changing = True

                elif col_type == "list":
                    df[col] = df[col].apply(
                        lambda x: x.tolist() if isinstance(x, np.ndarray) else x
                    )
                    new_cols = {}
                    for i, cell in enumerate(df[col]):
                        items = cell if isinstance(cell, list) else []
                        for idx, item in enumerate(items):
                            if isinstance(item, dict):
                                flat = flatten_one_record(item, parent_key=col + "." + str(idx))
                                for k, v in flat.items():
                                    if k not in new_cols:
                                        new_cols[k] = [None] * len(df)
                                    new_cols[k][i] = v
                            else:
                                key = col + "." + str(idx)
                                if key not in new_cols:
                                    new_cols[key] = [None] * len(df)
                                new_cols[key][i] = item

                    if new_cols:
                        new_df = pd.DataFrame(new_cols)
                        df = pd.concat(
                            [df.drop(columns=[col]).reset_index(drop=True),
                             new_df.reset_index(drop=True)],
                            axis=1
                        )
                    else:
                        df = df.drop(columns=[col]).reset_index(drop=True)

                    still_changing = True

            except Exception:
                pass

    return df


def flatten_json_data(data):
    if isinstance(data, list):
        if len(data) == 0:
            return pd.DataFrame()
        if all(isinstance(item, dict) for item in data):
            return pd.DataFrame([flatten_one_record(row) for row in data])
        return pd.DataFrame({"value": data})

    if isinstance(data, dict):
        all_values = list(data.values())
        all_lists  = all(isinstance(v, list) for v in all_values)
        if all_values and all_lists:
            try:
                return expand_nested_columns(pd.DataFrame(data))
            except Exception:
                pass
        return pd.DataFrame([flatten_one_record(data)])

    return pd.DataFrame([{"value": data}])
