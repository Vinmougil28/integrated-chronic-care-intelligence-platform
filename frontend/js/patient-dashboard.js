/**
 * Patient Dashboard Logic
 * Shows the logged-in patient's own health data, timeline, and metrics.
 */

let charts = {};
let patientId = null;

document.addEventListener('DOMContentLoaded', async () => {
    const user = requireAuth('patient');
    if (!user) return;

    document.getElementById('user-name').textContent = user.name || user.email;
    document.getElementById('user-avatar').textContent = getInitials(user.name || user.email);

    // Determine patient ID
    patientId = user.patient_id || 'P-001';

    await loadPatientData();
    setupInteractions();
});

async function loadPatientData() {
    try {
        const [patient, risk, trends, wearable] = await Promise.all([
            apiFetch(`/api/patients/${patientId}`),
            apiFetch(`/api/patients/${patientId}/risk`),
            apiFetch(`/api/patients/${patientId}/trends`).catch(() => null),
            apiFetch(`/api/patients/${patientId}/wearable?limit=200`).catch(() => ({ readings: [] })),
        ]);

        // Hero
        document.getElementById('hero-avatar').textContent = getInitials(patient.name);
        document.getElementById('hero-avatar').style.background = getRiskBgColor(risk.risk_level);
        document.getElementById('hero-avatar').style.color = getRiskColor(risk.risk_level);
        document.getElementById('hero-name').textContent = patient.name;
        document.getElementById('hero-age').textContent = `Age: ${patient.age}`;
        document.getElementById('hero-sex').textContent = `Sex: ${patient.sex}`;
        document.getElementById('hero-id').textContent = `ID: ${patientId}`;

        // Risk Score
        const scoreEl = document.getElementById('risk-score');
        scoreEl.textContent = risk.risk_score.toFixed(0);
        scoreEl.style.color = getRiskColor(risk.risk_level);
        document.getElementById('risk-level').textContent = `${risk.risk_level.toUpperCase()} RISK`;
        document.getElementById('risk-level').style.color = getRiskColor(risk.risk_level);

        // Summary Alerts
        renderAlerts(risk, trends);

        // Latest stats
        const readings = wearable.readings || [];
        if (readings.length > 0) {
            const latest = readings[readings.length - 1].metrics || {};
            document.getElementById('stat-bpm').textContent = (latest.heart_rate_bpm || '--').toString();
            document.getElementById('stat-hrv').textContent = (latest.hrv_ms || '--') + 'ms';
            document.getElementById('stat-spo2').textContent = (latest.blood_oxygen_spo2 || '--') + '%';

            const irregCount = readings.slice(-24).filter(r => r.metrics?.irregular_rhythm).length;
            document.getElementById('stat-irregular').textContent = irregCount;
        }

        // Trend indicators
        if (trends && trends.trends) {
            const bpmTrend = trends.trends.bpm?.pct_change_7d || 0;
            const hrvTrend = trends.trends.hrv?.pct_change_7d || 0;
            const spo2Trend = trends.trends.spo2?.pct_change_7d || 0;

            document.getElementById('stat-bpm-trend').className = `stat-change ${bpmTrend > 0 ? 'up' : 'down'}`;
            document.getElementById('stat-bpm-trend').textContent = `${bpmTrend > 0 ? '↑' : '↓'} ${Math.abs(bpmTrend).toFixed(1)}% (7d)`;

            document.getElementById('stat-hrv-trend').className = `stat-change ${hrvTrend < 0 ? 'up' : 'down'}`;
            document.getElementById('stat-hrv-trend').textContent = `${hrvTrend > 0 ? '↑' : '↓'} ${Math.abs(hrvTrend).toFixed(1)}% (7d)`;

            document.getElementById('stat-spo2-trend').className = `stat-change ${spo2Trend < 0 ? 'up' : 'down'}`;
            document.getElementById('stat-spo2-trend').textContent = `${spo2Trend > 0 ? '↑' : '↓'} ${Math.abs(spo2Trend).toFixed(1)}% (7d)`;
        }

        // Charts
        renderCharts(readings);

        // Timeline
        document.getElementById('timeline-container').innerHTML = renderTimeline(patient.timeline || []);

        // Lab Reports
        renderLabReports(patient.lab_reports || []);

        // Recommendations
        renderRecommendations(risk, trends);

    } catch (e) {
        console.error('Failed to load patient data:', e);
        showToast('Error', 'Unable to load health data. Is the backend running?', 'warning');
    }
}

