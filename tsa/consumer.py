import json
import time
import os
import threading
import keyring
from keyrings.alt.file import PlaintextKeyring
import pika
import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas

keyring.set_keyring(PlaintextKeyring())

_config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

with open(_config_path, "r", encoding="utf-8") as _f:
    cfg = json.load(_f)

RABBITMQ_HOST = cfg["rabbitmq"]["host"]
RABBITMQ_PORT = cfg["rabbitmq"]["port"]
RABBITMQ_USER = cfg["rabbitmq"]["user"]
RABBITMQ_PASS = cfg["rabbitmq"]["pass"]
RABBITMQ_QUEUE = cfg["rabbitmq"]["queue"]
MAX_PRIORITY = cfg["rabbitmq"]["max_priority"]

SNOWFLAKE_ACCOUNT = cfg["snowflake"]["account"]
SNOWFLAKE_USER = cfg["snowflake"]["user"]
SNOWFLAKE_WAREHOUSE = cfg["snowflake"]["warehouse"]
SNOWFLAKE_DATABASE = cfg["snowflake"]["database"]
SNOWFLAKE_SCHEMA = cfg["snowflake"]["schema"]
SNOWFLAKE_TABLE = cfg["snowflake"]["table"]
STAGING_TABLE = cfg["snowflake"]["staging_table"]

_sf_lock = threading.Lock()
_ack_lock = threading.Lock()

def get_snowflake_connection():

    print("Connecting to Snowflake...")
    print("Browser will open if no cached session exists.")
    conn = snowflake.connector.connect(
        account = SNOWFLAKE_ACCOUNT,
        user = SNOWFLAKE_USER,
        authenticator = "OAUTH_AUTHORIZATION_CODE",
        warehouse = SNOWFLAKE_WAREHOUSE,
        database = SNOWFLAKE_DATABASE,
        schema = SNOWFLAKE_SCHEMA,
        client_store_temporary_credential = True
    )
    print("Snowflake connected.\n")
    return conn

def setup_snowflake(cursor):

    print("Setting up Snowflake objects...")

    cursor.execute(f"CREATE DATABASE IF NOT EXISTS {SNOWFLAKE_DATABASE}")
    cursor.execute(f"USE DATABASE {SNOWFLAKE_DATABASE}")
    print(f" Database : {SNOWFLAKE_DATABASE}")

    cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {SNOWFLAKE_SCHEMA}")
    cursor.execute(f"USE SCHEMA {SNOWFLAKE_SCHEMA}")
    print(f" Schema : {SNOWFLAKE_SCHEMA}")

    cursor.execute(f"""
        CREATE TABLE IF NOT EXISTS {SNOWFLAKE_TABLE} (
            TRAVEL_DATE    DATE   NOT NULL,
            TRAVEL_NUMBERS NUMBER NOT NULL,
            CONSTRAINT pk_{SNOWFLAKE_TABLE}_date
                PRIMARY KEY (TRAVEL_DATE)
        )
    """)
    print(f" Table : {SNOWFLAKE_TABLE}")

    cursor.execute(f"""
        CREATE TABLE IF NOT EXISTS {STAGING_TABLE} (
            TRAVEL_DATE    DATE   NOT NULL,
            TRAVEL_NUMBERS NUMBER NOT NULL
        )
    """)
    print(f" Staging : {STAGING_TABLE}")

    cursor.execute(f"SELECT COUNT(*) FROM {SNOWFLAKE_TABLE}")
    main_count = cursor.fetchone()[0]
    print(f"\n {SNOWFLAKE_TABLE} — {main_count:,} existing rows")
    print(f"\nSnowflake setup complete. Ready to receive batches.")


