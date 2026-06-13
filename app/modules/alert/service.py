import asyncio
import logging
import threading
from datetime import datetime
from typing import List, Dict, Optional
from enum import Enum

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class AlertLevel(str, Enum):
    WARNING = "warning"
    CRITICAL = "critical"


class AlertStatus(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class AlertPushService:
    def __init__(self):
        self._timeout = settings.alert_timeout
        self._max_retries = settings.alert_max_retries
        self._retry_delay = settings.alert_retry_delay
        self._enabled = settings.alert_enabled
        self._client: Optional[httpx.AsyncClient] = None
        self._sync_client: Optional[httpx.Client] = None
        self._lock = threading.Lock()
        self._push_history: List[Dict] = []
        self._max_history = 1000

    def _get_sync_client(self) -> httpx.Client:
        if self._sync_client is None:
            self._sync_client = httpx.Client(timeout=self._timeout)
        return self._sync_client

    async def _get_async_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout)
        return self._client

    def _build_alert_payload(
        self,
        sensor_code: str,
        anomaly_results: List[Dict],
        sensor_info: Optional[Dict] = None,
    ) -> Dict:
        anomaly_points = [r for r in anomaly_results if r.get("is_anomaly")]
        if not anomaly_points:
            return {}

        scores = [r.get("anomaly_score", 0.0) for r in anomaly_points]
        avg_score = sum(scores) / len(scores) if scores else 0.0
        level = AlertLevel.CRITICAL if avg_score < -0.5 else AlertLevel.WARNING

        return {
            "alert_type": "anomaly_detected",
            "level": level.value,
            "sensor_code": sensor_code,
            "sensor_info": sensor_info or {},
            "anomaly_count": len(anomaly_points),
            "total_detected": len(anomaly_results),
            "avg_anomaly_score": round(avg_score, 6),
            "anomalies": [
                {
                    "timestamp": r.get("timestamp"),
                    "value": r.get("value"),
                    "anomaly_score": r.get("anomaly_score"),
                }
                for r in anomaly_points[:50]
            ],
            "triggered_at": datetime.utcnow().isoformat(),
            "service": settings.app_name,
        }

    def _record_history(
        self,
        sensor_code: str,
        callback_url: str,
        status: str,
        payload: Dict,
        error: Optional[str] = None,
    ):
        record = {
            "sensor_code": sensor_code,
            "callback_url": callback_url,
            "status": status,
            "timestamp": datetime.utcnow().isoformat(),
            "anomaly_count": payload.get("anomaly_count", 0),
            "level": payload.get("level", ""),
        }
        if error:
            record["error"] = error

        with self._lock:
            self._push_history.append(record)
            if len(self._push_history) > self._max_history:
                self._push_history = self._push_history[-self._max_history:]

    async def push_alert_async(
        self,
        callback_url: str,
        sensor_code: str,
        anomaly_results: List[Dict],
        sensor_info: Optional[Dict] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> bool:
        if not self._enabled:
            logger.debug("Alert push is disabled")
            return False

        payload = self._build_alert_payload(sensor_code, anomaly_results, sensor_info)
        if not payload:
            return False

        request_headers = {"Content-Type": "application/json"}
        if headers:
            request_headers.update(headers)

        client = await self._get_async_client()
        last_error = None

        for attempt in range(self._max_retries):
            try:
                response = await client.post(
                    callback_url,
                    json=payload,
                    headers=request_headers,
                )
                if 200 <= response.status_code < 300:
                    self._record_history(sensor_code, callback_url, AlertStatus.SENT, payload)
                    logger.info(
                        "Alert pushed to %s for sensor %s, anomalies=%d",
                        callback_url, sensor_code, payload["anomaly_count"],
                    )
                    return True
                else:
                    last_error = f"HTTP {response.status_code}: {response.text[:200]}"
                    logger.warning(
                        "Alert push attempt %d failed for %s: %s",
                        attempt + 1, callback_url, last_error,
                    )
            except Exception as e:
                last_error = str(e)
                logger.warning(
                    "Alert push attempt %d error for %s: %s",
                    attempt + 1, callback_url, last_error,
                )

            if attempt < self._max_retries - 1:
                await asyncio.sleep(self._retry_delay)

        self._record_history(sensor_code, callback_url, AlertStatus.FAILED, payload, last_error)
        logger.error(
            "Alert push failed after %d retries for sensor %s to %s: %s",
            self._max_retries, sensor_code, callback_url, last_error,
        )
        return False

    def push_alert_sync(
        self,
        callback_url: str,
        sensor_code: str,
        anomaly_results: List[Dict],
        sensor_info: Optional[Dict] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> bool:
        if not self._enabled:
            return False

        payload = self._build_alert_payload(sensor_code, anomaly_results, sensor_info)
        if not payload:
            return False

        request_headers = {"Content-Type": "application/json"}
        if headers:
            request_headers.update(headers)

        client = self._get_sync_client()
        last_error = None

        for attempt in range(self._max_retries):
            try:
                response = client.post(
                    callback_url,
                    json=payload,
                    headers=request_headers,
                )
                if 200 <= response.status_code < 300:
                    self._record_history(sensor_code, callback_url, AlertStatus.SENT, payload)
                    return True
                else:
                    last_error = f"HTTP {response.status_code}"
            except Exception as e:
                last_error = str(e)

            if attempt < self._max_retries - 1:
                import time
                time.sleep(self._retry_delay)

        self._record_history(sensor_code, callback_url, AlertStatus.FAILED, payload, last_error)
        return False

    def push_alert_background(
        self,
        callback_url: str,
        sensor_code: str,
        anomaly_results: List[Dict],
        sensor_info: Optional[Dict] = None,
        headers: Optional[Dict[str, str]] = None,
    ):
        if not self._enabled or not callback_url:
            return

        def _worker():
            self.push_alert_sync(callback_url, sensor_code, anomaly_results, sensor_info, headers)

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()

    def get_push_history(
        self,
        sensor_code: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict]:
        with self._lock:
            history = list(self._push_history)
        if sensor_code:
            history = [h for h in history if h["sensor_code"] == sensor_code]
        return history[-limit:]

    def close(self):
        if self._sync_client is not None:
            try:
                self._sync_client.close()
            except Exception:
                pass
            self._sync_client = None


alert_push_service = AlertPushService()
