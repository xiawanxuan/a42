from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.config import settings
from app.database.mysql import engine, Base
from app.api.sensor import router as sensor_router
from app.api.ingestion import router as ingestion_router
from app.api.detection import router as detection_router
from app.api.query import router as query_router
from app.api.alert import router as alert_router
from app.modules.alert.service import alert_push_service


def create_tables():
    import app.models.sensor
    import app.models.alert_config
    Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield
    alert_push_service.close()


app = FastAPI(
    title=settings.app_name,
    description="Industrial Sensor Time Series Anomaly Detection Backend Service",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(sensor_router, prefix="/api/v1")
app.include_router(ingestion_router, prefix="/api/v1")
app.include_router(detection_router, prefix="/api/v1")
app.include_router(query_router, prefix="/api/v1")
app.include_router(alert_router, prefix="/api/v1")


@app.get("/")
def root():
    return {
        "name": settings.app_name,
        "version": "1.0.0",
        "status": "running",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_env == "development",
    )
