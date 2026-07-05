# Email Priority-Based Intelligent Decision System

## Project Overview
This project is an AI-driven system that classifies email priority levels (0, 1, 2) using a hybrid approach of Rule-Based Reasoning and Machine Learning.

## AI Decision Philosophy
The system prioritizes human-interpretable logic (Rules) while leveraging the semantic depth of BERT embeddings. Decision logic follows a hierarchy where explicit rules can escalate or override statistical predictions.

## Priority Definition
- **0 → Low Priority**: Standard newsletters, non-urgent updates.
- **1 → Medium Priority**: General meetings, reviews, scheduled tasks.
- **2 → High Priority**: Immediate action items, critical alerts, deadlines.

## Architecture
- **Frontend**: Chrome Extension (Manifest v3) for UI.
- **Backend**: Flask API managing AI engine modules.
- **AI Engine**: Hybrid of Rule-Based and Logistic Regression logic.

## Rule-Based Intelligence
- Urgency keyword detection (urgent, immediate, critical).
- Priority escalation based on subject line heuristics.
- Deterministic logic for human-interpretable decision transparency.

## Machine Learning Intelligence
- **BERT Embeddings**: Semantic understanding of email context.
- **Logistic Regression**: Interpretable multi-class classification model.

## Hybrid Decision Logic
Rules and ML predictions are fused. If a rule identifies a high-priority trigger, it overrides the ML prediction to ensure reliability.

## Folder Structure
(Refer to the folder structure listed in the prompt)

## Setup Instructions
1. Navigate to the `backend` folder.
2. Create vertical environment: `python -m venv venv`.
3. Activate environment: `venv\Scripts\activate` (Windows).
4. Install dependencies: `pip install -r requirements.txt`.

## First-Run Validation
### Step 1 — Dependency Validation
`pip install -r requirements.txt`

### Step 2 — Import Sanity Test
`python -c "import flask, torch, transformers, sklearn"`

### Step 3 — Backend Startup Test
`python app.py`
Expected: Backend running on http://localhost:5000

### Step 4 — API Smoke Test
`curl -X POST http://localhost:5000/predict -H "Content-Type: application/json" -d "{\"text\": \"Meeting scheduled at 3 PM\"}"`

### Step 5 — Evaluation Runner (No Dataset)
`python test_runner.py`
Expected: Graceful warning, clean exit, no errors.

## Common Commands (Windows / PowerShell)
Run all commands from the `backend` folder unless noted otherwise:

- **Navigate to backend**
  - `cd backend`

- **Create virtual environment**
  - `python -m venv venv`

- **Activate virtual environment (PowerShell)**
  - `.\venv\Scripts\Activate.ps1`

- **Install dependencies**
  - `pip install -r requirements.txt`

- **Start Flask backend/API**
  - `python app.py`

- **Offline evaluation (train + metrics + confusion matrix)**
  - `python test_runner.py`

- **Detailed evaluation metrics (accuracy/F1/precision/recall/TPR + confusion matrix values)**
  - `python evaluate_models.py`

- **Gmail fetcher (live email classification)**
  - Start backend in one terminal: `python app.py`
  - In a second terminal (venv active): `python fetch_gmail.py`

- **Quick import sanity check**
  - `python -c "import flask, torch, transformers, sklearn"`

## Extension Setup (Standard Mode)
1. Open Chrome Extensions (`chrome://extensions/`).
2. Enable "Developer mode".
3. Click "Load unpacked" and select the `extension` folder.

## Optional Gmail Integration
Connecting to your live Gmail account is optional but recommended for demo purposes.

### Prerequisite — Configure OAuth Consent Screen
Before creating your Client ID, you must tell Google what your app is:
1. In Google Cloud Console, go to **APIs & Services** > **OAuth consent screen**.
2. Choose **External** (unless you have a Google Workspace/Business account) and click **Create**.
3. **App Information**: Enter any name (e.g., "Email AI") and select your email for support.
4. **Developer Contact**: Enter your email address at the bottom. Click **Save and Continue**.
5. **Scopes**: Click "Add or Remove Scopes". Search for `gmail.readonly`, check it, and click **Add to Table** then **Update**. Click **Save and Continue**.
6. **Test Users**: Click **+ Add Users** and type your own Gmail address. This is critical—Google will only let *you* log in while the app is in development.
7. Click **Save and Continue** until you are back at the Dashboard.

### Step 1 — Download Credentials
1. Go to your [Google Cloud Console](https://console.cloud.google.com/).
2. Navigate to **APIs & Services** > **Credentials**.
3. Find your **OAuth 2.0 Client ID** (created for Desktop App).
4. Click the **Download (↓)** icon and save the file to your computer.

### Step 2 — Place and Rename File
1. Copy the downloaded file to the `backend/` folder of this project.
2. Rename the file to `credentials.json` (ensure the file extension is exactly `.json`).

### Step 3 — Run the Fetcher
1. Start your backend first: `python app.py` (in one terminal).
2. In a second terminal (with venv active), run: `python fetch_gmail.py`.
3. A browser window will open. Log in with your Gmail account and click "Allow".
4. The script will fetch and classify your latest emails directly in the terminal!

## Datasets
The `datasets/raw` and `datasets/processed` folders exist but are empty by default for evaluation.

## Outputs & Metrics
Metrics and plots are saved to the `backend/results/` directory after evaluation runs.

### Latest Model Evaluation (GitHub-labelled dataset, 80/20 split)
- **Accuracy**: `0.7850`
- **Precision (macro)**: `0.7938`
- **Recall (macro)**: `0.7201`
- **F1 (macro)**: `0.7459`
- **TPR (macro)**: `0.7201`
- **TPR per class** (`0=low, 1=medium, 2=high`): `0=0.6170, 1=0.6087, 2=0.9346`

### Confusion Matrix Values
Rows = true labels, Columns = predicted labels, label order `[0, 1, 2]`.

```text
[29, 3, 15]
[4, 28, 14]
[2, 5, 100]
```

## Notes for Viva / Evaluation
- This system demonstrates intelligent reasoning, not just statistics.
- The hybrid logic ensures deterministic safety for urgent items.
- Runs cleanly without external datasets or OAuth configured.
