from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from datetime import datetime

from app.database.mysql import get_db
from app.models.sensor import Sensor as SensorModel
from app.schemas.data import (
    SensorDataIngest,
    SensorDataBatchIngest,
    IngestResponse,
)
from app.modules.data_ingestion.service import data_ingestion_service

router = APIRouter(prefix="/ingest", tags=["ingestion"])


@router.post("/single", response_model=IngestResponse)
def ingest_single(data: SensorDataIngest, db: Session = Depends(get_db)):
    sensor = db.query(SensorModel).filter(SensorModel.sensor_code == data.sensor_code).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")

    timestamp = data.timestamp or datetime.utcnow()
    success = data_ingestion_service.ingest_single(
        sensor_code=data.sensor_code,
        value=data.value,
        timestamp=timestamp,
    )

    if not success:
        raise HTTPException(status_code=500, detail="Failed to ingest data")

    return IngestResponse(
        success=True,
        message="Data ingested successfully",
        count=1,
    )


@router.post("/batch", response_model=IngestResponse)
def ingest_batch(data: SensorDataBatchIngest, db: Session = Depends(get_db)):
    sensor = db.query(SensorModel).filter(SensorModel.sensor_code == data.sensor_code).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")

    data_points = [
        {"value": dp.value, "timestamp": dp.timestamp or datetime.utcnow()}
        for dp in data.data_points
    ]

    count = data_ingestion_service.ingest_batch(
        sensor_code=data.sensor_code,
        data_points=data_points,
    )

    if count == 0:
        raise HTTPException(status_code=500, detail="Failed to ingest batch data")

    return IngestResponse(
        success=True,
        message=f"Successfully ingested {count} data points",
        count=count,
    )
