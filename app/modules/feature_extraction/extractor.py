import numpy as np
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass


@dataclass
class FeatureVector:
    mean: float
    std: float
    min: float
    max: float
    median: float
    range_val: float
    skewness: float
    kurtosis: float
    rms: float
    peak_to_peak: float
    variance: float
    coefficient_of_variation: float
    diff_mean: float
    diff_std: float
    percentile_25: float
    percentile_75: float
    iqr: float
    zero_crossing_rate: float
    energy: float
    entropy: float

    def to_dict(self) -> Dict[str, float]:
        return {
            "mean": self.mean,
            "std": self.std,
            "min": self.min,
            "max": self.max,
            "median": self.median,
            "range": self.range_val,
            "skewness": self.skewness,
            "kurtosis": self.kurtosis,
            "rms": self.rms,
            "peak_to_peak": self.peak_to_peak,
            "variance": self.variance,
            "coefficient_of_variation": self.coefficient_of_variation,
            "diff_mean": self.diff_mean,
            "diff_std": self.diff_std,
            "percentile_25": self.percentile_25,
            "percentile_75": self.percentile_75,
            "iqr": self.iqr,
            "zero_crossing_rate": self.zero_crossing_rate,
            "energy": self.energy,
            "entropy": self.entropy,
        }


class FeatureExtractor:
    def __init__(self, window_size: int = 60):
        self.window_size = window_size

    def extract_features(self, values: np.ndarray) -> Optional[FeatureVector]:
        if len(values) < 2:
            return None

        values = np.asarray(values, dtype=float)
        values_clean = values[~np.isnan(values)]

        if len(values_clean) < 2:
            return None

        mean_val = np.mean(values_clean)
        std_val = np.std(values_clean)
        min_val = np.min(values_clean)
        max_val = np.max(values_clean)
        median_val = np.median(values_clean)
        range_val = max_val - min_val
        variance_val = np.var(values_clean)

        if std_val != 0:
            skewness_val = float(pd.Series(values_clean).skew())
            kurtosis_val = float(pd.Series(values_clean).kurtosis())
            cv_val = std_val / abs(mean_val) if mean_val != 0 else 0.0
        else:
            skewness_val = 0.0
            kurtosis_val = 0.0
            cv_val = 0.0

        rms_val = np.sqrt(np.mean(values_clean ** 2))
        peak_to_peak_val = max_val - min_val

        diffs = np.diff(values_clean)
        diff_mean_val = np.mean(diffs) if len(diffs) > 0 else 0.0
        diff_std_val = np.std(diffs) if len(diffs) > 0 else 0.0

        p25 = np.percentile(values_clean, 25)
        p75 = np.percentile(values_clean, 75)
        iqr_val = p75 - p25

        zero_crossings = np.sum(np.diff(np.sign(values_clean)) != 0)
        zero_crossing_rate_val = zero_crossings / len(values_clean) if len(values_clean) > 0 else 0.0

        energy_val = np.sum(values_clean ** 2) / len(values_clean) if len(values_clean) > 0 else 0.0

        normalized = np.abs(values_clean) / np.sum(np.abs(values_clean)) if np.sum(np.abs(values_clean)) > 0 else values_clean
        normalized = normalized[normalized > 0]
        entropy_val = -np.sum(normalized * np.log(normalized)) if len(normalized) > 0 else 0.0

        return FeatureVector(
            mean=float(mean_val),
            std=float(std_val),
            min=float(min_val),
            max=float(max_val),
            median=float(median_val),
            range_val=float(range_val),
            skewness=skewness_val,
            kurtosis=kurtosis_val,
            rms=float(rms_val),
            peak_to_peak=float(peak_to_peak_val),
            variance=float(variance_val),
            coefficient_of_variation=float(cv_val),
            diff_mean=float(diff_mean_val),
            diff_std=float(diff_std_val),
            percentile_25=float(p25),
            percentile_75=float(p75),
            iqr=float(iqr_val),
            zero_crossing_rate=float(zero_crossing_rate_val),
            energy=float(energy_val),
            entropy=float(entropy_val),
        )

    def extract_rolling_features(self, values: np.ndarray, timestamps: List = None) -> List[Dict]:
        if len(values) < self.window_size:
            return []

        feature_list = []
        for i in range(self.window_size - 1, len(values)):
            window = values[i - self.window_size + 1:i + 1]
            feature = self.extract_features(window)
            if feature is not None:
                feature_dict = feature.to_dict()
                feature_dict["window_start_idx"] = i - self.window_size + 1
                feature_dict["window_end_idx"] = i
                if timestamps is not None and i < len(timestamps):
                    feature_dict["timestamp"] = timestamps[i]
                    feature_dict["value"] = values[i]
                feature_list.append(feature_dict)

        return feature_list

    def extract_batch_features(self, data: List[Dict]) -> List[Dict]:
        if len(data) < self.window_size:
            return []

        values = np.array([d["value"] for d in data])
        timestamps = [d.get("timestamp") for d in data]
        return self.extract_rolling_features(values, timestamps)


feature_extractor = FeatureExtractor()
