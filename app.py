from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from datetime import datetime, timezone
import threading
import os
import time

from data_store import DataStore
from model import ModelService
from serial_reader import SerialReader, SerialStatus
from utils import safe_int, parse_incoming_packet, allowed_file


def create_app() -> Flask:
	app = Flask(__name__, static_folder="static", static_url_path="/")
	CORS(app)

	# Configuration
	app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024  # 32MB
	app.config["COM_PORT"] = os.environ.get("COM_PORT", "COM3")
	app.config["BAUD_RATE"] = int(os.environ.get("BAUD_RATE", "115200"))
	app.config["SERIAL_RETRY_SECONDS"] = safe_int(os.environ.get("SERIAL_RETRY_SECONDS"), 3)
	app.config["PAUSE_AFTER_SECONDS"] = safe_int(os.environ.get("PAUSE_AFTER_SECONDS"), 10)

	# Services
	data_store = DataStore(max_rows=50000)  # enough headroom for live + CSV
	model_service = ModelService()
	serial_reader = SerialReader(
		port=app.config["COM_PORT"],
		baudrate=app.config["BAUD_RATE"],
		on_packet=lambda pkt: _handle_packet(pkt, data_store, model_service),
		on_status_change=lambda s: data_store.update_serial_status(s),
		retry_seconds=app.config["SERIAL_RETRY_SECONDS"],
	)

	# Start serial listening in background
	threading.Thread(target=serial_reader.run_forever, daemon=True).start()

	@app.get("/")
	def index():
		return send_from_directory(app.static_folder, "index.html")

	@app.get("/api/liveData")
	def api_live_data():
		# Pagination params
		page = safe_int(request.args.get("page"), 1)
		page_size = max(1, min(500, safe_int(request.args.get("pageSize"), 100)))
		since_seconds = safe_int(request.args.get("sinceSeconds"), 60)

		rows, total = data_store.get_rows(page=page, page_size=page_size)
		stats = data_store.get_realtime_stats(window_seconds=since_seconds)
		now = datetime.now(timezone.utc).isoformat()
		connected = data_store.is_live_active(pause_after_seconds=app.config["PAUSE_AFTER_SECONDS"])

		return jsonify({
			"rows": rows,
			"total": total,
			"page": page,
			"pageSize": page_size,
			"stats": stats,
			"connected": connected and data_store.serial_status == SerialStatus.CONNECTED,
			"serialStatus": data_store.serial_status.value,
			"lastUpdate": data_store.last_update_iso(),
			"serverTime": now
		})

	@app.post("/api/uploadCsv")
	def api_upload_csv():
		if "file" not in request.files:
			return jsonify({"error": "No file provided"}), 400
		file = request.files["file"]
		if file.filename == "":
			return jsonify({"error": "Empty filename"}), 400
		if not allowed_file(file.filename, {"csv"}):
			return jsonify({"error": "Invalid file type"}), 400

		try:
			count, preview = data_store.ingest_csv(file.stream, model_service=model_service, max_rows=20000)
			return jsonify({
				"ingested": count,
				"preview": preview[:20],
				"totalRows": data_store.count()
			})
		except Exception as e:
			return jsonify({"error": str(e)}), 400

	@app.post("/api/runModel")
	def api_run_model():
		payload = request.get_json(silent=True) or {}
		features, used_columns = model_service.prepare_features(payload)
		label, conf, raw = model_service.predict_with_confidence(features)
		return jsonify({
			"predicted_label": label,
			"confidence": conf,
			"used_features": used_columns,
			"proba": raw
		})

	@app.post("/api/clearLocalData")
	def api_clear():
		data_store.clear()
		return jsonify({"cleared": True})

	return app


def _handle_packet(pkt_dict, data_store: DataStore, model_service: ModelService):
	parsed = parse_incoming_packet(pkt_dict)
	features, _ = model_service.prepare_features(parsed)
	label, confidence, _ = model_service.predict_with_confidence(features)
	parsed["label"] = parsed.get("label") or label
	parsed["confidence"] = confidence
	data_store.append(parsed)


if __name__ == "__main__":
	app = create_app()
	port = int(os.environ.get("PORT", "5000"))
	app.run(host="0.0.0.0", port=port, debug=True)

