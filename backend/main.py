"""
FastAPI Backend for Integrated Chronic Care Intelligence Platform.
Handles all API endpoints for patient data, ML inference, and data ingestion.
"""
from fastapi import FastAPI, HTTPException, Header, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import json
import os
import sys
import numpy as np
from datetime import datetime

# Add backend dir to path
sys.path.insert(0, os.path.dirname(__file__))

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), '..', 'frontend')

app = FastAPI(
    title="Chronic Care Intelligence Platform",
    description="Health analytics API for arrhythmia monitoring",
    version="1.0.0"
)

# CORS - allow frontend to call backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Firebase Setup ───
try:
    from firebase_config import db, verify_firebase_token, get_user_role
    FIREBASE_AVAILABLE = True
except Exception as e:
    print(f"Firebase not available: {e}")
    FIREBASE_AVAILABLE = False
    db = None

# ─── ML Models ───
from risk_model import predict_risk, load_risk_model
from trend_detector import detect_deterioration
from ppg_ecg_model import infer_ecg, get_model as get_ppg_model
from data_generator import (
    generate_patient_emr, generate_wearable_readings,
    generate_lab_report, generate_timeline_events,
    generate_ppg_signal, generate_ecg_signal
)

# ─── In-Memory Fallback Store (when Firebase is not configured) ───
_memory_store = {
    'patients': {},
    'wearable': {},
    'labs': {},
    'timeline': {},
    'users': {},
}


def _init_demo_data():
    """Initialize demo data in memory if Firebase is not available."""
    import random
    random.seed(42)
    
    profiles = [
        ('P-001', 'low', False), ('P-002', 'low', False), ('P-003', 'low', False),
        ('P-004', 'low', False), ('P-005', 'medium', False), ('P-006', 'medium', True),
        ('P-007', 'medium', False), ('P-008', 'high', True), ('P-009', 'high', True),
        ('P-010', 'high', False), ('P-011', 'critical', True), ('P-012', 'critical', True),
        ('P-013', 'critical', True), ('P-014', 'low', False), ('P-015', 'low', False),
        ('P-016', 'medium', False), ('P-017', 'medium', True), ('P-018', 'high', False),
        ('P-019', 'low', False), ('P-020', 'low', False),
    ]
    
    for pid, risk, deteriorate in profiles:
        emr = generate_patient_emr(pid, risk)
        _memory_store['patients'][pid] = emr
        
        readings = generate_wearable_readings(pid, risk, days=30, readings_per_day=4, deteriorate=deteriorate)
        _memory_store['wearable'][pid] = readings
        
        labs = [generate_lab_report(pid, risk) for _ in range(2)]
        _memory_store['labs'][pid] = labs
        
        events = generate_timeline_events(pid, risk, days=30)
        _memory_store['timeline'][pid] = events
    
    print(f"Initialized {len(profiles)} demo patients in memory store.")


# ─── Request/Response Models ───
class WearableReading(BaseModel):
    patient_id: str
    timestamp: str
    device_type: str = "Simulated_Smartwatch_v1"
    metrics: Dict[str, Any]

class UserRegistration(BaseModel):
    uid: str
    email: str
    role: str  # 'doctor' or 'patient'
    name: str
    patient_id: Optional[str] = None  # For patient role, link to patient record

class PPGInput(BaseModel):
    ppg_signal: List[float]

class RiskInput(BaseModel):
    age: float = 50
    resting_bpm: float = 70
    hrv_ms: float = 40
    spo2: float = 97
    potassium: float = 4.0
    magnesium: float = 1.9
    tsh: float = 2.5
    systolic_bp: float = 120
    irregular_rhythm_count: int = 0
    sleep_hours: float = 7
    afib_history: int = 0


