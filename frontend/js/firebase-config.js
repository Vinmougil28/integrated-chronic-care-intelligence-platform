// Firebase Web SDK Configuration
// REPLACE these values with your actual Firebase project config
const firebaseConfig = {
    apiKey: "YOUR_API_KEY",
    authDomain: "YOUR_PROJECT.firebaseapp.com",
    projectId: "YOUR_PROJECT_ID",
    storageBucket: "YOUR_PROJECT.appspot.com",
    messagingSenderId: "YOUR_SENDER_ID",
    appId: "YOUR_APP_ID"
};

// API Base URL
const API_BASE = 'http://localhost:8000';

// Initialize Firebase
let firebaseApp, firebaseAuth;

function initFirebase() {
    try {
        if (typeof firebase !== 'undefined') {
            if (!firebase.apps.length) {
                firebaseApp = firebase.initializeApp(firebaseConfig);
            } else {
                firebaseApp = firebase.apps[0];
            }
            firebaseAuth = firebase.auth();
            console.log('Firebase initialized');
            return true;
        }
    } catch (e) {
        console.warn('Firebase SDK not loaded, running in demo mode:', e);
    }
    return false;
}

// Demo mode fallback (when Firebase is not configured)
const DEMO_MODE = firebaseConfig.apiKey === 'YOUR_API_KEY';

if (DEMO_MODE) {
    console.log('%c🔧 Running in DEMO MODE - Firebase not configured',
        'color: #f97316; font-weight: bold; font-size: 14px;');
}
