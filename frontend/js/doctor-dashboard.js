/**
 * Doctor Dashboard Logic
 * Manages patient list, charts, risk scoring, timeline, and PPG-to-ECG visualization.
 */

let allPatients = [];
let selectedPatientId = null;
let charts = {};
let refreshInterval = null;

// ─── Initialization ───
document.addEventListener('DOMContentLoaded', async () => {
    const user = requireAuth('doctor');
    if (!user) return;

    // Set user info
    document.getElementById('user-name').textContent = user.name || user.email;
    document.getElementById('user-avatar').textContent = getInitials(user.name || user.email);

    // Load data
    await loadAlerts();
    await loadPatients();

    // Setup interactions
    setupSearch();
    setupFileUpload();
    setupSimulateButtons();
    setupPPGRefresh();
});

// ─── Load Alerts Summary ───
async function loadAlerts() {
    try {
        const data = await apiFetch('/api/alerts');
        const summary = data.summary;

        document.getElementById('stat-total').textContent = summary.total_patients;
        document.getElementById('stat-critical').textContent = summary.critical;
        document.getElementById('stat-warning').textContent = summary.warning;
        document.getElementById('stat-normal').textContent = summary.normal;

        // Show toast for new critical alerts
        if (summary.critical > 0) {
            const criticals = data.alerts.filter(a => a.alert_status === 'critical');
            if (criticals.length > 0 && !selectedPatientId) {
                showToast('🚨 Critical Alert',
                    `${criticals[0].name} has a risk score of ${criticals[0].risk_score.toFixed(0)}`,
                    'critical');
            }
        }
    } catch (e) {
        console.error('Failed to load alerts:', e);
    }
}

// ─── Load Patient List ───
async function loadPatients() {
    try {
        const data = await apiFetch('/api/patients');
        allPatients = data.patients || [];
        renderPatientList(allPatients);
        document.getElementById('patient-count').textContent = allPatients.length;
    } catch (e) {
        console.error('Failed to load patients:', e);
        document.getElementById('patient-list').innerHTML =
            '<div class="empty-state"><p>Unable to load patients. Is the backend running?</p></div>';
    }
}

function renderPatientList(patients) {
    const container = document.getElementById('patient-list');

    if (!patients.length) {
        container.innerHTML = '<div class="empty-state"><p>No patients found</p></div>';
        return;
    }

    container.innerHTML = patients.map(p => {
        const riskLevel = p.risk_level || 'low';
        const riskScore = (p.risk_score || 0).toFixed(0);
        const isActive = p.patient_id === selectedPatientId || p.id === selectedPatientId;
        const pid = p.patient_id || p.id;

        return `
            <div class="patient-card risk-${riskLevel} ${isActive ? 'active' : ''}" 
                 onclick="selectPatient('${pid}')" data-patient-id="${pid}">
                <div class="patient-avatar risk-${riskLevel}">${getInitials(p.name)}</div>
                <div class="patient-info">
                    <div class="patient-name">${p.name || 'Unknown'}</div>
                    <div class="patient-meta">
                        <span>${p.age || '--'}y</span>
                        <span>${pid}</span>
                    </div>
                </div>
                <span class="risk-badge ${riskLevel}">${riskScore}</span>
            </div>
        `;
    }).join('');
}

// ─── Search ───
function setupSearch() {
    document.getElementById('patient-search').addEventListener('input', (e) => {
        const query = e.target.value.toLowerCase();
        const filtered = allPatients.filter(p =>
            (p.name || '').toLowerCase().includes(query) ||
            (p.patient_id || p.id || '').toLowerCase().includes(query)
        );
        renderPatientList(filtered);
    });
}

// ─── Select Patient ───
async function selectPatient(patientId) {
    selectedPatientId = patientId;

    // Highlight in sidebar
    document.querySelectorAll('.patient-card').forEach(card => {
        card.classList.toggle('active', card.dataset.patientId === patientId);
    });

    // Show detail view
    document.getElementById('empty-state').style.display = 'none';
    document.getElementById('patient-detail').style.display = 'block';

    await loadPatientDetail(patientId);
}

