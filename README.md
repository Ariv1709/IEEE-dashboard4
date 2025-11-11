RF Monitor - Serial + CSV Unified Dashboard
===========================================

Run locally
-----------
1) Create a virtual environment and install deps:
   - `python -m venv .venv`
   - `.\.venv\Scripts\activate` (Windows)
   - `pip install -r requirements.txt`

2) Configure serial:
   - Set environment variables if needed:
     - `COM_PORT=COM3`
     - `BAUD_RATE=115200`
     - `PAUSE_AFTER_SECONDS=10`

3) Start:
   - `python app.py`
   - Open http://localhost:5000

ESP32 input format
------------------
Send either JSON lines:
`{"timestamp": 1731281000, "source_id":"DEV_001", "rssi_dbm":-55, "payload":"...", "pkt_count":1, "crc":"abcd", "wifi_rssi":-55, "rfm_rssi":-60, ...}`

or key=value CSV-like:
`timestamp=1731281000,source_id=DEV_001,rssi_dbm=-55,payload=...,pkt_count=1,crc=abcd`

or plain CSV in order:
`timestamp,source_id,rssi_dbm,payload,pkt_count,crc`

Endpoints
---------
- GET `/api/liveData?page=1&pageSize=100&sinceSeconds=60`
- POST `/api/uploadCsv` (multipart/form-data, key: `file`)
- POST `/api/runModel` (JSON of features)
- POST `/api/clearLocalData`

Notes
-----
- Live feed auto-pauses when no new data is appended for `PAUSE_AFTER_SECONDS`.
- CSV rows are predicted with the ML model and merged into the same feed and graphs.

