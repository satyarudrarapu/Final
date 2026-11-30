import logging
import requests
from datetime import datetime
from config import AppConfig
from models import WeatherData

logger = logging.getLogger("weather_etl")

class WeatherApiClient:
    def __init__(self, config: AppConfig):
        self.config = config

    def _build_params(self) -> dict:
        variables_str = ",".join(self.config.api_minutely_15_variables)
        return {
            "latitude": self.config.api_latitude,
            "longitude": self.config.api_longitude,
            "minutely_15": variables_str,
            "timezone": self.config.api_timezone
        }
    
    def _get_current_slot_index(self, time_list: list) -> int:
        now = datetime.now()
        slot_minute = (now.minute // 15) * 15
        slot_str = now.strftime(f"%Y-%m-%dT%H:{slot_minute:02d}")

        if slot_str not in time_list:
            raise ValueError(
                f"Current 15-min slot '{slot_str}' not found in API response. "
                f"Available range: {time_list[0]} to {time_list[-1]}"
            )

        logger.info(f"Current 15-min slot: {slot_str}")
        return time_list.index(slot_str)

    def _parse_response(self, data: dict, index: int) -> WeatherData:
        m15 = data["minutely_15"]
        datetime_str = m15["time"][index]
        date_part, time_part = datetime_str.split("T")
        time_part = time_part + ":00"

        return WeatherData(
            record_date = date_part,
            record_time = time_part,
            temperature = float(m15["temperature_2m"][index]),
            humidity = int(m15["relativehumidity_2m"][index]),
            wind_speed = float(m15["windspeed_10m"][index]),
            wind_direction= int(m15["winddirection_10m"][index]),
            weather_code  = int(m15["weathercode"][index]),
            latitude = float(self.config.api_latitude),
            longitude = float(self.config.api_longitude)
        )

    def fetch_current_weather(self) -> WeatherData:
        logger.info("API request started")
        try:
            params = self._build_params()
            response = requests.get(
                url=self.config.api_base_url,
                params=params,
                timeout=10
            )
            logger.info(
                f"API response received — "
                f"Status: {response.status_code} | "
                f"URL: {response.url}"
            )
            response.raise_for_status()

            data = response.json()
            time_list = data["minutely_15"]["time"]
            index = self._get_current_slot_index(time_list)
            weather = self._parse_response(data, index)

            logger.info(f"Weather data extracted successfully → {weather}")
            return weather

        except requests.exceptions.ConnectionError as e:
            logger.error(f"Connection error — cannot reach API: {e}")
            raise

        except requests.exceptions.Timeout as e:
            logger.error(f"API request timed out after 10 seconds: {e}")
            raise

        except requests.exceptions.HTTPError as e:
            logger.error(f"API returned an error status: {response.status_code} — {e}")
            raise

        except ValueError as e:
            logger.error(f"Data extraction error: {e}")
            raise

        except Exception as e:
            logger.error(f"Unexpected error during API fetch: {e}")
            raise
