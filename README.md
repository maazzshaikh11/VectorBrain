# Vector Brain

Vector Brain is a multi-document RAG (Retrieval-Augmented Generation) research assistant that allows users to upload, process, and query multiple PDF documents using semantic search with PostgreSQL (pgvector) and LLM-based answer generation.

---

## System Architecture

Vector Brain is built around a modular four-layer pipeline:

### 1. Docling Ingestion

Uploaded PDF documents are parsed using Docling. OCR is intentionally disabled because the application targets digital, text-based PDFs. This significantly reduces document processing time while maintaining accurate text extraction.

### 2. Sentence-Transformers Embedding

The extracted text is split into chunks of approximately 400 tokens with a 50-token overlap. Each chunk is converted into a 384-dimensional embedding using the `all-MiniLM-L6-v2` model from the `sentence-transformers` library.

### 3. pgvector Retrieval

Embeddings and document metadata (filename and page number) are stored in PostgreSQL using the `pgvector` extension. User queries are embedded using the same model, and cosine similarity search retrieves the five most relevant chunks across all uploaded documents.

### 4. Cerebras Generation

The retrieved context is combined with the user's question and sent to the Cerebras Cloud API. The model used is **gemma-4-31b**. Responses are streamed back to the frontend using Server-Sent Events (SSE), along with citations indicating the source document and page.

---

## Data Flow

### Ingestion Pipeline

```text
PDF Document
      │
      ▼
Docling (Text Extraction, OCR Disabled)
      │
      ▼
Chunking
      │
      ▼
Sentence Embeddings
      │
      ▼
PostgreSQL + pgvector
```

### Query Pipeline

```text
User Question
      │
      ▼
Question Embedding
      │
      ▼
Cosine Similarity Search (pgvector)
      │
      ▼
Top 5 Relevant Chunks
      │
      ▼
Prompt Construction
      │
      ▼
Cerebras (gemma-4-31b)
      │
      ▼
Streamed Answer + Source Citations
```

---

## Tech Stack

### Backend

- FastAPI
- PostgreSQL
- pgvector
- SQLAlchemy
- Docling
- Sentence Transformers
- Cerebras Cloud API

### Frontend

- Vue 3
- Vite
- JavaScript

---

## Project Structure

```text
vector-brain/
│
├── backend/
│   ├── app/
│   │   ├── db/
│   │   ├── routers/
│   │   ├── services/
│   │   └── main.py
│   ├── Dockerfile
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   ├── public/
│   └── package.json
│
├── docker-compose.yml
├── README.md
└── .env.example
```

---

## Local Setup

### 1. Clone the Repository

```bash
git clone <repository-url>
cd vector-brain
```

---

### 2. Configure Environment Variables

Copy the example environment files.

```bash
cp .env.example .env
cp backend/.env.example backend/.env
```

Configure the following variables.

```env
DATABASE_URL=postgresql://vectorbrain:vectorbrain@db:5432/vectorbrain
CEREBRAS_API_KEY=your_api_key
```

---

### 3. Start Backend and Database

```bash
docker compose up --build -d
```

This starts:

- PostgreSQL with pgvector on port **5432**
- FastAPI backend on port **8000**

---

### 4. Start the Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend will be available at:

```
http://localhost:5173
```

(or the next available port if 5173 is already in use.)

---

## API Endpoints

### Upload Document

```http
POST /api/upload
```

Accepts:

- Multipart form-data
- PDF document

Returns:

```json
{
  "id": 1,
  "filename": "sample.pdf",
  "total_pages": 8,
  "chunk_count": 22
}
```

---

### Chat

```http
POST /api/chat
```

Request

```json
{
  "question": "Summarize this document"
}
```

Response

```json
{
  "answer": "...",
  "sources": [
    {
      "filename": "sample.pdf",
      "page": 2
    }
  ]
}
```

---

## Features

- Multi-document PDF upload
- Semantic search across all uploaded documents
- PostgreSQL vector database using pgvector
- Fast document ingestion with Docling
- Automatic text chunking and embeddings
- Citation-aware responses
- Vue.js frontend
- Streaming responses using Server-Sent Events (SSE)

---

## Known Limitations

- Uses a single embedding model (`all-MiniLM-L6-v2`).
- No authentication or authorization.
- No multi-user isolation; all uploaded documents are shared.
- Chunk size and overlap are fixed in code.
- Cerebras free-tier rate limits may throttle frequent requests.
- OCR is intentionally disabled; scanned or image-based PDFs are not supported.

---

## Future Improvements

- User authentication
- Per-user document isolation
- Configurable chunk size and overlap
- Support for OCR on scanned PDFs
- Document deletion and management
- Conversation history
- Hybrid keyword + semantic retrieval
- Multiple embedding model support
- Support for additional document formats (DOCX, TXT, Markdown)