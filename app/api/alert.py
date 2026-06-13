import json
from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.database.mysql import get_db
from app.models.alert_config import AlertConfig as AlertConfigModel
from app.models.sensor import Sensor as SensorModel
from app.schemas.alert import (
    AlertConfigCreate,
    AlertConfigUpdate,
    AlertConfigResponse,
    AlertPushLog,
)
from app.modules.alert.service import alert_push_service

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("/configs", response_model=List[AlertConfigResponse])
def list_alert_configs(
    sensor_code: Optional[str] = Query(None, description="Filter by sensor code"),
    enabled: Optional[bool] = Query(None, description="Filter by enabled status"),
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    query = db.query(AlertConfigModel)
    if sensor_code:
        query = query.filter(AlertConfigModel.sensor_code == sensor_code)
    if enabled is not None:
        query = query.filter(AlertConfigModel.enabled == enabled)
    configs = query.offset(skip).limit(limit).all()
    return configs


@router.get("/configs/{config_id}", response_model=AlertConfigResponse)
def get_alert_config(config_id: int, db: Session = Depends(get_db)):
    config = db.query(AlertConfigModel).filter(AlertConfigModel.id == config_id).first()
    if not config:
        raise HTTPException(status_code=404, detail="Alert config not found")
    return config


@router.post("/configs", response_model=AlertConfigResponse)
def create_alert_config(config: AlertConfigCreate, db: Session = Depends(get_db)):
    sensor = db.query(SensorModel).filter(SensorModel.sensor_code == config.sensor_code).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")

    db_config = AlertConfigModel(**config.model_dump())
    db.add(db_config)
    db.commit()
    db.refresh(db_config)
    return db_config


@router.put("/configs/{config_id}", response_model=AlertConfigResponse)
def update_alert_config(
    config_id: int,
    config: AlertConfigUpdate,
    db: Session = Depends(get_db),
):
    db_config = db.query(AlertConfigModel).filter(AlertConfigModel.id == config_id).first()
    if not db_config:
        raise HTTPException(status_code=404, detail="Alert config not found")

    update_data = config.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_config, key, value)

    db.commit()
    db.refresh(db_config)
    return db_config


@router.delete("/configs/{config_id}")
def delete_alert_config(config_id: int, db: Session = Depends(get_db)):
    db_config = db.query(AlertConfigModel).filter(AlertConfigModel.id == config_id).first()
    if not db_config:
        raise HTTPException(status_code=404, detail="Alert config not found")

    db.delete(db_config)
    db.commit()
    return {"message": "Alert config deleted successfully"}


@router.get("/history", response_model=List[AlertPushLog])
def get_alert_push_history(
    sensor_code: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=1000),
):
    history = alert_push_service.get_push_history(sensor_code=sensor_code, limit=limit)
    return history


@router.post("/test/{config_id}")
def test_alert_push(config_id: int, db: Session = Depends(get_db)):
    config = db.query(AlertConfigModel).filter(AlertConfigModel.id == config_id).first()
    if not config:
        raise HTTPException(status_code=404, detail="Alert config not found")

    headers = None
    if config.headers:
        try:
            headers = json.loads(config.headers)
        except json.JSONDecodeError:
            pass

    test_results = [
        {
            "timestamp": "2026-01-01T00:00:00",
            "value": 999.0,
            "is_anomaly": True,
            "anomaly_score": -0.8,
        }
    ]
    sensor_info = {"name": "test_sensor", "sensor_type": "test"}

    success = alert_push_service.push_alert_sync(
        callback_url=config.callback_url,
        sensor_code=config.sensor_code,
        anomaly_results=test_results,
        sensor_info=sensor_info,
        headers=headers,
    )
    return {
        "success": success,
        "callback_url": config.callback_url,
        "message": "Test alert push completed" if success else "Test alert push failed",
    }
