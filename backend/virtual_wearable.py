"""
Virtual Wearable Simulator.
Streams simulated smartwatch data to the backend API.
Can run in real-time mode for live demos.
"""
import requests
import time
import random
import numpy as np
from datetime import datetime
import json
import sys

API_URL = "http://localhost:8000"


def stream_wearable_data(patient_id: str, deteriorate: bool = False,
                          interval: float = 5.0, duration_minutes: int = 10):
    """
    Stream wearable data to the backend API in real-time.
    
    Args:
        patient_id: Patient ID to stream data for
        deteriorate: Whether to simulate health deterioration
        interval: Seconds between readings
        duration_minutes: How long to stream
    """
    print(f"Starting virtual wearable for patient {patient_id}")
    print(f"Mode: {'DETERIORATION' if deteriorate else 'NORMAL'}")
    print(f"Interval: {interval}s, Duration: {duration_minutes} min")
    print("-" * 50)
    
    bpm = 72 if not deteriorate else 85
    hrv = 45 if not deteriorate else 32
    spo2 = 97 if not deteriorate else 94
    
    start_time = time.time()
    reading_num = 0
    total_readings = int(duration_minutes * 60 / interval)
    
    while reading_num < total_readings:
        progress = reading_num / total_readings
        
        # Simulate deterioration over time
        if deteriorate:
            bpm_val = bpm + random.gauss(0, 2) + (25 * progress)
            hrv_val = hrv + random.gauss(0, 1.5) - (15 * progress)
            spo2_val = spo2 + random.gauss(0, 0.3) - (4 * progress)
            irregular = random.random() < (0.1 + 0.4 * progress)
        else:
            bpm_val = bpm + random.gauss(0, 3)
            hrv_val = hrv + random.gauss(0, 2)
            spo2_val = spo2 + random.gauss(0, 0.3)
            irregular = random.random() < 0.05
        
        payload = {
            'patient_id': patient_id,
            'timestamp': datetime.utcnow().isoformat(),
            'device_type': 'Simulated_Smartwatch_v1',
            'metrics': {
                'heart_rate_bpm': round(max(45, min(180, bpm_val)), 1),
                'hrv_ms': round(max(5, min(80, hrv_val)), 1),
                'blood_oxygen_spo2': round(max(85, min(100, spo2_val)), 1),
                'irregular_rhythm': irregular,
                'step_count': random.randint(0, 200),
                'sleep_quality': None,
            }
        }
        
        try:
            response = requests.post(
                f"{API_URL}/api/patients/{patient_id}/wearable",
                json=payload,
                timeout=5
            )
            status = "✓" if response.status_code == 200 else f"✗ ({response.status_code})"
        except requests.exceptions.ConnectionError:
            status = "✗ (connection failed)"
        
        bpm_display = payload['metrics']['heart_rate_bpm']
        hrv_display = payload['metrics']['hrv_ms']
        spo2_display = payload['metrics']['blood_oxygen_spo2']
        irr_display = "⚠ IRREGULAR" if irregular else "Normal"
        
        print(f"[{status}] Reading #{reading_num+1}/{total_readings} | "
              f"BPM: {bpm_display} | HRV: {hrv_display}ms | "
              f"SpO2: {spo2_display}% | Rhythm: {irr_display}")
        
        reading_num += 1
        time.sleep(interval)
    
    print("\n" + "=" * 50)
    print("Virtual wearable simulation complete!")


if __name__ == '__main__':
    patient = sys.argv[1] if len(sys.argv) > 1 else 'P-001'
    mode = sys.argv[2] if len(sys.argv) > 2 else 'normal'
    
    stream_wearable_data(
        patient_id=patient,
        deteriorate=(mode == 'deteriorate'),
        interval=5.0,
        duration_minutes=5
    )
