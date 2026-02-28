/**
 * Shared Utility Functions
 */

// Format date string for display
function formatDate(dateStr) {
    if (!dateStr) return 'N/A';
    const d = new Date(dateStr);
    return d.toLocaleDateString('en-US', {
        month: 'short', day: 'numeric', year: 'numeric'
    });
}

function formatDateTime(dateStr) {
    if (!dateStr) return 'N/A';
    const d = new Date(dateStr);
    return d.toLocaleDateString('en-US', {
        month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'
    });
}

function formatTime(dateStr) {
    if (!dateStr) return '';
    const d = new Date(dateStr);
    return d.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
}

function timeAgo(dateStr) {
    const now = new Date();
    const d = new Date(dateStr);
    const diff = Math.floor((now - d) / 1000);
    if (diff < 60) return 'just now';
    if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
    return `${Math.floor(diff / 86400)}d ago`;
}

// Risk level helpers
function getRiskColor(riskLevel) {
    const colors = {
        critical: 'var(--risk-critical)',
        high: 'var(--risk-high)',
        medium: 'var(--risk-medium)',
        low: 'var(--risk-low)',
    };
    return colors[riskLevel] || colors.low;
}

function getRiskBgColor(riskLevel) {
    const colors = {
        critical: 'rgba(239, 68, 68, 0.15)',
        high: 'rgba(249, 115, 22, 0.15)',
        medium: 'rgba(234, 179, 8, 0.15)',
        low: 'rgba(34, 197, 94, 0.15)',
    };
    return colors[riskLevel] || colors.low;
}

function getRiskIcon(riskLevel) {
    const icons = {
        critical: '🔴', high: '🟠', medium: '🟡', low: '🟢'
    };
    return icons[riskLevel] || '⚪';
}

function getTypeIcon(type) {
    const icons = {
        emr: '🏥', lab: '🧪', wearable: '⌚'
    };
    return icons[type] || '📄';
}

// Initials from name
function getInitials(name) {
    if (!name) return '?';
    return name.split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2);
}

// Fetch wrapper with auth
async function apiFetch(endpoint, options = {}) {
    const token = localStorage.getItem('token');
    const headers = {
        'Content-Type': 'application/json',
        ...(token ? { 'Authorization': `Bearer ${token}` } : {}),
        ...(options.headers || {})
    };

    try {
        const response = await fetch(`${API_BASE}${endpoint}`, {
            ...options,
            headers
        });

        if (!response.ok) {
            throw new Error(`API error: ${response.status}`);
        }

        return await response.json();
    } catch (error) {
        console.error(`API fetch failed for ${endpoint}:`, error);
        throw error;
    }
}

// Show toast notification
function showToast(title, message, type = 'info') {
    let container = document.getElementById('toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toast-container';
        container.className = 'toast-container';
        document.body.appendChild(container);
    }

    const icons = { critical: '🚨', warning: '⚠️', info: 'ℹ️', success: '✅' };

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        <span class="toast-icon">${icons[type] || icons.info}</span>
        <div class="toast-content">
            <div class="toast-title">${title}</div>
            <div class="toast-message">${message}</div>
        </div>
        <button class="toast-close" onclick="this.parentElement.remove()">✕</button>
    `;

    container.appendChild(toast);
    setTimeout(() => toast.remove(), 6000);
}

// Render timeline HTML
function renderTimeline(events) {
    if (!events || events.length === 0) {
        return '<div class="empty-state"><div class="empty-icon">📋</div><h3>No events yet</h3><p>Health events will appear here</p></div>';
    }

    // Sort descending (latest first)
    const sorted = [...events].sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp));

    let html = '<div class="timeline">';
    sorted.forEach(event => {
        html += `
            <div class="timeline-item severity-${event.severity || 'info'}">
                <div class="timeline-date">${formatDateTime(event.timestamp)}</div>
                <span class="timeline-type ${event.type || ''}">${getTypeIcon(event.type)} ${(event.type || 'event').toUpperCase()}</span>
                <div class="timeline-title">${event.title || 'Event'}</div>
                <div class="timeline-desc">${event.description || ''}</div>
            </div>
        `;
    });
    html += '</div>';
    return html;
}

// Chart.js default config
function getChartDefaults() {
    return {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: {
                display: true,
                labels: {
                    color: '#94a3b8',
                    font: { family: 'Inter', size: 11 },
                    boxWidth: 12,
                    padding: 12,
                }
            },
            tooltip: {
                backgroundColor: 'rgba(17, 24, 39, 0.95)',
                titleColor: '#f1f5f9',
                bodyColor: '#94a3b8',
                borderColor: 'rgba(148, 163, 184, 0.1)',
                borderWidth: 1,
                cornerRadius: 8,
                padding: 10,
                titleFont: { family: 'Inter', weight: '600' },
                bodyFont: { family: 'Inter' },
            }
        },
        scales: {
            x: {
                grid: { color: 'rgba(148, 163, 184, 0.06)' },
                ticks: { color: '#64748b', font: { family: 'Inter', size: 10 } }
            },
            y: {
                grid: { color: 'rgba(148, 163, 184, 0.06)' },
                ticks: { color: '#64748b', font: { family: 'Inter', size: 10 } }
            }
        }
    };
}

// Create gradient for chart
function createGradient(ctx, colorStart, colorEnd) {
    const gradient = ctx.createLinearGradient(0, 0, 0, 200);
    gradient.addColorStop(0, colorStart);
    gradient.addColorStop(1, colorEnd);
    return gradient;
}
