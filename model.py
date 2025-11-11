from typing import Dict, Tuple, List
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.utils.validation import check_is_fitted


FEATURE_COLUMNS = [
	"wifi_rssi",
	"rfm_rssi",
	"rf_noise_floor",
	"delta_rssi",
	"rssi_entropy",
	"rssi_variance",
	"rf_noise_rms",
	"gas_rate",
	"temp_humidity_index",
	"rfm_rssi_mean",
	"rfm_rssi_std",
]

LABELS = ["safe", "medium", "alert"]


class ModelService:
	def __init__(self):
		# Lightweight synthetic model so predictions are meaningful
		self.pipeline = Pipeline([
			("scaler", StandardScaler()),
			("clf", LogisticRegression(max_iter=200, multi_class="auto"))
		])
		self._train_synthetic()

	def _train_synthetic(self):
		# Create synthetic data representing three classes across the features
		rng = np.random.default_rng(42)
		n = 900
		X = rng.normal(0, 1, size=(n, len(FEATURE_COLUMNS)))
		# Create label by combining a few dimensions
		score = 0.8 * (-X[:, 0]) + 0.6 * (-X[:, 1]) + 0.5 * X[:, 6] + 0.3 * X[:, 7]
		# thresholds for three classes
		y = np.where(score < -0.5, 0, np.where(score < 0.8, 1, 2))
		self.pipeline.fit(X, y)

	def prepare_features(self, payload: Dict) -> Tuple[np.ndarray, List[str]]:
		values = []
		used = []
		for col in FEATURE_COLUMNS:
			val = payload.get(col)
			try:
				val = float(val)
			except Exception:
				val = 0.0
			values.append(val)
			used.append(col)
		X = np.array(values, dtype=float).reshape(1, -1)
		return X, used

	def predict_with_confidence(self, X: np.ndarray):
		try:
			check_is_fitted(self.pipeline)
		except Exception:
			self._train_synthetic()
		proba = self.pipeline.predict_proba(X)[0]
		idx = int(np.argmax(proba))
		label = LABELS[idx]
		conf = float(proba[idx])
		return label, conf, {LABELS[i]: float(proba[i]) for i in range(len(LABELS))}

