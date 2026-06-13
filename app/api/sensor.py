from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from typing import List

from app.database.mysql import get_db
from app.models.sensor import Sensor as SensorModel
from app.schemas.sensor import SensorCreate, SensorUpdate, SensorResponse

router = APIRouter(prefix="/sensors", tags=["sensors"])


@router.get("", response_model=List[SensorResponse])
def list_sensors(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    sensors = db.query(SensorModel).offset(skip).limit(limit).all()
    return sensors


@router.get("/{sensor_code}", response_model=SensorResponse)
def get_sensor(sensor_code: str, db: Session = Depends(get_db)):
    sensor = db.query(SensorModel).filter(SensorModel.sensor_code == sensor_code).first()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")
    return sensor


@router.post("", response_model=SensorResponse)
def create_sensor(sensor: SensorCreate, db: Session = Depends(get_db)):
    existing = db.query(SensorModel).filter(SensorModel.sensor_code == sensor.sensor_code).first()
    if existing:
        raise HTTPException(status_code=400, detail="Sensor code already exists")

    db_sensor = SensorModel(**sensor.model_dump())
    db.add(db_sensor)
    db.commit()
    db.refresh(db_sensor)
    return db_sensor


@router.put("/{sensor_code}", response_model=SensorResponse)
def update_sensor(sensor_code: str, sensor: SensorUpdate, db: Session = Depends(get_db)):
    db_sensor = db.query(SensorModel).filter(SensorModel.sensor_code == sensor_code).first()
    if not db_sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")

    update_data = sensor.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_sensor, key, value)

    db.commit()
    db.refresh(db_sensor)
    return db_sensor


@router.delete("/{sensor_code}")
def delete_sensor(sensor_code: str, db: Session = Depends(get_db)):
    db_sensor = db.query(SensorModel).filter(SensorModel.sensor_code == sensor_code).first()
    if not db_sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")

    db.delete(db_sensor)
    db.commit()
    return {"message": "Sensor deleted successfully"}
