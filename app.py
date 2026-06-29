from flask import Flask, request, jsonify
from database import init_db, log_submission, get_log_entries, appeal_submission
from signals import evaluate_with_llm, evaluate_with_stylometrics
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

app = Flask(__name__)

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri="memory://",
)

# Initialize DB on startup
init_db()

def get_label_and_attribution(confidence):
    if confidence >= 0.75:
        return "Likely AI", "This content exhibits strong patterns typical of AI generation. Attribution: Likely AI."
    elif confidence > 0.40:
        return "Uncertain", "This content has mixed signals. It may be heavily edited human work or a mix of human and AI. Attribution: Uncertain."
    else:
        return "Likely Human", "This content exhibits natural variability and reads like human work. Attribution: Likely Human."

@app.route("/submit", methods=["POST"])
@limiter.limit("10 per minute;100 per day")
def submit():
    data = request.get_json()
    if not data or 'text' not in data or 'creator_id' not in data:
        return jsonify({"error": "Missing 'text' or 'creator_id' in request body"}), 400
        
    text = data['text']
    creator_id = data['creator_id']
    
    # 1. Run first signal (Groq LLM)
    llm_score = evaluate_with_llm(text)
    
    # 2. Run second signal (Stylometrics)
    stylometric_score = evaluate_with_stylometrics(text)
    
    # 3. Confidence scoring (60% LLM, 40% Stylometrics)
    confidence = (0.6 * llm_score) + (0.4 * stylometric_score)
    
    # 4. Transparency label
    attribution, label = get_label_and_attribution(confidence)
    
    # Log the submission
    log_entry = log_submission(
        creator_id=creator_id,
        attribution=attribution,
        confidence=confidence,
        llm_score=llm_score,
        stylometric_score=stylometric_score,
        label=label
    )
    
    # Return response
    return jsonify({
        "content_id": log_entry["content_id"],
        "attribution": attribution,
        "confidence": confidence,
        "label": label
    })

@app.route("/appeal", methods=["POST"])
def appeal():
    data = request.get_json()
    if not data or 'content_id' not in data or 'creator_reasoning' not in data:
        return jsonify({"error": "Missing 'content_id' or 'creator_reasoning' in request body"}), 400
        
    content_id = data['content_id']
    reasoning = data['creator_reasoning']
    
    success = appeal_submission(content_id, reasoning)
    if success:
        return jsonify({"status": "success", "message": "Appeal submitted successfully and is under review."})
    else:
        return jsonify({"error": "Content ID not found"}), 404

@app.route("/log", methods=["GET"])
def get_log():
    entries = get_log_entries()
    return jsonify({"entries": entries})

if __name__ == "__main__":
    app.run(debug=True)
