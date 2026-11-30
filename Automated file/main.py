import os

from config.config_loader import load_config
from database.connection import ensure_database
from scanner.folder_scanner import scan_feed
from scheduler.scheduler import start_scheduler


def create_feed_folders(config):
    for feed in config["feeds"]:
        os.makedirs(feed["input_folder"], exist_ok=True)
        os.makedirs(feed["processed_folder"], exist_ok=True)


def run_initial_scan(config):
    db_config = config["database"]
    for feed in config["feeds"]:
        scan_feed(feed, db_config)


def main():
    print("\nFile Ingestion Framework Started")
    config = load_config()
    ensure_database(config["database"])
    create_feed_folders(config)
    print("\nConfigured Feeds:")
    for feed in config["feeds"]:
        print("  [" + feed["name"] + "]  mode=" + feed["load_mode"] + "  type=" + feed["file_type"] + "  scan_interval=" + str(feed["scan_interval"]) + "s  folder=" + feed["input_folder"])

    print("\nPress Ctrl+C to stop.\n")

    run_initial_scan(config)

    start_scheduler(config)


if __name__ == "__main__":
    main()
