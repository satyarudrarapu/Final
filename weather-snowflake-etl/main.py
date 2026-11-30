import sys
import logging
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.events import EVENT_JOB_EXECUTED, EVENT_JOB_ERROR
from config import AppConfig
from logger import setup_logger
from etl import run_pipeline

def scheduler_event_listener(event):
    logger = logging.getLogger("weather_etl")
    if event.exception:
        logger.error(f"Scheduled job raised an unexpected exception: {event.exception}")
    else:
        logger.info("Scheduled job finished — waiting for next interval")

def start_scheduler(config: AppConfig):
    logger = logging.getLogger("weather_etl")

    trigger_kwargs = {
        config.scheduler_interval_unit: config.scheduler_interval_value
    }

    logger.info(
        f"Scheduler starting — interval: every "
        f"{config.scheduler_interval_value} {config.scheduler_interval_unit}"
    )

    scheduler = BlockingScheduler(timezone="UTC")

    scheduler.add_job(
        func=run_pipeline,
        trigger="interval",
        **trigger_kwargs,
        args=[config],
        id="weather_etl_job",
        name="Weather ETL Pipeline",
        misfire_grace_time=300,
        max_instances=1,
        coalesce=True
    )

    scheduler.add_listener(
        scheduler_event_listener,
        EVENT_JOB_EXECUTED | EVENT_JOB_ERROR
    )

    if config.scheduler_run_immediately:
        logger.info("Running pipeline immediately on startup (run_immediately_on_start=true)")
        run_pipeline(config)

    logger.info("Scheduler is running. Press Ctrl+C to stop.")
    logger.info(
        f"Next run in {config.scheduler_interval_value} "
        f"{config.scheduler_interval_unit}"
    )

    try:
        scheduler.start()
    except KeyboardInterrupt:
        logger.info("Shutdown signal received (Ctrl+C)")
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped.")

def main():
    try:
        config = AppConfig()
    except FileNotFoundError as e:
        print(f"[CRITICAL] config.json not found: {e}")
        return 1

    setup_logger(config.log_file, config.log_level)
    logger = logging.getLogger("weather_etl")

    logger.info("Application started — Weather ETL Pipeline (Snowflake)")
    logger.info(repr(config))
    logger.info(
        f"Scheduler: enabled={config.scheduler_enabled} | "
        f"interval={config.scheduler_interval_value} "
        f"{config.scheduler_interval_unit}"
    )

    if config.scheduler_enabled:
        start_scheduler(config)
        return 0
    else:
        logger.info("Scheduler disabled — running pipeline once")
        return run_pipeline(config)

if __name__ == "__main__":
    sys.exit(main())
