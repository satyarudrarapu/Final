import json
import os
import threading
import pika
import pandas as pd
import keyring
from keyrings.alt.file import PlaintextKeyring
import snowflake.connector

keyring.set_keyring(PlaintextKeyring())

_config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

with open(_config_path, "r", encoding="utf-8") as _f:
    cfg = json.load(_f)

MODE = cfg["pipeline"]["mode"]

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

_publish_lock = threading.Lock()

def get_snowflake_connection():
    print("Connecting to Snowflake to get MAX date...")
    conn = snowflake.connector.connect(
        account = SNOWFLAKE_ACCOUNT,
        user = SNOWFLAKE_USER,
        authenticator = "OAUTH_AUTHORIZATION_CODE",
        warehouse = SNOWFLAKE_WAREHOUSE,
        database = SNOWFLAKE_DATABASE,
        schema = SNOWFLAKE_SCHEMA,
        client_store_temporary_credential = True
    )
    return conn


def get_max_date(conn):
    cursor = conn.cursor()
    try:
        cursor.execute(f"SELECT MAX(TRAVEL_DATE) FROM {SNOWFLAKE_TABLE}")
        row = cursor.fetchone()
        return pd.Timestamp(row[0]) if row and row[0] else None
    except Exception:
        return None
    finally:
        cursor.close()


def get_rabbitmq_channel():
    credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASS)
    connection = pika.BlockingConnection(
        pika.ConnectionParameters(
            host = RABBITMQ_HOST,
            port = RABBITMQ_PORT,
            credentials = credentials,
            heartbeat = 600
        )
    )
    channel = connection.channel()
    channel.queue_declare(
        queue = RABBITMQ_QUEUE,
        durable = True,
        arguments = {"x-max-priority": MAX_PRIORITY}
    )
    return connection, channel


def assign_priority(year, all_years):

    sorted_years = sorted(all_years)
    total = len(sorted_years)
    index = sorted_years.index(year)

    if index == total - 1:
        return MAX_PRIORITY
    if index == 0:
        return 1
    return max(1, min(
        1 + int((index / (total - 1)) * (MAX_PRIORITY - 1)),
        MAX_PRIORITY
    ))


def publish_batch(channel, year, df, priority):
    records = df.copy()
    records["TRAVEL_DATE"] = records["TRAVEL_DATE"].dt.strftime("%Y-%m-%d")
    batch   = records.to_dict(orient="records")
    message = {"year": year, "records": batch}

    with _publish_lock:
        channel.basic_publish(
            exchange = "",
            routing_key = RABBITMQ_QUEUE,
            body = json.dumps(message),
            properties = pika.BasicProperties(
                content_type = "application/json",
                delivery_mode = 2,
                priority = priority
            )
        )

    print(f" [{year}] Published {len(batch)} records — priority {priority}")


def process_csv(csv_file, all_years, channel, max_date, results, idx):

    year = csv_file.replace("tsa_", "").replace("_clean.csv", "")
    csv_path = os.path.join("processed_data", csv_file)
    priority = assign_priority(year, all_years)

    df = pd.read_csv(csv_path, parse_dates=["TRAVEL_DATE"])

    if MODE == "incremental" and max_date is not None:
        df = df[df["TRAVEL_DATE"] >= max_date]

    if df.empty:
        print(f"  [{year}] No new records — skipping.")
        results[idx] = 0
        return

    publish_batch(channel, year, df, priority)
    results[idx] = len(df)


def main():

    print(f"Producer mode : {MODE.upper()}")
    print(f"Queue : {RABBITMQ_QUEUE}")
    print(f"Max priority : {MAX_PRIORITY}\n")

    csv_files = sorted([
        f for f in os.listdir("processed_data")
        if f.startswith("tsa_") and f.endswith("_clean.csv")
    ])

    if not csv_files:
        print("No CSV files found. Run scraper.py then parser.py first.")
        return

    all_years = [
        f.replace("tsa_", "").replace("_clean.csv", "")
        for f in csv_files
    ]

    print(f"Years available: {all_years}")

    max_date = None
    if MODE == "incremental":
        sf_conn = get_snowflake_connection()
        max_date = get_max_date(sf_conn)
        sf_conn.close()

        if max_date:
            print(f"\nMAX date in Snowflake : {max_date.date()}")
            print(f"Publishing records from {max_date.date()} onwards.\n")
        else:
            print("\nSnowflake table empty — publishing all records.\n")

    print(f"Connecting to RabbitMQ at {RABBITMQ_HOST}:{RABBITMQ_PORT} ...")
    connection, channel = get_rabbitmq_channel()
    print("Connected.\n")

    results = [0] * len(csv_files)
    threads = []

    for idx, csv_file in enumerate(reversed(csv_files)):
        t = threading.Thread(
            target = process_csv,
            args = (csv_file, all_years, channel, max_date, results, idx),
            name = f"producer-{csv_file}"
        )
        threads.append(t)

    for t in threads:
        t.start()

    for t in threads:
        t.join()

    connection.close()

    total = sum(results)
    print(f"\nTotal records published : {total}")

if __name__ == "__main__":
    main()
