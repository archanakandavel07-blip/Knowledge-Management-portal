from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from .. import crud, schemas, auth, database, models
from ..services import ai

router = APIRouter(prefix="/api/questions", tags=["Questions"])

@router.post("/generate/{doc_id}")
def generate_questions(doc_id: int, db: Session = Depends(database.get_db),
                       current_user: models.User = Depends(auth.require_role(
                           [models.UserRole.ADMIN, models.UserRole.FACULTY]))):
    doc = crud.get_document(db, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    text = ai.extract_text_from_file(doc.file_path)
    if not text:
        raise HTTPException(status_code=400, detail="Could not extract text from this document.")
    questions = ai.generate_questions(text, num_questions=8)
    crud.save_questions(db, doc_id, questions)
    
    # Refetch from DB to ensure the response uses the `question_text` and `question_type` schema properly
    db_questions = crud.get_questions(db, doc_id)
    return {"doc_id": doc_id, "questions": db_questions}

@router.get("/{doc_id}", response_model=List[schemas.QuestionResponse])
def get_questions(doc_id: int, db: Session = Depends(database.get_db),
                  current_user: models.User = Depends(auth.get_current_user)):
    return crud.get_questions(db, doc_id)