function renderAlerts(risk, trends) {
    const container = document.getElementById('summary-alerts');
    let html = '';

    if (risk.risk_score >= 60) {
        html += `<div class="summary-alert ${risk.risk_score >= 80 ? 'critical' : 'warning'}">
            <span class="alert-icon">${risk.risk_score >= 80 ? '🚨' : '⚠️'}</span>
            <span>Your risk score is elevated at ${risk.risk_score.toFixed(0)}/100. Please consult your physician.</span>
        </div>`;
    }

    if (trends && trends.deterioration_detected) {
        trends.alerts.forEach(a => {
            html += `<div class="summary-alert ${a.severity === 'critical' ? 'critical' : 'warning'}">
                <span class="alert-icon">${a.severity === 'critical' ? '🔴' : '⚠️'}</span>
                <span>${a.message}</span>
            </div>`;
        });
    }

    container.innerHTML = html;
}

function renderCharts(readings) {
    if (!readings.length) return;

    const labels = readings.map((r, i) => {
        if (i % Math.ceil(readings.length / 15) === 0) return formatTime(r.timestamp);
        return '';
    });

    const bpmData = readings.map(r => r.metrics?.heart_rate_bpm || 0);
    const hrvData = readings.map(r => r.metrics?.hrv_ms || 0);

    const defaults = getChartDefaults();
    const noLegend = { ...defaults, plugins: { ...defaults.plugins, legend: { display: false } } };

    destroyChart('chart-bpm');
    charts['chart-bpm'] = new Chart(document.getElementById('chart-bpm'), {
        type: 'line',
        data: {
            labels,
            datasets: [{
                label: 'BPM',
                data: bpmData,
                borderColor: '#ef4444',
                backgroundColor: 'rgba(239, 68, 68, 0.08)',
                borderWidth: 1.5,
                fill: true,
                tension: 0.4,
                pointRadius: 0,
            }]
        },
        options: noLegend
    });

    destroyChart('chart-hrv');
    charts['chart-hrv'] = new Chart(document.getElementById('chart-hrv'), {
        type: 'line',
        data: {
            labels,
            datasets: [{
                label: 'HRV (ms)',
                data: hrvData,
                borderColor: '#8b5cf6',
                backgroundColor: 'rgba(139, 92, 246, 0.08)',
                borderWidth: 1.5,
                fill: true,
                tension: 0.4,
                pointRadius: 0,
            }]
        },
        options: noLegend
    });
}

function renderLabReports(labs) {
    const container = document.getElementById('lab-reports');
    if (!labs.length) {
        container.innerHTML = '<div class="empty-state" style="padding:20px;"><p>No lab reports available</p></div>';
        return;
    }

    container.innerHTML = labs.map(lab => {
        const results = lab.results || {};
        const flags = lab.flags || [];

        return `
            <div style="padding:14px; border:1px solid var(--border-default); border-radius:var(--radius-sm); margin-bottom:10px; background:var(--bg-input);">
                <div class="flex-between" style="margin-bottom:8px;">
                    <span style="font-size:0.85rem; font-weight:600;">🧪 ${lab.report_type || 'Blood Panel'}</span>
                    <span style="font-size:0.72rem; color:var(--text-muted);">${formatDate(lab.report_date)}</span>
                </div>
                <div style="display:grid; grid-template-columns:1fr 1fr; gap:6px; font-size:0.78rem;">
                    ${results.potassium_mEqL ? `<div><span style="color:var(--text-muted)">Potassium:</span> <span style="color:${results.potassium_mEqL < 3.5 ? 'var(--alert-red)' : 'var(--text-primary)'}">${results.potassium_mEqL} mEq/L</span></div>` : ''}
                    ${results.magnesium_mgdL ? `<div><span style="color:var(--text-muted)">Magnesium:</span> <span style="color:${results.magnesium_mgdL < 1.7 ? 'var(--alert-red)' : 'var(--text-primary)'}">${results.magnesium_mgdL} mg/dL</span></div>` : ''}
                    ${results.tsh_mIUL ? `<div><span style="color:var(--text-muted)">TSH:</span> <span>${results.tsh_mIUL} mIU/L</span></div>` : ''}
                    ${results.total_cholesterol_mgdL ? `<div><span style="color:var(--text-muted)">Cholesterol:</span> <span style="color:${results.total_cholesterol_mgdL > 240 ? 'var(--alert-yellow)' : 'var(--text-primary)'}">${results.total_cholesterol_mgdL} mg/dL</span></div>` : ''}
                </div>
                ${flags.length ? `<div style="margin-top:8px; display:flex; gap:6px; flex-wrap:wrap;">
                    ${flags.map(f => `<span class="risk-badge ${f.severity === 'critical' ? 'critical' : 'medium'}">${f.parameter} ${f.status}</span>`).join('')}
                </div>` : ''}
            </div>
        `;
    }).join('');
}

