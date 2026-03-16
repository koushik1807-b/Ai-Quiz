import os
import firebase_admin
from firebase_admin import credentials, firestore
from dotenv import load_dotenv

# Load environment variables
from pathlib import Path
env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

# Path to service account key
# Ideally, this should be in the root or securely stored.
SERVICE_ACCOUNT_KEY_PATH = env_path.parent.parent / "serviceAccountKey.json"

def initialize_firebase():
    """
    Initializes Firebase Admin SDK.
    Tries to load credentials from serviceAccountKey.json.
    If missing, it logs a warning and returns a mock client or raises an error depending on strictness.
    """
    try:
        if not firebase_admin._apps:
            if os.path.exists(SERVICE_ACCOUNT_KEY_PATH):
                cred = credentials.Certificate(SERVICE_ACCOUNT_KEY_PATH)
                firebase_admin.initialize_app(cred)
                print("Firebase Admin SDK initialized successfully.")
            else:
                # Fallback or Warning
                # For development without the key, we might want to just warn.
                # However, Firestore calls will fail without auth.
                print(f"WARNING: {SERVICE_ACCOUNT_KEY_PATH} not found. Firestore calls may fail.")
                # Attempt to initialize with default credentials (e.g. if running in Cloud)
                # firebase_admin.initialize_app()
                pass
    except Exception as e:
        print(f"Error initializing Firebase: {e}")

initialize_firebase()

# Get Firestore client
try:
    db = firestore.client()
except Exception as e:
    print(f"Error getting Firestore client: {e}")
    db = None
