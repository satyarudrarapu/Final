import mysql.connector

def get_connection(db_config):
    connection = mysql.connector.connect(
        host = db_config["host"],
        user = db_config["user"],
        password = db_config["password"],
        database = db_config["database"],
        charset = "utf8mb4"
    )
    return connection


def ensure_database(db_config):

    connection = mysql.connector.connect(
        host = db_config["host"],
        user = db_config["user"],
        password = db_config["password"],
        charset = "utf8mb4"
    )
    cursor = connection.cursor()
    cursor.execute(
        "CREATE DATABASE IF NOT EXISTS `" + db_config["database"] + "` "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
    )
    connection.commit()
    cursor.close()
    connection.close()
