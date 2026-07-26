"""
Knowledge Base module — ChromaDB + BM25 Hybrid Search.
Provides semantic + keyword search with Reciprocal Rank Fusion (RRF).
"""

import os
import json
import numpy as np
from typing import Optional

import chromadb
from sentence_transformers import SentenceTransformer
from rank_bm25 import BM25Okapi

from backend.config import settings


class KnowledgeBase:
    """
    Hybrid search engine combining ChromaDB (vector/semantic) and BM25 (keyword).
    Uses Reciprocal Rank Fusion (RRF) to merge results from both methods.
    """

    _instance: Optional["KnowledgeBase"] = None

    def __init__(self):
        print("  ⏳ Loading embedding model (all-MiniLM-L6-v2)...")
        self.embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
        print("  ✓ Embedding model loaded")

        # Initialize ChromaDB persistent client
        self.chroma_client = chromadb.PersistentClient(path=settings.CHROMA_DB_PATH)

        # Collections for different document types
        self.collections = {
            "products": self.chroma_client.get_or_create_collection(
                name="products",
                metadata={"hnsw:space": "cosine"},
            ),
            "faqs": self.chroma_client.get_or_create_collection(
                name="faqs",
                metadata={"hnsw:space": "cosine"},
            ),
            "policies": self.chroma_client.get_or_create_collection(
                name="policies",
                metadata={"hnsw:space": "cosine"},
            ),
            "past_tickets": self.chroma_client.get_or_create_collection(
                name="past_tickets",
                metadata={"hnsw:space": "cosine"},
            ),
        }

        # BM25 indexes — built during indexing
        self.bm25_indexes: dict[str, BM25Okapi] = {}
        self.bm25_documents: dict[str, list[str]] = {}
        self.bm25_doc_ids: dict[str, list[str]] = {}

    @classmethod
    def get_instance(cls) -> "KnowledgeBase":
        """Singleton pattern — reuse the same instance across the app."""
        if cls._instance is None:
            cls._instance = KnowledgeBase()
        return cls._instance

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for a list of texts."""
        embeddings = self.embedding_model.encode(texts, show_progress_bar=False)
        return embeddings.tolist()

    def add_documents(
        self,
        collection_name: str,
        documents: list[str],
        metadatas: list[dict],
        ids: list[str],
    ):
        """Add documents to both ChromaDB and BM25 index."""
        # Add to ChromaDB
        collection = self.collections[collection_name]
        embeddings = self.embed(documents)

        # ChromaDB has a batch size limit, so we chunk
        batch_size = 100
        for i in range(0, len(documents), batch_size):
            end = min(i + batch_size, len(documents))
            collection.upsert(
                ids=ids[i:end],
                embeddings=embeddings[i:end],
                documents=documents[i:end],
                metadatas=metadatas[i:end],
            )

        # Build BM25 index
        tokenized_docs = [doc.lower().split() for doc in documents]
        self.bm25_indexes[collection_name] = BM25Okapi(tokenized_docs)
        self.bm25_documents[collection_name] = documents
        self.bm25_doc_ids[collection_name] = ids

    def _vector_search(
        self, query: str, collection_name: str, top_k: int = 10
    ) -> list[tuple[str, str, float]]:
        """
        Search ChromaDB using vector similarity.
        Returns list of (doc_id, document_text, distance).
        """
        collection = self.collections[collection_name]
        if collection.count() == 0:
            return []

        query_embedding = self.embed([query])
        results = collection.query(
            query_embeddings=query_embedding,
            n_results=min(top_k, collection.count()),
            include=["documents", "distances"],
        )

        output = []
        if results["ids"] and results["ids"][0]:
            for doc_id, doc, dist in zip(
                results["ids"][0], results["documents"][0], results["distances"][0]
            ):
                output.append((doc_id, doc, dist))

        return output

    def _bm25_search(
        self, query: str, collection_name: str, top_k: int = 10
    ) -> list[tuple[str, str, float]]:
        """
        Search using BM25 keyword matching.
        Returns list of (doc_id, document_text, score).
        """
        if collection_name not in self.bm25_indexes:
            return []

        bm25 = self.bm25_indexes[collection_name]
        tokenized_query = query.lower().split()
        scores = bm25.get_scores(tokenized_query)

        # Get top_k indices
        top_indices = np.argsort(scores)[::-1][:top_k]

        output = []
        for idx in top_indices:
            if scores[idx] > 0:  # Only include relevant results
                doc_id = self.bm25_doc_ids[collection_name][idx]
                doc = self.bm25_documents[collection_name][idx]
                output.append((doc_id, doc, float(scores[idx])))

        return output

    def hybrid_search(
        self, query: str, collection_name: str, top_k: int = 5, rrf_k: int = 60
    ) -> list[str]:
        """
        Hybrid search combining ChromaDB vector search + BM25 keyword search.
        Uses Reciprocal Rank Fusion (RRF) to merge results.

        RRF score = sum(1 / (k + rank)) for each result across both methods.

        Args:
            query: Search query string
            collection_name: Which collection to search
            top_k: Number of results to return
            rrf_k: RRF constant (default 60, standard in literature)

        Returns:
            List of document strings, ranked by RRF score
        """
        # Get results from both methods
        vector_results = self._vector_search(query, collection_name, top_k=top_k * 2)
        bm25_results = self._bm25_search(query, collection_name, top_k=top_k * 2)

        # Calculate RRF scores
        rrf_scores: dict[str, float] = {}
        doc_map: dict[str, str] = {}  # doc_id -> document text

        # Score vector results
        for rank, (doc_id, doc, _) in enumerate(vector_results):
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0) + 1.0 / (rrf_k + rank + 1)
            doc_map[doc_id] = doc

        # Score BM25 results
        for rank, (doc_id, doc, _) in enumerate(bm25_results):
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0) + 1.0 / (rrf_k + rank + 1)
            doc_map[doc_id] = doc

        # Sort by RRF score (descending)
        sorted_ids = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)

        # Return top_k document texts
        return [doc_map[doc_id] for doc_id in sorted_ids[:top_k]]

    def search(
        self,
        query: str,
        collection_names: list[str] | None = None,
        top_k: int = 5,
    ) -> list[str]:
        """
        Search across one or more collections.

        Args:
            query: Search query
            collection_names: List of collections to search. If None, searches all.
            top_k: Number of results per collection

        Returns:
            Merged list of relevant documents
        """
        if collection_names is None:
            collection_names = list(self.collections.keys())

        all_results = []
        for name in collection_names:
            results = self.hybrid_search(query, name, top_k=top_k)
            all_results.extend(results)

        return all_results

    def get_collection_count(self, collection_name: str) -> int:
        """Get the number of documents in a collection."""
        return self.collections[collection_name].count()

    def is_indexed(self) -> bool:
        """Check if all collections have been indexed."""
        return all(
            self.collections[name].count() > 0
            for name in self.collections
        )