# ─── Auth Helpers ───
async def get_current_user(authorization: Optional[str] = Header(None)):
    """Extract user info from Authorization header."""
    if not authorization or not authorization.startswith('Bearer '):
        return None
    
    token = authorization.replace('Bearer ', '')
    
    if FIREBASE_AVAILABLE:
        try:
            decoded = verify_firebase_token(token)
            role = get_user_role(decoded['uid'])
            return {'uid': decoded['uid'], 'email': decoded.get('email'), 'role': role}
        except Exception:
            return None
    
    # Fallback: accept any token for demo
    return {'uid': 'demo-user', 'email': 'demo@example.com', 'role': 'doctor'}


# ─── Startup ───
@app.on_event("startup")
async def startup():
    """Initialize demo data and models on startup."""
    if not FIREBASE_AVAILABLE:
        _init_demo_data()
    
    # Pre-load risk model
    try:
        load_risk_model()
        print("✓ Risk model loaded")
    except Exception as e:
        print(f"Risk model not yet trained: {e}")
    
    # Pre-load PPG model
    try:
        model = get_ppg_model()
        if model.trained:
            print("✓ PPG-to-ECG model loaded")
        else:
            print("PPG-to-ECG model not yet trained")
    except Exception as e:
        print(f"PPG model not available: {e}")


# ─── Health Check ───
@app.get("/")
async def root():
    return {
        "status": "online",
        "platform": "Chronic Care Intelligence Platform",
        "version": "1.0.0",
        "firebase": FIREBASE_AVAILABLE,
    }


# ─── User Management ───
@app.post("/api/auth/register")
async def register_user(user: UserRegistration):
    """Register a user with their role (doctor/patient)."""
    user_data = {
        'uid': user.uid,
        'email': user.email,
        'role': user.role,
        'name': user.name,
        'patient_id': user.patient_id,
        'created_at': datetime.utcnow().isoformat(),
    }
    
    if FIREBASE_AVAILABLE:
        db.collection('users').document(user.uid).set(user_data)
    else:
        _memory_store['users'][user.uid] = user_data
    
    return {"status": "registered", "role": user.role}


