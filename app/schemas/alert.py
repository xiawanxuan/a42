import json
from pydantic import BaseModel, Field, field_validator
from typing import Optional, Dict
from datetime import datetime


class AlertConfigBase(BaseModel):
    sensor_code: str = Field(..., max_length=64)
    callback_url: str = Field(..., max_length=512)
    method: str = Field(default="POST", max_length=16)
    headers: Optional[str] = Field(None, description="JSON string of custom HTTP headers")
    enabled: Optional[bool] = True
    min_anomaly_score: Optional[float] = Field(0.0, description="Only push when anomaly score below this threshold")
    cooldown_seconds: Optional[int] = Field(300, description="Minimum seconds between consecutive alerts")
    description: Optional[str] = None

    @field_validator("headers")
    @classmethod
    def validate_headers_json(cls, v):
        if v is not None:
            try:
                json.loads(v)
            except json.JSONDecodeError:
                raise ValueError("headers must be a valid JSON string")
        return v


class AlertConfigCreate(AlertConfigBase):
    pass


class AlertConfigUpdate(BaseModel):
    callback_url: Optional[str] = Field(None, max_length=512)
    method: Optional[str] = Field(None, max_length=16)
    headers: Optional[str] = None
    enabled: Optional[bool] = None
    min_anomaly_score: Optional[float] = None
    cooldown_seconds: Optional[int] = None
    description: Optional[str] = None

    @field_validator("headers")
    @classmethod
    def validate_headers_json(cls, v):
        if v is not None:
            try:
                json.loads(v)
            except json.JSONDecodeError:
                raise ValueError("headers must be a valid JSON string")
        return v


class AlertConfigResponse(AlertConfigBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AlertPushLog(BaseModel):
    sensor_code: str
    callback_url: str
    status: str
    timestamp: str
    anomaly_count: int
    level: str
    error: Optional[str] = None


class AlertPayload(BaseModel):
    alert_type: str
    level: str
    sensor_code: str
    sensor_info: Dict
    anomaly_count: int
    total_detected: int
    avg_anomaly_score: float
    anomalies: list
    triggered_at: str
    service: str
