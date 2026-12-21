#!/usr/bin/env python3
import threading
import time
from sensors import SensorManager
from tasmota import TasmotaMonitor
class Monitor:
    def __init__(self, interval=1.0):
        self.interval = interval
        self.running = False
        self.state = "idle"
        self.samples = []
        self.lock = threading.Lock()
        self.sensors = SensorManager()

        self.tasmota = TasmotaMonitor()
    def set_state(self, state):
        with self.lock:
            self.state = state
    def stop(self):

        self.running = False

    def run(self):

        self.running = True

        while self.running:

            host_time = time.time()

            with self.lock:
                current_state = self.state

            sensor_data = self.sensors.read_all()

            tasmota_data = self.tasmota.read()

            sample = {

                "host_time": host_time,

                "state": current_state,

                "sensor": sensor_data,

                "tasmota": tasmota_data

            }

            self.samples.append(sample)

            time.sleep(self.interval)
