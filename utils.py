from datetime import datetime, timezone
from typing import Dict, Any, Set
from dateutil import parser as dtparser


def safe_int(val, default=0):
	try:
		return int(val)
	except Exception:
		return default


def allowed_file(filename: str, allowed: Set[str]) -> bool:
	return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed


def parse_timestamp(ts_val):
	if not ts_val:
		return datetime.now(timezone.utc)
	# Try to parse ISO or epoch seconds
	try:
		if isinstance(ts_val, (int, float)):
			return datetime.fromtimestamp(float(ts_val), tz=timezone.utc)
		text = str(ts_val).strip()
		if text.isdigit():
			return datetime.fromtimestamp(float(text), tz=timezone.utc)
		return dtparser.parse(text).astimezone(timezone.utc)
	except Exception:
		return datetime.now(timezone.utc)


def parse_incoming_packet(pkt: Dict[str, Any]) -> Dict[str, Any]:
	# Normalize known columns with fallbacks
	out = {}
	out["timestamp"] = pkt.get("timestamp") or pkt.get("time") or pkt.get("ts")
	ts = parse_timestamp(out["timestamp"])
	out["timestamp_dt"] = ts
	out["timestamp_iso"] = ts.isoformat()
	out["source_id"] = pkt.get("source_id") or pkt.get("src") or pkt.get("id") or "unknown"
	out["rssi_dbm"] = _to_float(pkt.get("rssi_dbm") or pkt.get("rssi") or pkt.get("wifi_rssi"))
	out["payload"] = str(pkt.get("payload") or pkt.get("data") or "")
	out["pkt_count"] = _to_int(pkt.get("pkt_count") or pkt.get("count") or pkt.get("pkt") or 0)
	out["crc"] = str(pkt.get("crc") or pkt.get("checksum") or "")
	out["label"] = pkt.get("label")
	# Carry through any model-ready features if present
	for key in (
		"wifi_rssi","rfm_rssi","rf_noise_floor","delta_rssi","rssi_entropy","rssi_variance",
		"rf_noise_rms","gas_rate","temp_humidity_index","rfm_rssi_mean","rfm_rssi_std"
	):
		if key in pkt:
			try:
				out[key] = float(pkt[key])
			except Exception:
				out[key] = 0.0
	return out


def _to_float(v, default=0.0):
	try:
		return float(v)
	except Exception:
		return default


def _to_int(v, default=0):
	try:
		return int(float(v))
	except Exception:
		return default

