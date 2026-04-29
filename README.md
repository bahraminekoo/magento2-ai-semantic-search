# AI Semantic Search for Magento 2

> Replace Magento's keyword search with AI-powered semantic search that understands shopper intent — not just keywords.

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![Magento](https://img.shields.io/badge/Magento-2.4.8-f46f25?logo=magento&logoColor=white)
![FAISS](https://img.shields.io/badge/FAISS-Vector_Search-4285F4)
![License](https://img.shields.io/badge/License-MIT-green)

---

## The Problem

Traditional ecommerce search is keyword-based. A shopper searching **"lightweight jacket for hiking"** gets zero results if no product title contains those exact words — even when the catalog has dozens of relevant items.

This directly hurts conversion rates and revenue.

## The Solution

This project replaces Magento's default search engine with an **AI semantic search** system that:

1. **Encodes every product** (name + description) into a dense vector embedding using [SentenceTransformers](https://www.sbert.net/)
2. **Indexes vectors** in a [FAISS](https://github.com/facebookresearch/faiss) similarity index for sub-millisecond retrieval
3. **Intercepts Magento search queries** via an `around` plugin on `SearchInterface::search()`
4. **Returns products ranked by semantic relevance** — understanding meaning, not just matching words
5. **Falls back gracefully** to the default search engine if the AI service is unavailable

---

## Architecture

```
┌──────────────┐     ┌──────────────────────┐     ┌─────────────────────────┐
│   Storefront │     │     Magento 2         │     │   AI Search Service     │
│   (Browser)  │────>│                       │     │   (FastAPI + FAISS)     │
│              │     │  SearchInterface       │     │                         │
│  "hiking     │     │       │               │     │  ┌───────────────────┐  │
│   jacket"    │     │       ▼               │     │  │ SentenceTransformer│  │
│              │     │  AiSearchPlugin ──────────>│  │ (all-MiniLM-L6-v2)│  │
│              │     │  (around plugin)      │     │  └────────┬──────────┘  │
│              │     │       │               │     │           │             │
│              │<────│  Ranked product IDs   │<────│  ┌────────▼──────────┐  │
│              │     │  applied to collection │     │  │  FAISS IndexFlatIP│  │
│              │     │                       │     │  │  (cosine similarity)│ │
└──────────────┘     └──────────────────────┘     │  └───────────────────┘  │
                                                   └─────────────────────────┘
```

### Request Flow

1. Shopper types a query in the Magento search bar
2. Magento dispatches `SearchInterface::search($searchCriteria)`
3. `AiSearchPlugin::aroundSearch()` intercepts the call
4. Plugin extracts the search term and sends it to the FastAPI service via HTTP
5. FastAPI encodes the query → searches FAISS index → returns ranked product IDs
6. Plugin constructs a `SearchResultInterface` with `Document` items for each product ID
7. Magento applies the result to the product collection (`WHERE entity_id IN (...)`, `ORDER BY FIELD(...)`)
8. Storefront renders semantically relevant products

**Fallback**: If the AI service is down, times out, or returns an error, the plugin transparently falls back to Magento's default search engine. Zero downtime risk.

---

## Key Features

- **Semantic understanding** — matches meaning, not just keywords ("warm winter coat" finds "insulated parka")
- **Sub-second latency** — FAISS vector search returns results in ~50ms on CPU
- **Automatic fallback** — gracefully degrades to default search if AI service is unavailable
- **Admin-configurable** — enable/disable, set API URL, top-K results, and timeout from Magento admin
- **Zero core modifications** — uses Magento's native plugin (interceptor) system
- **Production-ready architecture** — decoupled microservice, configurable via environment variables

---

## Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **AI Service** | Python 3.12, FastAPI | High-performance async API server |
| **Embeddings** | SentenceTransformers (`all-MiniLM-L6-v2`) | Encode text into 384-dim dense vectors |
| **Vector Search** | FAISS (`IndexFlatIP`) | Cosine similarity search over product embeddings |
| **Ecommerce** | Magento 2.4.8 (PHP 8.3) | Enterprise ecommerce platform |
| **Integration** | Magento Around Plugin | Intercept search without modifying core |
| **HTTP Client** | Guzzle | Magento → AI service communication |
| **Data Export** | MySQL + pandas | Extract product catalog for embedding |

---

## Quick Start

### 1. AI Search Service

```bash
cd ai-service

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# (Optional) Export your own product catalog
cp .env.example .env
# Edit .env with your Magento DB credentials
python export_products.py

# Start the service (uses included sample data by default)
uvicorn main:app --host 0.0.0.0 --port 8000
```

Test it:
```bash
# Health check
curl http://localhost:8000/health

# Search
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "lightweight jacket for hiking", "top_k": 5}'
```

### 2. Magento Module

```bash
# Copy module to Magento
cp -r magento-module/ /path/to/magento/app/code/AiSearch/SemanticSearch/

# Enable and install
cd /path/to/magento
php bin/magento module:enable AiSearch_SemanticSearch
php bin/magento setup:upgrade
php bin/magento cache:flush
```

### 3. Configure in Admin

Navigate to **Stores → Configuration → Catalog → Catalog → AI Semantic Search**:

| Setting | Default | Description |
|---------|---------|-------------|
| Enable AI Semantic Search | Yes | Toggle AI search on/off |
| AI Service API URL | `http://127.0.0.1:8000` | FastAPI service endpoint |
| Top-K Results | 10 | Max products returned |
| Request Timeout | 5 seconds | Fallback trigger threshold |

<!-- TODO: Add screenshot of admin configuration panel -->

---

## API Reference

### `GET /health`

Returns service status and number of indexed products.

```json
{
  "status": "ok",
  "products_indexed": 2040
}
```

### `POST /search`

Performs semantic search against the product catalog.

**Request:**
```json
{
  "query": "yoga mat for beginners",
  "top_k": 5
}
```

**Response:**
```json
{
  "results": [21, 24, 22, 8, 17]
}
```

Returns Magento product entity IDs ranked by semantic relevance (cosine similarity).

---

## Project Structure

```
magento2-ai-semantic-search/
├── ai-service/
│   ├── main.py                 # FastAPI app — model loading, FAISS index, /search endpoint
│   ├── export_products.py      # Export Magento product catalog to CSV
│   ├── requirements.txt        # Python dependencies
│   ├── products.sample.csv     # 20 sample products for quick demo
│   └── .env.example            # Environment variable template
├── magento-module/
│   ├── registration.php        # Magento module registration
│   ├── Helper/Config.php       # Admin config helper (enabled, API URL, top-K, timeout)
│   ├── Plugin/AiSearchPlugin.php  # Around plugin — intercepts SearchInterface::search()
│   └── etc/
│       ├── module.xml          # Module declaration & dependencies
│       ├── di.xml              # Plugin declaration
│       ├── config.xml          # Default config values
│       └── adminhtml/
│           └── system.xml      # Admin panel configuration fields
├── .gitignore
├── LICENSE
└── README.md
```

---

## Performance

Tested with Magento 2 sample data catalog (~2,040 products):

| Metric | Value |
|--------|-------|
| Index build time | ~15s (CPU, first startup) |
| Search latency | ~50ms per query |
| Model | `all-MiniLM-L6-v2` (384 dimensions) |
| Index type | `IndexFlatIP` (exact cosine similarity) |
| Memory footprint | ~200MB (model + index) |

For larger catalogs (100K+ products), consider using `IndexIVFFlat` for approximate nearest neighbors.

---

## License

MIT — see [LICENSE](LICENSE).
