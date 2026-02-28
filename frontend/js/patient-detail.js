/**
 * Patient Detail View Logic (Doctor's deep-dive)
 * Full analysis: PPG-to-ECG, charts, trends, risk factors, timeline, uploads.
 */

let charts = {};
let patientId = null;

document.addEventListener('DOMContentLoaded', async () => {
    const user = requireAuth('doctor');
    if (!user) return;

    // Get patient ID from URL
    const params = new URLSearchParams(window.location.search);
    patientId = params.get('id');

    if (!patientId) {
        showToast('Error', 'No patient ID specified', 'warning');
        return;
    }

    await loadFullDetail();
    setupInteractions();
});

async function loadFullDetail(silent = false) {
    try {
        const [patient, risk, trends, wearable, ppgEcg] = await Promise.all([
            apiFetch(`/api/patients/${patientId}`),
            apiFetch(`/api/patients/${patientId}/risk`),
            apiFetch(`/api/patients/${patientId}/trends`).catch(() => null),
            apiFetch(`/api/patients/${patientId}/wearable?limit=200`).catch(() => ({ readings: [] })),
            apiFetch('/api/ppg-to-ecg/demo').catch(() => null),
        ]);

        // Hero
        document.getElementById('hero-avatar').textContent = getInitials(patient.name);
        document.getElementById('hero-avatar').style.background = getRiskBgColor(risk.risk_level);
        document.getElementById('hero-avatar').style.color = getRiskColor(risk.risk_level);
        document.getElementById('hero-name').textContent = patient.name;
        document.getElementById('hero-age').textContent = `Age: ${patient.age}`;
        document.getElementById('hero-sex').textContent = `Sex: ${patient.sex}`;
        document.getElementById('hero-id').textContent = `ID: ${patientId}`;
        document.getElementById('hero-conditions').textContent = (patient.medical_history || []).join(', ');

        // Risk
        const scoreEl = document.getElementById('risk-score');
        scoreEl.textContent = risk.risk_score.toFixed(0);
        scoreEl.style.color = getRiskColor(risk.risk_level);
        document.getElementById('risk-level').textContent = `${risk.risk_level.toUpperCase()} RISK`;
        document.getElementById('risk-level').style.color = getRiskColor(risk.risk_level);

        // Alerts
        renderAlerts(risk, trends);

        // Stats
        const readings = wearable.readings || [];
        if (readings.length > 0) {
            const latest = readings[readings.length - 1].metrics || {};
            document.getElementById('stat-bpm').textContent = latest.heart_rate_bpm || '--';
            document.getElementById('stat-hrv').textContent = (latest.hrv_ms || '--') + 'ms';
            document.getElementById('stat-spo2').textContent = (latest.blood_oxygen_spo2 || '--') + '%';
            document.getElementById('stat-irregular').textContent = readings.slice(-24).filter(r => r.metrics?.irregular_rhythm).length;
        }
        document.getElementById('stat-afib').textContent = patient.afib_history ? 'YES' : 'No';
        document.getElementById('stat-afib').style.color = patient.afib_history ? 'var(--alert-red)' : 'var(--accent-green)';

        // Trend stats
        if (trends && trends.trends) {
            const bpmT = trends.trends.bpm?.pct_change_7d || 0;
            const hrvT = trends.trends.hrv?.pct_change_7d || 0;
            const spo2T = trends.trends.spo2?.pct_change_7d || 0;

            setTrend('stat-bpm-trend', bpmT, true);
            setTrend('stat-hrv-trend', hrvT, false);
            setTrend('stat-spo2-trend', spo2T, false);
        }

        // PPG/ECG
        if (ppgEcg) renderPPGECG(ppgEcg);

        // Charts
        renderCharts(readings);

        // Risk factors chart
        if (risk.top_contributing_factors) renderRiskFactorsChart(risk.top_contributing_factors);

        // Trends
        renderTrendAnalysis(trends);

        // Timeline
        document.getElementById('timeline-container').innerHTML = renderTimeline(patient.timeline || []);

        // Lab reports
        renderLabReports(patient.lab_reports || []);

        // Medications
        renderMedications(patient.medications || []);
        renderMedicalHistory(patient.medical_history || []);

    } catch (e) {
        console.error('Load failed:', e);
        if (!silent) showToast('Error', 'Failed to load patient data', 'warning');
    }
}

