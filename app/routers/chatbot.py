from fastapi import APIRouter, Depends
from pydantic import BaseModel
from ..services import ai

router = APIRouter(
    prefix="/api/chatbot",
    tags=["Chatbot"]
)

class ChatRequest(BaseModel):
    query: str

@router.post("/ask")
def ask_chatbot(request: ChatRequest):
    """Answers user query using RAG pipeline connected to knowledge base."""
    # 1. Semantic search for context
    search_results = ai.semantic_search(request.query, top_k=3)
    
    context = ""
    for idx, res in enumerate(search_results):
        context += f"Source {idx+1} ({res['metadata'].get('title', 'Unknown')}):\n{res['content']}\n\n"
        
    # 2. Generate answer
    answer = ai.generate_rag_answer(query=request.query, context=context)
    
    return {
        "query": request.query,
        "answer": answer,
        "sources": [res['metadata'] for res in search_results]
    }
