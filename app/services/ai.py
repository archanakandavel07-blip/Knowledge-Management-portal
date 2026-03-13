import os
import re
import math
import pypdf
import docx
from typing import List, Dict, Any, Optional

# ── Lazy-loaded globals ────────────────────────────────────────────────
_chroma_client = None
_collection = None
_embedding_model = None


def _get_collection():
    global _chroma_client, _collection
    if _collection is None:
        import chromadb
        os.makedirs("chroma_db", exist_ok=True)
        _chroma_client = chromadb.PersistentClient(path="./chroma_db")
        _collection = _chroma_client.get_or_create_collection(name="kmp_documents")
    return _collection


def _get_model():
    global _embedding_model
    if _embedding_model is None:
        from sentence_transformers import SentenceTransformer
        _embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
    return _embedding_model


# ── Text Extraction ────────────────────────────────────────────────────
def extract_text_from_file(file_path: str) -> str:
    ext = os.path.splitext(file_path)[1].lower()
    text = ""
    try:
        if ext == ".pdf":
            reader = pypdf.PdfReader(file_path)
            for page in reader.pages:
                t = page.extract_text()
                if t: text += t + "\n"
        elif ext == ".docx":
            doc = docx.Document(file_path)
            text = "\n".join(p.text for p in doc.paragraphs)
        elif ext == ".txt":
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
    except Exception as e:
        print(f"Text extraction error ({file_path}): {e}")
    return text.strip()


