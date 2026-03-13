from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
import os

from . import models
from .database import engine
from .routers import auth, documents, chatbot, categories, profile, notifications, analytics, questions

# Create all DB tables
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI-Powered Knowledge Management Portal", version="2.0")

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

for d in ["uploads", "static", "templates", "chroma_db"]:
    os.makedirs(d, exist_ok=True)

# Register all routers
for router in [auth.router, documents.router, chatbot.router, categories.router,
               profile.router, notifications.router, analytics.router, questions.router]:
    app.include_router(router)

# Static + Templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

@app.get("/")
async def root():
    return RedirectResponse(url="/login")

@app.get("/login")
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.get("/dashboard")
async def dashboard(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/analytics")
async def analytics_page(request: Request):
    return templates.TemplateResponse("analytics.html", {"request": request})

@app.get("/profile")
async def profile_page(request: Request):
    return templates.TemplateResponse("profile.html", {"request": request})

@app.get("/knowledge-graph")
async def graph_page(request: Request):
    return templates.TemplateResponse("knowledge_graph.html", {"request": request})

@app.get("/approval")
async def approval_page(request: Request):
    return templates.TemplateResponse("approval.html", {"request": request})

@app.get("/questions/{doc_id}")
async def questions_page(request: Request, doc_id: int):
    return templates.TemplateResponse("questions.html", {"request": request, "doc_id": doc_id})

@app.get("/document/{doc_id}")
async def view_document_page(request: Request, doc_id: int):
    return templates.TemplateResponse("view_document.html", {"request": request, "doc_id": doc_id})
