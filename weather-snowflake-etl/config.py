import json
import os

class AppConfig:
    def __init__(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        config_path = os.path.join(base_dir, "config.json")

        if not os.path.exists(config_path):
            raise FileNotFoundError(
                f"Configuration file not found: {config_path}\n"
                "Please ensure config.json exists in the project folder."
            )

        with open(config_path, "r", encoding="utf-8") as f:
            raw = json.load(f)

        sf = raw["snowflake"]
        self.sf_user = sf.get("user", "")
        self.sf_password = sf.get("password", "")
        self.sf_account = sf.get("account", "")
        self.sf_warehouse = sf.get("warehouse", "")
        self.sf_database = sf.get("database", "")
        self.sf_schema = sf.get("schema", "")
        self.sf_role = sf.get("role", "")

        api = raw["api"]
        self.api_base_url = api.get("base_url", "")
        self.api_latitude = api.get("latitude", 0.0)
        self.api_longitude = api.get("longitude", 0.0)
        self.api_timezone = api.get("timezone", "UTC")
        self.api_minutely_15_variables = api.get("minutely_15_variables", [])

        log = raw["logging"]
        log_file_relative = log.get("log_file", "logs/weather_etl.log")
        self.log_file  = os.path.join(base_dir, log_file_relative)
        self.log_level = log.get("log_level", "INFO")

        sched = raw.get("scheduler", {})
        self.scheduler_enabled = sched.get("enabled", False)
        self.scheduler_interval_unit = sched.get("interval_unit", "minutes")
        self.scheduler_interval_value = sched.get("interval_value", 15)
        self.scheduler_run_immediately = sched.get("run_immediately_on_start", True)

    def __repr__(self) -> str:
        return (
            f"AppConfig("
            f"sf_account={self.sf_account}, "
            f"sf_database={self.sf_database}, "
            f"sf_schema={self.sf_schema}, "
            f"api_latitude={self.api_latitude}, "
            f"api_longitude={self.api_longitude}, "
            f"log_level={self.log_level})"
        )