function renderRecommendations(risk, trends) {
    const container = document.getElementById('recommendations');
    const recs = [];

    if (risk.risk_score >= 60) {
        recs.push({ icon: '🏥', text: 'Schedule an appointment with your cardiologist within the next 48 hours.' });
    }
    if (trends && trends.trends?.bpm?.pct_change_7d > 5) {
        recs.push({ icon: '❤️', text: 'Your resting heart rate is elevated. Avoid caffeine and ensure adequate rest.' });
    }
    if (trends && trends.trends?.hrv?.pct_change_7d < -5) {
        recs.push({ icon: '🧘', text: 'Your HRV is declining. Consider breathing exercises and stress reduction.' });
    }
    if (trends && trends.trends?.spo2?.pct_change_7d < -1) {
        recs.push({ icon: '🫁', text: 'Blood oxygen is trending down. Monitor closely and report shortness of breath.' });
    }
    recs.push({ icon: '💊', text: 'Continue taking prescribed medications as directed by your physician.' });
    recs.push({ icon: '🏃', text: 'Maintain light physical activity — 30 min walking daily unless restricted.' });

    container.innerHTML = recs.map(r =>
        `<div style="display:flex; gap:10px; padding:10px 0; border-bottom:1px solid var(--border-default); font-size:0.8rem;">
            <span style="font-size:1.2rem;">${r.icon}</span>
            <span style="color:var(--text-secondary)">${r.text}</span>
        </div>`
    ).join('');
}

function destroyChart(id) {
    if (charts[id]) {
        charts[id].destroy();
        delete charts[id];
    }
}

function setupInteractions() {
    // Simulate All button
    document.getElementById('btn-simulate-all').addEventListener('click', async () => {
        const btn = document.getElementById('btn-simulate-all');
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner"></span> Simulating...';
        try {
            await apiFetch(`/api/simulate/all?patient_id=${patientId}&deteriorate=true`, { method: 'POST' });
            showToast('🔬 All Sources Simulated', `EMR + Wearable + Lab data injected for ${patientId}`, 'info');
            await loadPatientData();
        } catch (e) {
            showToast('Error', 'Simulation failed', 'warning');
        }
        btn.disabled = false;
        btn.innerHTML = '🔬 Simulate All';
    });

    // Simulate Wearable button
    document.getElementById('btn-simulate-wearable').addEventListener('click', async () => {
        const btn = document.getElementById('btn-simulate-wearable');
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner"></span> Simulating...';
        try {
            await apiFetch(`/api/simulate?patient_id=${patientId}&count=15&deteriorate=true`, { method: 'POST' });
            showToast('⌚ Wearable Simulated', `15 wearable readings injected for ${patientId}`, 'info');
            await loadPatientData();
        } catch (e) {
            showToast('Error', 'Simulation failed', 'warning');
        }
        btn.disabled = false;
        btn.innerHTML = '⌚ Simulate Wearable';
    });

    // File upload
    const zone = document.getElementById('upload-zone');
    const input = document.getElementById('file-input');
    zone.addEventListener('click', () => input.click());
    zone.addEventListener('dragover', (e) => { e.preventDefault(); zone.classList.add('dragover'); });
    zone.addEventListener('dragleave', () => zone.classList.remove('dragover'));
    zone.addEventListener('drop', (e) => { e.preventDefault(); zone.classList.remove('dragover'); if (e.dataTransfer.files.length) handleUpload(e.dataTransfer.files[0]); });
    input.addEventListener('change', (e) => { if (e.target.files.length) handleUpload(e.target.files[0]); });
}

async function handleUpload(file) {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('report_type', document.getElementById('upload-type').value);
    formData.append('title', `${file.name} uploaded`);
    try {
        await fetch(`${API_BASE}/api/patients/${patientId}/upload`, { method: 'POST', body: formData });
        showToast('Upload Complete', `${file.name} added to timeline`, 'success');
        await loadPatientData();
    } catch (e) {
        showToast('Upload Failed', e.message, 'warning');
    }
}
