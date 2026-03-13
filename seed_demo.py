# -*- coding: utf-8 -*-
"""
KMP Demo Data Seeder
Run: python seed_demo.py
Populates the portal with sample users, categories, documents, and search logs.
"""
import os, sys, shutil

# Fix Windows encoding for print statements
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore

# Make sure we run from the project root
os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ".")

from app import models, crud, auth  # type: ignore
from app.database import engine, SessionLocal  # type: ignore
from app.services import ai  # type: ignore

print("=" * 50)
print("  KMP Demo Data Seeder")
print("=" * 50)

# Recreate DB from scratch
print("[1/5] Resetting database...")
models.Base.metadata.drop_all(bind=engine)
models.Base.metadata.create_all(bind=engine)
db = SessionLocal()

# ── Categories ───────────────────────────────────────────
cats_data = [
    ("Computer Science", "Programming, algorithms, AI, databases, and software engineering"),
    ("Mathematics",      "Calculus, linear algebra, statistics, and discrete mathematics"),
    ("Physics",          "Mechanics, thermodynamics, electromagnetism, and quantum physics"),
    ("Policies",         "Institutional rules, regulations, and student guidelines"),
    ("Research",         "Research papers, theses, and project reports"),
]
categories = {}
for name, desc in cats_data:
    cat = models.Category(name=name, description=desc)
    db.add(cat)
    db.flush()
    categories[name] = cat
db.commit()
print(f"  Created {len(categories)} categories")

# ── Users ────────────────────────────────────────────────
print("[2/5] Creating users...")
users_data = [
    ("admin@kmp.edu",    "admin123",   models.UserRole.ADMIN,   "Dr. Priya Kapoor",   "Administration"),
    ("faculty@kmp.edu",  "faculty123", models.UserRole.FACULTY, "Prof. Arjun Sharma", "Computer Science"),
    ("faculty2@kmp.edu", "faculty123", models.UserRole.FACULTY, "Prof. Neha Gupta",   "Mathematics"),
    ("student@kmp.edu",  "student123", models.UserRole.STUDENT, "Ananya Verma",       "Computer Science"),
    ("student2@kmp.edu", "student123", models.UserRole.STUDENT, "Rahul Tiwari",       "Computer Science"),
]
users = {}
for email, password, role, name, dept in users_data:
    user = models.User(
        email=email,
        hashed_password=auth.get_password_hash(password),
        role=role, full_name=name, department=dept, is_active=1
    )
    db.add(user)
    db.flush()
    users[email] = user
db.commit()
print(f"  Created {len(users)} users")

# ── Documents ─────────────────────────────────────────────
os.makedirs("uploads", exist_ok=True)
import glob
import random

docs_data = []
seed_files = glob.glob("datasets/seeded/*.txt")
for sf in seed_files:
    meta_file = sf.replace(".txt", ".meta")
    title, category, tags = "Untitled", "General", "doc"
    if os.path.exists(meta_file):
        try:
            with open(meta_file, "r", encoding="utf-8") as f:
                parts = f.read().strip().split("|")
                if len(parts) >= 3:
                    title, category, tags = parts[0], parts[1], parts[2]
        except: pass
    
    docs_data.append({
        "title": title,
        "description": "Auto-seeded comprehensive dataset file.",
        "file": sf,
        "category": category,
        "tags": tags,
        "owner": random.choice(["admin@kmp.edu", "faculty@kmp.edu", "faculty2@kmp.edu"]),
        "views": random.randint(10, 150),
    })

print(f"[3/5] Indexing {len(docs_data)} documents with AI...")
for d in docs_data:
    file_path = str(d["file"])
    dest = "uploads/" + os.path.basename(file_path)
    shutil.copy2(file_path, dest)

    text = ai.extract_text_from_file(dest)
    summary = ai.summarize_text(text) if text else None
    cat_name = str(d["category"])
    cat = crud.get_or_create_category(db, cat_name)
    if cat_name not in categories:
        categories[cat_name] = cat

    doc = models.Document(
        title=str(d["title"]), description=str(d["description"]),
        file_path=dest, file_type="txt", tags=str(d["tags"]),
        status=models.DocStatus.APPROVED, view_count=int(d["views"]),  # type: ignore
        summary=summary, owner_id=users[str(d["owner"])].id, category_id=cat.id,
    )
    db.add(doc)
    db.flush()

    try:
        doc_id = int(doc.id)  # type: ignore
        doc_title = str(doc.title)
        ai.process_and_index_document(doc_id, doc_title, dest, str(d["category"]))
        print(f"  [OK] {d['title']}")
    except Exception as e:
        print(f"  [WARN] {d['title']} - indexing failed: {e}")

db.commit()

# ── Search Logs ───────────────────────────────────────────
print("[4/5] Creating search logs and knowledge gaps...")
search_logs = [
    ("machine learning algorithms",      3, "student@kmp.edu"),
    ("attendance shortage rules",         2, "student@kmp.edu"),
    ("how to apply for scholarship",      2, "student2@kmp.edu"),
    ("neural networks explained",         3, "student@kmp.edu"),
    ("exam revaluation process",          1, "student2@kmp.edu"),
    ("docker kubernetes difference",      2, "faculty@kmp.edu"),
    ("binary search tree operations",     3, "student@kmp.edu"),
    ("CGPA calculation formula",          0, "student2@kmp.edu"),   # knowledge gap
    ("hostel fee waiver",                 0, "student@kmp.edu"),    # knowledge gap
    ("internship policy 2025",            0, "student2@kmp.edu"),   # knowledge gap
    ("plagiarism detection tools",        1, "faculty@kmp.edu"),
    ("AI ChatGPT usage policy",           2, "faculty2@kmp.edu"),
    ("deep learning vs machine learning", 3, "student@kmp.edu"),
    ("graph traversal BFS DFS",           2, "student2@kmp.edu"),
]
for query, count, email in search_logs:
    db.add(models.SearchLog(query=query, results_count=count, user_id=users[email].id))

db.commit()
print(f"  Created {len(search_logs)} search logs (3 are knowledge gaps)")

# ── Notifications ─────────────────────────────────────────
print("[5/5] Creating notifications...")
notifs = [
    (users["student@kmp.edu"].id,  "New document available: 'Cloud Computing and DevOps Handbook'", "/dashboard"),
    (users["student@kmp.edu"].id,  "Your submitted document has been approved!", "/dashboard"),
    (users["student2@kmp.edu"].id, "New document: 'Data Structures and Algorithms Notes'", "/dashboard"),
    (users["faculty@kmp.edu"].id,  "A student submission is pending your review", "/approval"),
]
for uid, msg, link in notifs:
    db.add(models.Notification(user_id=uid, message=msg, link=link))

db.commit()
db.close()
print(f"  Created {len(notifs)} notifications")

print()
print("=" * 50)
print("  SEEDING COMPLETE - LOGIN CREDENTIALS")
print("=" * 50)
print("  Admin   : admin@kmp.edu    / admin123")
print("  Faculty : faculty@kmp.edu  / faculty123")
print("  Student : student@kmp.edu  / student123")
print("=" * 50)
print()
print("  Start: python -m uvicorn app.main:app --port 8000")
print("  Open : http://localhost:8000/login")
print()