function setTrend(id, pct, invertColor) {
    const el = document.getElementById(id);
    if (!el) return;
    const isUp = pct > 0;
    const bad = invertColor ? isUp : !isUp;
    el.className = `stat-change ${bad ? 'up' : 'down'}`;
    el.textContent = `${isUp ? '↑' : '↓'} ${Math.abs(pct).toFixed(1)}% (7d)`;
}

function renderAlerts(risk, trends) {
    const container = document.getElementById('summary-alerts');
    let html = '';
    if (risk.risk_score >= 70) {
        html += `<div class="summary-alert critical"><span class="alert-icon">🚨</span>
            <span>CRITICAL: Risk score ${risk.risk_score.toFixed(0)}/100 — Sustained arrhythmia risk detected</span></div>`;
    } else if (risk.risk_score >= 40) {
        html += `<div class="summary-alert warning"><span class="alert-icon">⚠️</span>
            <span>ELEVATED: Risk score ${risk.risk_score.toFixed(0)}/100 — Close monitoring required</span></div>`;
    }
    if (trends && trends.alerts) {
        trends.alerts.forEach(a => {
            html += `<div class="summary-alert ${a.severity === 'critical' ? 'critical' : 'warning'}">
                <span class="alert-icon">${a.severity === 'critical' ? '🔴' : '⚠️'}</span>
                <span>${a.message}</span></div>`;
        });
    }
    container.innerHTML = html;
}

function renderPPGECG(data) {
    const ppg = data.ppg_input || [];
    const ecg = data.synthetic_ecg || [];
    const labels = ppg.map((_, i) => i);

    const opts = {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: { enabled: false } },
        scales: { x: { display: false }, y: { display: false } },
        animation: { duration: 800 }
    };

    destroyChart('chart-ppg');
    charts['chart-ppg'] = new Chart(document.getElementById('chart-ppg'), {
        type: 'line',
        data: { labels, datasets: [{ data: ppg, borderColor: '#f97316', borderWidth: 1.2, pointRadius: 0, tension: 0.2 }] },
        options: opts
    });

    destroyChart('chart-ecg');
    charts['chart-ecg'] = new Chart(document.getElementById('chart-ecg'), {
        type: 'line',
        data: { labels, datasets: [{ data: ecg, borderColor: '#10b981', borderWidth: 1.5, pointRadius: 0, tension: 0.1 }] },
        options: opts
    });
}

function renderCharts(readings) {
    if (!readings.length) return;
    const labels = readings.map((r, i) => i % Math.ceil(readings.length / 15) === 0 ? formatTime(r.timestamp) : '');
    const defaults = getChartDefaults();
    const noLegend = { ...defaults, plugins: { ...defaults.plugins, legend: { display: false } } };

    const bpmData = readings.map(r => r.metrics?.heart_rate_bpm || 0);
    const hrvData = readings.map(r => r.metrics?.hrv_ms || 0);
    const spo2Data = readings.map(r => r.metrics?.blood_oxygen_spo2 || 0);

    destroyChart('chart-bpm');
    charts['chart-bpm'] = new Chart(document.getElementById('chart-bpm'), {
        type: 'line', data: { labels, datasets: [{ label: 'BPM', data: bpmData, borderColor: '#ef4444', backgroundColor: 'rgba(239,68,68,0.08)', borderWidth: 1.5, fill: true, tension: 0.4, pointRadius: 0 }] }, options: noLegend
    });

    destroyChart('chart-hrv');
    charts['chart-hrv'] = new Chart(document.getElementById('chart-hrv'), {
        type: 'line', data: { labels, datasets: [{ label: 'HRV', data: hrvData, borderColor: '#8b5cf6', backgroundColor: 'rgba(139,92,246,0.08)', borderWidth: 1.5, fill: true, tension: 0.4, pointRadius: 0 }] }, options: noLegend
    });

    destroyChart('chart-spo2');
    charts['chart-spo2'] = new Chart(document.getElementById('chart-spo2'), {
        type: 'line', data: { labels, datasets: [{ label: 'SpO2', data: spo2Data, borderColor: '#06b6d4', backgroundColor: 'rgba(6,182,212,0.08)', borderWidth: 1.5, fill: true, tension: 0.4, pointRadius: 0 }] }, options: noLegend
    });

    // Irregular bar chart
    const irregByDay = {};
    readings.forEach(r => {
        const d = (r.timestamp || '').slice(0, 10);
        irregByDay[d] = (irregByDay[d] || 0) + (r.metrics?.irregular_rhythm ? 1 : 0);
    });
    const days = Object.keys(irregByDay).slice(-14);
    const counts = days.map(d => irregByDay[d]);

    destroyChart('chart-irregular');
    charts['chart-irregular'] = new Chart(document.getElementById('chart-irregular'), {
        type: 'bar',
        data: { labels: days.map(d => d.slice(5)), datasets: [{ label: 'Events', data: counts, backgroundColor: counts.map(c => c > 5 ? 'rgba(239,68,68,0.7)' : c > 2 ? 'rgba(234,179,8,0.7)' : 'rgba(34,197,94,0.5)'), borderRadius: 4 }] },
        options: noLegend
    });
}

