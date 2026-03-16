from enum import Enum
from typing import List, Optional, Union
from pydantic import BaseModel, Field

class QuestionType(str, Enum):
    MCQ = "mcq"
    FILL_IN_THE_BLANK = "fitb"
    TRUE_FALSE = "tf"
    SHORT_ANSWER = "short"

class BloomsLevel(str, Enum):
    RECALL = "Recall"
    UNDERSTAND = "Understand"
    APPLY = "Apply"
    ANALYZE = "Analyze"
    EVALUATE = "Evaluate"
    CREATE = "Create"

class BaseQuestion(BaseModel):
    id: str = Field(description="Unique internal ID for the question")
    question_text: str = Field(description="The main text of the question")
    type: QuestionType = Field(description="Type of the question")
    blooms_level: BloomsLevel = Field(description="Cognitive level based on Bloom's taxonomy")
    explanation: str = Field(description="Detailed explanation of the correct answer")

class MCQQuestion(BaseQuestion):
    type: QuestionType = QuestionType.MCQ
    options: List[str] = Field(description="List of 4 possible options")
    correct_option_index: int = Field(description="0-based index of the correct option")

class FITBQuestion(BaseQuestion):
    type: QuestionType = QuestionType.FILL_IN_THE_BLANK
    question_text: str = Field(description="Question text with '___' indicating the blank")
    correct_answer: str = Field(description="The exact missing word or phrase")

class TrueFalseQuestion(BaseQuestion):
    type: QuestionType = QuestionType.TRUE_FALSE
    is_true: bool = Field(description="Whether the statement is True or False")

class ShortAnswerQuestion(BaseQuestion):
    type: QuestionType = QuestionType.SHORT_ANSWER
    expected_keywords: List[str] = Field(description="Key concepts or words expected in a correct answer")

# A union type to represent any type of question generated
QuizQuestion = tuple([MCQQuestion, FITBQuestion, TrueFalseQuestion, ShortAnswerQuestion])

class QuizGenerationResponse(BaseModel):
    title: str = Field(description="Generated title for the quiz based on context")
    questions: List[Union[MCQQuestion, FITBQuestion, TrueFalseQuestion, ShortAnswerQuestion]] = Field(description="List of generated questions")

class QuizGenerationRequest(BaseModel):
    user_id: str
    document_ids: List[str]
    difficulty: Optional[str] = None # Will default to user profile or config
    question_count: Optional[int] = 5

class GradedAnswer(BaseModel):
    question_id: str
    is_correct: bool = Field(description="Whether the user's answer is considered fundamentally correct")
    feedback: str = Field(description="Brief explanation of why the answer is correct or incorrect, pointing out missing concepts if any")

class QuizSubmission(BaseModel):
    user_id: str
    answers: dict[str, str] = Field(description="Dictionary mapping question_id to user's answer string")

class AdaptiveSessionStartRequest(BaseModel):
    user_id: str
    document_ids: List[str]
    max_questions: Optional[int] = 5

class AdaptiveSessionResponse(BaseModel):
    session_id: str
    difficulty: str
    questions: List[Union[MCQQuestion, FITBQuestion, TrueFalseQuestion, ShortAnswerQuestion]]

class BulkEvaluationRequest(BaseModel):
    answers: dict[str, str] = Field(description="Dictionary mapping question_id to user's answer string")

class AdaptiveSessionResult(BaseModel):
    session_id: str
    total_score: int
    max_questions: int
    accuracy: float
    results: List[dict] = Field(description="Detailed results for each question including feedback")
class FeedbackRequest(BaseModel):
    user_id: str
    session_id: str
    question_id: str
    question_text: str
    reason: str
    details: Optional[str] = None

class QuizProfileCreate(BaseModel):
    user_id: str
    document_ids: List[str]
    max_questions: int
    title: str
