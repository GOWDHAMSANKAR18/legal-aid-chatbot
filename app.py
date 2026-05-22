from flask import Flask, render_template, request, jsonify, session
from src.helper import download_hugging_face_embeddings
from src.prompt import system_prompt
from langchain_pinecone import PineconeVectorStore
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from dotenv import load_dotenv
import os
import uuid
import json
from datetime import datetime

# ── Load environment variables ───────────────────────────────────────────────
load_dotenv()

PINECONE_API_KEY = os.environ.get('PINECONE_API_KEY')
GROQ_API_KEY     = os.environ.get('GROQ_API_KEY')

os.environ["PINECONE_API_KEY"] = PINECONE_API_KEY

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', os.urandom(24))

# ── Conversation persistence ─────────────────────────────────────────────────
CONVERSATIONS_FILE = os.path.join(os.path.dirname(__file__), "conversations.json")

def load_conversations():
    if os.path.exists(CONVERSATIONS_FILE):
        with open(CONVERSATIONS_FILE, "r") as f:
            return json.load(f)
    return {}

def save_conversations(convs):
    with open(CONVERSATIONS_FILE, "w") as f:
        json.dump(convs, f)

conversations = load_conversations()

# Per-session chat history (list of LangChain messages)
chat_histories = {}

# ── Load embeddings & connect to Pinecone ────────────────────────────────────
print("Loading HuggingFace embeddings...")
embeddings = download_hugging_face_embeddings()

print("Connecting to Pinecone vector store...")
docsearch = PineconeVectorStore.from_existing_index(
    index_name="legalbot",
    embedding=embeddings
)
retriever = docsearch.as_retriever(search_type="similarity", search_kwargs={"k": 3})

# ── LLM ──────────────────────────────────────────────────────────────────────
print("Initialising Groq LLM (llama-3.3-70b-versatile)...")
llm = ChatGroq(
    model="llama-3.3-70b-versatile",
    temperature=0.4,
    max_tokens=1024,
    api_key=GROQ_API_KEY,
)

# ── Prompt ───────────────────────────────────────────────────────────────────
prompt = ChatPromptTemplate.from_messages([
    ("system", system_prompt),
    MessagesPlaceholder(variable_name="chat_history"),
    ("human", "{question}"),
])

chain = prompt | llm | StrOutputParser()

# ── Routes ────────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():
    data       = request.get_json(force=True)
    user_msg   = data.get("message", "").strip()
    session_id = data.get("session_id") or session.get("session_id")

    if not session_id:
        session_id = str(uuid.uuid4())
    session["session_id"] = session_id

    if not user_msg:
        return jsonify({"answer": "Please enter a question.", "session_id": session_id}), 400

    history = chat_histories.setdefault(session_id, [])

    # Retrieve context
    docs    = retriever.invoke(user_msg)
    context = "\n\n".join(d.page_content for d in docs)

    try:
        answer = chain.invoke({
            "context":      context,
            "chat_history": history,
            "question":     user_msg,
        })
    except Exception as e:
        answer = f"An error occurred: {str(e)}"

    # Update in-memory history
    history.append(HumanMessage(content=user_msg))
    history.append(AIMessage(content=answer))

    # Persist to disk
    if session_id not in conversations:
        conversations[session_id] = {
            "title":      user_msg[:50],
            "created_at": datetime.now().isoformat(),
            "messages":   []
        }
    conversations[session_id]["messages"].append({"role": "user", "content": user_msg})
    conversations[session_id]["messages"].append({"role": "bot",  "content": answer})
    save_conversations(conversations)

    return jsonify({"answer": answer, "session_id": session_id})


@app.route("/conversations", methods=["GET"])
def list_conversations():
    summary = [
        {"id": sid, "title": c["title"], "created_at": c["created_at"]}
        for sid, c in sorted(conversations.items(), key=lambda x: x[1]["created_at"], reverse=True)
    ]
    return jsonify(summary)


@app.route("/conversations/<conv_id>", methods=["GET"])
def get_conversation(conv_id):
    conv = conversations.get(conv_id)
    if not conv:
        return jsonify({"error": "Not found"}), 404
    return jsonify({"session_id": conv_id, "messages": conv["messages"]})


@app.route("/conversations", methods=["POST"])
def new_conversation():
    return jsonify({"session_id": str(uuid.uuid4())})


@app.route("/conversations/<conv_id>", methods=["DELETE"])
def delete_conversation(conv_id):
    if conv_id in conversations:
        del conversations[conv_id]
        chat_histories.pop(conv_id, None)
        save_conversations(conversations)
    return jsonify({"ok": True})


@app.route("/conversations/<conv_id>/rename", methods=["POST"])
def rename_conversation(conv_id):
    title = request.get_json(force=True).get("title", "").strip()
    if conv_id in conversations and title:
        conversations[conv_id]["title"] = title[:80]
        save_conversations(conversations)
    return jsonify({"ok": True})


@app.route("/conversations/<conv_id>/pin", methods=["POST"])
def pin_conversation(conv_id):
    if conv_id in conversations:
        conversations[conv_id]["pinned"] = not conversations[conv_id].get("pinned", False)
        save_conversations(conversations)
        return jsonify({"pinned": conversations[conv_id]["pinned"]})
    return jsonify({"error": "Not found"}), 404


if __name__ == "__main__":
    print("Legal Aid Chatbot is running -> http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)