def bulk_load_batch(conn, year, df):
    
    df = df.copy()
    df.columns = ["TRAVEL_DATE", "TRAVEL_NUMBERS"]
    df["TRAVEL_DATE"]  = pd.to_datetime(df["TRAVEL_DATE"]).dt.date
    df["TRAVEL_NUMBERS"] = df["TRAVEL_NUMBERS"].astype(int)

    with _sf_lock:
        _, nchunks, nrows, _ = write_pandas(
            conn = conn,
            df = df,
            table_name = STAGING_TABLE,
            database = SNOWFLAKE_DATABASE,
            schema = SNOWFLAKE_SCHEMA,
            overwrite = True
        )
        print(f"  [{year}] Staged {nrows} rows in {nchunks} chunk(s)")

        cursor = conn.cursor()
        cursor.execute(f"""
            MERGE INTO {SNOWFLAKE_TABLE} AS target
            USING {STAGING_TABLE} AS source
            ON target.TRAVEL_DATE = source.TRAVEL_DATE
            WHEN MATCHED THEN
                UPDATE SET target.TRAVEL_NUMBERS = source.TRAVEL_NUMBERS
            WHEN NOT MATCHED THEN
                INSERT (TRAVEL_DATE, TRAVEL_NUMBERS)
                VALUES (source.TRAVEL_DATE, source.TRAVEL_NUMBERS)
        """)
        print(f"  [{year}] MERGE complete → {SNOWFLAKE_TABLE}")

        cursor.execute(f"TRUNCATE TABLE {STAGING_TABLE}")
        cursor.close()


def process_batch(ch, method, properties, body, sf_conn):

    try:
        message = json.loads(body.decode("utf-8"))
        year = message["year"]
        records = message["records"]

        print(f"\n[{year}] Received batch: {len(records)} records "
              f"(priority {properties.priority}) "
              f"[thread: {threading.current_thread().name}]")

        df = pd.DataFrame(records)

        if df.empty:
            print(f" [{year}] Empty batch — skipping.")
        else:
            bulk_load_batch(sf_conn, year, df)

            with _sf_lock:
                cursor = sf_conn.cursor()
                cursor.execute(f"SELECT COUNT(*) FROM {SNOWFLAKE_TABLE}")
                total = cursor.fetchone()[0]
                cursor.close()
            print(f"  [{year}] Done. Total rows in Snowflake: {total:,}")

        with _ack_lock:
            ch.basic_ack(delivery_tag=method.delivery_tag)

    except Exception as exc:
        print(f" ERROR [{year}]: {exc}")
        try:
            with _ack_lock:
                ch.basic_nack(
                    delivery_tag = method.delivery_tag,
                    requeue = True
                )
        except Exception:
            pass


def get_rabbitmq_channel():
    credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASS)
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(
            host = RABBITMQ_HOST,
            port = RABBITMQ_PORT,
            credentials = credentials,
            heartbeat = 0,
            blocked_connection_timeout = 300
        )
    )
    channel = connection.channel()
    channel.queue_declare(
        queue = RABBITMQ_QUEUE,
        durable = True,
        arguments = {"x-max-priority": MAX_PRIORITY}
    )
    channel.basic_qos(prefetch_count=4)
    return connection, channel


def make_callback(sf_conn):

    def callback(ch, method, properties, body):
        t = threading.Thread(
            target = process_batch,
            args = (ch, method, properties, body, sf_conn),
            name = f"batch-{json.loads(body)['year']}"
        )
        t.start()

    return callback

def main():

    sf_conn = get_snowflake_connection()
    sf_cursor = sf_conn.cursor()
    setup_snowflake(sf_cursor)
    sf_cursor.close()

    print(f"\nListening on queue : {RABBITMQ_QUEUE}")
    print(f"Threading : up to 4 batches processed in parallel")
    print(f"Priority order : newest year first (highest priority)")
    print(f"Press CTRL+C to stop.\n")

    while True:
        try:
            print(f"Connecting to RabbitMQ at {RABBITMQ_HOST}:{RABBITMQ_PORT} ...")
            connection, channel = get_rabbitmq_channel()

            channel.basic_consume(
                queue = RABBITMQ_QUEUE,
                on_message_callback = make_callback(sf_conn),
                auto_ack = False
            )

            print("Waiting for batch messages...\n")
            channel.start_consuming()

        except KeyboardInterrupt:
            print("\nStopping consumer...")
            try:
                channel.stop_consuming()
                connection.close()
            except Exception:
                pass
            break

        except pika.exceptions.StreamLostError:
            print("\nRabbitMQ connection lost. Reconnecting in 5 seconds...")
            time.sleep(5)

        except pika.exceptions.AMQPConnectionError:
            print("\nCannot reach RabbitMQ. Retrying in 10 seconds...")
            time.sleep(10)

        except Exception as exc:
            print(f"\nUnexpected error: {exc}")
            print("Reconnecting in 5 seconds...")
            time.sleep(5)

    try:
        sf_conn.close()
    except Exception:
        pass

    print("Consumer stopped.")


if __name__ == "__main__":
    main()