async function loadPatientDetail(patientId, silent = false) {
    try {
        // Load patient data, risk, trends, and wearable concurrently
        const [patient, risk, trends, wearable, ppgEcg] = await Promise.all([
            apiFetch(`/api/patients/${patientId}`),
            apiFetch(`/api/patients/${patientId}/risk`),
            apiFetch(`/api/patients/${patientId}/trends`).catch(() => null),
            apiFetch(`/api/patients/${patientId}/wearable?limit=200`).catch(() => ({ readings: [] })),
            apiFetch('/api/ppg-to-ecg/demo').catch(() => null),
        ]);

        // Update hero
        const heroAvatar = document.getElementById('detail-avatar');
        heroAvatar.textContent = getInitials(patient.name);
        heroAvatar.className = `patient-hero-avatar risk-${risk.risk_level}`;
        heroAvatar.style.background = getRiskBgColor(risk.risk_level);
        heroAvatar.style.color = getRiskColor(risk.risk_level);
        document.getElementById('detail-name').textContent = patient.name;
        document.getElementById('detail-age').textContent = `Age: ${patient.age}`;
        document.getElementById('detail-sex').textContent = `Sex: ${patient.sex}`;
        document.getElementById('detail-id').textContent = `ID: ${patientId}`;
        document.getElementById('btn-full-detail').href = `patient-detail.html?id=${patientId}`;

        // Update risk gauge
        updateRiskGauge(risk.risk_score, risk.risk_level);
        updateRiskFactors(risk.top_contributing_factors);

        // Update summary alerts
        renderSummaryAlerts(risk, trends);

        // Render timeline
        document.getElementById('timeline-container').innerHTML = renderTimeline(patient.timeline || []);

        // Render charts
        renderWearableCharts(wearable.readings || []);

        // Render trends
        renderTrends(trends);

        // Render PPG/ECG
        if (ppgEcg) {
            renderPPGECG(ppgEcg);
        }

    } catch (e) {
        console.error('Failed to load patient detail:', e);
        if (!silent) {
            showToast('Error', 'Failed to load patient data', 'warning');
        }
    }
}

// ─── Risk Gauge ───
function updateRiskGauge(score, level) {
    const canvas = document.getElementById('risk-gauge-canvas');
    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const centerX = canvas.width / 2;
    const centerY = canvas.height - 5;
    const radius = 65;

    // Background arc
    ctx.beginPath();
    ctx.arc(centerX, centerY, radius, Math.PI, 0, false);
    ctx.lineWidth = 12;
    ctx.strokeStyle = 'rgba(148, 163, 184, 0.1)';
    ctx.stroke();

    // Colored arc
    const angle = Math.PI + (score / 100) * Math.PI;
    const gradient = ctx.createLinearGradient(0, 0, canvas.width, 0);
    gradient.addColorStop(0, '#22c55e');
    gradient.addColorStop(0.35, '#eab308');
    gradient.addColorStop(0.65, '#f97316');
    gradient.addColorStop(1, '#ef4444');

    ctx.beginPath();
    ctx.arc(centerX, centerY, radius, Math.PI, angle, false);
    ctx.lineWidth = 12;
    ctx.lineCap = 'round';
    ctx.strokeStyle = gradient;
    ctx.stroke();

    // Score display
    const scoreEl = document.getElementById('risk-score-value');
    scoreEl.textContent = score.toFixed(0);
    scoreEl.style.color = getRiskColor(level);

    const labelEl = document.getElementById('risk-level-label');
    labelEl.textContent = `${level.toUpperCase()} RISK`;
    labelEl.style.color = getRiskColor(level);
}

