import json
import time
import threading
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from typing import List, Dict
from datetime import datetime

from app.database.mysql import get_db
from app.models.sensor import Sensor as SensorModel
from app.models.alert_config import AlertConfig as AlertConfigModel
from app.schemas.data import (
    DetectionResponse,
    AnomalyResult,
)
from app.modules.isolation_forest.detector import detector_manager
from app.modules.data_query.service import data_query_service
from app.modules.data_ingestion.service import data_ingestion_service
from app.modules.alert.service import alert_push_service

router = APIRouter(prefix="/detection", tags=["detection"])

_last_alert_time: Dict[str, float] = {}
_last_alert_lock = threading.Lock()


@router.post("/train/{sensor_code}")
def train_model(sensor_code: str, db: Session = Depends(get_db)):
    sensor = db.query(SensorModel).filter(SensorModel.sensor_code == sensor_code).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")

    end_time = datetime.utcnow()
    start_time = end_time.replace(hour=0, minute=0, second=0, microsecond=0)

    from app.config import settings
    from datetime import timedelta
    start_time = end_time - timedelta(days=7)

    historical_data = data_query_service.query_sensor_data(
        sensor_code=sensor_code,
        start_time=start_time,
        end_time=end_time,
        limit=5000,
    )

    if len(historical_data) < settings.feature_window_size * 2:
        raise HTTPException(
            status_code=400,
            detail=f"Not enough historical data for training. Need at least {settings.feature_window_size * 2} points, got {len(historical_data)}",
        )

    success = detector_manager.train_detector(sensor_code, historical_data)

    if not success:
        raise HTTPException(status_code=500, detail="Failed to train model")

    return {
        "success": True,
        "message": f"Model trained successfully with {len(historical_data)} data points",
        "data_points_used": len(historical_data),
    }


@router.post("/detect/{sensor_code}", response_model=DetectionResponse)
def detect_anomalies(
    sensor_code: str,
    start_time: datetime = None,
    end_time: datetime = None,
    db: Session = Depends(get_db),
):
    sensor = db.query(SensorModel).filter(SensorModel.sensor_code == sensor_code).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")

    if not detector_manager.is_detector_trained(sensor_code):
        raise HTTPException(
            status_code=400,
            detail="Model not trained for this sensor. Please train first.",
        )

    if end_time is None:
        end_time = datetime.utcnow()
    if start_time is None:
        from datetime import timedelta
        start_time = end_time - timedelta(hours=1)

    data = data_query_service.query_sensor_data(
        sensor_code=sensor_code,
        start_time=start_time,
        end_time=end_time,
        limit=10000,
    )

    if not data:
        raise HTTPException(status_code=404, detail="No data found in the specified time range")

    results = detector_manager.detect(sensor_code, data)

    if not results:
        raise HTTPException(status_code=400, detail="Not enough data for detection")

    data_ingestion_service.ingest_batch_with_anomaly(sensor_code, results)

    anomaly_count = sum(1 for r in results if r["is_anomaly"])
    if anomaly_count > 0:
        alert_configs = db.query(AlertConfigModel).filter(
            AlertConfigModel.sensor_code == sensor_code,
            AlertConfigModel.enabled == True,
        ).all()

        if alert_configs:
            sensor_info = {
                "id": sensor.id,
                "name": sensor.name,
                "sensor_type": sensor.sensor_type,
                "unit": sensor.unit,
                "location": sensor.location,
            }
            now = time.time()
            for config in alert_configs:
                try:
                    headers = None
                    if config.headers:
                        try:
                            headers = json.loads(config.headers)
                        except json.JSONDecodeError:
                            pass

                    cooldown_key = f"{sensor_code}:{config.id}"
                    with _last_alert_lock:
                        last_time = _last_alert_time.get(cooldown_key, 0.0)
                        if now - last_time < config.cooldown_seconds:
                            continue
                        _last_alert_time[cooldown_key] = now

                    alert_push_service.push_alert_background(
                        callback_url=config.callback_url,
                        sensor_code=sensor_code,
                        anomaly_results=results,
                        sensor_info=sensor_info,
                        headers=headers,
                    )
                except Exception:
                    pass

    anomaly_results = [
        AnomalyResult(
            sensor_code=sensor_code,
            timestamp=r["timestamp"],
            value=r["value"],
            is_anomaly=r["is_anomaly"],
            anomaly_score=r["anomaly_score"],
            feature_vector=r.get("feature_vector"),
        )
        for r in results
    ]

    return DetectionResponse(
        sensor_code=sensor_code,
        total_points=len(results),
        anomaly_count=anomaly_count,
        results=anomaly_results,
    )


@router.get("/status/{sensor_code}")
def get_detector_status(sensor_code: str, db: Session = Depends(get_db)):
    sensor = db.query(SensorModel).filter(SensorModel.sensor_code == sensor_code).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")

    detector = detector_manager.get_detector(sensor_code)
    return detector.get_model_info()
