import uuid
from datetime import datetime
from fastapi import APIRouter, HTTPException
from firebase_admin import firestore
from backend.src.firebase_config import db
from backend.src.models.quiz import QuizGenerationRequest
from backend.src.utils.llm import generate_quiz_from_context
from backend.src.utils.logger import logger, config

router = APIRouter()

@router.post("/generate")
def generate_quiz(request: QuizGenerationRequest):
    logger.info(f"Generating quiz for user: {request.user_id}, docs: {request.document_ids}")
    
    # 1. Fetch chunks from selected documents
    combined_context = ""
    try:
        user_docs_ref = db.collection("users").document(request.user_id).collection("documents")
        for doc_id in request.document_ids:
            doc_snap = user_docs_ref.document(doc_id).get()
            if doc_snap.exists:
                doc_data = doc_snap.to_dict()
                chunks = doc_data.get("chunks", [])
                combined_context += "\n".join(chunks) + "\n\n"
            else:
                logger.warning(f"Document {doc_id} not found for context generation.")
    except Exception as e:
         logger.error(f"Error fetching context docs: {e}")
         raise HTTPException(status_code=500, detail="Failed to retrieve knowledge base context.")
         
    if not combined_context.strip():
        raise HTTPException(status_code=400, detail="No readable content found in the selected documents.")

    # 2. Determine Difficulty
    difficulty = request.difficulty
    if not difficulty:
        # Fallback to user profile
        user_profile = db.collection("users").document(request.user_id).get().to_dict()
        difficulty = user_profile.get("difficulty_level", config.get("quiz", {}).get("default_difficulty", "Medium"))

    # 3. Call AI
    count = request.question_count or config.get("quiz", {}).get("max_questions", 10)
    try:
        raw_quiz_data = generate_quiz_from_context(combined_context, difficulty, count)
    except Exception as e:
        logger.error(f"AI Generation Failed: {e}")
        raise HTTPException(status_code=502, detail="Failed to generate quiz from AI provider.")
        
    # 4. Save to Firestore
    quiz_id = str(uuid.uuid4())
    logger.debug(f"Saving generated quiz to quizzes/{quiz_id}")
    
    # Save Quiz Metadata
    quiz_meta = {
        "id": quiz_id,
        "user_id": request.user_id,
        "title": raw_quiz_data.get("title", f"Generated Quiz - {difficulty}"),
        "difficulty": difficulty,
        "created_at": datetime.now(),
        "source_docs": request.document_ids,
        "question_count": len(raw_quiz_data.get("questions", [])),
        "status": "generated"
    }
    
    batch = db.batch()
    quiz_ref = db.collection("quizzes").document(quiz_id)
    batch.set(quiz_ref, quiz_meta)
    
    # Save individual questions as a subcollection to avoid large document sizes
    # (And to make grading logic easier later)
    for q in raw_quiz_data.get("questions", []):
         q_ref = quiz_ref.collection("questions").document(q["id"])
         batch.set(q_ref, q)
         
    batch.commit()
    logger.info(f"Quiz {quiz_id} created successfully with {quiz_meta['question_count']} questions.")

    return {"message": "Quiz generated successfully", "quiz_id": quiz_id, "title": quiz_meta["title"]}

@router.get("/{quiz_id}")
def get_quiz(quiz_id: str):
    logger.debug(f"Fetching quiz {quiz_id}")
    try:
        quiz_doc = db.collection("quizzes").document(quiz_id).get()
        if not quiz_doc.exists:
            raise HTTPException(status_code=404, detail="Quiz not found")
            
        quiz_data = quiz_doc.to_dict()
        
        # Fetch questions
        questions_ref = db.collection("quizzes").document(quiz_id).collection("questions").stream()
        questions = [q.to_dict() for q in questions_ref]
        
        quiz_data["questions"] = questions
        return quiz_data
        
    except Exception as e:
         logger.error(f"Error fetching quiz: {e}")
         raise HTTPException(status_code=500, detail="Internal server error")

from backend.src.models.quiz import (
    AdaptiveSessionStartRequest, BulkEvaluationRequest, AdaptiveSessionResponse, AdaptiveSessionResult, FeedbackRequest, QuizProfileCreate
)
from backend.src.utils.llm import generate_quiz_from_context, grade_subjective_answer

