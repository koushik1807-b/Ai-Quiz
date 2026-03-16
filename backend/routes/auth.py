import os
import requests
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from firebase_admin import auth, firestore

router = APIRouter()
db = firestore.client()

# Pydantic Models
from backend.models.auth import UserSignup, UserLogin, UserProfileUpdate

# Load environment variables
from dotenv import load_dotenv
from pathlib import Path
env_path = Path(__file__).parent.parent / ".env"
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
        user_doc = {
            "uid": user_record.uid,
            "email": user.email,
            "username": user.username,
            "difficulty_level": "Medium", # Default difficulty
            "subjects_of_interest": [],
            "quiz_history": []
        }
        db.collection("users").document(user_record.uid).set(user_doc)
        
        return {"message": "User created successfully", "uid": user_record.uid}

    except auth.EmailAlreadyExistsError:
        raise HTTPException(status_code=400, detail="Email already exists")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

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
            return {
                "message": "Login successful",
                "idToken": data["idToken"],
                "localId": data["localId"],
                "email": data["email"]
            }
        else:
            error_msg = data.get("error", {}).get("message", "Login failed")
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
