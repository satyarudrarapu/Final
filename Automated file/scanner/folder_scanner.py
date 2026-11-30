import os
import shutil

from readers.csv_reader import read_csv
from readers.json_reader import read_json
from readers.excel_reader import read_excel
from readers.parquet_reader import read_parquet

from database.connection import get_connection
from database.schema import create_table
from database.loader import load_data
from processing.schema_evolution import evolve_schema
from processing.validator import is_valid_file_type
from utils.helpers import resolve_table_name
from utils import logger

READERS = {
    ".csv" : read_csv,
    ".json" : read_json,
    ".xlsx" : read_excel,
    ".xls" : read_excel,
    ".parquet" : read_parquet,
}


def read_file(file_path, feed):
    
    extension = os.path.splitext(file_path)[1].lower()

    if not is_valid_file_type(file_path, feed):
        logger.skip("file type '" + extension + "' does not match feed '" + feed["name"] + "' expected '" + feed["file_type"] + "'")
        return None

    reader = READERS.get(extension)
    if reader is None:
        logger.skip("no reader available for extension: " + extension)
        return None

    return reader(file_path)


def process_file(file_path, feed, db_config):
   
    file_name = os.path.basename(file_path)
    logger.info("\nProcessing: " + file_name)

    try:
        df = read_file(file_path, feed)

        if df is None or df.empty:
            logger.skip("empty or unsupported file.")
            return

        logger.info("\nData Preview:\n")
        print(df)
        logger.info("\nRows : "    + str(len(df)))
        logger.info("Columns : " + str(len(df.columns)))

        table_name = resolve_table_name(file_name, feed)
        connection = get_connection(db_config)

        try:
            cursor = connection.cursor()
            cursor.execute("SHOW TABLES LIKE '" + table_name + "';")
            table_exists = cursor.fetchone()
            cursor.close()

            if not table_exists:
                create_table(connection, table_name, df, feed)
            else:
                evolve_schema(connection, table_name, df, feed)

            load_data(connection, table_name, df, feed)

        finally:
            connection.close()

        os.makedirs(feed["processed_folder"], exist_ok=True)
        destination = os.path.join(feed["processed_folder"], file_name)
        shutil.move(file_path, destination)

        logger.info("Loaded Successfully")

    except Exception as error:
        logger.error(error)


def scan_feed(feed, db_config):
    input_folder = feed["input_folder"]
    os.makedirs(input_folder, exist_ok=True)

    try:
        all_entries = os.listdir(input_folder)
    except FileNotFoundError:
        logger.error("Input folder not found: " + input_folder)
        return

    files_found = [
        entry for entry in all_entries
        if os.path.isfile(os.path.join(input_folder, entry))
    ]

    if not files_found:
        return

    for file_name in files_found:
        file_path = os.path.join(input_folder, file_name)
        process_file(file_path, feed, db_config)