@app.post("/api/auth/verify")
async def verify_token(authorization: Optional[str] = Header(None)):
    """Verify Firebase token and return user role."""
    user = await get_current_user(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or missing token")
    
    # Get user profile
    if FIREBASE_AVAILABLE:
        doc = db.collection('users').document(user['uid']).get()
        if doc.exists:
            profile = doc.to_dict()
            return {
                "authenticated": True,
                "uid": user['uid'],
                "email": user['email'],
                "role": profile.get('role', 'patient'),
                "name": profile.get('name', ''),
                "patient_id": profile.get('patient_id'),
            }
    else:
        if user['uid'] in _memory_store['users']:
            profile = _memory_store['users'][user['uid']]
            return {
                "authenticated": True,
                "uid": user['uid'],
                "email": user['email'],
                "role": profile.get('role', 'patient'),
                "name": profile.get('name', ''),
                "patient_id": profile.get('patient_id'),
            }
    
    return {"authenticated": True, "uid": user['uid'], "email": user['email'], "role": "doctor"}


@app.get("/api/auth/lookup")
async def lookup_user_by_email(email: str):
    """Look up a registered user by email to get their role. Used by demo sign-in."""
    if FIREBASE_AVAILABLE:
        users = db.collection('users').where('email', '==', email).limit(1).stream()
        for doc in users:
            profile = doc.to_dict()
            return {
                "found": True,
                "uid": profile.get('uid'),
                "email": profile.get('email'),
                "role": profile.get('role', 'patient'),
                "name": profile.get('name', ''),
                "patient_id": profile.get('patient_id'),
            }
    else:
        for uid, profile in _memory_store['users'].items():
            if profile.get('email') == email:
                return {
                    "found": True,
                    "uid": profile.get('uid'),
                    "email": profile.get('email'),
                    "role": profile.get('role', 'patient'),
                    "name": profile.get('name', ''),
                    "patient_id": profile.get('patient_id'),
                }
    
    return {"found": False}


# ─── Patient Endpoints ───
@app.get("/api/patients")
async def list_patients():
    """List all patients with basic info and risk scores."""
    patients = []
    
    if FIREBASE_AVAILABLE:
        docs = db.collection('patients').stream()
        for doc in docs:
            patient = doc.to_dict()
            patient['id'] = doc.id
            # Compute quick risk score
            try:
                risk = _compute_patient_risk(patient)
                patient['risk_score'] = risk['risk_score']
                patient['risk_level'] = risk['risk_level']
            except Exception:
                patient['risk_score'] = 0
                patient['risk_level'] = 'unknown'
            patients.append(patient)
    else:
        for pid, patient in _memory_store['patients'].items():
            p = dict(patient)
            p['id'] = pid
            try:
                risk = _compute_patient_risk(p)
                p['risk_score'] = risk['risk_score']
                p['risk_level'] = risk['risk_level']
            except Exception:
                p['risk_score'] = 0
                p['risk_level'] = 'unknown'
            patients.append(p)
    
    # Sort by risk score descending
    patients.sort(key=lambda x: x.get('risk_score', 0), reverse=True)
    return {"patients": patients, "total": len(patients)}


@app.get("/api/patients/{patient_id}")
async def get_patient(patient_id: str):
    """Get full patient details including timeline."""
    patient = None
    
    if FIREBASE_AVAILABLE:
        doc = db.collection('patients').document(patient_id).get()
        if doc.exists:
            patient = doc.to_dict()
            patient['id'] = doc.id
            
            # Get timeline
            timeline_docs = db.collection('patients').document(patient_id).collection('timeline').stream()
            patient['timeline'] = [d.to_dict() for d in timeline_docs]
            
            # Get lab reports
            lab_docs = db.collection('patients').document(patient_id).collection('lab_reports').stream()
            patient['lab_reports'] = [d.to_dict() for d in lab_docs]
    else:
        if patient_id in _memory_store['patients']:
            patient = dict(_memory_store['patients'][patient_id])
            patient['id'] = patient_id
            patient['timeline'] = _memory_store['timeline'].get(patient_id, [])
            patient['lab_reports'] = _memory_store['labs'].get(patient_id, [])
    
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    # Add computed risk
    try:
        risk = _compute_patient_risk(patient)
        patient['risk_score'] = risk['risk_score']
        patient['risk_level'] = risk['risk_level']
        patient['risk_factors'] = risk.get('top_contributing_factors', [])
    except Exception:
        pass
    
    # Sort timeline
    patient['timeline'] = sorted(patient.get('timeline', []), key=lambda x: x.get('timestamp', ''))
    
    return patient


@app.get("/api/patients/{patient_id}/wearable")
async def get_wearable_data(patient_id: str, limit: int = 200):
    """Get wearable readings for a patient."""
    readings = []
    
    if FIREBASE_AVAILABLE:
        docs = (db.collection('patients').document(patient_id)
                .collection('wearable_readings')
                .order_by('timestamp')
                .limit(limit)
                .stream())
        readings = [d.to_dict() for d in docs]
    else:
        all_readings = _memory_store['wearable'].get(patient_id, [])
        readings = all_readings[-limit:]
    
    return {"patient_id": patient_id, "readings": readings, "count": len(readings)}


@app.post("/api/patients/{patient_id}/wearable")
async def ingest_wearable(patient_id: str, reading: WearableReading):
    """Ingest a new wearable data point."""
    reading_data = reading.dict()
    
    if FIREBASE_AVAILABLE:
        db.collection('patients').document(patient_id).collection('wearable_readings').add(reading_data)
    else:
        if patient_id not in _memory_store['wearable']:
            _memory_store['wearable'][patient_id] = []
        _memory_store['wearable'][patient_id].append(reading_data)
    
    # Check if this triggers an alert
    metrics = reading_data.get('metrics', {})
    alert = None
    if metrics.get('heart_rate_bpm', 0) > 120 or metrics.get('irregular_rhythm', False):
        alert = {
            'patient_id': patient_id,
            'timestamp': reading_data['timestamp'],
            'type': 'wearable',
            'title': 'Abnormal wearable reading detected',
            'description': f"BPM: {metrics.get('heart_rate_bpm')}, Irregular: {metrics.get('irregular_rhythm')}",
            'severity': 'critical' if metrics.get('heart_rate_bpm', 0) > 140 else 'warning',
        }
        # Add to timeline
        if FIREBASE_AVAILABLE:
            db.collection('patients').document(patient_id).collection('timeline').add(alert)
        else:
            if patient_id not in _memory_store['timeline']:
                _memory_store['timeline'][patient_id] = []
            _memory_store['timeline'][patient_id].append(alert)
    
    return {"status": "ingested", "alert": alert}


# ─── File Upload ───
@app.post("/api/patients/{patient_id}/upload")
async def upload_report(
    patient_id: str,
    file: UploadFile = File(...),
    report_type: str = Form("lab"),
    title: str = Form("Report uploaded"),
):
    """Upload EMR or lab report file for a patient."""
    content = await file.read()
    content_str = content.decode('utf-8', errors='replace')
    
    # Create timeline event for the upload
    event = {
        'patient_id': patient_id,
        'timestamp': datetime.utcnow().isoformat(),
        'type': report_type,
        'title': title,
        'description': f"File: {file.filename} ({len(content)} bytes)",
        'severity': 'info',
        'file_content': content_str[:5000],  # Store first 5000 chars
        'filename': file.filename,
    }
    
    if FIREBASE_AVAILABLE:
        db.collection('patients').document(patient_id).collection('timeline').add(event)
        if report_type == 'lab':
            # Try to parse as lab report
            db.collection('patients').document(patient_id).collection('lab_reports').add({
                'patient_id': patient_id,
                'report_date': datetime.utcnow().isoformat(),
                'report_type': 'Uploaded',
                'filename': file.filename,
                'content': content_str[:5000],
            })
    else:
        if patient_id not in _memory_store['timeline']:
            _memory_store['timeline'][patient_id] = []
        _memory_store['timeline'][patient_id].append(event)
        
        if report_type == 'lab':
            if patient_id not in _memory_store['labs']:
                _memory_store['labs'][patient_id] = []
            _memory_store['labs'][patient_id].append({
                'patient_id': patient_id,
                'report_date': datetime.utcnow().isoformat(),
                'report_type': 'Uploaded',
                'filename': file.filename,
                'content': content_str[:5000],
            })
    
    return {"status": "uploaded", "filename": file.filename, "event": event}


# ─── Risk Scoring ───
def _compute_patient_risk(patient: dict) -> dict:
    """Compute risk score for a patient using their latest data."""
    # Get latest wearable data
    pid = patient.get('patient_id', patient.get('id', ''))
    
    latest_bpm = 70
    latest_hrv = 40
    latest_spo2 = 97
    irregular_count = 0
    
    if FIREBASE_AVAILABLE:
        readings = list(db.collection('patients').document(pid)
                       .collection('wearable_readings')
                       .order_by('timestamp', direction='DESCENDING')
                       .limit(24)
                       .stream())
        if readings:
            recent_metrics = [r.to_dict().get('metrics', {}) for r in readings]
            latest_bpm = np.mean([m.get('heart_rate_bpm', 70) for m in recent_metrics])
            latest_hrv = np.mean([m.get('hrv_ms', 40) for m in recent_metrics])
            latest_spo2 = np.mean([m.get('blood_oxygen_spo2', 97) for m in recent_metrics])
            irregular_count = sum(1 for m in recent_metrics if m.get('irregular_rhythm', False))
    else:
        readings = _memory_store['wearable'].get(pid, [])[-10:]
        if readings:
            recent_metrics = [r.get('metrics', {}) for r in readings]
            latest_bpm = np.mean([m.get('heart_rate_bpm', 70) for m in recent_metrics])
            latest_hrv = np.mean([m.get('hrv_ms', 40) for m in recent_metrics])
            latest_spo2 = np.mean([m.get('blood_oxygen_spo2', 97) for m in recent_metrics])
            irregular_count = sum(1 for m in recent_metrics if m.get('irregular_rhythm', False))
    
    # Get latest lab values (defaults if not available)
    potassium = 4.0
    magnesium = 1.9
    tsh = 2.5
    
    if FIREBASE_AVAILABLE:
        lab_docs = list(db.collection('patients').document(pid)
                       .collection('lab_reports')
                       .limit(1)
                       .stream())
        if lab_docs:
            lab = lab_docs[0].to_dict()
            results = lab.get('results', {})
            potassium = results.get('potassium_mEqL', 4.0)
            magnesium = results.get('magnesium_mgdL', 1.9)
            tsh = results.get('tsh_mIUL', 2.5)
    else:
        labs = _memory_store['labs'].get(pid, [])
        if labs:
            results = labs[-1].get('results', {})
            potassium = results.get('potassium_mEqL', 4.0)
            magnesium = results.get('magnesium_mgdL', 1.9)
            tsh = results.get('tsh_mIUL', 2.5)
    
    features = {
        'age': patient.get('age', 50),
        'resting_bpm': latest_bpm,
        'hrv_ms': latest_hrv,
        'spo2': latest_spo2,
        'potassium': potassium,
        'magnesium': magnesium,
        'tsh': tsh,
        'systolic_bp': patient.get('systolic_bp', 120),
        'irregular_rhythm_count': irregular_count,
        'sleep_hours': 6.5,  # Default
        'afib_history': 1 if patient.get('afib_history', False) else 0,
    }
    
    return predict_risk(features)


@app.get("/api/patients/{patient_id}/risk")
async def get_risk_score(patient_id: str):
    """Compute and return risk score for a patient."""
    # Get patient data
    patient = None
    if FIREBASE_AVAILABLE:
        doc = db.collection('patients').document(patient_id).get()
        if doc.exists:
            patient = doc.to_dict()
    else:
        patient = _memory_store['patients'].get(patient_id)
    
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    patient['id'] = patient_id
    risk = _compute_patient_risk(patient)
    return {"patient_id": patient_id, **risk}


# ─── Trend Detection ───
@app.get("/api/patients/{patient_id}/trends")
async def get_trends(patient_id: str):
    """Get deterioration trend analysis for a patient."""
    readings = []
    
    if FIREBASE_AVAILABLE:
        docs = db.collection('patients').document(patient_id).collection('wearable_readings').stream()
        readings = [d.to_dict() for d in docs]
    else:
        readings = _memory_store['wearable'].get(patient_id, [])
    
    if not readings:
        raise HTTPException(status_code=404, detail="No wearable data found")
    
    trends = detect_deterioration(readings)
    trends['patient_id'] = patient_id
    return trends


# ─── PPG-to-ECG ───
@app.post("/api/ppg-to-ecg")
async def ppg_to_ecg(data: PPGInput):
    """Translate PPG signal to synthetic ECG."""
    if len(data.ppg_signal) < 10:
        raise HTTPException(status_code=400, detail="PPG signal too short")
    
    result = infer_ecg(data.ppg_signal)
    return result


@app.get("/api/ppg-to-ecg/demo")
async def ppg_ecg_demo():
    """Generate a demo PPG signal and translate to ECG."""
    ppg = generate_ppg_signal(512, noise_level=0.35, irregular=True)
    result = infer_ecg(ppg.tolist())
    return result


# ─── Alerts Dashboard ───
@app.get("/api/alerts")
async def get_alerts():
    """Get all patients sorted by risk score with alert information."""
    patients_response = await list_patients()
    patients = patients_response['patients']
    
    alerts = []
    for p in patients:
        pid = p.get('patient_id', p.get('id', ''))
        risk_score = round(p.get('risk_score', 0))
        risk_level = p.get('risk_level', 'low')
        
        alert_status = 'normal'
        if risk_score >= 70:
            alert_status = 'critical'
        elif risk_score >= 40:
            alert_status = 'warning'
        
        alerts.append({
            'patient_id': pid,
            'name': p.get('name', 'Unknown'),
            'age': p.get('age', 0),
            'risk_score': risk_score,
            'risk_level': risk_level,
            'alert_status': alert_status,
            'conditions': p.get('medical_history', []),
            'afib_history': p.get('afib_history', False),
        })
    
    # Sort by risk score descending
    alerts.sort(key=lambda x: x['risk_score'], reverse=True)
    
    critical_count = sum(1 for a in alerts if a['alert_status'] == 'critical')
    warning_count = sum(1 for a in alerts if a['alert_status'] == 'warning')
    
    return {
        "alerts": alerts,
        "summary": {
            "total_patients": len(alerts),
            "critical": critical_count,
            "warning": warning_count,
            "normal": len(alerts) - critical_count - warning_count,
        }
    }


# ─── Simulation Control ───
@app.post("/api/simulate")
async def simulate_wearable_burst(patient_id: str = "P-018", count: int = 15, deteriorate: bool = True):
    """Inject a burst of simulated WEARABLE data only."""
    import random
    
    injected = []
    for i in range(count):
        progress = i / count
        
        if deteriorate:
            bpm_val = 100 + random.gauss(0, 3) + (50 * progress)
            hrv_val = 20 + random.gauss(0, 1) - (15 * progress)
            spo2_val = 91 + random.gauss(0, 0.3) - (5 * progress)
            irregular = random.random() < (0.3 + 0.5 * progress)
        else:
            bpm_val = 70 + random.gauss(0, 3)
            hrv_val = 45 + random.gauss(0, 2)
            spo2_val = 97 + random.gauss(0, 0.3)
            irregular = random.random() < 0.05
        
        reading = WearableReading(
            patient_id=patient_id,
            timestamp=datetime.utcnow().isoformat(),
            metrics={
                'heart_rate_bpm': round(max(45, min(180, bpm_val)), 1),
                'hrv_ms': round(max(5, min(80, hrv_val)), 1),
                'blood_oxygen_spo2': round(max(85, min(100, spo2_val)), 1),
                'irregular_rhythm': irregular,
                'step_count': random.randint(0, 100),
                'sleep_quality': None,
            }
        )
        await ingest_wearable(patient_id, reading)
        injected.append(reading.dict())
    
    return {"status": "simulated", "type": "wearable", "count": count, "patient_id": patient_id}


@app.post("/api/simulate/all")
async def simulate_all_sources(patient_id: str = "P-018", deteriorate: bool = True):
    """Inject simulated data for ALL three sources: EMR, Wearable, and Lab."""
    import random
    results = {}
    
    # 1) Simulate wearable data (15 readings)
    sim_result = await simulate_wearable_burst(patient_id=patient_id, count=15, deteriorate=deteriorate)
    results['wearable'] = sim_result
    
    # 2) Simulate EMR event
    if deteriorate:
        emr_events = [
            {'title': 'Emergency department visit', 'description': 'Patient presented with palpitations and shortness of breath', 'severity': 'critical'},
            {'title': 'Cardiology referral initiated', 'description': 'Referred for urgent arrhythmia evaluation', 'severity': 'warning'},
            {'title': 'Medication adjustment', 'description': 'Beta-blocker dosage increased due to elevated heart rate', 'severity': 'warning'},
        ]
    else:
        emr_events = [
            {'title': 'Routine checkup completed', 'description': 'All vitals within normal range', 'severity': 'info'},
            {'title': 'Follow-up appointment scheduled', 'description': 'Next visit in 3 months', 'severity': 'info'},
        ]
    
    emr_event = random.choice(emr_events)
    emr_entry = {
        'patient_id': patient_id,
        'timestamp': datetime.utcnow().isoformat(),
        'type': 'emr',
        'title': emr_event['title'],
        'description': emr_event['description'],
        'severity': emr_event['severity'],
    }
    if FIREBASE_AVAILABLE:
        db.collection('patients').document(patient_id).collection('timeline').add(emr_entry)
    else:
        if patient_id not in _memory_store['timeline']:
            _memory_store['timeline'][patient_id] = []
        _memory_store['timeline'][patient_id].append(emr_entry)
    results['emr'] = emr_entry
    
    # 3) Simulate lab report
    if deteriorate:
        lab_results = {
            'potassium_mEqL': round(random.uniform(2.8, 3.3), 1),
            'magnesium_mgdL': round(random.uniform(1.2, 1.5), 1),
            'tsh_mIUL': round(random.uniform(5.5, 8.0), 1),
            'bnp_pgmL': round(random.uniform(200, 500), 0),
            'crp_mgL': round(random.uniform(5, 15), 1),
        }
    else:
        lab_results = {
            'potassium_mEqL': round(random.uniform(3.8, 4.5), 1),
            'magnesium_mgdL': round(random.uniform(1.8, 2.2), 1),
            'tsh_mIUL': round(random.uniform(1.5, 3.5), 1),
            'bnp_pgmL': round(random.uniform(10, 50), 0),
            'crp_mgL': round(random.uniform(0.3, 1.5), 1),
        }
    
    lab_report = {
        'patient_id': patient_id,
        'report_date': datetime.utcnow().isoformat(),
        'report_type': 'Comprehensive Metabolic Panel',
        'ordered_by': 'Dr. Simulated',
        'results': lab_results,
    }
    lab_timeline = {
        'patient_id': patient_id,
        'timestamp': datetime.utcnow().isoformat(),
        'type': 'lab',
        'title': 'Lab results received' if not deteriorate else 'ABNORMAL lab results flagged',
        'description': f"Potassium: {lab_results['potassium_mEqL']} mEq/L, Magnesium: {lab_results['magnesium_mgdL']} mg/dL",
        'severity': 'warning' if deteriorate else 'info',
    }
    
    if FIREBASE_AVAILABLE:
        db.collection('patients').document(patient_id).collection('lab_reports').add(lab_report)
        db.collection('patients').document(patient_id).collection('timeline').add(lab_timeline)
    else:
        if patient_id not in _memory_store['labs']:
            _memory_store['labs'][patient_id] = []
        _memory_store['labs'][patient_id].append(lab_report)
        if patient_id not in _memory_store['timeline']:
            _memory_store['timeline'][patient_id] = []
        _memory_store['timeline'][patient_id].append(lab_timeline)
    results['lab'] = lab_report
    
    return {
        "status": "simulated",
        "type": "all",
        "patient_id": patient_id,
        "sources": ["wearable", "emr", "lab"],
        "deteriorate": deteriorate,
    }


# ─── Frontend Static Files ───
@app.get("/app")
@app.get("/app/{path:path}")
async def serve_frontend(path: str = "index.html"):
    """Serve frontend HTML files."""
    if not path or path == "":
        path = "index.html"
    
    file_path = os.path.join(FRONTEND_DIR, path)
    if os.path.isfile(file_path):
        # Determine content type
        ext = os.path.splitext(path)[1].lower()
        media_types = {
            '.html': 'text/html',
            '.css': 'text/css',
            '.js': 'application/javascript',
            '.json': 'application/json',
            '.png': 'image/png',
            '.jpg': 'image/jpeg',
            '.svg': 'image/svg+xml',
            '.ico': 'image/x-icon',
        }
        media_type = media_types.get(ext, 'application/octet-stream')
        return FileResponse(file_path, media_type=media_type)
    
    # Fallback to index.html for SPA-style routing
    index_path = os.path.join(FRONTEND_DIR, 'index.html')
    if os.path.isfile(index_path):
        return FileResponse(index_path, media_type='text/html')
    
    raise HTTPException(status_code=404, detail="File not found")


if __name__ == '__main__':
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

