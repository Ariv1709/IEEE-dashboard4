from collections import deque, defaultdict
from datetime import datetime, timezone, timedelta
from typing import Deque, Dict, List, Tuple, Any
import csv
import io

from serial_reader import SerialStatus


class DataStore:
	def __init__(self, max_rows: int = 50000):
		self.rows: Deque[Dict[str, Any]] = deque(maxlen=max_rows)
		self._last_update = None
		self.serial_status: SerialStatus = SerialStatus.DISCONNECTED

	def append(self, row: Dict[str, Any]):
		self.rows.append(row)
		self._last_update = datetime.now(timezone.utc)

	def clear(self):
		self.rows.clear()
		self._last_update = None

	def count(self) -> int:
		return len(self.rows)

	def last_update_iso(self):
		return self._last_update.isoformat() if self._last_update else None

	def update_serial_status(self, status: SerialStatus):
		self.serial_status = status

	def is_live_active(self, pause_after_seconds: int = 10) -> bool:
		if not self._last_update:
			return False
		return (datetime.now(timezone.utc) - self._last_update) <= timedelta(seconds=pause_after_seconds)

	def get_rows(self, page: int = 1, page_size: int = 100) -> Tuple[List[Dict[str, Any]], int]:
		total = len(self.rows)
		start = max(0, (page - 1) * page_size)
		end = min(total, start + page_size)
		# Rows are stored oldest->newest; return newest first
		snapshot = list(self.rows)
		latest_first = list(reversed(snapshot))
		return latest_first[start:end], total

	def get_realtime_stats(self, window_seconds: int = 60) -> Dict[str, Any]:
		now = datetime.now(timezone.utc)
		window_start = now - timedelta(seconds=window_seconds)
		packet_count = 0
		sum_rssi = 0.0
		label_counts = defaultdict(int)
		for r in reversed(self.rows):
			ts = r.get("timestamp_dt")
			if not ts or ts < window_start:
				break
			packet_count += 1
			try:
				sum_rssi += float(r.get("rssi_dbm") or 0.0)
			except Exception:
				pass
			label_counts[str(r.get("label") or "").lower()] += 1
		avg_rssi = (sum_rssi / packet_count) if packet_count > 0 else 0.0
		return {
			"packetRate": packet_count / max(1, window_seconds),
			"avgRssi": avg_rssi,
			"labels": {
				"safe": label_counts.get("safe", 0),
				"medium": label_counts.get("medium", 0),
				"alert": label_counts.get("alert", 0),
			}
		}

	def ingest_csv(self, file_stream, model_service, max_rows: int = 20000):
		data = file_stream.read()
		if isinstance(data, bytes):
			data = data.decode("utf-8", errors="ignore")
		reader = csv.DictReader(io.StringIO(data))
		count = 0
		preview = []
		for row in reader:
			if count >= max_rows:
				break
			# Normalize field names to our schema
			normalized = {}
			for k, v in row.items():
				if k is None:
					continue
				normalized[k.strip()] = (v or "").strip()
			# prediction
			features, _ = model_service.prepare_features(normalized)
			label, conf, _ = model_service.predict_with_confidence(features)
			normalized["label"] = normalized.get("label") or label
			normalized["confidence"] = conf
			# Try parse basic columns
			from utils import parse_incoming_packet
			parsed = parse_incoming_packet(normalized)
			self.append(parsed)
			if len(preview) < 20:
				preview.append(parsed)
			count += 1
		return count, preview

