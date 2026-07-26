# 🤖 Smart Customer Support Agent

An **AI-powered multi-agent customer support system** for e-commerce, built with FastAPI, LangGraph, Google Gemini, ChromaDB, and real-time WebSocket chat.

> This is NOT a simple chatbot. It's a production-quality system with intent classification, RAG-powered knowledge retrieval, sentiment analysis, automated actions (order tracking, refund processing), and smart escalation to human agents.

![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green)
![LangGraph](https://img.shields.io/badge/LangGraph-0.4-purple)
![Gemini](https://img.shields.io/badge/Gemini-2.0_Flash-orange)

---

## ✨ Features

### 🧠 AI & Agent Capabilities
- **Multi-Agent Orchestration** — LangGraph state machine with 10 specialized nodes
- **Intent Classification** — Gemini LLM classifies into 8 intent categories
- **Entity Extraction** — spaCy NER + regex for order numbers, products, amounts
- **Sentiment Analysis** — DistilBERT model + rule-based anger detection (ALL CAPS, keywords)
- **RAG Knowledge Base** — Hybrid search (ChromaDB vector + BM25 keyword) with Reciprocal Rank Fusion
- **Conversation Memory** — Full chat history for context-aware responses
- **Smart Escalation** — Auto-escalates on anger, legal threats, or unresolvable issues

### 🛒 Automated Actions
- **Order Tracking** — Real-time status lookup with delay detection
- **Refund Processing** — 6-step policy-aware flow with return window validation
- **Product Q&A** — RAG-powered answers from product catalog + FAQs
- **Ticket Creation** — AI-generated summaries with priority classification

### 💬 Customer Chat UI
- Real-time WebSocket messaging with typing indicators
- Quick reply buttons, satisfaction rating, customer profile selector
- Premium dark theme with glassmorphism and smooth animations

### 📊 Admin Dashboard
- Live stat cards with animated counters
- Canvas-based charts (intent donut + resolution trends)
- Ticket management with assign/resolve actions
- Conversation logs with detail view modal

---

## 🏗️ Architecture

```
┌─────────────────┐     ┌──────────────────────────────────┐     ┌─────────────┐
│  Customer Chat   │◄───►│      FastAPI + WebSocket          │     │   SQLite DB  │
│  (WebSocket)     │     │                                    │◄───►│  (Orders,    │
├─────────────────┤     │  ┌──────────────────────────────┐  │     │  Customers,  │
│  Admin Dashboard │◄───►│  │     LangGraph Agent Graph     │  │     │  Tickets)    │
│  (REST API)      │     │  │                                │  │     └─────────────┘
└─────────────────┘     │  │  Intent ─► Sentiment ─► Route  │  │     ┌─────────────┐
                         │  │       ▼         ▼        ▼     │  │     │  ChromaDB    │
                         │  │  Order    Refund   Product  │  │◄───►│  (Products,   │
                         │  │  Tracker  Agent    QA (RAG) │  │     │  FAQs,        │
                         │  │       ▼         ▼        ▼     │  │     │  Policies)    │
                         │  │       Check Escalation         │  │     └─────────────┘
                         │  └──────────────────────────────┘  │
                         └──────────────────────────────────┘
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI (Python 3.12) |
| Agent Orchestration | LangGraph (stateful multi-agent graph) |
| LLM | Google Gemini 2.0 Flash |
| Intent & NER | Gemini + spaCy + regex |
| Vector DB | ChromaDB (semantic search) |
| Keyword Search | BM25 via rank_bm25 |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2) |
| Sentiment | DistilBERT (HuggingFace transformers) |
| Database | SQLite (SQLAlchemy ORM) |
| Frontend | Vanilla HTML + CSS + JavaScript |
| Real-time | WebSocket (FastAPI) |

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Google Gemini API key ([Get one free](https://aistudio.google.com/))

### Setup

```bash
# 1. Clone the repository
git clone <repo-url>
cd smart-support-agent

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Download spaCy model
python -m spacy download en_core_web_sm

# 5. Configure environment
# Edit .env and add your GEMINI_API_KEY
# (a .env file is already created with placeholders)

# 6. Start the application
python run.py
```

### Access
- 📱 **Chat UI**: [http://localhost:8000](http://localhost:8000)
- 📊 **Admin Dashboard**: [http://localhost:8000/admin](http://localhost:8000/admin)
- 💚 **Health Check**: [http://localhost:8000/api/health](http://localhost:8000/api/health)

---

## 📁 Project Structure

```
smart-support-agent/
├── backend/
│   ├── main.py                    # FastAPI app entry point
│   ├── config.py                  # Settings, API keys, currency config
│   ├── database.py                # SQLAlchemy engine & session
│   ├── models.py                  # 7 ORM models
│   ├── seed_data.py               # Sample data seeder
│   ├── agents/
│   │   ├── graph.py               # LangGraph state machine
│   │   ├── state.py               # AgentState TypedDict
│   │   ├── intent_router.py       # Intent classification + NER
│   │   ├── order_tracker.py       # Order status lookup
│   │   ├── refund_agent.py        # Return/refund processing
│   │   ├── product_qa.py          # RAG-powered product Q&A
│   │   ├── escalation_agent.py    # Human escalation handler
│   │   └── sentiment.py           # Sentiment analysis
│   ├── knowledge/
│   │   ├── knowledge_base.py      # Hybrid search engine
│   │   ├── indexer.py             # Knowledge base indexer
│   │   └── data/                  # Products, FAQs, policies, tickets
│   ├── routes/
│   │   ├── chat.py                # WebSocket endpoint
│   │   ├── admin.py               # REST API for dashboard
│   │   └── health.py              # Health check
│   └── tools/                     # DB operation functions
├── frontend/
│   ├── index.html                 # Customer chat page
│   ├── admin.html                 # Admin dashboard
│   ├── css/                       # Stylesheets
│   └── js/                        # Client-side scripts
├── requirements.txt
├── .env                           # API keys (not committed)
├── .env.example                   # Example environment file
├── run.py                         # One-command startup
└── README.md
```

---

## 🧪 Demo Scenarios

| # | Scenario | Expected Behavior |
|---|---|---|
| 1 | "Where is my order?" | Finds most recent order, returns status |
| 2 | "Track order ORD-1005" | Looks up specific order with tracking |
| 3 | "I want to return the headphones" | Checks return policy, processes if eligible |
| 4 | "Return after 20 days (electronics)" | Explains 15-day policy, offers alternatives |
| 5 | "Is the Sony headphone good for gym?" | RAG answer from product catalog |
| 6 | "THIS IS TERRIBLE SERVICE!!!" | Sentiment detection → escalation |
| 7 | Multi-turn: "Track order" → "Refund it" | Uses conversation context |
| 8 | Admin dashboard | Stats, charts, tickets, conversations |

---

## ⚙️ Configuration

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | (required) | Google Gemini API key |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Gemini model to use |
| `CURRENCY` | `INR` | Currency: `INR` or `USD` |
| `HOST` | `0.0.0.0` | Server host |
| `PORT` | `8000` | Server port |

---

## 📄 License

This project is for educational and portfolio purposes.
