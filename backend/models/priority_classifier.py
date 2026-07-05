from sklearn.linear_model import LogisticRegression
import numpy as np
import os

try:
    import joblib
except Exception:  # pragma: no cover - handled gracefully at runtime
    joblib = None


# Classify emails into three priority categories
class PriorityClassifier:
    def __init__(
        self,
        model_path: str | None = None,
        *,
        C: float = 1.0,
        class_weight=None,
        max_iter: int = 1000,
        load_pretrained: bool = True,
    ):
        # Initialize logistic regression for classification
        # multinomial is handled automatically by modern sklearn
        self.model = LogisticRegression(
            solver="lbfgs",
            C=C,
            class_weight=class_weight,
            max_iter=max_iter,
        )
        # Track if the classifier is trained
        self.is_trained = False

        # Optionally load a pre-trained model from disk.
        # This connects the github-only training to the live app
        # without breaking behavior when the file is absent.
        if load_pretrained:
            if model_path is None:
                model_path = os.environ.get(
                    "PRIORITY_MODEL_PATH",
                    os.path.join("models", "priority_classifier_github_only.joblib"),
                )

            if joblib is not None and os.path.exists(model_path):
                try:
                    self.model = joblib.load(model_path)
                    self.is_trained = True
                    print(f"Loaded pre-trained priority model from: {model_path}")
                except Exception:
                    # If loading fails, fall back to untrained model
                    self.is_trained = False

    def train(self, X, y):
        # Train model using embeddings and labels
        self.model.fit(X, y)
        # Mark classifier as trained for usage
        self.is_trained = True

    def predict(self, embedding):
        # Handle cases where model is not trained
        if not self.is_trained:
            # Return neutral prediction if not trained
            return 1, 0.5
        # Predict priority class for given embedding
        prediction = self.model.predict(embedding)
        # Calculate probability for the predicted class
        probabilities = self.model.predict_proba(embedding)
        return int(prediction[0]), float(np.max(probabilities))
