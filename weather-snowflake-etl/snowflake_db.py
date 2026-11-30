import logging
import snowflake.connector
from snowflake.connector import Error
from config import AppConfig
from models import WeatherData

logger = logging.getLogger("weather_etl")

class SnowflakeHandler:

    def __init__(self, config: AppConfig):
        self.config = config
        self.connection = None
        self.cursor = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False

    def connect(self):
        try:
            self.connection = snowflake.connector.connect(
                user      = self.config.sf_user,
                password  = self.config.sf_password,
                account   = self.config.sf_account,
                warehouse = self.config.sf_warehouse,
                role      = self.config.sf_role
            )
            self.cursor = self.connection.cursor()
            logger.info(
                f"Snowflake connected — "
                f"{self.config.sf_user}@{self.config.sf_account}"
            )
            self.setup_environment()
        except Error as e:
            logger.error(f"Snowflake connection failed: {e}")
            raise

    def setup_environment(self):
        db   = self.config.sf_database
        sch  = self.config.sf_schema

        try:
            self.cursor.execute(f'CREATE DATABASE IF NOT EXISTS "{db}"')
            logger.info(f"Database '{db}' verified / created")

            self.cursor.execute(f'USE DATABASE "{db}"')

            self.cursor.execute(f'CREATE SCHEMA IF NOT EXISTS "{sch}"')
            logger.info(f"Schema '{sch}' verified / created")

            self.cursor.execute(f'USE SCHEMA "{sch}"')
            logger.info(f"Session context set → {db}.{sch}")

        except Error as e:
            logger.error(f"Failed to set up database/schema environment: {e}")
            raise

    def close(self):
        if self.cursor:
            try:
                self.cursor.close()
            except Exception:
                pass

        if self.connection:
            try:
                self.connection.close()
                logger.info("Snowflake connection closed")
            except Exception:
                pass

    def ensure_table_exists(self):
        create_sql = """
            CREATE TABLE IF NOT EXISTS WEATHER (
                ID             INTEGER AUTOINCREMENT PRIMARY KEY,
                RECORD_DATE    DATE          NOT NULL,
                RECORD_TIME    TIME          NOT NULL,
                TEMPERATURE    FLOAT         NOT NULL,
                HUMIDITY       INTEGER       NOT NULL,
                WIND_SPEED     FLOAT         NOT NULL,
                WIND_DIRECTION INTEGER       NOT NULL,
                WEATHER_CODE   INTEGER       NOT NULL,
                LATITUDE       DECIMAL(9,6)  NOT NULL,
                LONGITUDE      DECIMAL(9,6)  NOT NULL,
                INSERTED_AT    TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
            )
        """
        try:
            self.cursor.execute(create_sql)
            logger.info("WEATHER table verified / created successfully")
        except Error as e:
            logger.error(f"Failed to create WEATHER table: {e}")
            raise

    def insert_weather_data(self, weather: WeatherData):
        insert_sql = """
            INSERT INTO WEATHER (
                RECORD_DATE,
                RECORD_TIME,
                TEMPERATURE,
                HUMIDITY,
                WIND_SPEED,
                WIND_DIRECTION,
                WEATHER_CODE,
                LATITUDE,
                LONGITUDE
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"""
        
        values = (
            weather.record_date,
            weather.record_time,
            weather.temperature,
            weather.humidity,
            weather.wind_speed,
            weather.wind_direction,
            weather.weather_code,
            weather.latitude,
            weather.longitude
        )

        try:
            self.cursor.execute(insert_sql, values)
            self.connection.commit()
            logger.info(
                f"Data inserted into Snowflake — "
                f"Date: {weather.record_date} | "
                f"Time: {weather.record_time} | "
                f"Temp: {weather.temperature}°C | "
                f"Humidity: {weather.humidity}% | "
                f"Wind: {weather.wind_speed}km/h"
            )
        except Error as e:
            self.connection.rollback()
            logger.error(f"Failed to insert weather data: {e}")
            raise
