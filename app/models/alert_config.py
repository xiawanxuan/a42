from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text
from sqlalchemy.sql import func

from app.database.mysql import Base


class AlertConfig(Base):
    __tablename__ = "alert_configs"

    id = Column(Integer, primary_key=True, index=True)
    sensor_code = Column(String(64), index=True, nullable=False)
    callback_url = Column(String(512), nullable=False)
    method = Column(String(16), default="POST")
    headers = Column(Text, nullable=True)
    enabled = Column(Boolean, default=True)
    min_anomaly_score = Column(Float, default=0.0)
    cooldown_seconds = Column(Integer, default=300)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
