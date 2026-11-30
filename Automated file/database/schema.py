import pandas as pd

def get_mysql_type(column_data_type, column_values):
    dtype = str(column_data_type).lower()

    if "datetime" in dtype: return "DATETIME"
    if "bool" in dtype: return "BOOLEAN"

    if "int8" in dtype or "int16" in dtype or "int32" in dtype: return "INT"
    if "int64" in dtype or "int" in dtype: return "BIGINT"
    if "float16" in dtype or "float32" in dtype: return "FLOAT"
    if "float64" in dtype or "float" in dtype: return "DOUBLE"

    if "object" in dtype or "string" in dtype:
        try:
            pd.to_datetime(column_values.dropna().head(50))
            return "DATETIME"
        except Exception:
            pass
        try:
            max_length = int(column_values.dropna().astype(str).str.len().max())
            if max_length <= 255:
                return "VARCHAR(" + str(max(max_length, 1)) + ")"
        except Exception:
            pass
        return "TEXT"

    return "TEXT"


def get_schema(df):
    schema = {}
    for column_name in df.columns:
        column_values = df[column_name]
        mysql_type = get_mysql_type(column_values.dtype, column_values)
        has_null_values = bool(column_values.isnull().any())
        schema[column_name] = {
            "mysql_type" : mysql_type,
            "nullable" : has_null_values
        }
    return schema


def create_table(connection, table_name, df, feed):

    schema = get_schema(df)
    cursor = connection.cursor()

    column_definitions = []
    for col_name, col_info in schema.items():
        null_clause = "NULL" if col_info["nullable"] else "NOT NULL"
        column_definitions.append(
            "    `" + col_name + "` " + col_info["mysql_type"] + " " + null_clause
        )

    primary_keys = feed.get("primary_keys", [])
    pk_columns   = [pk for pk in primary_keys if pk in schema]
    if pk_columns:
        pk_list = ", ".join("`" + pk + "`" for pk in pk_columns)
        column_definitions.append("    PRIMARY KEY (" + pk_list + ")")

    all_columns_sql = ",\n".join(column_definitions)
    create_sql = (
        "CREATE TABLE IF NOT EXISTS `" + table_name + "` (\n" +
        all_columns_sql +
        "\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;"
    )

    cursor.execute(create_sql)
    connection.commit()
    cursor.close()