function updateRiskFactors(factors) {
    const container = document.getElementById('risk-factors');
    if (!factors || !factors.length) {
        container.innerHTML = '';
        return;
    }
    container.innerHTML = '<h4 style="margin-bottom:8px; font-size:0.7rem;">Top Risk Factors</h4>' +
        factors.slice(0, 4).map(f => `
            <div style="display:flex; justify-content:space-between; margin-bottom:4px; font-size:0.75rem;">
                <span style="color:var(--text-secondary)">${f.factor.replace(/_/g, ' ')}</span>
                <span style="color:var(--text-accent); font-family:var(--font-mono)">${(f.importance * 100).toFixed(0)}%</span>
            </div>
        `).join('');
}

// ─── Summary Alerts ───
function renderSummaryAlerts(risk, trends) {
    const container = document.getElementById('summary-alerts');
    let html = '';

    if (risk.risk_score >= 80) {
        html += `<div class="summary-alert critical">
            <span class="alert-icon">🚨</span>
            <span>CRITICAL: Risk score ${risk.risk_score.toFixed(0)}/100 — Immediate attention required</span>
        </div>`;
    }

    if (trends && trends.deterioration_detected) {
        trends.alerts.forEach(alert => {
            const cls = alert.severity === 'critical' ? 'critical' : 'warning';
            html += `<div class="summary-alert ${cls}">
                <span class="alert-icon">${cls === 'critical' ? '🔴' : '⚠️'}</span>
                <span>${alert.message}</span>
            </div>`;
        });
    }

    container.innerHTML = html;
}

// ─── Wearable Charts ───
function renderWearableCharts(readings) {
    if (!readings.length) return;

    const labels = readings.map((r, i) => {
        if (i % Math.ceil(readings.length / 20) === 0) {
            return formatTime(r.timestamp) || `#${i}`;
        }
        return '';
    });

    const bpmData = readings.map(r => r.metrics?.heart_rate_bpm || 0);
    const hrvData = readings.map(r => r.metrics?.hrv_ms || 0);
    const spo2Data = readings.map(r => r.metrics?.blood_oxygen_spo2 || 0);

    // Irregular rhythm daily count
    const irregularByDay = {};
    readings.forEach(r => {
        const day = (r.timestamp || '').slice(0, 10);
        if (!irregularByDay[day]) irregularByDay[day] = 0;
        if (r.metrics?.irregular_rhythm) irregularByDay[day]++;
    });
    const irregDays = Object.keys(irregularByDay).slice(-14);
    const irregCounts = irregDays.map(d => irregularByDay[d]);

    const defaults = getChartDefaults();

    // BPM Chart
    destroyChart('chart-bpm');
    charts['chart-bpm'] = new Chart(document.getElementById('chart-bpm'), {
        type: 'line',
        data: {
            labels,
            datasets: [{
                label: 'Heart Rate (BPM)',
                data: bpmData,
                borderColor: '#ef4444',
                backgroundColor: 'rgba(239, 68, 68, 0.1)',
                borderWidth: 1.5,
                fill: true,
                tension: 0.4,
                pointRadius: 0,
            }]
        },
        options: { ...defaults, plugins: { ...defaults.plugins, legend: { display: false } } }
    });

    // HRV Chart
    destroyChart('chart-hrv');
    charts['chart-hrv'] = new Chart(document.getElementById('chart-hrv'), {
        type: 'line',
        data: {
            labels,
            datasets: [{
                label: 'HRV (ms)',
                data: hrvData,
                borderColor: '#8b5cf6',
                backgroundColor: 'rgba(139, 92, 246, 0.1)',
                borderWidth: 1.5,
                fill: true,
                tension: 0.4,
                pointRadius: 0,
            }]
        },
        options: { ...defaults, plugins: { ...defaults.plugins, legend: { display: false } } }
    });

    // SpO2 Chart
    destroyChart('chart-spo2');
    charts['chart-spo2'] = new Chart(document.getElementById('chart-spo2'), {
        type: 'line',
        data: {
            labels,
            datasets: [{
                label: 'SpO2 (%)',
                data: spo2Data,
                borderColor: '#06b6d4',
                backgroundColor: 'rgba(6, 182, 212, 0.1)',
                borderWidth: 1.5,
                fill: true,
                tension: 0.4,
                pointRadius: 0,
            }]
        },
        options: { ...defaults, plugins: { ...defaults.plugins, legend: { display: false } } }
    });

    // Irregular Rhythm Bar Chart
    destroyChart('chart-irregular');
    charts['chart-irregular'] = new Chart(document.getElementById('chart-irregular'), {
        type: 'bar',
        data: {
            labels: irregDays.map(d => d.slice(5)),
            datasets: [{
                label: 'Irregular Events',
                data: irregCounts,
                backgroundColor: irregCounts.map(c => c > 5 ? 'rgba(239, 68, 68, 0.7)' :
                    c > 2 ? 'rgba(234, 179, 8, 0.7)' : 'rgba(34, 197, 94, 0.5)'),
                borderRadius: 4,
            }]
        },
        options: { ...defaults, plugins: { ...defaults.plugins, legend: { display: false } } }
    });
}

