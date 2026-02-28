/**
 * Authentication Module
 * Handles sign in/up with Firebase Auth + demo mode fallback.
 */

document.addEventListener('DOMContentLoaded', () => {
    initFirebase();

    // Only run auth UI setup and redirect check on the login page
    const isLoginPage = window.location.pathname.endsWith('index.html')
        || window.location.pathname.endsWith('/app/')
        || window.location.pathname === '/app';

    if (isLoginPage) {
        setupAuthUI();
        checkExistingAuth();
    }
});

function setupAuthUI() {
    // Tab switching
    const tabs = document.querySelectorAll('.tab-btn');
    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            tabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            const target = tab.dataset.tab;
            document.querySelectorAll('.auth-form').forEach(f => f.style.display = 'none');
            document.getElementById(`${target}-form`).style.display = 'block';
        });
    });

    // Sign Up form
    const signupForm = document.getElementById('signup-form');
    if (signupForm) {
        signupForm.addEventListener('submit', handleSignUp);
    }

    // Sign In form
    const signinForm = document.getElementById('signin-form');
    if (signinForm) {
        signinForm.addEventListener('submit', handleSignIn);
    }
}

async function handleSignUp(e) {
    e.preventDefault();
    const btn = e.target.querySelector('button[type="submit"]');
    const errorEl = document.getElementById('signup-error');

    const name = document.getElementById('signup-name').value.trim();
    const email = document.getElementById('signup-email').value.trim();
    const password = document.getElementById('signup-password').value;
    const role = document.querySelector('input[name="role"]:checked')?.value || 'patient';
    const patientId = document.getElementById('signup-patient-id')?.value?.trim() || null;

    if (!name || !email || !password) {
        showError(errorEl, 'Please fill in all fields');
        return;
    }

    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Creating account...';

    try {
        if (DEMO_MODE) {
            // Demo mode: store in localStorage and redirect
            const uid = 'demo-' + Date.now();
            const userData = { uid, email, name, role, patient_id: patientId };
            localStorage.setItem('user', JSON.stringify(userData));
            localStorage.setItem('token', 'demo-token-' + uid);

            // Register with backend
            await fetch(`${API_BASE}/api/auth/register`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ uid, email, role, name, patient_id: patientId })
            }).catch(() => { });

            redirectToDashboard(role);
        } else {
            // Firebase Auth
            const credential = await firebaseAuth.createUserWithEmailAndPassword(email, password);
            const user = credential.user;
            await user.updateProfile({ displayName: name });

            const token = await user.getIdToken();

            // Register role with backend
            await fetch(`${API_BASE}/api/auth/register`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${token}`
                },
                body: JSON.stringify({
                    uid: user.uid,
                    email: user.email,
                    role: role,
                    name: name,
                    patient_id: patientId
                })
            });

            localStorage.setItem('user', JSON.stringify({
                uid: user.uid, email: user.email, name, role, patient_id: patientId
            }));
            localStorage.setItem('token', token);

            redirectToDashboard(role);
        }
    } catch (error) {
        showError(errorEl, error.message || 'Sign up failed');
        btn.disabled = false;
        btn.textContent = 'Create Account';
    }
}

async function handleSignIn(e) {
    e.preventDefault();
    const btn = e.target.querySelector('button[type="submit"]');
    const errorEl = document.getElementById('signin-error');

    const email = document.getElementById('signin-email').value.trim();
    const password = document.getElementById('signin-password').value;

    if (!email || !password) {
        showError(errorEl, 'Please enter email and password');
        return;
    }

    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Signing in...';

    try {
        if (DEMO_MODE) {
            // Demo mode: check localStorage for existing user or create one
            const storedUser = localStorage.getItem('user');
            let userData;

            if (storedUser) {
                userData = JSON.parse(storedUser);
            } else {
                // Auto-create demo user
                const role = email.includes('doctor') ? 'doctor' : 'patient';
                userData = {
                    uid: 'demo-' + Date.now(),
                    email: email,
                    name: email.split('@')[0],
                    role: role,
                    patient_id: role === 'patient' ? 'P-001' : null
                };
            }

            localStorage.setItem('user', JSON.stringify(userData));
            localStorage.setItem('token', 'demo-token-' + userData.uid);
            redirectToDashboard(userData.role);
        } else {
            const credential = await firebaseAuth.signInWithEmailAndPassword(email, password);
            const user = credential.user;
            const token = await user.getIdToken();

            // Get role from backend
            const response = await fetch(`${API_BASE}/api/auth/verify`, {
                headers: { 'Authorization': `Bearer ${token}` }
            });
            const data = await response.json();

            localStorage.setItem('user', JSON.stringify({
                uid: user.uid,
                email: user.email,
                name: user.displayName || data.name,
                role: data.role,
                patient_id: data.patient_id
            }));
            localStorage.setItem('token', token);

            redirectToDashboard(data.role);
        }
    } catch (error) {
        showError(errorEl, error.message || 'Sign in failed');
        btn.disabled = false;
        btn.textContent = 'Sign In';
    }
}

function checkExistingAuth() {
    const user = localStorage.getItem('user');
    if (user) {
        const userData = JSON.parse(user);
        redirectToDashboard(userData.role);
    }
}

function redirectToDashboard(role) {
    if (role === 'doctor') {
        window.location.href = 'doctor-dashboard.html';
    } else {
        window.location.href = 'patient-dashboard.html';
    }
}

function signOut() {
    localStorage.removeItem('user');
    localStorage.removeItem('token');
    if (!DEMO_MODE && firebaseAuth) {
        firebaseAuth.signOut();
    }
    window.location.href = 'index.html';
}

function showError(el, message) {
    if (el) {
        el.textContent = '⚠ ' + message;
        el.classList.add('visible');
        setTimeout(() => el.classList.remove('visible'), 5000);
    }
}

function getAuthHeaders() {
    const token = localStorage.getItem('token');
    return {
        'Content-Type': 'application/json',
        'Authorization': token ? `Bearer ${token}` : ''
    };
}

function getCurrentUser() {
    try {
        return JSON.parse(localStorage.getItem('user'));
    } catch {
        return null;
    }
}

function requireAuth(requiredRole) {
    const user = getCurrentUser();
    if (!user) {
        window.location.href = 'index.html';
        return null;
    }
    if (requiredRole && user.role !== requiredRole) {
        window.location.href = user.role === 'doctor' ? 'doctor-dashboard.html' : 'patient-dashboard.html';
        return null;
    }
    return user;
}
