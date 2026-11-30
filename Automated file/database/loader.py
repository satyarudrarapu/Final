import json
import numpy as np
import pandas as pd

def prepare_data_for_mysql(df):
    
    df = df.copy()
    for col in df.columns:
        for i in range(len(df[col])):
            cell = df[col].iloc[i]
            if isinstance(cell, np.ndarray):
                df.at[i, col] = json.dumps(cell.tolist(), ensure_ascii=False)
            elif isinstance(cell, (dict, list)):
                df.at[i, col] = json.dumps(cell, ensure_ascii=False)
    df = df.where(df.notna(), other=None)
    return df


def insert_all_rows(cursor, table_name, df, insert_type="INSERT"):
    column_names = ", ".join("`" + c + "`" for c in df.columns)
    placeholders = ", ".join(["%s"] * len(df.columns))
    insert_sql = insert_type + " INTO `" + table_name + "` (" + column_names + ") VALUES (" + placeholders + ")"
    rows_as_tuples = [tuple(row) for row in df.values]
    cursor.executemany(insert_sql, rows_as_tuples)


def load_append(connection, table_name, df, feed):
    df = prepare_data_for_mysql(df)
    cursor = connection.cursor()
    try:
        primary_keys = feed.get("primary_keys", [])
        pk_columns = [pk for pk in primary_keys if pk in df.columns]

        if not pk_columns:
            insert_all_rows(cursor, table_name, df)
        else:
            insert_all_rows(cursor, table_name, df, insert_type="INSERT IGNORE")

        connection.commit()
    except Exception as error:
        connection.rollback()
        raise error
    finally:
        cursor.close()


def load_overwrite(connection, table_name, df, feed):
   
    df = prepare_data_for_mysql(df)
    cursor = connection.cursor()
    try:
        cursor.execute("TRUNCATE TABLE `" + table_name + "`;")
        insert_all_rows(cursor, table_name, df)
        connection.commit()
    except Exception as error:
        connection.rollback()
        raise error
    finally:
        cursor.close()


def load_merge(connection, table_name, df, feed):

    df = prepare_data_for_mysql(df)
    cursor = connection.cursor()
    try:
        primary_keys = feed.get("primary_keys", [])
        pk_columns = [pk for pk in primary_keys if pk in df.columns]

        if not pk_columns:
            insert_all_rows(cursor, table_name, df)
            connection.commit()
            return

        all_columns = list(df.columns)
        non_pk_columns = [c for c in all_columns if c not in pk_columns]

        if non_pk_columns:
            update_part = ", ".join("`" + c + "` = VALUES(`" + c + "`)" for c in non_pk_columns)
        else:
            update_part = "`" + pk_columns[0] + "` = VALUES(`" + pk_columns[0] + "`)"

        column_names = ", ".join("`" + c + "`" for c in all_columns)
        placeholders = ", ".join(["%s"] * len(all_columns))

        merge_sql = (
            "INSERT INTO `" + table_name + "` (" + column_names + ") "
            "VALUES (" + placeholders + ") "
            "ON DUPLICATE KEY UPDATE " + update_part + ";"
        )
        cursor.executemany(merge_sql, [tuple(row) for row in df.values])
        connection.commit()
    except Exception as error:
        connection.rollback()
        raise error
    finally:
        cursor.close()


def load_data(connection, table_name, df, feed):

    load_mode = feed.get("load_mode", "append").lower()

    if load_mode == "append":
        load_append(connection, table_name, df, feed)

    elif load_mode == "overwrite":
        load_overwrite(connection, table_name, df, feed)

    elif load_mode == "merge":
        load_merge(connection, table_name, df, feed)

    else:
        print("  Unknown load_mode '" + load_mode + "' for feed: " + feed.get("name", ""))
