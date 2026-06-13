from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class SensorBase(BaseModel):
    sensor_code: str = Field(..., max_length=64)
    name: str = Field(..., max_length=128)
    sensor_type: str = Field(..., max_length=64)
    unit: Optional[str] = Field(None, max_length=32)
    location: Optional[str] = Field(None, max_length=256)
    description: Optional[str] = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    is_active: Optional[bool] = True


class SensorCreate(SensorBase):
    pass


class SensorUpdate(BaseModel):
    name: Optional[str] = None
    sensor_type: Optional[str] = None
    unit: Optional[str] = None
    location: Optional[str] = None
    description: Optional[str] = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    is_active: Optional[bool] = None


class SensorResponse(SensorBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class SensorGroupBase(BaseModel):
    group_code: str = Field(..., max_length=64)
    name: str = Field(..., max_length=128)
    description: Optional[str] = None


class SensorGroupCreate(SensorGroupBase):
    pass


class SensorGroupResponse(SensorGroupBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True
