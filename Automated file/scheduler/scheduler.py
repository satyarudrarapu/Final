from apscheduler.schedulers.blocking import BlockingScheduler
from scanner.folder_scanner import scan_feed

def start_scheduler(config):
    db_config = config["database"]

    scheduler = BlockingScheduler(
        job_defaults = {"coalesce": True, "max_instances": 1}
    )

    for feed in config["feeds"]:
        scan_interval = feed["scan_interval"]

        scheduler.add_job(
            scan_feed,
            trigger = "interval",
            seconds = scan_interval,
            args = [feed, db_config],
            id = "scan_" + feed["name"]
        )

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        print("\nProgram Stopped.")
