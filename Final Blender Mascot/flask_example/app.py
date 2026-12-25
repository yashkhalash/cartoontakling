"""Small working example: python app.py, then open http://127.0.0.1:5000"""
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

EMOTIONS = ["neutral", "happy", "excited", "amused", "proud", "grateful", "caring", "sad",
            "worried", "surprised", "curious", "thinking", "confused", "shy", "upset", "sleepy"]

# Add this to your AI's system prompt so every answer arrives with a feeling.
EMOTION_PROMPT = f"""
You are the voice of a kind mascot in a learning app for children.
Answer only with JSON: {{"reply": "...", "emotion": "...", "intensity": 0.0-1.0}}
"emotion" is what the MASCOT feels while saying the reply. Choose one of: {", ".join(EMOTIONS)}.
Match the child kindly: use "caring" when the child is sad, scared, angry or stuck, never "amused".
Use "proud" for effort and success, "curious" for questions. Keep intensity 0.3-0.6 for everyday
talk and 0.8-1.0 only for big moments. Never be upset with the child.
"""


def ask_ai(text):
    """TODO: call your AI service here with EMOTION_PROMPT and return its parsed JSON.
    Returning emotion=None lets the browser estimate the feeling from the child's words."""
    return {"reply": None, "emotion": None, "intensity": None}


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/ask")
def ask():
    text = str((request.get_json(silent=True) or {}).get("text") or "").strip()
    if not text:
        return jsonify(error="Type something first."), 400
    answer = ask_ai(text)
    if answer.get("emotion") not in EMOTIONS:
        answer["emotion"] = None
    return jsonify(answer)


if __name__ == "__main__":
    app.run()  # development server only
