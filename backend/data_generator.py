"""
Synthetic Data Generator for Arrhythmia Chronic Care Platform.
Generates EMR records, wearable metrics, lab reports, and PPG/ECG paired data.
"""
import numpy as np
import pandas as pd
from faker import Faker
import json
import random
from datetime import datetime, timedelta
import os

fake = Faker()
Faker.seed(42)
np.random.seed(42)
random.seed(42)

# ─── Constants ───
MEDICATIONS = [
    "Metoprolol 50mg", "Amiodarone 200mg", "Flecainide 100mg",
    "Diltiazem 120mg", "Warfarin 5mg", "Apixaban 5mg",
    "Digoxin 0.25mg", "Sotalol 80mg", "Propafenone 150mg"
]

CONDITIONS = [
    "Hypertension", "Type 2 Diabetes", "Hyperlipidemia",
    "Coronary Artery Disease", "Heart Failure", "Obesity",
    "Chronic Kidney Disease", "Sleep Apnea", "COPD"
]

RISK_PROFILES = {
    'low':      {'bpm_base': 68, 'hrv_base': 55, 'spo2_base': 98, 'irregular_prob': 0.02},
    'medium':   {'bpm_base': 78, 'hrv_base': 42, 'spo2_base': 96, 'irregular_prob': 0.10},
    'high':     {'bpm_base': 92, 'hrv_base': 30, 'spo2_base': 94, 'irregular_prob': 0.25},
    'critical': {'bpm_base': 110, 'hrv_base': 18, 'spo2_base': 91, 'irregular_prob': 0.50},
}


def generate_patient_emr(patient_id: str, risk_level: str = 'low') -> dict:
    """Generate a synthetic EMR record for a patient."""
    age = random.randint(35, 85) if risk_level in ['high', 'critical'] else random.randint(25, 70)
    sex = random.choice(['Male', 'Female'])
    weight = round(random.gauss(85 if risk_level in ['high', 'critical'] else 72, 12), 1)
    
    num_conditions = {'low': 1, 'medium': 2, 'high': 3, 'critical': 4}[risk_level]
    num_meds = {'low': 1, 'medium': 2, 'high': 3, 'critical': 4}[risk_level]
    
    systolic = {'low': random.randint(110, 125), 'medium': random.randint(125, 140),
                'high': random.randint(135, 160), 'critical': random.randint(150, 180)}[risk_level]
    diastolic = systolic - random.randint(30, 50)
    
    return {
        'patient_id': patient_id,
        'name': fake.name(),
        'age': age,
        'sex': sex,
        'weight_kg': weight,
        'height_cm': random.randint(155, 190),
        'blood_pressure': f"{systolic}/{diastolic}",
        'systolic_bp': systolic,
        'diastolic_bp': diastolic,
        'medical_history': random.sample(CONDITIONS, min(num_conditions, len(CONDITIONS))),
        'medications': random.sample(MEDICATIONS, min(num_meds, len(MEDICATIONS))),
        'family_history_heart_disease': risk_level in ['high', 'critical'] or random.random() < 0.3,
        'afib_history': risk_level == 'critical' or (risk_level == 'high' and random.random() < 0.6),
        'smoker': random.random() < (0.4 if risk_level in ['high', 'critical'] else 0.15),
        'risk_level': risk_level,
        'created_at': datetime.utcnow().isoformat(),
    }


def generate_wearable_readings(patient_id: str, risk_level: str = 'low',
                                 days: int = 30, readings_per_day: int = 24,
                                 deteriorate: bool = False) -> list:
    """Generate wearable sensor readings over time with optional deterioration."""
    profile = RISK_PROFILES[risk_level]
    readings = []
    
    bpm = profile['bpm_base']
    hrv = profile['hrv_base']
    spo2 = profile['spo2_base']
    
    start_date = datetime.utcnow() - timedelta(days=days)
    
    for day in range(days):
        for hour in range(readings_per_day):
            timestamp = start_date + timedelta(days=day, hours=hour)
            
            # Random walk with circadian rhythm
            hour_factor = 1.0 + 0.1 * np.sin(2 * np.pi * (hour - 6) / 24)
            
            # Deterioration: gradual worsening over time
            if deteriorate:
                decay = day / days
                bpm_val = bpm + random.gauss(0, 3) + (15 * decay)
                hrv_val = hrv + random.gauss(0, 2) - (12 * decay)
                spo2_val = spo2 + random.gauss(0, 0.5) - (3 * decay)
                irregular_prob = profile['irregular_prob'] + (0.3 * decay)
            else:
                bpm_val = bpm + random.gauss(0, 4)
                hrv_val = hrv + random.gauss(0, 3)
                spo2_val = spo2 + random.gauss(0, 0.5)
                irregular_prob = profile['irregular_prob']
            
            bpm_val = max(45, min(180, bpm_val * hour_factor))
            hrv_val = max(5, min(80, hrv_val))
            spo2_val = max(85, min(100, spo2_val))
            
            readings.append({
                'patient_id': patient_id,
                'timestamp': timestamp.isoformat(),
                'device_type': 'Simulated_Smartwatch_v1',
                'metrics': {
                    'heart_rate_bpm': round(bpm_val, 1),
                    'hrv_ms': round(hrv_val, 1),
                    'blood_oxygen_spo2': round(spo2_val, 1),
                    'irregular_rhythm': random.random() < irregular_prob,
                    'step_count': random.randint(0, 800) if 6 <= hour <= 22 else 0,
                    'sleep_quality': round(random.uniform(40, 95), 1) if 0 <= hour <= 7 else None,
                }
            })
    
    return readings


