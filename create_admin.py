import os
import sys
from pathlib import Path

# Add the project root to the python path so imports work
current_dir = Path(__file__).resolve().parent
sys.path.append(str(current_dir))

from backend.src.firebase_config import db
from firebase_admin import auth

def create_admin_user():
    email = "admin@smartquizzer.com"
    password = "adminpassword123"
    username = "SuperAdmin"
    
    try:
        # Check if user already exists
        user = auth.get_user_by_email(email)
        print(f"User {email} already exists with UID: {user.uid}")
        uid = user.uid
    except auth.UserNotFoundError:
        # Create new user in Firebase Auth
        print(f"Creating new auth user for {email}...")
        user = auth.create_user(
            email=email,
            password=password,
            display_name=username
        )
        uid = user.uid
        print(f"Successfully created new user: {user.uid}")
    except Exception as e:
        print(f"Error checking/creating auth user: {e}")
        return

    # Update or Create Firestore Document
    print(f"Setting is_admin=True in Firestore for UID: {uid}...")
    user_doc_ref = db.collection("users").document(uid)
    
    # We use set with merge=True so we don't accidentally overwrite existing profile data 
    # if they already had an account, while still enforcing the admin flag.
    user_doc_ref.set({
        "email": email,
        "username": username,
        "is_admin": True,
        "difficulty_level": "Medium", # Defaults
        "subjects_of_interest": []
    }, merge=True)
    
    print("\nAdmin User Setup Complete!")
    print("--------------------------------------------------")
    print(f"Email:    {email}")
    print(f"Password: {password}")
    print("--------------------------------------------------")
    print("You can now log in with these credentials to access the Admin Dashboard.")

if __name__ == "__main__":
    create_admin_user()