# ── Extractive Summarization (TF-IDF) ─────────────────────────────────
def summarize_text(text: str, num_sentences: int = 5) -> str:
    sentences = re.split(r'(?<=[.!?])\s+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 30]
    if len(sentences) <= num_sentences:
        return " ".join(sentences)

    # TF-IDF scoring
    words_per = [re.findall(r'\w+', s.lower()) for s in sentences]
    all_words = [w for ws in words_per for w in ws]
    tf = [{w: ws.count(w)/len(ws) for w in set(ws)} for ws in words_per]
    doc_freq = {}
    for ws in words_per:
        for w in set(ws):
            doc_freq[w] = doc_freq.get(w, 0) + 1
    N = len(sentences)
    scores = []
    for i, ws in enumerate(words_per):
        score = sum(tf[i].get(w, 0) * math.log((N + 1) / (doc_freq.get(w, 1) + 1))
                    for w in ws) / (len(ws) or 1)
        scores.append((score, i))
    top = sorted(scores, reverse=True)[:num_sentences]
    top_idx = sorted(idx for _, idx in top)
    return " ".join(sentences[i] for i in top_idx)


# ── Auto-Categorization ────────────────────────────────────────────────
def suggest_category(text: str, existing_categories: List[str]) -> str:
    """Suggests an existing category or creates a new one based on text keywords."""
    if not text:
        return "General"
        
    text_lower = text.lower()
    
    # 1. Heavily favor existing categories if they appear multiple times
    best_existing = None
    max_count = 0
    for cat in existing_categories:
        count = text_lower.count(cat.lower())
        if count > max_count and count >= 2:
            max_count = count
            best_existing = cat
            
    if best_existing:
        return best_existing
        
    # 2. Extract a new category from prominent nouns
    words = re.findall(r'\b[a-zA-Z]{5,15}\b', text[:5000])  # look at first 5000 chars
    
    STOP_WORDS = {
        "which", "their", "there", "about", "could", "would", "these", "those", "other", "where", "after", "first", 
        "years", "often", "being", "under", "because", "while", "between", "through", "should", "using", "however", 
        "therefore", "always", "never", "might", "every", "something", "anything", "nothing", "someone", "anyone", 
        "without", "within", "during", "before", "really", "almost", "already", "although", "always", "another", 
        "example", "number", "system", "time", "what", "when", "why", "how", "this", "that", "with", "from", "have",
        "state", "shows", "given", "taken", "made", "used", "paper", "document", "study", "analysis", "report"
    }
    
    def score_word(w: str) -> int:
        lower_w = w.lower()
        if lower_w in STOP_WORDS:
            return -100
        score = len(w)
        # Academic / Subject noun suffixes get a massive boost
        if lower_w.endswith(('tion', 'logy', 'ics', 'ment', 'phy', 'try')):
            score += 30
        # Frequency bonus 
        score += text_lower.count(lower_w) * 3
        return score

    valid_words = list(set([w for w in words]))
    if valid_words:
        best_word = max(valid_words, key=score_word)
        if score_word(best_word) > 10:
            return best_word.capitalize()
            
    return "General"

def extract_tags(text: str) -> str:
    """Extracts top 5 descriptive nouns from the text to use as tags."""
    if not text: return "document"
    text_lower = text[:5000].lower()
    words = re.findall(r'\b[a-zA-Z]{5,15}\b', text_lower)
    
    STOP_WORDS = { "which", "their", "there", "about", "could", "would", "these", "those", "other", "where", "after", "first", "years", "often", "being", "under", "because", "while", "between", "through", "should", "using", "however", "therefore", "always", "never", "might", "every", "something", "anything", "nothing", "someone", "anyone", "without", "within", "during", "before", "really", "almost", "already", "although", "always", "another", "example", "number", "system", "time", "what", "when", "why", "this", "that", "with", "from", "have", "state", "shows", "given", "taken", "made", "used", "paper", "document", "study", "analysis", "report" }
    
    def score_word(w: str) -> int:
        if w in STOP_WORDS: return -100
        score = len(w)
        if w.endswith(('tion', 'logy', 'ics', 'ment', 'phy', 'try', 'ing')): score += 20
        score += text_lower.count(w) * 2
        return score
        
    valid_words = list(set(words))
    valid_words.sort(key=score_word, reverse=True)
    tags = [w for w in valid_words if score_word(w) > 5][:5]
    return ", ".join(tags) if tags else "document"

# ── AI Indexing ────────────────────────────────────────────────────────
def process_and_index_document(document_id: int, title: str, file_path: str, category: str) -> bool:
    text = extract_text_from_file(file_path)
    if not text:
        return False
    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
        chunks = splitter.split_text(text)

        model = _get_model()
        collection = _get_collection()
        embeddings = model.encode(chunks).tolist()
        ids = [f"doc_{document_id}_chunk_{i}" for i in range(len(chunks))]
        metas = [{"document_id": document_id, "title": title, "category": category, "chunk_index": i}
                 for i in range(len(chunks))]
        collection.add(documents=chunks, embeddings=embeddings, metadatas=metas, ids=ids)
        return True
    except Exception as e:
        print(f"Indexing error: {e}")
        return False

def remove_document_from_index(document_id: int) -> bool:
    try:
        collection = _get_collection()
        collection.delete(where={"document_id": document_id})
        return True
    except Exception as e:
        print(f"Index deletion error: {e}")
        return False


# ── Duplicate Detection ────────────────────────────────────────────────
def check_duplicate(file_path: str, threshold: float = 0.92) -> Optional[Dict]:
    """Returns existing doc info if duplicate found, else None."""
    try:
        text = extract_text_from_file(file_path)
        if not text:
            return None
        snippet = text[:2000]
        model = _get_model()
        collection = _get_collection()
        if collection.count() == 0:
            return None
        emb = model.encode([snippet]).tolist()
        results = collection.query(query_embeddings=emb, n_results=1)
        if results['distances'] and results['distances'][0]:
            dist = results['distances'][0][0]
            similarity = 1 - (dist / 2)   # cosine distance → similarity
            if similarity >= threshold:
                meta = results['metadatas'][0][0]
                return {"document_id": meta.get("document_id"), "title": meta.get("title"), "similarity": round(similarity * 100, 1)}
    except Exception as e:
        print(f"Duplicate check error: {e}")
    return None


# ── Semantic Search ────────────────────────────────────────────────────
def semantic_search(query: str, top_k: int = 5, category: str = None) -> List[Dict[str, Any]]:
    try:
        collection = _get_collection()
        if collection.count() == 0:
            return []
        model = _get_model()
        emb = model.encode([query]).tolist()
        where = {"category": category} if category else None
        results = collection.query(
            query_embeddings=emb,
            n_results=min(top_k, collection.count()),
            where=where
        )
        out = []
        if results['documents'] and results['documents'][0]:
            for i in range(len(results['documents'][0])):
                dist = results['distances'][0][i] if 'distances' in results else 0
                # Filter out clearly unrelated results (distance > 1.0 is < 0.5 cosine similarity)
                if dist > 1.0:
                    continue
                out.append({
                    "content": results['documents'][0][i],
                    "metadata": results['metadatas'][0][i],
                    "distance": dist
                })
        return out
    except Exception as e:
        print(f"Search error: {e}")
        return []


# ── RAG Answer ────────────────────────────────────────────────────────
def generate_rag_answer(query: str, context: str) -> str:
    if not context.strip():
        return "I couldn't find relevant information in the knowledge base for your query. Please ensure documents have been uploaded and indexed."
    return f"Based on the knowledge base:\n\n{context}"


# ── Question Generator ─────────────────────────────────────────────────
def generate_questions(text: str, num_questions: int = 5) -> List[Dict]:
    """Smarter Rule-based question generation from document text."""
    sentences = re.split(r'(?<=[.!?])\s+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 50]

    questions = []
    used = set()
    STOP_WORDS = {
        "which", "their", "there", "about", "could", "would", "these", "those", "other", "where", "after", "first", 
        "years", "often", "being", "under", "because", "while", "between", "through", "should", "using", "however", 
        "therefore", "always", "never", "might", "every", "something", "anything", "nothing", "someone", "anyone", 
        "without", "within", "during", "before", "really", "almost", "already", "although", "always", "another", 
        "example", "number", "system", "time", "what", "when", "why", "how", "this", "that", "with", "from", "have"
    }

    def score_word(w, sent):
        score = len(w)
        # High value placed on capitalized words midway through the sentence (Proper Nouns)
        if w[0].isupper() and not sent.startswith(w):
            score += 15
        lower_w = w.lower()
        # High value placed on academic noun suffixes
        if lower_w.endswith(('tion', 'ment', 'ness', 'ity', 'logy', 'ism', 'ance', 'ence', 'ship', 'hood', 'ics')):
            score += 10
        # Penalties for very common structural words
        if lower_w in STOP_WORDS or lower_w in ('state', 'shows', 'given', 'taken', 'made', 'used', 'paper', 'report'):
            score -= 50
        return score

    import random
    random.shuffle(sentences) # randomize to not just pull from the intro

    for sent in sentences:
        if len(questions) >= 7: # Dynamic ceiling, highly strict selection
            break
        
        words_in_sent = re.findall(r'\b[a-zA-Z]{5,}\b', sent)
        valid_words = [w for w in words_in_sent if w.lower() not in used]
        if not valid_words:
            continue

        best_word = max(valid_words, key=lambda w: score_word(w, sent))
        
        # Super strict quality control: Only accept high-scoring nouns
        if score_word(best_word, sent) < 15:
            continue
            
        answer = best_word
        used.add(answer.lower())
        
        # Create a blanked version
        pattern = re.compile(r'\b' + re.escape(answer) + r'\b', re.IGNORECASE)
        blanked = pattern.sub("________", sent, count=1)
        q_text = f"Fill in the blank: {blanked}"

        import random
        # Distractors: pull other high-scoring words from the full text
        all_text_words = list(set(re.findall(r'\b[a-zA-Z]{5,}\b', text)))
        unique_distractors = [w for w in all_text_words if w.lower() != answer.lower() and score_word(w, text) > 5]
        random.shuffle(unique_distractors)
        distractors = unique_distractors[:3]

        options = [answer] + distractors
        if len(options) < 4:
            # Fallback if text is too short
            options += ["Analysis", "Framework", "Methodology", "Process", "Algorithm"][:4 - len(options)]
            
        random.shuffle(options)
        questions.append({
            "question": q_text,
            "type": "mcq",
            "options": options,
            "answer": answer
        })

    return questions


# ── Knowledge Graph ────────────────────────────────────────────────────
def build_knowledge_graph(categories: list, documents: list) -> Dict:
    """Build a simple topic graph from categories and document keywords."""
    nodes = []
    links = []
    node_ids = {}

    # Category nodes
    for cat in categories:
        node_ids[f"cat_{cat.id}"] = len(nodes)
        nodes.append({"id": f"cat_{cat.id}", "label": cat.name, "type": "category", "size": 20})

    # Document nodes + links to categories
    for doc in documents:
        nodes.append({"id": f"doc_{doc.id}", "label": doc.title[:30], "type": "document", "size": 10})
        if doc.category_id and f"cat_{doc.category_id}" in node_ids:
            links.append({"source": f"cat_{doc.category_id}", "target": f"doc_{doc.id}"})

    return {"nodes": nodes, "links": links}
