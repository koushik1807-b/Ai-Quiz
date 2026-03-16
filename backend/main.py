from fastapi import FastAPI
from backend.src.firebase_config import db
from backend.src.routes import auth, ingest, quiz, admin

app = FastAPI(title="SmartQuizzer API")

# Include Routers
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(ingest.router, prefix="/api", tags=["Ingestion"])
app.include_router(quiz.router, prefix="/api/quiz", tags=["Quiz Generation"])
app.include_router(admin.router, prefix="/api/admin", tags=["Admin Dashboard"])

@app.get("/")
def read_root():
    return {"message": "Welcome to SmartQuizzer API", "firestore_connected": db is not None}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
