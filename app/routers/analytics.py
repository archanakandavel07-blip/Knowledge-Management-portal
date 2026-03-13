from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from .. import crud, schemas, auth, database, models
from ..services import ai

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])

def admin_only(current_user: models.User = Depends(auth.get_current_user)):
    if current_user.role != models.UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin only")
    return current_user

@router.get("/overview")
def analytics_overview(db: Session = Depends(database.get_db), _=Depends(admin_only)):
    return crud.get_analytics_overview(db)

@router.get("/top-docs")
def top_docs(db: Session = Depends(database.get_db), _=Depends(admin_only)):
    return crud.get_top_docs(db)

@router.get("/search-trends")
def search_trends(db: Session = Depends(database.get_db), _=Depends(admin_only)):
    trends = crud.get_search_trends(db)
    return [{"query": t[0], "count": t[1]} for t in trends]

@router.get("/knowledge-gaps")
def knowledge_gaps(db: Session = Depends(database.get_db), _=Depends(admin_only)):
    gaps = crud.get_knowledge_gaps(db)
    return [{"query": g[0], "count": g[1]} for g in gaps]

@router.get("/knowledge-graph")
def knowledge_graph(db: Session = Depends(database.get_db),
                    current_user: models.User = Depends(auth.get_current_user)):
    cats = crud.get_categories(db)
    docs = crud.get_documents(db, limit=200, status=models.DocStatus.APPROVED)
    return ai.build_knowledge_graph(cats, docs)
