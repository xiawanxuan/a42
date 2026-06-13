from datetime import datetime, timedelta
from typing import List, Dict, Optional
from influxdb_client import Point
from app.database.influxdb import influxdb_manager
from app.config import settings


class DataQueryService:
    def __init__(self):
        self.bucket = settings.influxdb_bucket
        self.org = settings.influxdb_org
        self.measurement = "sensor_metrics"

    def _build_time_range_filter(self, start_time: datetime, end_time: datetime) -> str:
        start_str = start_time.strftime("%Y-%m-%dT%H:%M:%SZ")
        end_str = end_time.strftime("%Y-%m-%dT%H:%M:%SZ")
        return f'|> range(start: {start_str}, stop: {end_str})'

    def query_sensor_data(
        self,
        sensor_code: str,
        start_time: datetime,
        end_time: datetime,
        limit: Optional[int] = 1000,
        only_anomaly: bool = False,
    ) -> List[Dict]:
        time_filter = self._build_time_range_filter(start_time, end_time)

        flux_query = f'''
            from(bucket: "{self.bucket}")
                {time_filter}
                |> filter(fn: (r) => r["_measurement"] == "{self.measurement}")
                |> filter(fn: (r) => r["_field"] == "value")
                |> filter(fn: (r) => r["sensor_code"] == "{sensor_code}")
                |> sort(columns: ["_time"], desc: false)
        '''

        if limit:
            flux_query += f'|> limit(n: {limit})'

        try:
            tables = influxdb_manager.query_api.query(flux_query, org=self.org)
            results = []
            for table in tables:
                for record in table.records:
                    results.append({
                        "timestamp": record.get_time(),
                        "value": record.get_value(),
                        "sensor_code": sensor_code,
                    })
            return results
        except Exception as e:
            raise RuntimeError(f"Failed to query sensor data: {str(e)}")

    def query_sensor_data_with_anomaly(
        self,
        sensor_code: str,
        start_time: datetime,
        end_time: datetime,
        limit: Optional[int] = 1000,
        only_anomaly: bool = False,
    ) -> List[Dict]:
        time_filter = self._build_time_range_filter(start_time, end_time)

        flux_query = f'''
            from(bucket: "{self.bucket}")
                {time_filter}
                |> filter(fn: (r) => r["_measurement"] == "{self.measurement}")
                |> filter(fn: (r) => r["sensor_code"] == "{sensor_code}")
                |> pivot(rowKey:["_time"], columnKey: ["_field"], valueColumn: "_value")
                |> sort(columns: ["_time"], desc: false)
        '''

        if only_anomaly:
            flux_query += '|> filter(fn: (r) => r["is_anomaly"] == 1)'

        if limit:
            flux_query += f'|> limit(n: {limit})'

        try:
            tables = influxdb_manager.query_api.query(flux_query, org=self.org)
            results = []
            for table in tables:
                for record in table.records:
                    row = {
                        "timestamp": record.get_time(),
                        "sensor_code": sensor_code,
                        "value": record.values.get("value"),
                        "is_anomaly": bool(record.values.get("is_anomaly", 0)),
                        "anomaly_score": record.values.get("anomaly_score"),
                    }
                    results.append(row)
            return results
        except Exception as e:
            raise RuntimeError(f"Failed to query sensor data with anomaly: {str(e)}")

    def get_latest_data(
        self,
        sensor_code: str,
        limit: int = 1,
    ) -> List[Dict]:
        flux_query = f'''
            from(bucket: "{self.bucket}")
                |> range(start: -1h)
                |> filter(fn: (r) => r["_measurement"] == "{self.measurement}")
                |> filter(fn: (r) => r["_field"] == "value")
                |> filter(fn: (r) => r["sensor_code"] == "{sensor_code}")
                |> sort(columns: ["_time"], desc: true)
                |> limit(n: {limit})
        '''

        try:
            tables = influxdb_manager.query_api.query(flux_query, org=self.org)
            results = []
            for table in tables:
                for record in table.records:
                    results.append({
                        "timestamp": record.get_time(),
                        "value": record.get_value(),
                        "sensor_code": sensor_code,
                    })
            return results
        except Exception as e:
            raise RuntimeError(f"Failed to get latest data: {str(e)}")

    def get_anomaly_count(
        self,
        sensor_code: str,
        start_time: datetime,
        end_time: datetime,
    ) -> int:
        time_filter = self._build_time_range_filter(start_time, end_time)

        flux_query = f'''
            from(bucket: "{self.bucket}")
                {time_filter}
                |> filter(fn: (r) => r["_measurement"] == "{self.measurement}")
                |> filter(fn: (r) => r["_field"] == "is_anomaly")
                |> filter(fn: (r) => r["sensor_code"] == "{sensor_code}")
                |> filter(fn: (r) => r["_value"] == 1)
                |> count()
        '''

        try:
            tables = influxdb_manager.query_api.query(flux_query, org=self.org)
            for table in tables:
                for record in table.records:
                    return record.get_value()
            return 0
        except Exception as e:
            raise RuntimeError(f"Failed to get anomaly count: {str(e)}")

    def get_data_count(
        self,
        sensor_code: str,
        start_time: datetime,
        end_time: datetime,
    ) -> int:
        time_filter = self._build_time_range_filter(start_time, end_time)

        flux_query = f'''
            from(bucket: "{self.bucket}")
                {time_filter}
                |> filter(fn: (r) => r["_measurement"] == "{self.measurement}")
                |> filter(fn: (r) => r["_field"] == "value")
                |> filter(fn: (r) => r["sensor_code"] == "{sensor_code}")
                |> count()
        '''

        try:
            tables = influxdb_manager.query_api.query(flux_query, org=self.org)
            for table in tables:
                for record in table.records:
                    return record.get_value()
            return 0
        except Exception as e:
            raise RuntimeError(f"Failed to get data count: {str(e)}")

    def get_sensor_stats(
        self,
        sensor_code: str,
        start_time: datetime,
        end_time: datetime,
    ) -> Dict:
        time_filter = self._build_time_range_filter(start_time, end_time)

        flux_query = f'''
            data = from(bucket: "{self.bucket}")
                {time_filter}
                |> filter(fn: (r) => r["_measurement"] == "{self.measurement}")
                |> filter(fn: (r) => r["_field"] == "value")
                |> filter(fn: (r) => r["sensor_code"] == "{sensor_code}")

            mean = data |> mean() |> yield(name: "mean")
            std = data |> stddev() |> yield(name: "std")
            min_val = data |> min() |> yield(name: "min")
            max_val = data |> max() |> yield(name: "max")
            count_val = data |> count() |> yield(name: "count")
        '''

        try:
            tables = influxdb_manager.query_api.query(flux_query, org=self.org)
            stats = {}
            for table in tables:
                group_key = table.group_key.get_field("name", "unknown")
                for record in table.records:
                    stats[record["_name"]] = record.get_value()
            return stats
        except Exception as e:
            raise RuntimeError(f"Failed to get sensor stats: {str(e)}")

    def get_history_values_list(
        self,
        sensor_code: str,
        count: int = 100,
    ) -> List[float]:
        flux_query = f'''
            from(bucket: "{self.bucket}")
                |> range(start: -24h)
                |> filter(fn: (r) => r["_measurement"] == "{self.measurement}")
                |> filter(fn: (r) => r["_field"] == "value")
                |> filter(fn: (r) => r["sensor_code"] == "{sensor_code}")
                |> sort(columns: ["_time"], desc: true)
                |> limit(n: {count})
                |> sort(columns: ["_time"], desc: false)
        '''

        try:
            tables = influxdb_manager.query_api.query(flux_query, org=self.org)
            values = []
            for table in tables:
                for record in table.records:
                    values.append(float(record.get_value()))
            return values
        except Exception:
            return []


data_query_service = DataQueryService()
