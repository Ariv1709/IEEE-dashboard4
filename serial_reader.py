from enum import Enum
import serial
import serial.tools.list_ports
import time
import json
from typing import Callable, Optional


class SerialStatus(Enum):
	DISCONNECTED = "disconnected"
	CONNECTING = "connecting"
	CONNECTED = "connected"


class SerialReader:
	def __init__(self, port: str, baudrate: int, on_packet: Callable, on_status_change: Callable[[SerialStatus], None], retry_seconds: int = 3):
		self.port = port
		self.baudrate = baudrate
		self.on_packet = on_packet
		self.on_status_change = on_status_change
		self.retry_seconds = retry_seconds
		self._stop = False

	def stop(self):
		self._stop = True

	def _open_port(self) -> Optional[serial.Serial]:
		try:
			self.on_status_change(SerialStatus.CONNECTING)
			ser = serial.Serial(self.port, self.baudrate, timeout=1)
			self.on_status_change(SerialStatus.CONNECTED)
			return ser
		except Exception:
			self.on_status_change(SerialStatus.DISCONNECTED)
			return None

	def run_forever(self):
		while not self._stop:
			ser = self._open_port()
			if ser is None:
				time.sleep(self.retry_seconds)
				continue
			try:
				while not self._stop:
					try:
						line = ser.readline()
					except Exception:
						break
					if not line:
						# no data; brief pause to avoid busy loop
						time.sleep(0.05)
						continue
					try:
						text = line.decode("utf-8", errors="ignore").strip()
					except Exception:
						continue
					if not text:
						continue
					# Prefer JSON; fallback to CSV-like "k1=v1,k2=v2" or plain CSV
					packet = None
					try:
						packet = json.loads(text)
					except Exception:
						# try key=value pairs
						try:
							fields = {}
							for part in text.split(","):
								if "=" in part:
									k, v = part.split("=", 1)
									fields[k.strip()] = v.strip()
							if fields:
								packet = fields
						except Exception:
							packet = None
					if packet is None:
						# basic CSV order assumption
						parts = [p.strip() for p in text.split(",")]
						if len(parts) >= 6:
							packet = {
								"timestamp": parts[0],
								"source_id": parts[1],
								"rssi_dbm": parts[2],
								"payload": parts[3],
								"pkt_count": parts[4],
								"crc": parts[5],
							}
					if packet:
						try:
							self.on_packet(packet)
						except Exception:
							# avoid killing the loop
							pass
			finally:
				try:
					ser.close()
				except Exception:
					pass
				self.on_status_change(SerialStatus.DISCONNECTED)
				time.sleep(self.retry_seconds)

