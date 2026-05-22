"""
train_vectordb.py
-----------------
Reads the cleaned legal dataset (data/legal_dataset_chunks.csv),
embeds every chunk with HuggingFace all-MiniLM-L6-v2, and upserts
them into a Pinecone 'legalbot' index (creates it if it doesn't exist).

Usage:
    python train_vectordb.py
"""

import os
import csv
import time
from dotenv import load_dotenv

# ── 0. Load .env ──────────────────────────────────────────────────────────────
load_dotenv()
PINECONE_API_KEY = os.environ.get("PINECONE_API_KEY")
os.environ["PINECONE_API_KEY"] = PINECONE_API_KEY

CHUNKS_CSV  = os.path.join("data", "legal_dataset_chunks.csv")
INDEX_NAME  = "legalbot"
DIMENSION   = 384                 # all-MiniLM-L6-v2 output size
BATCH_SIZE  = 64                  # upsert this many docs at once


# ── 1. Load chunks ────────────────────────────────────────────────────────────
print("\n" + "="*60)
print(" Legal Aid – Training Vector DB")
print("="*60)

print(f"\n[1/4] Loading chunks from {CHUNKS_CSV}…")
chunks = []
with open(CHUNKS_CSV, newline="", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        text = row["text"].strip()
        if text:
            chunks.append({"id": f"chunk-{row['chunk_id']}", "text": text})

print(f"      Chunks loaded : {len(chunks):,}")


# ── 2. Load embedding model ───────────────────────────────────────────────────
print("\n[2/4] Loading HuggingFace embedding model (all-MiniLM-L6-v2)…")
from langchain_community.embeddings import HuggingFaceEmbeddings

embeddings_model = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2"
)
print("      Model loaded ✓")


# ── 3. Pinecone setup (REST client, no gRPC) ──────────────────────────────────
print("\n[3/4] Setting up Pinecone index…")
import pinecone as _pinecone
from pinecone import ServerlessSpec

pc = _pinecone.Pinecone(api_key=PINECONE_API_KEY)

existing = [idx.name for idx in pc.list_indexes()]
if INDEX_NAME not in existing:
    print(f"      Creating index '{INDEX_NAME}' (dim={DIMENSION}, cosine)…")
    pc.create_index(
        name=INDEX_NAME,
        dimension=DIMENSION,
        metric="cosine",
        spec=ServerlessSpec(cloud="aws", region="us-east-1"),
    )
    print("      Waiting for index to become ready…")
    while True:
        status = pc.describe_index(INDEX_NAME).status
        if status.get("ready"):
            break
        time.sleep(5)
    print(f"      Index '{INDEX_NAME}' created and ready ✓")
else:
    print(f"      Index '{INDEX_NAME}' already exists ✓")


# ── 4. Embed & upsert in batches using langchain_pinecone ─────────────────────
print(f"\n[4/4] Embedding & upserting {len(chunks):,} chunks "
      f"in batches of {BATCH_SIZE}…")

from langchain_pinecone import PineconeVectorStore
from langchain_core.documents import Document

total   = len(chunks)
upserted = 0
store   = None

for i in range(0, total, BATCH_SIZE):
    batch = chunks[i : i + BATCH_SIZE]
    docs  = [Document(page_content=c["text"], metadata={"chunk_id": c["id"]})
             for c in batch]

    if store is None:
        store = PineconeVectorStore.from_documents(
            documents=docs,
            embedding=embeddings_model,
            index_name=INDEX_NAME,
        )
    else:
        store.add_documents(docs)

    upserted += len(batch)
    pct = 100 * upserted / total
    print(f"      Upserted {upserted:,}/{total:,}  ({pct:.1f}%)…", end="\r")

print(f"\n      ✓ All {upserted:,} chunks indexed successfully!")


# ── Done ──────────────────────────────────────────────────────────────────────
print("\n" + "="*60)
print(" Training Complete!")
print("="*60)
print(f"  Pinecone index : {INDEX_NAME}")
print(f"  Chunks indexed : {upserted:,}")
print(f"  Dimensions     : {DIMENSION}")
print(f"\n  app.py is already set to use '{INDEX_NAME}'.")
print(f"  Run:  python app.py   to start the chatbot.\n")