@router.post("/feedback")
def submit_feedback(request: FeedbackRequest):
    logger.info(f"User {request.user_id} submitting feedback for question {request.question_id}")
    try:
        feedback_id = str(uuid.uuid4())
        feedback_data = request.model_dump()
        feedback_data["feedback_id"] = feedback_id
        feedback_data["timestamp"] = datetime.now()
        feedback_data["status"] = "pending" # pending review by admin
        
        db.collection("feedbacks").document(feedback_id).set(feedback_data)
        return {"status": "success", "feedback_id": feedback_id}
    except Exception as e:
        logger.error(f"Error submitting feedback: {e}")
        raise HTTPException(status_code=500, detail="Failed to submit feedback")

@router.post("/session/start", response_model=AdaptiveSessionResponse)
def start_adaptive_session(request: AdaptiveSessionStartRequest):
    logger.info(f"Starting inter-quiz adaptive session for user: {request.user_id}")
    
    # 1. Fetch context
    combined_context = ""
    user_docs_ref = db.collection("users").document(request.user_id).collection("documents")
    for doc_id in request.document_ids:
        doc_snap = user_docs_ref.document(doc_id).get()
        if doc_snap.exists:
             combined_context += "\n".join(doc_snap.to_dict().get("chunks", [])) + "\n\n"
             
    if not combined_context.strip():
        raise HTTPException(status_code=400, detail="No readable content found in the selected documents.")

    # 2. Inter-Quiz Adaptive Logic
    # Query the user's history to see how they performed recently
    target_difficulty = "Medium" # Default
    try:
        history_ref = db.collection("users").document(request.user_id).collection("quiz_history").order_by("date", direction=firestore.Query.DESCENDING).limit(1).stream()
        history_list = list(history_ref)
        if history_list:
            last_quiz = history_list[0].to_dict()
            last_accuracy = last_quiz.get("accuracy", 0)
            logger.info(f"User's last quiz accuracy: {last_accuracy}%")
            
            if last_accuracy >= 80:
                target_difficulty = "Hard"
            elif last_accuracy < 50:
                target_difficulty = "Easy"
    except Exception as e:
        logger.warning(f"Could not fetch history for adaptive diff calculation, defaulting to Medium. {e}")

    # 3. Generate exactly the requested number of questions at the target difficulty
    try:
         raw_q = generate_quiz_from_context(combined_context, target_difficulty, request.max_questions or 5)
         generated_questions = raw_q.get("questions", [])
         for q in generated_questions:
             q['difficulty'] = target_difficulty
    except Exception as e:
         logger.error(f"Failed generating {target_difficulty} questions: {e}")
         raise HTTPException(status_code=502, detail="Failed to generate questions.")
             
    if not generated_questions:
         raise HTTPException(status_code=502, detail="Failed to generate question bank.")

    # 4. Create Session Record
    session_id = str(uuid.uuid4())
    session_data = {
        "session_id": session_id,
        "user_id": request.user_id,
        "max_questions": len(generated_questions),
        "difficulty": target_difficulty,
        "questions": generated_questions,
        "start_time": datetime.now(),
        "status": "pending_submission"
    }
    
    db.collection("adaptive_sessions").document(session_id).set(session_data)
    
    return {
        "session_id": session_id,
        "difficulty": target_difficulty,
        "questions": generated_questions
    }

