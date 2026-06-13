from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from datetime import datetime


class SensorDataPoint(BaseModel):
    timestamp: Optional[datetime] = None
    value: float


class SensorDataIngest(BaseModel):
    sensor_code: str = Field(..., max_length=64)
    value: float
    timestamp: Optional[datetime] = None


class SensorDataBatchIngest(BaseModel):
    sensor_code: str = Field(..., max_length=64)
    data_points: List[SensorDataPoint]


class IngestResponse(BaseModel):
    success: bool
    message: str
    count: int


class AnomalyResult(BaseModel):
    sensor_code: str
    timestamp: datetime
    value: float
    is_anomaly: bool
    anomaly_score: float
    feature_vector: Optional[Dict[str, float]] = None


class DetectionResponse(BaseModel):
    sensor_code: str
    total_points: int
    anomaly_count: int
    results: List[AnomalyResult]


class TimeRangeQuery(BaseModel):
    sensor_code: str
    start_time: datetime
    end_time: datetime
    limit: Optional[int] = 1000
    only_anomaly: Optional[bool] = False


class SensorDataQueryResponse(BaseModel):
    sensor_code: str
    start_time: datetime
    end_time: datetime
    total_count: int
    data_points: List[Dict]
