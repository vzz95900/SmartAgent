"""
Knowledge Base Indexer — Loads JSON data files and indexes them into ChromaDB + BM25.
Idempotent: skips indexing if collections already have data.
"""

import json
import os
from backend.knowledge.knowledge_base import KnowledgeBase
from backend.config import settings, get_currency_symbol


def _get_data_path(filename: str) -> str:
    """Get absolute path to a data file."""
    return os.path.join(os.path.dirname(__file__), "data", filename)


def _load_json(filename: str) -> list[dict]:
    """Load a JSON data file."""
    filepath = _get_data_path(filename)
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def index_products(kb: KnowledgeBase):
    """Index products into the knowledge base."""
    products = _load_json("products.json")
    currency = settings.CURRENCY
    symbol = get_currency_symbol()

    documents = []
    metadatas = []
    ids = []

    for product in products:
        # Build a rich text document for each product
        price = product.get(f"price_{currency.lower()}", product.get("price_inr", 0))
        doc = (
            f"Product: {product['name']}\n"
            f"Category: {product['category']}\n"
            f"Price: {symbol}{price:,.2f}\n"
            f"Description: {product['description']}\n"
            f"Specifications: {product['specs']}\n"
            f"In Stock: {'Yes' if product['in_stock'] else 'No - Out of Stock'}\n"
            f"Tags: {', '.join(product.get('tags', []))}"
        )
        documents.append(doc)
        metadatas.append({
            "source": "products",
            "product_id": product["id"],
            "name": product["name"],
            "category": product["category"],
            "in_stock": str(product["in_stock"]),
        })
        ids.append(product["id"])

    kb.add_documents("products", documents, metadatas, ids)
    print(f"    ✓ Indexed {len(documents)} products")


def index_faqs(kb: KnowledgeBase):
    """Index FAQs into the knowledge base."""
    faqs = _load_json("faqs.json")

    documents = []
    metadatas = []
    ids = []

    for faq in faqs:
        doc = f"Question: {faq['question']}\nAnswer: {faq['answer']}"
        documents.append(doc)
        metadatas.append({"source": "faqs", "faq_id": faq["id"]})
        ids.append(faq["id"])

    kb.add_documents("faqs", documents, metadatas, ids)
    print(f"    ✓ Indexed {len(documents)} FAQs")


def index_policies(kb: KnowledgeBase):
    """Index policies into the knowledge base."""
    policies = _load_json("policies.json")

    documents = []
    metadatas = []
    ids = []

    for policy in policies:
        doc = f"Policy: {policy['title']}\n\n{policy['content']}"
        documents.append(doc)
        metadatas.append({
            "source": "policies",
            "policy_id": policy["id"],
            "title": policy["title"],
        })
        ids.append(policy["id"])

    kb.add_documents("policies", documents, metadatas, ids)
    print(f"    ✓ Indexed {len(documents)} policies")


def index_past_tickets(kb: KnowledgeBase):
    """Index past resolved tickets into the knowledge base."""
    tickets = _load_json("past_tickets.json")

    documents = []
    metadatas = []
    ids = []

    for ticket in tickets:
        doc = (
            f"Category: {ticket['category']}\n"
            f"Priority: {ticket['priority']}\n"
            f"Customer Issue: {ticket['customer_issue']}\n"
            f"Resolution: {ticket['resolution']}\n"
            f"Agent Notes: {ticket['agent_notes']}\n"
            f"Outcome: {ticket['outcome']}"
        )
        documents.append(doc)
        metadatas.append({
            "source": "past_tickets",
            "ticket_id": ticket["id"],
            "category": ticket["category"],
            "priority": ticket["priority"],
            "outcome": ticket["outcome"],
        })
        ids.append(ticket["id"])

    kb.add_documents("past_tickets", documents, metadatas, ids)
    print(f"    ✓ Indexed {len(documents)} past tickets")


def index_knowledge_base():
    """
    Main indexing function. Indexes all data into ChromaDB + BM25.
    Idempotent: skips if collections already have data.
    """
    kb = KnowledgeBase.get_instance()

    if kb.is_indexed():
        counts = {name: kb.get_collection_count(name) for name in kb.collections}
        print(f"  ✓ Knowledge base already indexed: {counts}")
        # Still build BM25 indexes from ChromaDB data
        _rebuild_bm25_indexes(kb)
        return

    print("  ⏳ Indexing knowledge base...")
    index_products(kb)
    index_faqs(kb)
    index_policies(kb)
    index_past_tickets(kb)

    counts = {name: kb.get_collection_count(name) for name in kb.collections}
    print(f"  ✓ Knowledge base indexed: {counts}")


def _rebuild_bm25_indexes(kb: KnowledgeBase):
    """Rebuild BM25 indexes from existing ChromaDB data (for restart scenarios)."""
    from rank_bm25 import BM25Okapi

    for name, collection in kb.collections.items():
        count = collection.count()
        if count == 0:
            continue

        # Fetch all documents from ChromaDB
        results = collection.get(include=["documents"])
        if results["documents"]:
            documents = results["documents"]
            ids = results["ids"]

            tokenized_docs = [doc.lower().split() for doc in documents]
            kb.bm25_indexes[name] = BM25Okapi(tokenized_docs)
            kb.bm25_documents[name] = documents
            kb.bm25_doc_ids[name] = ids

    print("  ✓ BM25 indexes rebuilt from ChromaDB data")