@router.post("/session/{session_id}/submit_all", response_model=AdaptiveSessionResult)
def submit_all_answers(session_id: str, request: BulkEvaluationRequest):
    logger.info(f"Bulk evaluating quiz session: {session_id}")
    session_ref = db.collection("adaptive_sessions").document(session_id)
    session = session_ref.get()
    
    if not session.exists:
        raise HTTPException(status_code=404, detail="Session not found")
        
    data = session.to_dict()
    if data.get("status") == "completed":
        raise HTTPException(status_code=400, detail="Session already completed and graded.")
        
    questions = data.get("questions", [])
    if not questions:
        raise HTTPException(status_code=400, detail="No questions found in this session.")
        
    total_score = 0
    detailed_results = []
    
    # 1. Grade all answers
    for q in questions:
        q_id = q['id']
        q_type = q['type']
        
        # User answer might be empty if they skipped it
        user_answer = request.answers.get(q_id, "")
        
        is_correct = False
        feedback = ""
        
        if not user_answer.strip():
             is_correct = False
             feedback = "No answer provided."
        elif q_type == 'mcq':
            correct_opt = str(q['options'][q['correct_option_index']])
            is_correct = (str(user_answer) == correct_opt)
            feedback = "Correct." if is_correct else f"Incorrect. Right option: {correct_opt}."
        elif q_type == 'tf':
             user_bool = str(user_answer).lower() == "true"
             is_correct = (user_bool == q['is_true'])
             feedback = "Correct." if is_correct else f"Incorrect. Statement was {q['is_true']}."
        elif q_type in ['fitb', 'short']:
             expected = q.get('correct_answer') if q_type == 'fitb' else ", ".join(q.get('expected_keywords', []))
             grade_data = grade_subjective_answer(q.get('question_text', ''), expected, user_answer, q_type)
             is_correct = grade_data.get('is_correct', False)
             feedback = grade_data.get('feedback', '')
             
        if not is_correct:
             feedback += f"\n\nContext: {q.get('explanation', '')}"
             
        if is_correct:
            total_score += 1
            
        detailed_results.append({
            "question_id": q_id,
            "question_text": q.get('question_text'),
            "user_answer": user_answer,
            "is_correct": is_correct,
            "feedback": feedback
        })

    total_questions = len(questions)
    accuracy = (total_score / total_questions) * 100 if total_questions > 0 else 0
    
    # 2. Update Session State
    data["status"] = "completed"
    data["current_score"] = total_score
    data["detailed_results"] = detailed_results
    session_ref.update(data)
    
    # 3. Save to User History (for dashboard and inter-quiz adaptation)
    user_attempt_data = {
         "date": datetime.now(),
         "score": total_score,
         "total": total_questions,
         "accuracy": float(accuracy),
         "difficulty": data.get("difficulty", "Medium"),
         "type": "adaptive"
    }
    db.collection("users").document(data["user_id"]).collection("quiz_history").add(user_attempt_data)
    
    return {
         "session_id": session_id,
         "total_score": total_score,
         "max_questions": total_questions,
         "accuracy": accuracy,
         "results": detailed_results
    }
    
@router.delete("/session/{session_id}")
def delete_session(session_id: str):
    logger.info(f"Deleting session: {session_id}")
    try:
         db.collection("adaptive_sessions").document(session_id).delete()
         return {"status": "success"}
    except Exception as e:
         raise HTTPException(status_code=500, detail=str(e))

@router.get("/sessions/{user_id}")
def get_user_sessions(user_id: str):
    """Fetch all pending sessions for a user to display in the UI lobby."""
    try:
        sessions_ref = db.collection("adaptive_sessions").where("user_id", "==", user_id).where("status", "==", "pending_submission").stream()
        sessions = []
        for s in sessions_ref:
            sessions.append(s.to_dict())
        return sessions
    except Exception as e:
        logger.error(f"Error fetching sessions for {user_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch sessions.")

@router.post("/profiles")
def create_quiz_profile(request: QuizProfileCreate):
    """Save a quiz configuration (documents + length) for repeated use."""
    try:
        profile_id = str(uuid.uuid4())
        data = request.model_dump()
        data["id"] = profile_id
        data["created_at"] = datetime.now()
        db.collection("quiz_profiles").document(profile_id).set(data)
        return {"id": profile_id, "status": "success"}
    except Exception as e:
        logger.error(f"Error creating quiz profile: {e}")
        raise HTTPException(status_code=500, detail="Failed to create quiz profile.")

@router.get("/profiles/{user_id}")
def get_quiz_profiles(user_id: str):
    """Fetch all saved quiz configurations for a user."""
    try:
        profiles_ref = db.collection("quiz_profiles").where("user_id", "==", user_id).stream()
        profiles = []
        for p in profiles_ref:
            data = p.to_dict()
            if "created_at" in data and hasattr(data["created_at"], "isoformat"):
                data["created_at"] = data["created_at"].isoformat()
            profiles.append(data)
        return profiles
    except Exception as e:
        logger.error(f"Error fetching profiles for {user_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch profiles.")

@router.delete("/profiles/{profile_id}")
def delete_quiz_profile(profile_id: str):
    """Delete a saved quiz configuration."""
    try:
        db.collection("quiz_profiles").document(profile_id).delete()
        return {"status": "success"}
    except Exception as e:
        logger.error(f"Error deleting profile {profile_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete profile.")