def generate_lab_report(patient_id: str, risk_level: str = 'low',
                         report_date: str = None) -> dict:
    """Generate a synthetic lab report."""
    if report_date is None:
        report_date = (datetime.utcnow() - timedelta(days=random.randint(1, 30))).isoformat()
    
    potassium = {
        'low': round(random.uniform(3.8, 5.0), 1),
        'medium': round(random.uniform(3.5, 4.8), 1),
        'high': round(random.uniform(3.0, 3.8), 1),
        'critical': round(random.uniform(2.5, 3.3), 1),
    }[risk_level]
    
    magnesium = {
        'low': round(random.uniform(1.8, 2.4), 1),
        'medium': round(random.uniform(1.6, 2.2), 1),
        'high': round(random.uniform(1.3, 1.8), 1),
        'critical': round(random.uniform(1.0, 1.5), 1),
    }[risk_level]
    
    tsh = {
        'low': round(random.uniform(0.5, 4.0), 2),
        'medium': round(random.uniform(0.3, 5.0), 2),
        'high': round(random.uniform(0.1, 6.0), 2),
        'critical': round(random.uniform(0.05, 8.0), 2),
    }[risk_level]
    
    cholesterol = {
        'low': random.randint(150, 200),
        'medium': random.randint(180, 230),
        'high': random.randint(210, 270),
        'critical': random.randint(240, 310),
    }[risk_level]
    
    return {
        'patient_id': patient_id,
        'report_date': report_date,
        'report_type': 'Blood Panel',
        'results': {
            'potassium_mEqL': potassium,
            'magnesium_mgdL': magnesium,
            'tsh_mIUL': tsh,
            'total_cholesterol_mgdL': cholesterol,
            'ldl_mgdL': cholesterol - random.randint(40, 80),
            'hdl_mgdL': random.randint(35, 65),
            'triglycerides_mgdL': random.randint(100, 250),
            'bnp_pgmL': {'low': random.randint(10, 80), 'medium': random.randint(50, 200),
                          'high': random.randint(150, 500), 'critical': random.randint(400, 1200)}[risk_level],
        },
        'flags': _generate_lab_flags(potassium, magnesium, tsh, cholesterol),
    }


def _generate_lab_flags(potassium, magnesium, tsh, cholesterol) -> list:
    """Generate warning flags for abnormal lab values."""
    flags = []
    if potassium < 3.5:
        flags.append({'parameter': 'Potassium', 'status': 'LOW', 'severity': 'warning'})
    if potassium < 3.0:
        flags.append({'parameter': 'Potassium', 'status': 'CRITICAL LOW', 'severity': 'critical'})
    if magnesium < 1.7:
        flags.append({'parameter': 'Magnesium', 'status': 'LOW', 'severity': 'warning'})
    if tsh > 4.5:
        flags.append({'parameter': 'TSH', 'status': 'HIGH', 'severity': 'warning'})
    if tsh < 0.4:
        flags.append({'parameter': 'TSH', 'status': 'LOW', 'severity': 'warning'})
    if cholesterol > 240:
        flags.append({'parameter': 'Cholesterol', 'status': 'HIGH', 'severity': 'warning'})
    return flags