// ─── PPG / ECG Charts ───
function renderPPGECG(data) {
    const ppgSignal = data.ppg_input || [];
    const ecgSignal = data.synthetic_ecg || [];
    const labels = ppgSignal.map((_, i) => i);

    const defaults = getChartDefaults();
    const noLegend = { ...defaults, plugins: { ...defaults.plugins, legend: { display: false } } };

    // Remove axis labels for signal display
    const signalOpts = {
        ...noLegend,
        scales: {
            x: { display: false },
            y: { display: false }
        }
    };

    // PPG Chart
    destroyChart('chart-ppg');
    charts['chart-ppg'] = new Chart(document.getElementById('chart-ppg'), {
        type: 'line',
        data: {
            labels,
            datasets: [{
                data: ppgSignal,
                borderColor: '#f97316',
                borderWidth: 1.2,
                pointRadius: 0,
                tension: 0.2,
                fill: false,
            }]
        },
        options: signalOpts
    });

    // ECG Chart
    destroyChart('chart-ecg');
    charts['chart-ecg'] = new Chart(document.getElementById('chart-ecg'), {
        type: 'line',
        data: {
            labels,
            datasets: [{
                data: ecgSignal,
                borderColor: '#10b981',
                borderWidth: 1.5,
                pointRadius: 0,
                tension: 0.1,
                fill: false,
            }]
        },
        options: signalOpts
    });
}

async function setupPPGRefresh() {
    document.getElementById('btn-refresh-ppg').addEventListener('click', async () => {
        try {
            const data = await apiFetch('/api/ppg-to-ecg/demo');
            renderPPGECG(data);
            showToast('Signal Updated', 'New PPG→ECG synthesis generated', 'success');
        } catch (e) {
            showToast('Error', 'Failed to generate signal', 'warning');
        }
    });
}

// ─── Trend Alerts ───
function renderTrends(trends) {
    const container = document.getElementById('trend-alerts');

    if (!trends || !trends.deterioration_detected) {
        container.innerHTML = `
            <div style="padding:12px; text-align:center;">
                <span style="font-size:1.5rem;">✅</span>
                <p style="font-size:0.8rem; color:var(--accent-green); margin-top:8px;">No deterioration detected</p>
            </div>`;
        return;
    }

    let html = `<div style="text-align:center; margin-bottom:12px;">
        <span style="font-size:0.7rem; font-weight:600; color:${getRiskColor(trends.severity)}; 
              text-transform:uppercase; letter-spacing:0.08em;">
            ${trends.severity} DETERIORATION
        </span>
    </div>`;

    trends.alerts.forEach(alert => {
        const color = alert.severity === 'critical' ? 'var(--risk-critical)' : 'var(--risk-medium)';
        const icon = alert.trend === 'increasing' ? '📈' : '📉';
        html += `
            <div style="padding:10px; margin-bottom:8px; background:${alert.severity === 'critical' ? 'rgba(239,68,68,0.08)' : 'rgba(234,179,8,0.08)'}; 
                 border:1px solid ${alert.severity === 'critical' ? 'rgba(239,68,68,0.2)' : 'rgba(234,179,8,0.2)'}; 
                 border-radius:var(--radius-sm);">
                <div style="font-size:0.75rem; font-weight:600; color:${color}; margin-bottom:2px;">
                    ${icon} ${alert.metric}
                </div>
                <div style="font-size:0.72rem; color:var(--text-secondary);">${alert.message}</div>
            </div>`;
    });

    container.innerHTML = html;
}

