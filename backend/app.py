from flask import Flask, request, jsonify
from flask_cors import CORS
from models.bert_embedder import BERTEmbedder
from models.priority_classifier import PriorityClassifier
from rules.priority_rules import apply_rules, hybrid_decision_logic
from utils.preprocessing import clean_text
import os

app = Flask(__name__)
# Enable cross origin resource sharing safely
CORS(app)

# Initialize ai components during startup phase
embedder = BERTEmbedder()
classifier = PriorityClassifier()

@app.route('/predict', methods=['POST'])
def predict():
    # Retrieve json data from incoming request
    data = request.get_json()
    # Ensure request body contains text field
    if not data or 'text' not in data:
        return jsonify({"error": "No text provided"}), 400
    
    # Process raw email text for analysis
    raw_text = data['text']
    # Sanitize text before passing to models
    clean_email = clean_text(raw_text)
    
    # Generate semantic vector for email text
    embedding = embedder.get_embedding(clean_email)
    # Get initial prediction from ml model
    ml_label, confidence = classifier.predict(embedding)
    
    # Use deterministic rules for specific triggers
    rule_label, rule_explanation = apply_rules(clean_email)
    
    # Combine ml results with human logic
    final_label, decision_source = hybrid_decision_logic(ml_label, rule_label, rule_explanation)
    
    # Return formatted results to user interface
    return jsonify({
        "priority": final_label,
        "confidence": confidence,
        "explanation": decision_source
    })

# Start flask application on local server
if __name__ == '__main__':
    # Listen on port five thousand default
    app.run(port=5000, debug=True)
