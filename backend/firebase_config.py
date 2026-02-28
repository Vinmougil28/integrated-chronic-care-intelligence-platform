"""
Firebase Admin SDK Configuration
Replace serviceAccountKey.json with your actual Firebase service account key.
"""
import firebase_admin
from firebase_admin import credentials, firestore, auth
import os

# Path to your Firebase service account key JSON file
SERVICE_ACCOUNT_PATH = os.path.join(os.path.dirname(__file__), '..', 'serviceAccountKey.json')

# Initialize Firebase Admin SDK
if not firebase_admin._apps:
    if os.path.exists(SERVICE_ACCOUNT_PATH):
        cred = credentials.Certificate(SERVICE_ACCOUNT_PATH)
        firebase_admin.initialize_app(cred)
    else:
        # Fallback: initialize without credentials (for local dev / testing)
        print("WARNING: serviceAccountKey.json not found. Firebase features will be limited.")
        print(f"Expected path: {os.path.abspath(SERVICE_ACCOUNT_PATH)}")
        firebase_admin.initialize_app(credentials.ApplicationDefault())

# Firestore client
db = firestore.client()

def verify_firebase_token(id_token: str) -> dict:
    """Verify a Firebase ID token and return decoded claims."""
    try:
        decoded = auth.verify_id_token(id_token)
        return decoded
    except Exception as e:
        raise ValueError(f"Invalid token: {str(e)}")

def get_user_role(uid: str) -> str:
    """Get user role from Firestore users collection."""
    doc = db.collection('users').document(uid).get()
    if doc.exists:
        return doc.to_dict().get('role', 'patient')
    return 'patient'