// ─── File Upload ───
function setupFileUpload() {
    const zone = document.getElementById('upload-zone');
    const input = document.getElementById('file-input');

    zone.addEventListener('click', () => input.click());
    zone.addEventListener('dragover', (e) => { e.preventDefault(); zone.classList.add('dragover'); });
    zone.addEventListener('dragleave', () => zone.classList.remove('dragover'));
    zone.addEventListener('drop', (e) => {
        e.preventDefault();
        zone.classList.remove('dragover');
        if (e.dataTransfer.files.length) handleFileUpload(e.dataTransfer.files[0]);
    });
    input.addEventListener('change', (e) => {
        if (e.target.files.length) handleFileUpload(e.target.files[0]);
    });
}

async function handleFileUpload(file) {
    if (!selectedPatientId) {
        showToast('Error', 'Select a patient first', 'warning');
        return;
    }

    const formData = new FormData();
    formData.append('file', file);
    formData.append('report_type', document.getElementById('upload-type').value);
    formData.append('title', `${file.name} uploaded`);

    try {
        const response = await fetch(`${API_BASE}/api/patients/${selectedPatientId}/upload`, {
            method: 'POST',
            body: formData
        });
        const result = await response.json();
        showToast('Upload Complete', `${file.name} added to patient timeline`, 'success');
        // Refresh timeline
        await loadPatientDetail(selectedPatientId, true);
    } catch (e) {
        showToast('Upload Failed', e.message, 'warning');
    }
}

// ─── Simulation Buttons ───
function setupSimulateButtons() {
    // Simulate All (EMR + Wearable + Lab)
    document.getElementById('btn-simulate-all').addEventListener('click', async () => {
        const pid = selectedPatientId || 'P-018';
        const btn = document.getElementById('btn-simulate-all');
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner"></span> Simulating...';

        try {
            await apiFetch(`/api/simulate/all?patient_id=${pid}&deteriorate=true`, { method: 'POST' });
            showToast('🔬 All Sources Simulated', `EMR + Wearable + Lab data injected for ${pid}`, 'info');

            // Reload data
            await loadAlerts();
            await loadPatients();
            if (selectedPatientId) {
                await loadPatientDetail(selectedPatientId);
            }
        } catch (e) {
            showToast('Error', 'Simulation failed', 'warning');
        }

        btn.disabled = false;
        btn.innerHTML = '🔬 Simulate All';
    });

    // Simulate Wearable Only
    document.getElementById('btn-simulate-wearable').addEventListener('click', async () => {
        const pid = selectedPatientId || 'P-018';
        const btn = document.getElementById('btn-simulate-wearable');
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner"></span> Simulating...';

        try {
            await apiFetch(`/api/simulate?patient_id=${pid}&count=15&deteriorate=true`, { method: 'POST' });
            showToast('⌚ Wearable Simulated', `15 wearable readings injected for ${pid}`, 'info');

            // Reload data
            await loadAlerts();
            await loadPatients();
            if (selectedPatientId) {
                await loadPatientDetail(selectedPatientId);
            }
        } catch (e) {
            showToast('Error', 'Simulation failed', 'warning');
        }

        btn.disabled = false;
        btn.innerHTML = '⌚ Simulate Wearable';
    });
}

// ─── Chart Helpers ───
function destroyChart(id) {
    if (charts[id]) {
        charts[id].destroy();
        delete charts[id];
    }
}
