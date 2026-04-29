#!/usr/bin/env python3
"""
AI Semantic Search Service for Magento 2.
FastAPI + SentenceTransformers + FAISS.
"""

import os
import logging

# Force CPU to avoid CUDA compatibility issues with older GPUs
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")

import numpy as np
import pandas as pd
import faiss
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
MODEL_NAME = os.getenv("MODEL_NAME", "all-MiniLM-L6-v2")
PRODUCTS_CSV = os.getenv("PRODUCTS_CSV", "products.sample.csv")
TOP_K = int(os.getenv("TOP_K", "10"))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Global state (populated on startup)
# ---------------------------------------------------------------------------
model: SentenceTransformer = None
index: faiss.IndexFlatIP = None
product_ids: np.ndarray = None

app = FastAPI(title="AI Semantic Search", version="1.0.0")


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------
class SearchRequest(BaseModel):
    query: str
    top_k: int | None = None


class SearchResponse(BaseModel):
    results: list[int]


# ---------------------------------------------------------------------------
# Startup: load model, products, and build FAISS index
# ---------------------------------------------------------------------------
@app.on_event("startup")
def startup():
    global model, index, product_ids

    logger.info("Loading SentenceTransformer model '%s' ...", MODEL_NAME)
    model = SentenceTransformer(MODEL_NAME)

    logger.info("Reading products from '%s' ...", PRODUCTS_CSV)
    if not os.path.exists(PRODUCTS_CSV):
        logger.error("Products CSV not found at '%s'. Run export_products.py first.", PRODUCTS_CSV)
        raise FileNotFoundError(f"{PRODUCTS_CSV} not found")

    df = pd.read_csv(PRODUCTS_CSV)
    df = df.fillna("")
    logger.info("Loaded %d products.", len(df))

    # Combine name + description for richer embeddings
    texts = (df["name"] + " " + df["description"]).tolist()
    product_ids = df["id"].values.astype(np.int64)

    logger.info("Generating embeddings for %d products (this may take a minute) ...", len(texts))
    embeddings = model.encode(texts, show_progress_bar=True, normalize_embeddings=True)
    embeddings = np.array(embeddings, dtype=np.float32)

    # Build FAISS index (Inner Product on normalized vectors == cosine similarity)
    dim = embeddings.shape[1]
    index = faiss.IndexFlatIP(dim)
    index.add(embeddings)
    logger.info("FAISS index built: %d vectors, dimension %d.", index.ntotal, dim)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/health")
def health():
    return {
        "status": "ok",
        "products_indexed": int(index.ntotal) if index else 0,
    }


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest):
    if not req.query or not req.query.strip():
        raise HTTPException(status_code=400, detail="Query must not be empty.")

    k = req.top_k or TOP_K

    # Embed query
    query_vec = model.encode([req.query], normalize_embeddings=True)
    query_vec = np.array(query_vec, dtype=np.float32)

    # Search
    distances, indices = index.search(query_vec, k)

    # Map FAISS indices back to Magento product IDs
    result_ids = [int(product_ids[i]) for i in indices[0] if i >= 0]

    logger.info("Query: '%s' -> %d results", req.query, len(result_ids))
    return SearchResponse(results=result_ids)
