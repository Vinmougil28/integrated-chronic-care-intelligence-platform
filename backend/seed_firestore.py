"""
Seed Firestore with demo patient data.
Creates 20 patients with varying risk levels and 30 days of history.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from data_generator import (
    generate_patient_emr, generate_wearable_readings,
    generate_lab_report, generate_timeline_events
)
from firebase_config import db
from datetime import datetime, timedelta
import random

random.seed(42)

# Patient distribution: 8 low, 5 medium, 4 high, 3 critical
PATIENTS = [
    # Low risk patients
    {'id': 'P-001', 'risk': 'low', 'deteriorate': False},
    {'id': 'P-002', 'risk': 'low', 'deteriorate': False},
    {'id': 'P-003', 'risk': 'low', 'deteriorate': False},
    {'id': 'P-004', 'risk': 'low', 'deteriorate': False},
    {'id': 'P-005', 'risk': 'low', 'deteriorate': False},
    {'id': 'P-006', 'risk': 'low', 'deteriorate': False},
    {'id': 'P-007', 'risk': 'low', 'deteriorate': False},
    {'id': 'P-008', 'risk': 'low', 'deteriorate': False},
    # Medium risk patients
    {'id': 'P-009', 'risk': 'medium', 'deteriorate': False},
    {'id': 'P-010', 'risk': 'medium', 'deteriorate': False},
    {'id': 'P-011', 'risk': 'medium', 'deteriorate': True},
    {'id': 'P-012', 'risk': 'medium', 'deteriorate': False},
    {'id': 'P-013', 'risk': 'medium', 'deteriorate': False},
    # High risk patients
    {'id': 'P-014', 'risk': 'high', 'deteriorate': True},
    {'id': 'P-015', 'risk': 'high', 'deteriorate': True},
    {'id': 'P-016', 'risk': 'high', 'deteriorate': False},
    {'id': 'P-017', 'risk': 'high', 'deteriorate': False},
    # Critical patients (star demo patients)
    {'id': 'P-018', 'risk': 'critical', 'deteriorate': True},
    {'id': 'P-019', 'risk': 'critical', 'deteriorate': True},
    {'id': 'P-020', 'risk': 'critical', 'deteriorate': True},
]


def seed_patients():
    """Seed Firestore with demo patients."""
    print("Seeding Firestore with demo patients...")
    print("=" * 50)
    
    for p in PATIENTS:
        pid = p['id']
        risk = p['risk']
        deteriorate = p['deteriorate']
        
        print(f"\nCreating patient {pid} (risk: {risk}, deteriorate: {deteriorate})...")
        
        # 1. Generate and store EMR
        emr = generate_patient_emr(pid, risk)
        db.collection('patients').document(pid).set(emr)
        print(f"  ✓ EMR record created: {emr['name']}, age {emr['age']}")
        
        # 2. Generate and store wearable readings (last 30 days, 4x/day for size)
        readings = generate_wearable_readings(
            pid, risk, days=30, readings_per_day=4, deteriorate=deteriorate
        )
        # Store as subcollection (batch write for speed)
        batch = db.batch()
        for i, reading in enumerate(readings):
            ref = db.collection('patients').document(pid).collection('wearable_readings').document(f'wr-{i:04d}')
            batch.set(ref, reading)
            if (i + 1) % 400 == 0:
                batch.commit()
                batch = db.batch()
        batch.commit()
        print(f"  ✓ {len(readings)} wearable readings stored")
        
        # 3. Generate and store lab reports (2-3 per patient)
        num_labs = random.randint(2, 3)
        for j in range(num_labs):
            report_date = (datetime.utcnow() - timedelta(days=random.randint(1, 28))).isoformat()
            lab = generate_lab_report(pid, risk, report_date)
            db.collection('patients').document(pid).collection('lab_reports').document(f'lab-{j:03d}').set(lab)
        print(f"  ✓ {num_labs} lab reports created")
        
        # 4. Generate and store timeline events
        events = generate_timeline_events(pid, risk, days=30)
        for k, event in enumerate(events):
            db.collection('patients').document(pid).collection('timeline').document(f'evt-{k:03d}').set(event)
        print(f"  ✓ {len(events)} timeline events created")
    
    print("\n" + "=" * 50)
    print(f"✓ Seeded {len(PATIENTS)} patients successfully!")
    print("  - 8 low risk, 5 medium risk, 4 high risk, 3 critical")


if __name__ == '__main__':
    seed_patients()
