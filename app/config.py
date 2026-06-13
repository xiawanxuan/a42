from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    app_name: str = "Industrial Sensor Anomaly Detection"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = "password"
    mysql_database: str = "sensor_db"

    influxdb_url: str = "http://localhost:8086"
    influxdb_token: str = "your-token"
    influxdb_org: str = "your-org"
    influxdb_bucket: str = "sensor_data"

    isolation_forest_n_estimators: int = 100
    isolation_forest_contamination: float = 0.05
    isolation_forest_random_state: int = 42

    feature_window_size: int = 60

    alert_enabled: bool = True
    alert_timeout: int = 5
    alert_max_retries: int = 3
    alert_retry_delay: float = 1.0

    class Config:
        env_file = ".env"
        case_sensitive = False

    @property
    def mysql_database_url(self) -> str:
        return f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"


settings = Settings()
