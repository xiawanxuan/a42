from datetime import datetime
from typing import List, Dict, Optional
from influxdb_client import Point, WritePrecision

from app.database.influxdb import influxdb_manager
from app.config import settings


class DataIngestionService:
    def __init__(self):
        self.bucket = settings.influxdb_bucket
        self.org = settings.influxdb_org
        self.measurement = "sensor_metrics"

    def ingest_single(
        self,
        sensor_code: str,
        value: float,
        timestamp: Optional[datetime] = None,
        tags: Optional[Dict[str, str]] = None,
    ) -> bool:
        try:
            point = Point(self.measurement)
            point.tag("sensor_code", sensor_code)

            if tags:
                for key, val in tags.items():
                    point.tag(key, str(val))

            point.field("value", float(value))

            if timestamp is not None:
                point.time(timestamp, WritePrecision.NS)

            influxdb_manager.write_api.write(
                bucket=self.bucket, org=self.org, record=point
            )
            return True
        except Exception:
            return False

    def ingest_batch(
        self,
        sensor_code: str,
        data_points: List[Dict],
        tags: Optional[Dict[str, str]] = None,
    ) -> int:
        points = []
        for dp in data_points:
            try:
                point = Point(self.measurement)
                point.tag("sensor_code", sensor_code)

                if tags:
                    for key, val in tags.items():
                        point.tag(key, str(val))

                point.field("value", float(dp["value"]))

                if "timestamp" in dp and dp["timestamp"] is not None:
                    point.time(dp["timestamp"], WritePrecision.NS)

                points.append(point)
            except (KeyError, ValueError):
                continue

        if points:
            try:
                influxdb_manager.write_api.write(
                    bucket=self.bucket, org=self.org, record=points
                )
                return len(points)
            except Exception:
                return 0
        return 0

    def ingest_multiple_sensors(
        self,
        sensor_data: Dict[str, List[Dict]],
        tags: Optional[Dict[str, str]] = None,
    ) -> Dict[str, int]:
        results = {}
        for sensor_code, data_points in sensor_data.items():
            results[sensor_code] = self.ingest_batch(sensor_code, data_points, tags)
        return results

    def ingest_with_anomaly(
        self,
        sensor_code: str,
        value: float,
        is_anomaly: bool,
        anomaly_score: float,
        timestamp: Optional[datetime] = None,
        features: Optional[Dict[str, float]] = None,
    ) -> bool:
        try:
            point = Point(self.measurement)
            point.tag("sensor_code", sensor_code)
            point.tag("is_anomaly", str(is_anomaly).lower())
            point.field("value", float(value))
            point.field("is_anomaly", int(is_anomaly))
            point.field("anomaly_score", float(anomaly_score))

            if features:
                for key, val in features.items():
                    point.field(f"feat_{key}", float(val))

            if timestamp is not None:
                point.time(timestamp, WritePrecision.NS)

            influxdb_manager.write_api.write(
                bucket=self.bucket, org=self.org, record=point
            )
            return True
        except Exception:
            return False

    def ingest_batch_with_anomaly(
        self,
        sensor_code: str,
        results: List[Dict],
    ) -> int:
        points = []
        for result in results:
            try:
                point = Point(self.measurement)
                point.tag("sensor_code", sensor_code)
                point.tag("is_anomaly", str(result.get("is_anomaly", False)).lower())
                point.field("value", float(result["value"]))
                point.field("is_anomaly", int(result.get("is_anomaly", False)))
                point.field(
                    "anomaly_score", float(result.get("anomaly_score", 0.0))
                )

                feature_vector = result.get("feature_vector", {})
                if feature_vector:
                    for key, val in feature_vector.items():
                        point.field(f"feat_{key}", float(val))

                if "timestamp" in result and result["timestamp"] is not None:
                    point.time(result["timestamp"], WritePrecision.NS)

                points.append(point)
            except (KeyError, ValueError):
                continue

        if points:
            try:
                influxdb_manager.write_api.write(
                    bucket=self.bucket, org=self.org, record=points
                )
                return len(points)
            except Exception:
                return 0
        return 0


data_ingestion_service = DataIngestionService()
