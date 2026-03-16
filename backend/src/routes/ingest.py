import uuid
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from backend.src.firebase_config import db
from backend.src.utils.pdf_processor import extract_text_from_pdf
from backend.src.utils.chunker import chunk_text
from datetime import datetime
from backend.src.utils.logger import logger

router = APIRouter()

@router.post("/ingest")
async def ingest_document(
    user_id: str = Form(...),
    file: UploadFile = File(...)
):
    # 1. Read File
    content = await file.read()
    
    # 2. Extract Text
    text = ""
    if file.filename.endswith(".pdf"):
        text = extract_text_from_pdf(content)
    elif file.filename.endswith(".txt"):
        text = content.decode("utf-8")
    else:
        raise HTTPException(status_code=400, detail="Unsupported file format")
        
    if not text:
        raise HTTPException(status_code=400, detail="Could not extract text from file")
        
    # 3. Chunk Text
    chunks = chunk_text(text)
    
    # 4. Store in Firestore
    doc_id = str(uuid.uuid4())
    collection_path = f"users/{user_id}/documents"
    doc_ref = db.collection("users").document(user_id).collection("documents").document(doc_id)
    
    logger.debug(f"Storing document in {collection_path}/{doc_id}")
    
    doc_data = {
        "id": doc_id,
        "filename": file.filename,
        "upload_timestamp": datetime.now(),
        "chunks": chunks, # Storing chunks directly in doc for simplicity in this phase
        "full_text_length": len(text)
    }
    
    doc_ref.set(doc_data)
    logger.info(f"Document {doc_id} stored successfully for user {user_id}.")
    
    return {"message": "Document uploaded and processed", "doc_id": doc_id, "chunks_count": len(chunks)}

@router.get("/documents/{user_id}")
def list_documents(user_id: str):
    try:
        logger.debug(f"Fetching documents for user {user_id}")
        docs_ref = db.collection("users").document(user_id).collection("documents")
        docs = docs_ref.stream()
        
        result = []
        for doc in docs:
            data = doc.to_dict()
            logger.debug(f"Found document {doc.id}")
            # Omit large chunks field for listing
            result.append({
                "id": data.get("id"),
                "filename": data.get("filename"),
                "upload_timestamp": data.get("upload_timestamp"),
                "chunks_count": len(data.get("chunks", []))
            })
        logger.info(f"Found {len(result)} documents total for user {user_id}.")
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/document/{user_id}/{doc_id}")
def get_document(user_id: str, doc_id: str):
    try:
        doc_ref = db.collection("users").document(user_id).collection("documents").document(doc_id)
        doc = doc_ref.get()
        
        if doc.exists:
            return doc.to_dict()
        else:
             logger.warning(f"Document {doc_id} not found for user {user_id}")
             raise HTTPException(status_code=404, detail="Document not found")
    except Exception as e:
        logger.error(f"Error fetching document: {e}")
        raise HTTPException(status_code=500, detail=str(e))
