"""
Deterioration Trend Detection for Arrhythmia Patients.
Analyzes wearable data time-series to detect slow health decline.
"""
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict


def calculate_moving_average(values: List[float], window: int) -> List[float]:
    """Calculate simple moving average."""
    if len(values) < window:
        return values
    result = []
    for i in range(len(values)):
        start = max(0, i - window + 1)
        result.append(np.mean(values[start:i+1]))
    return result


def calculate_trend_slope(values: List[float], window: int = 7) -> float:
    """Calculate the slope of the trend over a window using linear regression."""
    if len(values) < 2:
        return 0.0
    recent = values[-window:] if len(values) >= window else values
    x = np.arange(len(recent))
    if len(x) < 2:
        return 0.0
    slope = np.polyfit(x, recent, 1)[0]
    return float(slope)


def detect_deterioration(wearable_readings: List[Dict]) -> Dict:
    """
    Analyze wearable readings to detect deterioration trends.
    
    Args:
        wearable_readings: List of wearable reading dicts with 'timestamp' and 'metrics'
    
    Returns:
        Dict with trend analysis, deterioration flags, and severity
    """
    if not wearable_readings:
        return {
            'status': 'insufficient_data',
            'message': 'Not enough wearable data for trend analysis',
            'trends': {},
            'deterioration_detected': False,
            'severity': 'none',
            'alerts': []
        }
    
    # Sort by timestamp
    sorted_readings = sorted(wearable_readings, key=lambda x: x.get('timestamp', ''))
    
    # Extract time series
    timestamps = []
    bpm_series = []
    hrv_series = []
    spo2_series = []
    irregular_counts_daily = {}
    
    for reading in sorted_readings:
        ts = reading.get('timestamp', '')
        metrics = reading.get('metrics', {})
        
        timestamps.append(ts)
        bpm_series.append(metrics.get('heart_rate_bpm', 70))
        hrv_series.append(metrics.get('hrv_ms', 40))
        spo2_series.append(metrics.get('blood_oxygen_spo2', 97))
        
        # Count irregular rhythms per day
        day_key = ts[:10] if len(ts) >= 10 else ts
        if day_key not in irregular_counts_daily:
            irregular_counts_daily[day_key] = 0
        if metrics.get('irregular_rhythm', False):
            irregular_counts_daily[day_key] += 1
    
    # Calculate moving averages
    bpm_ma3 = calculate_moving_average(bpm_series, 3 * 24)   # 3-day window (hourly readings)
    bpm_ma7 = calculate_moving_average(bpm_series, 7 * 24)   # 7-day window
    hrv_ma3 = calculate_moving_average(hrv_series, 3 * 24)
    hrv_ma7 = calculate_moving_average(hrv_series, 7 * 24)
    spo2_ma7 = calculate_moving_average(spo2_series, 7 * 24)
    
    # Calculate trend slopes (per reading unit)
    bpm_slope_7d = calculate_trend_slope(bpm_series, 7 * 24)
    bpm_slope_14d = calculate_trend_slope(bpm_series, 14 * 24)
    hrv_slope_7d = calculate_trend_slope(hrv_series, 7 * 24)
    hrv_slope_14d = calculate_trend_slope(hrv_series, 14 * 24)
    spo2_slope_7d = calculate_trend_slope(spo2_series, 7 * 24)
    
    # Calculate percentage changes
    if len(bpm_ma7) > 7 * 24:
        bpm_pct_change = ((bpm_ma7[-1] - bpm_ma7[-7*24]) / bpm_ma7[-7*24]) * 100
    else:
        bpm_pct_change = 0
    
    if len(hrv_ma7) > 7 * 24:
        hrv_pct_change = ((hrv_ma7[-1] - hrv_ma7[-7*24]) / (hrv_ma7[-7*24] + 1e-8)) * 100
    else:
        hrv_pct_change = 0
    
    if len(spo2_ma7) > 7 * 24:
        spo2_pct_change = ((spo2_ma7[-1] - spo2_ma7[-7*24]) / (spo2_ma7[-7*24] + 1e-8)) * 100
    else:
        spo2_pct_change = 0
    
    # Irregular rhythm trend
    irregular_days = sorted(irregular_counts_daily.keys())
    irregular_values = [irregular_counts_daily[d] for d in irregular_days]
    irregular_slope = calculate_trend_slope(irregular_values, 7) if irregular_values else 0
    
    # Detect deterioration flags
    alerts = []
    deterioration_score = 0
    
    # BPM increasing (bad for arrhythmia)
    if bpm_pct_change > 8:
        alerts.append({
            'metric': 'Heart Rate',
            'message': f'Resting heart rate increased by {bpm_pct_change:.1f}% over 7 days',
            'severity': 'critical' if bpm_pct_change > 15 else 'warning',
            'value': round(bpm_series[-1], 1) if bpm_series else 0,
            'trend': 'increasing'
        })
        deterioration_score += 30 if bpm_pct_change > 15 else 15
    
    # HRV decreasing (bad - indicates autonomic dysfunction)
    if hrv_pct_change < -5:
        alerts.append({
            'metric': 'HRV',
            'message': f'Heart rate variability decreased by {abs(hrv_pct_change):.1f}% over 7 days',
            'severity': 'critical' if hrv_pct_change < -15 else 'warning',
            'value': round(hrv_series[-1], 1) if hrv_series else 0,
            'trend': 'decreasing'
        })
        deterioration_score += 30 if hrv_pct_change < -15 else 15
    
    # SpO2 decreasing
    if spo2_pct_change < -1.5:
        alerts.append({
            'metric': 'SpO2',
            'message': f'Blood oxygen saturation decreased by {abs(spo2_pct_change):.1f}% over 7 days',
            'severity': 'critical' if spo2_pct_change < -3 else 'warning',
            'value': round(spo2_series[-1], 1) if spo2_series else 0,
            'trend': 'decreasing'
        })
        deterioration_score += 25 if spo2_pct_change < -3 else 10
    
    # Irregular rhythm frequency increasing
    if irregular_slope > 0.3:
        alerts.append({
            'metric': 'Irregular Rhythm',
            'message': 'Frequency of irregular heartbeat events is increasing',
            'severity': 'critical' if irregular_slope > 1.0 else 'warning',
            'value': irregular_values[-1] if irregular_values else 0,
            'trend': 'increasing'
        })
        deterioration_score += 25 if irregular_slope > 1.0 else 10
    
    # Determine overall severity
    if deterioration_score >= 60:
        severity = 'critical'
    elif deterioration_score >= 30:
        severity = 'high'
    elif deterioration_score > 0:
        severity = 'moderate'
    else:
        severity = 'none'
    
    # Build response with downsampled data for charts
    downsample = max(1, len(bpm_series) // 200)
    
    return {
        'status': 'analyzed',
        'deterioration_detected': deterioration_score > 0,
        'deterioration_score': deterioration_score,
        'severity': severity,
        'alerts': alerts,
        'trends': {
            'bpm': {
                'current': round(bpm_series[-1], 1) if bpm_series else 0,
                'avg_7d': round(np.mean(bpm_series[-7*24:]), 1) if len(bpm_series) > 24 else 0,
                'pct_change_7d': round(bpm_pct_change, 1),
                'slope_7d': round(bpm_slope_7d, 4),
                'moving_avg': [round(v, 1) for v in bpm_ma7[::downsample]],
                'raw': [round(v, 1) for v in bpm_series[::downsample]],
            },
            'hrv': {
                'current': round(hrv_series[-1], 1) if hrv_series else 0,
                'avg_7d': round(np.mean(hrv_series[-7*24:]), 1) if len(hrv_series) > 24 else 0,
                'pct_change_7d': round(hrv_pct_change, 1),
                'slope_7d': round(hrv_slope_7d, 4),
                'moving_avg': [round(v, 1) for v in hrv_ma7[::downsample]],
                'raw': [round(v, 1) for v in hrv_series[::downsample]],
            },
            'spo2': {
                'current': round(spo2_series[-1], 1) if spo2_series else 0,
                'avg_7d': round(np.mean(spo2_series[-7*24:]), 1) if len(spo2_series) > 24 else 0,
                'pct_change_7d': round(spo2_pct_change, 1),
                'slope_7d': round(spo2_slope_7d, 4),
                'moving_avg': [round(v, 1) for v in spo2_ma7[::downsample]],
                'raw': [round(v, 1) for v in spo2_series[::downsample]],
            },
            'irregular_rhythm': {
                'daily_counts': {d: c for d, c in zip(irregular_days[-14:], irregular_values[-14:])},
                'slope': round(irregular_slope, 4),
            },
        },
        'timestamps': timestamps[::downsample],
        'data_points_analyzed': len(bpm_series),
    }


if __name__ == '__main__':
    from data_generator import generate_wearable_readings
    
    # Test with deteriorating patient
    print("Testing trend detection on deteriorating patient...")
    readings = generate_wearable_readings('P-TEST', 'high', days=30, deteriorate=True)
    result = detect_deterioration(readings)
    
    print(f"\nDeterioration detected: {result['deterioration_detected']}")
    print(f"Severity: {result['severity']}")
    print(f"Deterioration score: {result['deterioration_score']}")
    print(f"Data points analyzed: {result['data_points_analyzed']}")
    print(f"\nAlerts:")
    for alert in result['alerts']:
        print(f"  [{alert['severity'].upper()}] {alert['metric']}: {alert['message']}")
    
    print(f"\nBPM trend: {result['trends']['bpm']['pct_change_7d']}% over 7 days")
    print(f"HRV trend: {result['trends']['hrv']['pct_change_7d']}% over 7 days")
    print(f"SpO2 trend: {result['trends']['spo2']['pct_change_7d']}% over 7 days")
