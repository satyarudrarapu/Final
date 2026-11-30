from dataclasses import dataclass

@dataclass
class WeatherData:
    record_date: str
    record_time: str
    temperature: float
    humidity: int
    wind_speed: float
    wind_direction: int
    weather_code: int
    latitude: float
    longitude: float

    def __str__(self) -> str:
        return (
            f"WeatherData [{self.record_date} {self.record_time}] "
            f"Temp={self.temperature}°C | "
            f"Humidity={self.humidity}% | "
            f"Wind={self.wind_speed}km/h @ {self.wind_direction}° | "
            f"Code={self.weather_code} | "
            f"Location=({self.latitude}, {self.longitude})"
        )