function renderRiskFactorsChart(factors) {
    if (!factors.length) return;

    destroyChart('chart-risk-factors');
    charts['chart-risk-factors'] = new Chart(document.getElementById('chart-risk-factors'), {
        type: 'bar',
        data: {
            labels: factors.map(f => f.factor.replace(/_/g, ' ')),
            datasets: [{
                label: 'Importance',
                data: factors.map(f => (f.importance * 100).toFixed(1)),
                backgroundColor: ['#ef4444', '#f97316', '#eab308', '#3b82f6', '#8b5cf6', '#06b6d4', '#10b981'].slice(0, factors.length),
                borderRadius: 6,
            }]
        },
        options: {
            ...getChartDefaults(),
            indexAxis: 'y',
            plugins: { legend: { display: false } }
        }
    });
}

function renderTrendAnalysis(trends) {
    const container = document.getElementById('trend-analysis');
    if (!trends) {
        container.innerHTML = '<div class="empty-state" style="padding:20px;"><p>No trend data available</p></div>';
        return;
    }

    let html = `<div style="display:grid; grid-template-columns:1fr 1fr 1fr; gap:16px; margin-bottom:16px;">`;

    ['bpm', 'hrv', 'spo2'].forEach(metric => {
        const t = trends.trends?.[metric];
        if (!t) return;
        const names = { bpm: 'Heart Rate', hrv: 'HRV', spo2: 'SpO2' };
        const pct = t.pct_change_7d || 0;
        const isBad = (metric === 'bpm' && pct > 5) || (metric !== 'bpm' && pct < -3);

        html += `
            <div style="padding:16px; border:1px solid ${isBad ? 'rgba(239,68,68,0.3)' : 'var(--border-default)'}; border-radius:var(--radius-sm); background:${isBad ? 'rgba(239,68,68,0.05)' : 'var(--bg-input)'};">
                <div style="font-size:0.75rem; color:var(--text-muted); text-transform:uppercase; margin-bottom:8px;">${names[metric]}</div>
                <div style="font-size:1.5rem; font-weight:700; font-family:var(--font-mono); color:${isBad ? 'var(--alert-red)' : 'var(--text-primary)'};">
                    ${t.current || '--'}
                </div>
                <div style="font-size:0.72rem; color:${isBad ? 'var(--alert-red)' : 'var(--accent-green)'}; margin-top:4px;">
                    ${pct > 0 ? '↑' : '↓'} ${Math.abs(pct).toFixed(1)}% (7d avg: ${t.avg_7d || '--'})
                </div>
            </div>`;
    });

    html += '</div>';

    if (trends.deterioration_detected) {
        html += `<div style="padding:12px; background:rgba(239,68,68,0.08); border:1px solid rgba(239,68,68,0.2); border-radius:var(--radius-sm); margin-top:8px;">
            <div style="font-size:0.8rem; font-weight:600; color:var(--alert-red); margin-bottom:4px;">⚠️ Deterioration Score: ${trends.deterioration_score} — ${trends.severity.toUpperCase()}</div>
            <div style="font-size:0.75rem; color:var(--text-secondary);">The system has detected a worsening trend in this patient's vitals. Review recommended.</div>
        </div>`;
    } else {
        html += `<div style="padding:12px; background:rgba(34,197,94,0.08); border:1px solid rgba(34,197,94,0.2); border-radius:var(--radius-sm);">
            <div style="font-size:0.8rem; color:var(--accent-green);">✅ No significant deterioration detected. Patient vitals are stable.</div>
        </div>`;
    }

    container.innerHTML = html;
}

