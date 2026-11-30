import json
import keyring
import keyring.backend
from keyrings.alt.file import PlaintextKeyring
from pathlib import Path
import snowflake.connector

keyring.set_keyring(PlaintextKeyring())

ACCOUNT = "PNIBBYQ-SUB89791"
USER = "SATYARUDRARAPU"
WAREHOUSE = "COMPUTE_WH"
DATABASE = "OPENCODE_DATABASE"
SCHEMA = "PUBLIC"

JSON_FILE = Path("raw_data/opencode_data.json")

DDL = {
    "OPENCODE_LEADERBOARD": """
        CREATE OR REPLACE TABLE OPENCODE_LEADERBOARD (
            SCRAPED_AT   TIMESTAMP_NTZ,
            MODEL        VARCHAR(200),
            PROVIDER     VARCHAR(100),
            AUTHOR       VARCHAR(100),
            TOKENS       NUMBER(38,0),
            CHANGE_PCT   NUMBER(10,2),
            RANK         NUMBER(10,0)
        )
    """,
    "OPENCODE_TOKEN_COST": """
        CREATE OR REPLACE TABLE OPENCODE_TOKEN_COST (
            SCRAPED_AT   TIMESTAMP_NTZ,
            MODEL        VARCHAR(200),
            TOTAL        NUMBER(18,6),
            INPUT        NUMBER(18,6),
            OUTPUT       NUMBER(18,6),
            CACHED       NUMBER(18,6)
        )
    """,
    "OPENCODE_CACHE_RATIO": """
        CREATE OR REPLACE TABLE OPENCODE_CACHE_RATIO (
            SCRAPED_AT   TIMESTAMP_NTZ,
            MODEL        VARCHAR(200),
            RATIO        NUMBER(10,2),
            CACHED       NUMBER(18,2),
            UNCACHED     NUMBER(18,2),
            TOTAL        NUMBER(18,2)
        )
    """,
    "OPENCODE_SESSION_COST": """
        CREATE OR REPLACE TABLE OPENCODE_SESSION_COST (
            SCRAPED_AT   TIMESTAMP_NTZ,
            MODEL        VARCHAR(200),
            COST         NUMBER(18,6),
            TOKENS       NUMBER(38,0)
        )
    """,
    "OPENCODE_RETENTION": """
        CREATE OR REPLACE TABLE OPENCODE_RETENTION (
            SCRAPED_AT           TIMESTAMP_NTZ,
            MODEL                VARCHAR(200),
            PROVIDER             VARCHAR(100),
            ELIGIBLE_USER_WEEKS  NUMBER(38,0),
            RETAINED_USER_WEEKS  NUMBER(38,0),
            AUTHOR               VARCHAR(100),
            RATE                 NUMBER(10,2),
            RANK                 NUMBER(10,0)
        )
    """,
    "OPENCODE_MARKET_SHARE": """
        CREATE OR REPLACE TABLE OPENCODE_MARKET_SHARE (
            SCRAPED_AT   TIMESTAMP_NTZ,
            DATE_LABEL   VARCHAR(20),
            MODEL        VARCHAR(200),
            VALUE        NUMBER(18,6)
        )
    """,
}


def rows_leaderboard(scraped_at, records):
    return [(scraped_at, r["model"], r["provider"], r["author"],
             r["tokens"], r["change"], r["rank"]) for r in records]

def rows_token_cost(scraped_at, records):
    return [(scraped_at, r["model"], r["total"], r["input"],
             r["output"], r["cached"]) for r in records]

def rows_cache_ratio(scraped_at, records):
    return [(scraped_at, r["model"], r["ratio"], r["cached"],
             r["uncached"], r["total"]) for r in records]

def rows_session_cost(scraped_at, records):
    return [(scraped_at, r["model"], r["cost"], r["tokens"]) for r in records]

def rows_retention(scraped_at, records):
    return [(scraped_at, r["model"], r["provider"],
             r["eligibleUserWeeks"], r["retainedUserWeeks"],
             r["author"], r["rate"], r["rank"]) for r in records]

def rows_market_share(scraped_at, records):
    return [(scraped_at, r["date"], r["model"], r["value"]) for r in records]


def get_connection():
    print("Connecting to Snowflake...")
    print("Browser will open if no cached session exists.")
    conn = snowflake.connector.connect(
        account = ACCOUNT,
        user = USER,
        authenticator = "OAUTH_AUTHORIZATION_CODE",
        warehouse = WAREHOUSE,
        client_store_temporary_credential = True,
    )
    print("Connected successfully.")
    return conn


def main():
    print("Loading data into Snowflake ...")

    with open(JSON_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    scraped_at = data["scraped_at"]

    conn = get_connection()
    cur = conn.cursor()

    cur.execute(f"CREATE DATABASE IF NOT EXISTS {DATABASE}")
    cur.execute(f"USE DATABASE {DATABASE}")
    cur.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
    cur.execute(f"USE SCHEMA {SCHEMA}")
    cur.execute(f"USE WAREHOUSE {WAREHOUSE}")

    for table_name, ddl in DDL.items():
        cur.execute(ddl)

    loads = [
        ("leaderboard", "OPENCODE_LEADERBOARD", rows_leaderboard),
        ("token_cost", "OPENCODE_TOKEN_COST", rows_token_cost),
        ("cache_ratio", "OPENCODE_CACHE_RATIO", rows_cache_ratio),
        ("session_cost", "OPENCODE_SESSION_COST", rows_session_cost),
        ("retention", "OPENCODE_RETENTION", rows_retention),
        ("market_share", "OPENCODE_MARKET_SHARE", rows_market_share),
    ]

    for json_key, table_name, row_builder in loads:
        records = data.get(json_key, [])
        if not records:
            continue
        rows = row_builder(scraped_at, records)
        cur.executemany(
            f"INSERT INTO {table_name} VALUES ({', '.join(['%s'] * len(rows[0]))})",
            rows
        )
        conn.commit()
        cur.execute(f"SELECT COUNT(*) FROM {table_name}")
        print(f"  {table_name:<30} {cur.fetchone()[0]:>6} rows loaded")

    cur.close()
    conn.close()
    print("Done.")


if __name__ == "__main__":
    main()
