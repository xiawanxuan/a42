from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime, timedelta

from app.database.mysql import get_db
from app.models.sensor import Sensor as SensorModel
from app.schemas.data import SensorDataQueryResponse

router = APIRouter(prefix="/query", tags=["query"])


@router.get("/sensor/{sensor_code}", response_model=SensorDataQueryResponse)
def query_sensor_data(
    sensor_code: str,
    start_time: datetime = Query(None, description="Start time of query range"),
    end_time: datetime = Query(None, description="End time of query range"),
    limit: Optional[int] = Query(1000, description="Maximum number of records"),
    only_anomaly: Optional[bool] = Query(False, description="Only return anomaly points"),
    db: Session = Depends(get_db),
):
    from app.modules.data_query.service import data_query_service

    sensor = db.query(SensorModel).filter(SensorModel.sensor_code == sensor_code).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")

    if end_time is None:
        end_time = datetime.utcnow()
    if start_time is None:
        start_time = end_time - timedelta(hours=1)

    data = data_query_service.query_sensor_data_with_anomaly(
        sensor_code=sensor_code,
        start_time=start_time,
        end_time=end_time,
        limit=limit,
        only_anomaly=only_anomaly,
    )

    return SensorDataQueryResponse(
        sensor_code=sensor_code,
        start_time=start_time,
        end_time=end_time,
        total_count=len(data),
        data_points=data,
    )


@router.get("/latest/{sensor_code}")
def get_latest_data(sensor_code: str, limit: int = 1, db: Session = Depends(get_db)):
    from app.modules.data_query.service import data_query_service

    sensor = db.query(SensorModel).filter(SensorModel.sensor_code == sensor_code).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")

    data = data_query_service.get_latest_data(
        sensor_code=sensor_code,
        limit=limit,
    )

    return {
        "sensor_code": sensor_code,
        "data_points": data,
        "count": len(data),
    }


@router.get("/stats/{sensor_code}")
def get_sensor_stats(
    sensor_code: str,
    start_time: datetime = Query(None),
    end_time: datetime = Query(None),
    db: Session = Depends(get_db),
):
    from app.modules.data_query.service import data_query_service

    sensor = db.query(SensorModel).filter(SensorModel.sensor_code == sensor_code).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")

    if end_time is None:
        end_time = datetime.utcnow()
    if start_time is None:
        start_time = end_time - timedelta(hours=1)

    stats = data_query_service.get_sensor_stats(
        sensor_code=sensor_code,
        start_time=start_time,
        end_time=end_time,
    )

    anomaly_count = data_query_service.get_anomaly_count(
        sensor_code=sensor_code,
        start_time=start_time,
        end_time=end_time,
    )

    return {
        "sensor_code": sensor_code,
        "time_range": {
            "start": start_time,
            "end": end_time,
        },
        "statistics": stats,
        "anomaly_count": anomaly_count,
    }


@router.get("/anomalies/{sensor_code}")
def get_anomalies(
    sensor_code: str,
    start_time: datetime = Query(None),
    end_time: datetime = Query(None),
    limit: Optional[int] = Query(100),
    db: Session = Depends(get_db),
):
    from app.modules.data_query.service import data_query_service

    sensor = db.query(SensorModel).filter(SensorModel.sensor_code == sensor_code).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")

    if end_time is None:
        end_time = datetime.utcnow()
    if start_time is None:
        start_time = end_time - timedelta(days=7)

    data = data_query_service.query_sensor_data_with_anomaly(
        sensor_code=sensor_code,
        start_time=start_time,
        end_time=end_time,
        limit=limit,
        only_anomaly=True,
    )

    return {
        "sensor_code": sensor_code,
        "start_time": start_time,
        "end_time": end_time,
        "anomaly_count": len(data),
        "anomalies": data,
    }
