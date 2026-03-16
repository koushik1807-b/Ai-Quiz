from pydantic import BaseModel

class UserSignup(BaseModel):
    email: str
    password: str
    username: str

class UserLogin(BaseModel):
    email: str
    password: str

class UserProfileUpdate(BaseModel):
    difficulty_level: str = None
    subjects_of_interest: list[str] = None
