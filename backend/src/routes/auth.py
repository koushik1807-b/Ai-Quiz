import os
import requests
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from firebase_admin import auth, firestore
from backend.src.firebase_config import db

router = APIRouter()

# Pydantic Models
from backend.src.models.auth import UserSignup, UserLogin, UserProfileUpdate
from backend.src.utils.logger import logger, config

# Load environment variables
from dotenv import load_dotenv
from pathlib import Path
env_path = Path(__file__).parent.parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

# Firebase REST API Key from .env
FIREBASE_API_KEY = os.getenv("FIREBASE_API_KEY")

@router.post("/signup")
def signup(user: UserSignup):
    if not user.email or not user.password:
        raise HTTPException(status_code=400, detail="Email and password are required")
    
    try:
        # 1. Create User in Firebase Authentication
        user_record = auth.create_user(
            email=user.email,
            password=user.password,
            display_name=user.username
        )
        
        # 2. Create User Document in Firestore
        default_diff = config.get("quiz", {}).get("default_difficulty", "Medium")
        user_doc = {
            "uid": user_record.uid,
            "email": user.email,
            "username": user.username,
            "created_at": firestore.SERVER_TIMESTAMP,
            "is_admin": False,
            "difficulty_level": default_diff,
            "subjects_of_interest": [],
            "quiz_history": []
        }
        db.collection("users").document(user_record.uid).set(user_doc)
        
        logger.info(f"New user signed up successfully: {user_record.uid}")
        return {"message": "User created successfully", "uid": user_record.uid}

    except auth.EmailAlreadyExistsError:
        logger.warning(f"Signup failed: Email {user.email} already exists")
        raise HTTPException(status_code=400, detail="Email already exists")
    except Exception as e:
        logger.error(f"Signup error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user/{user_id}/history")
def get_user_history(user_id: str):
    try:
        history_ref = db.collection("users").document(user_id).collection("quiz_history").order_by("date", direction=firestore.Query.DESCENDING).limit(10).stream()
        history = []
        for doc in history_ref:
            data = doc.to_dict()
            # Convert timestamp to ISO string for JSON serialization
            if "date" in data and hasattr(data["date"], "isoformat"):
                 data["date"] = data["date"].isoformat()
            elif "timestamp" in data and hasattr(data["timestamp"], "isoformat"): # Old statically graded format
                 data["date"] = data["timestamp"].isoformat()
                 data["total"] = data.get("total_questions", 0)
                 data["accuracy"] = (data.get("score", 0) / max(1, data.get("total_questions", 1))) * 100
                 data["avg_response_time"] = 0
                 data["type"] = "static"
            history.append(data)
        return history
    except Exception as e:
        logger.error(f"Error fetching history: {e}")
        return []

@router.post("/login")
def login(user: UserLogin):
    # Firebase Admin SDK does not support logging in with password.
    # We must use the Firebase REST API for this.
    
    if not FIREBASE_API_KEY:
         raise HTTPException(status_code=500, detail="Server misconfiguration: FIREBASE_API_KEY missing")

    request_url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={FIREBASE_API_KEY}"
    payload = {
        "email": user.email,
        "password": user.password,
        "returnSecureToken": True
    }
    
    try:
        response = requests.post(request_url, json=payload)
        data = response.json()
        
        if response.status_code == 200:
            logger.info(f"User logged in successfully: {data['localId']}")
            return {
                "message": "Login successful",
                "idToken": data["idToken"],
                "localId": data["localId"],
                "email": data["email"]
            }
        else:
            error_msg = data.get("error", {}).get("message", "Login failed")
            logger.warning(f"Login failed for {user.email}: {error_msg}")
            raise HTTPException(status_code=400, detail=error_msg)
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user/{uid}")
def get_user_profile(uid: str):
    try:
        doc = db.collection("users").document(uid).get()
        if doc.exists:
            return doc.to_dict()
        else:
            raise HTTPException(status_code=404, detail="User not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))



@router.put("/user/{uid}")
def update_user_profile(uid: str, profile: UserProfileUpdate):
    try:
        user_ref = db.collection("users").document(uid)
        
        # Check if user exists
        if not user_ref.get().exists:
             raise HTTPException(status_code=404, detail="User not found")
             
        # Update fields if provided
        update_data = {}
        if profile.difficulty_level:
            update_data["difficulty_level"] = profile.difficulty_level
        if profile.subjects_of_interest is not None:
             update_data["subjects_of_interest"] = profile.subjects_of_interest
             
        if update_data:
            user_ref.update(update_data)
            
        return {"message": "Profile updated successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