function renderLabReports(labs) {
    const container = document.getElementById('lab-reports');
    if (!labs.length) { container.innerHTML = '<div class="empty-state" style="padding:20px;"><p>No lab reports</p></div>'; return; }

    container.innerHTML = labs.map(lab => {
        const r = lab.results || {};
        const flags = lab.flags || [];
        return `
            <div style="padding:14px; border:1px solid var(--border-default); border-radius:var(--radius-sm); margin-bottom:10px; background:var(--bg-input);">
                <div class="flex-between" style="margin-bottom:8px;">
                    <span style="font-size:0.85rem; font-weight:600;">🧪 ${lab.report_type || 'Blood Panel'}</span>
                    <span style="font-size:0.72rem; color:var(--text-muted);">${formatDate(lab.report_date)}</span>
                </div>
                <div style="display:grid; grid-template-columns:1fr 1fr 1fr; gap:6px; font-size:0.78rem;">
                    ${r.potassium_mEqL !== undefined ? `<div>K⁺: <strong style="color:${r.potassium_mEqL < 3.5 ? 'var(--alert-red)' : 'inherit'}">${r.potassium_mEqL}</strong></div>` : ''}
                    ${r.magnesium_mgdL !== undefined ? `<div>Mg: <strong style="color:${r.magnesium_mgdL < 1.7 ? 'var(--alert-red)' : 'inherit'}">${r.magnesium_mgdL}</strong></div>` : ''}
                    ${r.tsh_mIUL !== undefined ? `<div>TSH: <strong>${r.tsh_mIUL}</strong></div>` : ''}
                    ${r.total_cholesterol_mgdL !== undefined ? `<div>Chol: <strong style="color:${r.total_cholesterol_mgdL > 240 ? 'var(--alert-yellow)' : 'inherit'}">${r.total_cholesterol_mgdL}</strong></div>` : ''}
                    ${r.bnp_pgmL !== undefined ? `<div>BNP: <strong style="color:${r.bnp_pgmL > 300 ? 'var(--alert-red)' : 'inherit'}">${r.bnp_pgmL}</strong></div>` : ''}
                </div>
                ${flags.length ? `<div style="margin-top:8px; display:flex; gap:6px; flex-wrap:wrap;">
                    ${flags.map(f => `<span class="risk-badge ${f.severity === 'critical' ? 'critical' : 'medium'}">${f.parameter} ${f.status}</span>`).join('')}
                </div>` : ''}
            </div>`;
    }).join('');
}

function renderMedications(meds) {
    document.getElementById('medications').innerHTML = meds.length
        ? meds.map(m => `<div style="padding:8px 0; border-bottom:1px solid var(--border-default); font-size:0.8rem; display:flex; gap:8px;"><span>💊</span><span>${m}</span></div>`).join('')
        : '<p style="color:var(--text-muted); font-size:0.8rem;">No medications recorded</p>';
}

function renderMedicalHistory(conditions) {
    document.getElementById('medical-history').innerHTML = conditions.length
        ? conditions.map(c => `<div style="padding:8px 0; border-bottom:1px solid var(--border-default); font-size:0.8rem; display:flex; gap:8px;"><span>🏥</span><span>${c}</span></div>`).join('')
        : '<p style="color:var(--text-muted); font-size:0.8rem;">No conditions recorded</p>';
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
            await loadFullDetail();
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
            await loadFullDetail();
        } catch (e) {
            showToast('Error', 'Simulation failed', 'warning');
        }
        btn.disabled = false;
        btn.innerHTML = '⌚ Simulate Wearable';
    });

    // PPG refresh
    document.getElementById('btn-refresh-signal').addEventListener('click', async () => {
        try {
            const data = await apiFetch('/api/ppg-to-ecg/demo');
            renderPPGECG(data);
            showToast('Signal Updated', 'New PPG→ECG synthesis generated', 'success');
        } catch (e) {
            showToast('Error', 'Failed to generate signal', 'warning');
        }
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
        await loadFullDetail(true);
    } catch (e) {
        showToast('Upload Failed', e.message, 'warning');
    }
}

function destroyChart(id) {
    if (charts[id]) { charts[id].destroy(); delete charts[id]; }
}
