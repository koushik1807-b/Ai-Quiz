import os
from openai import OpenAI
from backend.src.models.quiz import QuizGenerationResponse
from backend.src.utils.logger import logger, config

# Initialize OpenAI Client
# Assumes OPENAI_API_KEY is loaded in environment via dotenv (in auth.py or main.py)
api_key = os.getenv("OPENAI_API_KEY")
client = OpenAI(api_key=api_key)

def get_blooms_prompt(difficulty: str) -> str:
    """Returns instructions mapping difficulty to Bloom's taxonomy."""
    difficulty = difficulty.lower()
    prompts = config.get("llm_prompts", {})
    if difficulty == "easy":
        return prompts.get("blooms_easy", "Focus on Recall and Understand levels.")
    elif difficulty == "hard":
        return prompts.get("blooms_hard", "Focus on Analyze, Evaluate, and Create levels.")
    else: # Medium
        return prompts.get("blooms_medium", "Focus on Apply and Analyze levels.")

def generate_quiz_from_context(context: str, difficulty: str, count: int) -> dict:
    """
    Calls OpenAI to generate a structured quiz based on the provided text context.
    Uses GPT-4o-mini (or gpt-3.5-turbo) with Structured Outputs.
    """
    
    blooms_instructions = get_blooms_prompt(difficulty)
    
    raw_prompt = config.get("llm_prompts", {}).get("generation_system_prompt", "You are an educational AI. Generate {count} questions at {difficulty} difficulty.")
    system_prompt = raw_prompt.format(count=count, difficulty=difficulty, blooms_instructions=blooms_instructions)
    
    logger.info(f"Connecting to OpenAI to generate {count} '{difficulty}' questions...")
    
    try:
        response = client.beta.chat.completions.parse(
            model=config.get("llm", {}).get("model", "gpt-4o-mini"), # Structured outputs require 4o-mini or newer
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Context for the quiz:\n\n{context}"}
            ],
            response_format=QuizGenerationResponse,
        )
        
        quiz_data = response.choices[0].message.parsed
        return quiz_data.model_dump()
        
    except Exception as e:
        logger.error(f"Error generating quiz from OpenAI: {e}")
        raise

def grade_subjective_answer(question_text: str, expected_answer: str, user_answer: str, question_type: str) -> dict:
    """
    Evaluates a user's subjective answer (Short Answer or Fill-in-the-blank) against the expected answer semantically.
    """
    from backend.src.models.quiz import GradedAnswer # Inline import to avoid circular dependencies if any
    
    raw_prompt = config.get("llm_prompts", {}).get("grading_system_prompt", "You are an AI grader. Grade the {question_type} answer.")
    system_prompt = raw_prompt.format(
        question_type=question_type, 
        question_text=question_text, 
        expected_answer=expected_answer, 
        user_answer=user_answer
    )
    
    logger.debug(f"Calling OpenAI to grade answer: {user_answer[:20]}...")
    
    try:
        response = client.beta.chat.completions.parse(
            model=config.get("llm", {}).get("model", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": system_prompt}
            ],
            response_format=GradedAnswer,
        )
        
        grade_data = response.choices[0].message.parsed
        return grade_data.model_dump()
        
    except Exception as e:
        logger.error(f"Error grading answer with OpenAI: {e}")
        # Fallback if AI fails: Assume incorrect and note the error
        return {"question_id": "unknown", "is_correct": False, "feedback": "AI Grading failed temporarily."}
