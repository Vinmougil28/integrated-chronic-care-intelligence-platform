# Integrated Chronic Care Intelligence Platform

An AI-powered health analytics platform for arrhythmia detection and chronic disease management. Built with FastAPI, Vanilla JS, and custom ML models.

![CardioWatch AI](https://img.shields.io/badge/CardioWatch-AI-ff4444?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.9+-3776ab?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-ES6+-f7df1e?style=for-the-badge&logo=javascript&logoColor=black)

## Features

### 1. Multi-Source Data Simulation & Integration
- Simulated EMR records, wearable metrics (BPM, HRV, SpO2), and lab reports
- Real-time wearable data ingestion API
- File upload for EMR/lab documents
- Two simulation modes: **Simulate All** (EMR + Wearable + Lab) and **Simulate Wearable** only

### 2. Timeline-Based Patient Health Visualization
- Vertical clinical timeline with color-coded events (EMR, Lab, Wearable alerts)
- Doctor and patient dashboards with distinct interfaces

### 3. Predictive Risk Scoring Model
- Random Forest Regressor trained on synthetic patient data
- Risk score 0–100 with top contributing factor analysis
- Real-time risk gauge visualization

### 4. Deterioration Trend Detection
- Moving average and slope-based trend analysis
- Automatic detection of worsening BPM, HRV, and SpO2 trends
- Severity classification (warning/critical)

### 5. Alert Generation Dashboard
- Patients sorted by risk score with color-coded badges
- Stats grid: Total, Critical (≥70), Warning (≥40), Stable (<40)
- Real-time toast notifications for critical alerts

### 6. Innovative Feature: PPG → Synthetic ECG Translation
- Frequency-domain signal translation using FFT
- Converts optical wearable PPG signals to clinical-grade synthetic ECG
- Real-time waveform visualization

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Backend | Python 3.9+, FastAPI, Uvicorn |
| ML Models | scikit-learn (Random Forest), NumPy/SciPy (FFT) |
| Frontend | Vanilla HTML5, CSS3, ES6 JavaScript |
| Charts | Chart.js |
| Database | Firebase Firestore (with in-memory fallback) |
| Data Generation | Faker, NumPy |

## Project Structure

```
hackathon/
├── backend/
│   ├── main.py                 # FastAPI app (API + static file serving)
│   ├── risk_model.py           # Random Forest risk scoring model
│   ├── ppg_ecg_model.py        # PPG-to-ECG signal translator
│   ├── data_generator.py       # Synthetic patient data generator
│   ├── trend_detector.py       # Deterioration trend detection
│   ├── firebase_config.py      # Firebase configuration
│   ├── risk_model.joblib       # Trained risk model
│   └── ppg_ecg_model.joblib    # Trained PPG-ECG model
├── frontend/
│   ├── index.html              # Login page
│   ├── doctor-dashboard.html   # Doctor's monitoring dashboard
│   ├── patient-dashboard.html  # Patient's health view
│   ├── patient-detail.html     # Deep-dive patient analysis
│   ├── css/
│   │   └── styles.css          # Dark-mode clinical theme
│   └── js/
│       ├── firebase-config.js  # Firebase web SDK config
│       ├── auth.js             # Authentication module
│       ├── utils.js            # Shared utilities
│       ├── doctor-dashboard.js # Doctor dashboard logic
│       ├── patient-dashboard.js# Patient dashboard logic
│       └── patient-detail.js   # Patient detail page logic
└── README.md
```

## Quick Start

### 1. Install Dependencies
```bash
cd backend
pip install fastapi uvicorn scikit-learn numpy pandas joblib faker python-multipart pydantic aiofiles
```

### 2. Train ML Models
```bash
python risk_model.py
python ppg_ecg_model.py
```

### 3. Run the Server
```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

### 4. Open the App
Navigate to **http://localhost:8000/app/index.html**

- **Doctor login**: `doctor@demo.com` (any password)
- **Patient login**: `patient@demo.com` (any password)

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/patients` | List all patients with risk scores |
| GET | `/api/patients/{id}` | Patient detail with timeline |
| GET | `/api/patients/{id}/risk` | Risk score + top factors |
| GET | `/api/patients/{id}/trends` | Deterioration trend analysis |
| GET | `/api/patients/{id}/wearable` | Wearable reading history |
| POST | `/api/patients/{id}/wearable` | Ingest new wearable reading |
| POST | `/api/patients/{id}/upload` | Upload EMR/lab file |
| GET | `/api/alerts` | Alert dashboard summary |
| GET | `/api/ppg-to-ecg/demo` | Demo PPG→ECG synthesis |
| POST | `/api/ppg-to-ecg` | Custom PPG→ECG translation |
| POST | `/api/simulate` | Simulate wearable data |
| POST | `/api/simulate/all` | Simulate all data sources |

## Screenshots

### Doctor Dashboard
Three-column layout with patient sidebar, clinical analytics, and AI-powered risk assessment.

### Patient Detail
Deep-dive view with PPG→ECG synthesis, deterioration trends, and risk factor analysis.

## License
MIT
