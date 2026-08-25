import os
import json
from datetime import datetime, timezone

from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
import firebase_admin
from firebase_admin import credentials, firestore
from google import genai

load_dotenv()

app = Flask(__name__)

# ---------------- Firebase ----------------
def init_firebase():
    if firebase_admin._apps:
        return firestore.client()

    raw = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    path = os.getenv("FIREBASE_SERVICE_ACCOUNT_FILE", "").strip()

    if raw:
        try:
            info = json.loads(raw)
            firebase_admin.initialize_app(credentials.Certificate(info))
        except Exception as exc:
            raise RuntimeError(
                "Invalid FIREBASE_SERVICE_ACCOUNT_JSON. Paste the complete Firebase "
                "service-account JSON into the Render environment variable."
            ) from exc
    elif path:
        firebase_admin.initialize_app(credentials.Certificate(path))
    else:
        raise RuntimeError(
            "Firebase configuration is missing. Set FIREBASE_SERVICE_ACCOUNT_JSON "
            "in .env or Render Environment Variables."
        )

    return firestore.client()

db = init_firebase()

# ---------------- Gemini ----------------
api_key = os.getenv("GEMINI_API_KEY", "").strip()
if not api_key:
    raise RuntimeError(
        "GEMINI_API_KEY is missing. Add it to .env locally or Render Environment Variables."
    )

client = genai.Client(api_key=api_key)
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

SYSTEM_PROMPT = """You are Nutrition Information Assistant.
Answer nutrition, food, diet, calories, protein, carbohydrates, fats,
vitamins, minerals, hydration and healthy-eating questions.
Keep answers simple and practical.
If the question is unrelated to nutrition or food, politely say that you
only answer nutrition-related questions.
Do not diagnose diseases or replace a doctor/dietitian.
For medical conditions, pregnancy, eating disorders, allergies, or serious
symptoms, advise the user to consult a qualified healthcare professional.
"""

@app.get("/")
def index():
    return render_template("index.html")

@app.get("/health")
def health():
    return jsonify({"status": "ok", "service": "Nutrition Information Assistant"})

@app.post("/chat")
def chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()
    user_id = str(data.get("user_id", "guest")).strip() or "guest"

    if not message:
        return jsonify({"error": "Please enter a message."}), 400
    if len(message) > 4000:
        return jsonify({"error": "Message is too long. Please keep it under 4000 characters."}), 400

    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=SYSTEM_PROMPT + "\n\nUser question:\n" + message
        )
        reply = (response.text or "").strip()
        if not reply:
            reply = "Sorry, I could not generate an answer. Please try again."

        db.collection("chat_history").add({
            "user_id": user_id,
            "message": message,
            "reply": reply,
            "created_at": datetime.now(timezone.utc)
        })

        return jsonify({"reply": reply})
    except Exception as exc:
        app.logger.exception("Chat error")
        return jsonify({
            "error": "Unable to get a response right now. Check your Gemini API key and try again."
        }), 500

@app.get("/history/<user_id>")
def history(user_id):
    try:
        docs = (
            db.collection("chat_history")
            .where("user_id", "==", user_id)
            .order_by("created_at", direction=firestore.Query.ASCENDING)
            .limit(100)
            .stream()
        )
        items = []
        for doc in docs:
            d = doc.to_dict()
            created = d.get("created_at")
            items.append({
                "message": d.get("message", ""),
                "reply": d.get("reply", ""),
                "created_at": created.isoformat() if created else ""
            })
        return jsonify(items)
    except Exception:
        # History is optional; chat itself remains usable.
        return jsonify([])

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
