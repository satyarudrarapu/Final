import logging
from config import AppConfig
from api_client import WeatherApiClient
from snowflake_db import SnowflakeHandler

logger = logging.getLogger("weather_etl")

def run_pipeline(config: AppConfig) -> int:
   
    logger.info("ETL pipeline run started")
    logger.info(f"Location : Lat={config.api_latitude}, Lon={config.api_longitude}")
    logger.info(f"Snowflake : {config.sf_account} / {config.sf_database} / {config.sf_schema}")

    try:
        api_client = WeatherApiClient(config)
        weather_data = api_client.fetch_current_weather()

    except Exception as e:
        logger.error(f"Pipeline failed at EXTRACT stage: {e}")
        logger.info("No data written to Snowflake for this run")
        return 1

    try:
        with SnowflakeHandler(config) as db:
            db.ensure_table_exists()
            db.insert_weather_data(weather_data)

    except Exception as e:
        logger.error(f"Pipeline failed at LOAD stage: {e}")
        return 1

    logger.info("ETL pipeline run completed successfully")
    return 0
