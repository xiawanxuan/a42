import numpy as np
import pickle
import os
import threading
from typing import List, Dict, Optional, Tuple
from sklearn.ensemble import IsolationForest
from datetime import datetime

from app.config import settings
from app.modules.feature_extraction.extractor import FeatureExtractor, feature_extractor


class IsolationForestDetector:
    def __init__(
        self,
        n_estimators: int = None,
        contamination: float = None,
        random_state: int = None,
        window_size: int = None,
    ):
        self.n_estimators = n_estimators or settings.isolation_forest_n_estimators
        self.contamination = contamination or settings.isolation_forest_contamination
        self.random_state = random_state or settings.isolation_forest_random_state
        self.window_size = window_size or settings.feature_window_size
        self.feature_extractor = FeatureExtractor(window_size=self.window_size)
        self._model: Optional[IsolationForest] = None
        self._is_trained = False
        self._feature_names: List[str] = []
        self._lock = threading.Lock()

    def _init_model(self) -> IsolationForest:
        return IsolationForest(
            n_estimators=self.n_estimators,
            contamination=self.contamination,
            random_state=self.random_state,
            n_jobs=-1,
        )

    def _extract_feature_matrix(
        self, features: List[Dict], feature_names: Optional[List[str]] = None
    ) -> Tuple[np.ndarray, List[str]]:
        if not features:
            return np.array([]), []

        if feature_names is None:
            feature_keys = sorted(features[0].keys())
            exclude_keys = {"window_start_idx", "window_end_idx", "timestamp", "value"}
            feature_names = [k for k in feature_keys if k not in exclude_keys]

        matrix = []
        for f in features:
            row = [f.get(key, 0.0) for key in feature_names]
            matrix.append(row)

        return np.array(matrix, dtype=float), feature_names

    def fit(self, data: List[Dict]) -> bool:
        if len(data) < self.window_size * 2:
            return False

        features = self.feature_extractor.extract_batch_features(data)
        if not features:
            return False

        X, feature_names = self._extract_feature_matrix(features)
        if X.shape[0] < 10 or X.shape[1] == 0:
            return False

        model = self._init_model()
        model.fit(X)

        with self._lock:
            self._model = model
            self._feature_names = feature_names
            self._is_trained = True
        return True

    def predict(self, data: List[Dict]) -> List[Dict]:
        with self._lock:
            if not self._is_trained or self._model is None:
                return []
            feature_names = list(self._feature_names)
            model = self._model

        features = self.feature_extractor.extract_batch_features(data)
        if not features:
            return []

        X, _ = self._extract_feature_matrix(features, feature_names=feature_names)
        if X.shape[0] == 0:
            return []

        predictions = model.predict(X)
        scores = model.decision_function(X)

        results = []
        for i, feature in enumerate(features):
            is_anomaly = predictions[i] == -1
            anomaly_score = float(scores[i])
            result = {
                "timestamp": feature.get("timestamp"),
                "value": feature.get("value"),
                "is_anomaly": is_anomaly,
                "anomaly_score": anomaly_score,
                "feature_vector": {k: feature[k] for k in feature_names if k in feature},
            }
            results.append(result)

        return results

    def detect_single(self, value: float, history_values: List[float]) -> Optional[Dict]:
        if len(history_values) < self.window_size - 1:
            return None

        window = history_values[-(self.window_size - 1):] + [value]
        feature = self.feature_extractor.extract_features(np.array(window))
        if feature is None:
            return None

        with self._lock:
            if not self._is_trained or self._model is None:
                return None
            feature_names = list(self._feature_names)
            model = self._model

        feature_dict = feature.to_dict()
        X = np.array([[feature_dict.get(k, 0.0) for k in feature_names]])

        prediction = model.predict(X)[0]
        score = float(model.decision_function(X)[0])

        return {
            "value": value,
            "is_anomaly": prediction == -1,
            "anomaly_score": score,
            "feature_vector": feature_dict,
        }

    def is_trained(self) -> bool:
        return self._is_trained

    def save_model(self, filepath: str) -> bool:
        with self._lock:
            if not self._is_trained or self._model is None:
                return False

            try:
                os.makedirs(os.path.dirname(filepath), exist_ok=True)
                with open(filepath, "wb") as f:
                    pickle.dump(
                        {
                            "model": self._model,
                            "feature_names": self._feature_names,
                            "window_size": self.window_size,
                        },
                        f,
                    )
                return True
            except Exception:
                return False

    def load_model(self, filepath: str) -> bool:
        try:
            with open(filepath, "rb") as f:
                data = pickle.load(f)
        except Exception:
            return False

        with self._lock:
            self._model = data["model"]
            self._feature_names = data["feature_names"]
            self.window_size = data.get("window_size", self.window_size)
            self._is_trained = True
        return True

    def get_model_info(self) -> Dict:
        return {
            "is_trained": self._is_trained,
            "n_estimators": self.n_estimators,
            "contamination": self.contamination,
            "window_size": self.window_size,
            "feature_count": len(self._feature_names) if self._feature_names else 0,
        }


class DetectorManager:
    def __init__(self, model_dir: str = "./models"):
        self.model_dir = model_dir
        self._detectors: Dict[str, IsolationForestDetector] = {}
        self._lock = threading.Lock()
        os.makedirs(self.model_dir, exist_ok=True)

    def get_detector(self, sensor_code: str) -> IsolationForestDetector:
        with self._lock:
            if sensor_code not in self._detectors:
                detector = IsolationForestDetector()
                model_path = os.path.join(self.model_dir, f"{sensor_code}.pkl")
                if os.path.exists(model_path):
                    detector.load_model(model_path)
                self._detectors[sensor_code] = detector
            return self._detectors[sensor_code]

    def train_detector(self, sensor_code: str, data: List[Dict]) -> bool:
        detector = self.get_detector(sensor_code)
        success = detector.fit(data)
        if success:
            model_path = os.path.join(self.model_dir, f"{sensor_code}.pkl")
            detector.save_model(model_path)
        return success

    def detect(self, sensor_code: str, data: List[Dict]) -> List[Dict]:
        detector = self.get_detector(sensor_code)
        return detector.predict(data)

    def is_detector_trained(self, sensor_code: str) -> bool:
        if sensor_code not in self._detectors:
            model_path = os.path.join(self.model_dir, f"{sensor_code}.pkl")
            return os.path.exists(model_path)
        return self._detectors[sensor_code].is_trained()

    def get_all_detectors_info(self) -> Dict[str, Dict]:
        info = {}
        for sensor_code in self._detectors:
            info[sensor_code] = self._detectors[sensor_code].get_model_info()
        return info


detector_manager = DetectorManager()
