from fastapi import APIRouter, HTTPException
from backend.src.firebase_config import db
from backend.src.utils.logger import logger

router = APIRouter()

@router.get("/analytics")
def get_system_analytics():
    """
    Fetches high-level metrics across the platform for the admin dashboard.
    Note: In production with millions of documents, counting collections like this is expensive.
    Using len(list(stream())) is fine for this prototype.
    """
    try:
        # Count Users
        users_ref = db.collection("users").stream()
        total_users = len(list(users_ref))
        
        # Count Documents
        docs_ref = db.collection_group("documents").stream()
        total_docs = len(list(docs_ref))
        
        # Count Adaptive Sessions
        sessions_ref = db.collection("adaptive_sessions").stream()
        total_sessions = len(list(sessions_ref))
        
        # Count Pending Feedbacks
        feedbacks_ref = db.collection("feedbacks").where("status", "==", "pending").stream()
        pending_feedbacks = len(list(feedbacks_ref))
        
        return {
            "total_users": total_users,
            "total_documents": total_docs,
            "total_quiz_sessions": total_sessions,
            "pending_feedbacks": pending_feedbacks
        }
    except Exception as e:
        logger.error(f"Error fetching admin analytics: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch analytics")

@router.get("/feedbacks")
def get_pending_feedbacks():
    """Fetches all flagged questions requiring moderation."""
    try:
        feedbacks_ref = db.collection("feedbacks").where("status", "==", "pending").stream()
        feedbacks = []
        for doc in feedbacks_ref:
            data = doc.to_dict()
            if "timestamp" in data and hasattr(data["timestamp"], "isoformat"):
                data["timestamp"] = data["timestamp"].isoformat()
            feedbacks.append(data)
        return feedbacks
    except Exception as e:
        logger.error(f"Error fetching feedbacks: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch feedbacks")

@router.put("/feedbacks/{feedback_id}/resolve")
def resolve_feedback(feedback_id: str, action: str):
    """Marks a feedback as resolved (either dismissed or question deleted)."""
    try:
        feedback_ref = db.collection("feedbacks").document(feedback_id)
        if not feedback_ref.get().exists:
            raise HTTPException(status_code=404, detail="Feedback not found")
            
        feedback_ref.update({
            "status": "resolved",
            "resolution_action": action
        })
        
        return {"status": "success", "message": f"Feedback {action}"}
    except Exception as e:
        logger.error(f"Error resolving feedback: {e}")
        raise HTTPException(status_code=500, detail="Failed to resolve feedback")
