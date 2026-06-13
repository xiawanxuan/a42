from influxdb_client import InfluxDBClient, Point, WritePrecision
from influxdb_client.client.write_api import SYNCHRONOUS

from app.config import settings


class InfluxDBManager:
    def __init__(self):
        self.client = InfluxDBClient(
            url=settings.influxdb_url,
            token=settings.influxdb_token,
            org=settings.influxdb_org
        )
        self.bucket = settings.influxdb_bucket
        self.org = settings.influxdb_org
        self._write_api = None
        self._query_api = None
        self._delete_api = None

    @property
    def write_api(self):
        if self._write_api is None:
            self._write_api = self.client.write_api(write_options=SYNCHRONOUS)
        return self._write_api

    @property
    def query_api(self):
        if self._query_api is None:
            self._query_api = self.client.query_api()
        return self._query_api

    @property
    def delete_api(self):
        if self._delete_api is None:
            self._delete_api = self.client.delete_api()
        return self._delete_api

    def write_point(self, measurement: str, tags: dict, fields: dict, time=None):
        point = Point(measurement)
        for key, value in tags.items():
            point.tag(key, value)
        for key, value in fields.items():
            point.field(key, value)
        if time is not None:
            point.time(time, WritePrecision.NS)
        self.write_api.write(bucket=self.bucket, org=self.org, record=point)

    def write_points(self, points):
        self.write_api.write(bucket=self.bucket, org=self.org, record=points)

    def query(self, flux_query: str):
        return self.query_api.query(flux_query)

    def close(self):
        self.client.close()


influxdb_manager = InfluxDBManager()


def get_influxdb():
    try:
        yield influxdb_manager
    finally:
        pass
