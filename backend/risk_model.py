"""
Risk Scoring Model for Arrhythmia Prediction.
Trains a Random Forest Regressor on synthetic data and provides inference.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, r2_score
import joblib
import os

MODEL_DIR = os.path.join(os.path.dirname(__file__), 'models')
MODEL_PATH = os.path.join(MODEL_DIR, 'risk_model.pkl')

FEATURE_COLS = [
    'age', 'resting_bpm', 'hrv_ms', 'spo2', 'potassium',
    'magnesium', 'tsh', 'systolic_bp', 'irregular_rhythm_count',
    'sleep_hours', 'afib_history'
]


def train_risk_model():
    """Train the risk scoring model on synthetic data."""
    from data_generator import generate_risk_training_data
    
    print("Generating training data (5000 samples)...")
    df = generate_risk_training_data(5000)
    
    X = df[FEATURE_COLS].values
    y = df['risk_score'].values
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    print("Training Random Forest Regressor...")
    model = RandomForestRegressor(
        n_estimators=100,
        max_depth=15,
        min_samples_split=5,
        min_samples_leaf=2,
        random_state=42,
        n_jobs=-1
    )
    model.fit(X_train, y_train)
    
    # Evaluate
    y_pred = model.predict(X_test)
    mae = mean_absolute_error(y_test, y_pred)
    r2 = r2_score(y_test, y_pred)
    print(f"MAE: {mae:.2f}, R²: {r2:.4f}")
    
    # Feature importance
    importances = dict(zip(FEATURE_COLS, model.feature_importances_))
    print("Feature importances:")
    for feat, imp in sorted(importances.items(), key=lambda x: -x[1]):
        print(f"  {feat}: {imp:.4f}")
    
    # Save model
    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    print(f"Model saved to {MODEL_PATH}")
    
    return model


def load_risk_model():
    """Load the trained risk model."""
    if not os.path.exists(MODEL_PATH):
        print("No trained model found. Training now...")
        return train_risk_model()
    return joblib.load(MODEL_PATH)


def predict_risk(features: dict) -> dict:
    """
    Predict risk score for a patient.
    
    Args:
        features: dict with keys matching FEATURE_COLS
    
    Returns:
        dict with risk_score, risk_level, and contributing_factors
    """
    model = load_risk_model()
    
    # Build feature vector
    feature_vector = np.array([[
        features.get('age', 50),
        features.get('resting_bpm', 70),
        features.get('hrv_ms', 40),
        features.get('spo2', 97),
        features.get('potassium', 4.0),
        features.get('magnesium', 1.9),
        features.get('tsh', 2.5),
        features.get('systolic_bp', 120),
        features.get('irregular_rhythm_count', 0),
        features.get('sleep_hours', 7),
        features.get('afib_history', 0),
    ]])
    
    risk_score = float(model.predict(feature_vector)[0])
    risk_score = max(0, min(100, risk_score))
    
    # Determine risk level
    if risk_score >= 80:
        risk_level = 'critical'
    elif risk_score >= 60:
        risk_level = 'high'
    elif risk_score >= 35:
        risk_level = 'medium'
    else:
        risk_level = 'low'
    
    # Identify top contributing factors
    importances = dict(zip(FEATURE_COLS, model.feature_importances_))
    top_factors = sorted(importances.items(), key=lambda x: -x[1])[:5]
    
    return {
        'risk_score': round(risk_score, 1),
        'risk_level': risk_level,
        'top_contributing_factors': [
            {'factor': f, 'importance': round(imp, 4)} for f, imp in top_factors
        ]
    }


if __name__ == '__main__':
    model = train_risk_model()
    
    # Test prediction
    test_patient = {
        'age': 72,
        'resting_bpm': 105,
        'hrv_ms': 18,
        'spo2': 92,
        'potassium': 3.0,
        'magnesium': 1.3,
        'tsh': 5.5,
        'systolic_bp': 160,
        'irregular_rhythm_count': 12,
        'sleep_hours': 4.5,
        'afib_history': 1,
    }
    
    result = predict_risk(test_patient)
    print(f"\nTest prediction: {result}")