def generate_timeline_events(patient_id: str, risk_level: str, days: int = 30) -> list:
    """Generate timeline events for patient history."""
    events = []
    start_date = datetime.utcnow() - timedelta(days=days)
    
    # EMR events
    emr_dates = sorted([start_date + timedelta(days=random.randint(0, days)) for _ in range(3)])
    for d in emr_dates:
        events.append({
            'patient_id': patient_id,
            'timestamp': d.isoformat(),
            'type': 'emr',
            'title': random.choice([
                'Routine cardiology checkup',
                'Blood pressure medication adjusted',
                'ECG recorded at clinic',
                'Cardiac stress test performed',
                'Follow-up appointment completed'
            ]),
            'description': fake.sentence(nb_words=12),
            'severity': 'info',
        })
    
    # Lab events
    lab_dates = sorted([start_date + timedelta(days=random.randint(0, days)) for _ in range(2)])
    for d in lab_dates:
        sev = 'warning' if risk_level in ['high', 'critical'] else 'info'
        events.append({
            'patient_id': patient_id,
            'timestamp': d.isoformat(),
            'type': 'lab',
            'title': random.choice([
                'Blood panel results received',
                'Electrolyte levels tested',
                'Thyroid function test completed',
                'Lipid panel results uploaded'
            ]),
            'description': 'Potassium low' if risk_level in ['high', 'critical'] else 'All values normal',
            'severity': sev,
        })
    
    # Wearable alert events
    if risk_level in ['high', 'critical']:
        alert_dates = sorted([start_date + timedelta(days=random.randint(days//2, days)) for _ in range(4)])
        for d in alert_dates:
            events.append({
                'patient_id': patient_id,
                'timestamp': d.isoformat(),
                'type': 'wearable',
                'title': random.choice([
                    'Irregular heartbeat detected',
                    'Elevated resting heart rate',
                    'HRV dropping significantly',
                    'SpO2 below threshold',
                    'Sustained tachycardia detected',
                ]),
                'description': f'BPM: {random.randint(95, 145)}, HRV: {random.randint(10, 25)}ms',
                'severity': 'critical' if risk_level == 'critical' else 'warning',
            })
    elif risk_level == 'medium':
        alert_dates = sorted([start_date + timedelta(days=random.randint(days//2, days)) for _ in range(2)])
        for d in alert_dates:
            events.append({
                'patient_id': patient_id,
                'timestamp': d.isoformat(),
                'type': 'wearable',
                'title': 'Minor rhythm irregularity noted',
                'description': f'BPM: {random.randint(80, 100)}, HRV: {random.randint(30, 45)}ms',
                'severity': 'warning',
            })
    
    # Sort by timestamp
    events.sort(key=lambda x: x['timestamp'])
    return events


def generate_ppg_signal(length: int = 512, noise_level: float = 0.3, 
                         irregular: bool = False) -> np.ndarray:
    """Generate a synthetic PPG (photoplethysmography) waveform."""
    t = np.linspace(0, 4 * np.pi, length)
    
    # Base PPG waveform: combination of sinusoids mimicking blood volume pulse
    ppg = (0.6 * np.sin(t) + 
           0.3 * np.sin(2 * t + 0.5) + 
           0.15 * np.sin(3 * t + 1.0))
    
    # Add dicrotic notch
    ppg += 0.1 * np.exp(-((t % (2 * np.pi) - 3.5) ** 2) / 0.1)
    
    # Add noise (motion artifacts, sensor noise)
    noise = noise_level * np.random.randn(length)
    baseline_wander = 0.2 * np.sin(t / 5)
    
    if irregular:
        # Simulate irregular heartbeat by stretching/compressing random segments
        irregularity = np.zeros(length)
        for _ in range(random.randint(2, 5)):
            pos = random.randint(0, length - 50)
            irregularity[pos:pos+30] = 0.4 * np.random.randn(30)
        ppg += irregularity
    
    ppg = ppg + noise + baseline_wander
    # Normalize
    ppg = (ppg - ppg.mean()) / (ppg.std() + 1e-8)
    return ppg


def generate_ecg_signal(length: int = 512, irregular: bool = False) -> np.ndarray:
    """Generate a synthetic ECG (PQRST complex) waveform."""
    t = np.linspace(0, 4 * np.pi, length)
    ecg = np.zeros(length)
    
    # Number of heartbeats in the signal
    num_beats = 4
    beat_length = length // num_beats
    
    for i in range(num_beats):
        start = i * beat_length
        end = start + beat_length
        if end > length:
            break
            
        bt = np.linspace(0, 1, beat_length)
        beat = np.zeros(beat_length)
        
        # P wave
        beat += 0.15 * np.exp(-((bt - 0.15) ** 2) / 0.002)
        # Q wave
        beat -= 0.1 * np.exp(-((bt - 0.28) ** 2) / 0.0005)
        # R wave (tall sharp peak)
        beat += 1.0 * np.exp(-((bt - 0.32) ** 2) / 0.0003)
        # S wave
        beat -= 0.2 * np.exp(-((bt - 0.36) ** 2) / 0.0005)
        # T wave
        beat += 0.3 * np.exp(-((bt - 0.55) ** 2) / 0.005)
        
        if irregular and random.random() < 0.3:
            # Simulate PVC or missed beat
            beat *= random.uniform(0.3, 0.7)
            beat += 0.2 * np.random.randn(beat_length)
        
        ecg[start:end] = beat
    
    # Normalize
    ecg = (ecg - ecg.mean()) / (ecg.std() + 1e-8)
    return ecg


def generate_ppg_ecg_dataset(num_samples: int = 1000, signal_length: int = 512) -> tuple:
    """Generate paired PPG/ECG dataset for U-Net training."""
    ppg_data = []
    ecg_data = []
    
    for i in range(num_samples):
        irregular = random.random() < 0.3
        noise = random.uniform(0.2, 0.5)
        
        ppg = generate_ppg_signal(signal_length, noise_level=noise, irregular=irregular)
        ecg = generate_ecg_signal(signal_length, irregular=irregular)
        
        ppg_data.append(ppg)
        ecg_data.append(ecg)
    
    return np.array(ppg_data, dtype=np.float32), np.array(ecg_data, dtype=np.float32)


def generate_risk_training_data(num_samples: int = 5000) -> pd.DataFrame:
    """Generate synthetic training data for risk scoring model."""
    data = []
    
    for _ in range(num_samples):
        age = random.randint(25, 90)
        resting_bpm = random.gauss(75, 15)
        hrv = random.gauss(40, 15)
        spo2 = random.gauss(96, 2)
        potassium = random.gauss(4.0, 0.6)
        magnesium = random.gauss(1.9, 0.3)
        tsh = random.gauss(2.5, 1.5)
        systolic_bp = random.gauss(130, 20)
        irregular_rhythm_count = max(0, int(random.gauss(3, 5)))
        sleep_hours = random.gauss(6.5, 1.5)
        afib_history = random.random() < 0.2
        
        # Clinically-inspired risk formula
        risk = 0
        risk += max(0, (age - 40)) * 0.3  # Age factor
        risk += max(0, (resting_bpm - 70)) * 0.5  # Elevated HR
        risk += max(0, (40 - hrv)) * 0.6  # Low HRV
        risk += max(0, (96 - spo2)) * 3.0  # Low SpO2
        risk += max(0, (3.5 - potassium)) * 8.0  # Low potassium
        risk += max(0, (1.7 - magnesium)) * 5.0  # Low magnesium
        risk += max(0, (systolic_bp - 130)) * 0.3  # High BP
        risk += irregular_rhythm_count * 2.0  # Irregular rhythms
        risk += max(0, (6 - sleep_hours)) * 2.0  # Poor sleep
        risk += 15 if afib_history else 0  # History
        risk += max(0, (tsh - 4.5)) * 3.0  # Thyroid issues
        
        # Normalize to 0-100 and add noise
        risk = min(100, max(0, risk + random.gauss(0, 5)))
        
        data.append({
            'age': age,
            'resting_bpm': round(resting_bpm, 1),
            'hrv_ms': round(max(5, hrv), 1),
            'spo2': round(max(85, min(100, spo2)), 1),
            'potassium': round(max(2.0, potassium), 1),
            'magnesium': round(max(0.8, magnesium), 1),
            'tsh': round(max(0.05, tsh), 2),
            'systolic_bp': round(systolic_bp),
            'irregular_rhythm_count': irregular_rhythm_count,
            'sleep_hours': round(max(2, min(12, sleep_hours)), 1),
            'afib_history': int(afib_history),
            'risk_score': round(risk, 1),
        })
    
    return pd.DataFrame(data)


if __name__ == '__main__':
    # Generate sample data
    print("Generating sample EMR...")
    emr = generate_patient_emr('P-001', 'high')
    print(json.dumps(emr, indent=2, default=str))
    
    print("\nGenerating wearable readings (first 3)...")
    readings = generate_wearable_readings('P-001', 'high', days=3, readings_per_day=4)
    for r in readings[:3]:
        print(json.dumps(r, indent=2))
    
    print("\nGenerating lab report...")
    lab = generate_lab_report('P-001', 'high')
    print(json.dumps(lab, indent=2, default=str))
    
    print("\nGenerating risk training data...")
    df = generate_risk_training_data(100)
    print(df.describe())
    
    print("\nGenerating PPG/ECG dataset...")
    ppg, ecg = generate_ppg_ecg_dataset(10, 512)
    print(f"PPG shape: {ppg.shape}, ECG shape: {ecg.shape}")
    
    print("\nData generation complete!")
