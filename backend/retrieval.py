"""Recuperación vectorial local sobre fragmentos con procedencia versionada."""
from __future__ import annotations
import hashlib, json, os, re
from pathlib import Path
import numpy as np
from .corpus import DOCUMENTS

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CACHE = Path(__file__).resolve().parent.parent / ".cache" / "embeddings"
INDEX = Path(__file__).resolve().parent.parent / ".cache" / "corpus-v2.npz"
_model = None
_vectors = None

def chunks():
    # Existing documents are short: each is one traceable chunk.
    return [{"id":key,"chunk_id":key+"#1","title":doc["title"],"text":doc["text"],"version":"1","origin":"documentación de ejemplo"} for key,doc in DOCUMENTS.items()]

def embedding_model():
    global _model
    if _model is None:
        from fastembed import TextEmbedding
        _model = TextEmbedding(model_name=MODEL, cache_dir=str(CACHE), threads=2, local_files_only=True)
    return _model

def corpus_vectors():
    global _vectors
    if _vectors is not None: return _vectors
    docs=chunks()
    fingerprint=hashlib.sha256(json.dumps({"model":MODEL,"docs":docs},ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    if INDEX.exists():
        try:
            with np.load(INDEX,allow_pickle=False) as data:
                if str(data['fingerprint'].item())==fingerprint:
                    _vectors=data['vectors']; return _vectors
        except (OSError,ValueError,KeyError): pass
    vectors=np.asarray(list(embedding_model().embed([d['title']+': '+d['text'] for d in docs])),dtype=np.float32)
    INDEX.parent.mkdir(parents=True,exist_ok=True)
    temporary=INDEX.with_suffix('.tmp.npz')
    np.savez_compressed(temporary,vectors=vectors,fingerprint=fingerprint)
    os.replace(temporary,INDEX)
    _vectors=vectors
    return vectors

def vector_search(query: str, limit: int = 5):
    if not query.strip(): return []
    query_vector=np.asarray(list(embedding_model().query_embed([query]))[0],dtype=np.float32)
    vectors=corpus_vectors()
    denom=np.linalg.norm(vectors,axis=1)*np.linalg.norm(query_vector)
    scores=np.divide(vectors@query_vector,denom,out=np.zeros(len(vectors)),where=denom!=0)
    # No calibrated abstention threshold: scores are rankings, not confidence.
    order=np.argsort(-scores)[:max(1,min(limit,5))]
    docs=chunks()
    return [{**docs[int(i)],"score":round(float(scores[int(i)]),4),"retrieval":"vectorial"} for i in order]

def lexical_search(query: str,limit: int = 5):
    words={w for w in re.findall(r'\w+',query.lower()) if len(w)>3}
    ranked=[]
    for doc in chunks():
        text=(doc['title']+' '+doc['text']).lower()
        score=sum(word in text for word in words)
        if score: ranked.append({**doc,'score':score,'retrieval':'léxica'})
    return sorted(ranked,key=lambda x:-x['score'])[:max(1,min(limit,5))]



