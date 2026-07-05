import json
import os
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt


def create_charts():
    base_dir = Path(__file__).resolve().parent
    results_dir = base_dir / "results"
    metrics_path = results_dir / "evaluation_metrics.json"

    if not metrics_path.exists():
        raise FileNotFoundError(f"Missing metrics file: {metrics_path}")

    with open(metrics_path, "r", encoding="utf-8") as f:
        metrics = json.load(f)

    temp_path = None
    try:
        # Temporary file to stage chart values before plotting
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as tmp:
            temp_payload = {
                "model_name": "Logistic Regression + BERT embeddings",
                "accuracy": metrics.get("accuracy", 0.0),
                "precision": metrics.get("precision_macro", 0.0),
                "f1": metrics.get("f1_macro", 0.0),
                "tpr_per_class": metrics.get("tpr_per_class", {}),
            }
            json.dump(temp_payload, tmp, indent=2)
            temp_path = tmp.name

        with open(temp_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # Chart 1: Accuracy, Precision, F1 for model
        model_metrics = ["Accuracy", "Precision", "F1"]
        model_values = [data["accuracy"], data["precision"], data["f1"]]

        plt.figure(figsize=(8, 5))
        bars = plt.bar(model_metrics, model_values)
        plt.ylim(0, 1)
        plt.title("Model Metrics")
        plt.ylabel("Score")
        for bar, val in zip(bars, model_values):
            plt.text(
                bar.get_x() + bar.get_width() / 2,
                val + 0.02,
                f"{val:.3f}",
                ha="center",
            )
        plt.tight_layout()
        plt.savefig(results_dir / "model_metrics_bar.png", dpi=200)
        plt.close()

        # Chart 2: Class-wise TPR bar chart
        label_map = {"0": "Low (0)", "1": "Medium (1)", "2": "High (2)"}
        tpr_dict = data.get("tpr_per_class", {})
        class_labels = [label_map.get(k, k) for k in ["0", "1", "2"]]
        class_values = [float(tpr_dict.get(k, 0.0)) for k in ["0", "1", "2"]]

        plt.figure(figsize=(8, 5))
        bars = plt.bar(class_labels, class_values)
        plt.ylim(0, 1)
        plt.title("Class-wise TPR (Recall)")
        plt.ylabel("TPR")
        for bar, val in zip(bars, class_values):
            plt.text(
                bar.get_x() + bar.get_width() / 2,
                val + 0.02,
                f"{val:.3f}",
                ha="center",
            )
        plt.tight_layout()
        plt.savefig(results_dir / "class_tpr_bar.png", dpi=200)
        plt.close()

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
            print(f"Removed temp file: {temp_path}")

    print(f"Saved: {results_dir / 'model_metrics_bar.png'}")
    print(f"Saved: {results_dir / 'class_tpr_bar.png'}")


if __name__ == "__main__":
    create_charts()
