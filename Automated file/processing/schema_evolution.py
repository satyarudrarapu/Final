from database.schema import get_schema

def evolve_schema(connection, table_name, df, feed):
    if not feed.get("auto_schema_evolution", False):
        return

    schema = get_schema(df)
    cursor = connection.cursor()

    cursor.execute("SHOW COLUMNS FROM `" + table_name + "`;")
    existing_columns = [row[0] for row in cursor.fetchall()]

    for col_name, col_info in schema.items():
        if col_name not in existing_columns:
            alter_sql = (
                "ALTER TABLE `" + table_name + "` "
                "ADD COLUMN `" + col_name + "` " + col_info["mysql_type"] + " NULL;"
            )
            cursor.execute(alter_sql)

    connection.commit()
    cursor.close()
