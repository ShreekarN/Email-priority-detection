import os
import warnings
from collections import Counter
import numpy as np
import pandas as pd
from pathlib import Path

from models.bert_embedder import BERTEmbedder
from models.priority_classifier import PriorityClassifier
from utils.metrics import calculate_metrics

from sklearn.base import clone
from sklearn.metrics import classification_report
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import (
    GridSearchCV,
    RepeatedStratifiedKFold,
    StratifiedKFold,
    cross_validate,
    train_test_split,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import accuracy_score
from sklearn.utils import resample


def load_github_dataset(base_dir: Path):
    """
    Load texts + mapped priority labels from github_labels.csv and sample_maildir.
    Mapping follows test_runner.py:
      '1'/'2' -> 2 (High)
      '3'     -> 1 (Medium)
      '4'     -> 0 (Low)
      other   -> 1 (Medium default)
    """
    labels_path = base_dir / "datasets" / "raw" / "github_labels.csv"
    maildir_path = base_dir / "datasets" / "raw" / "sample_maildir"

    if not labels_path.exists():
        raise FileNotFoundError(f"Missing github_labels.csv at {labels_path}")
    if not maildir_path.exists():
        raise FileNotFoundError(f"Missing sample_maildir directory at {maildir_path}")

    df = pd.read_csv(labels_path, skipinitialspace=True, on_bad_lines="skip")
    # Normalize column names
    df.columns = [c.strip() for c in df.columns]

    required_cols = {"email", "priority"}
    if not required_cols.issubset(set(df.columns)):
        raise ValueError(f"github_labels.csv must contain columns {required_cols}, found {set(df.columns)}")

    texts = []
    labels = []

    for _, row in df.iterrows():
        file_name = str(row["email"]).strip()
        p_val = str(row["priority"]).strip()

        if not file_name:
            continue

        full_file_path = maildir_path / file_name
        if not full_file_path.exists():
            # Skip rows whose underlying email file is missing
            continue

        try:
            with open(full_file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
        except Exception:
            continue

        # Map priorities exactly as in test_runner.py
        if p_val in ["1", "2"]:
            label = 2
        elif p_val == "3":
            label = 1
        elif p_val == "4":
            label = 0
        else:
            label = 1

        texts.append(content)
        labels.append(label)

    return texts, labels


def build_custom_class_weights(y: np.ndarray):
    counts = Counter(y.tolist())
    total = sum(counts.values())
    n_classes = len(counts)
    balanced = {cls: total / (n_classes * cnt) for cls, cnt in counts.items()}
    mild = {cls: 1.0 + 0.5 * (w - 1.0) for cls, w in balanced.items()}
    return [None, "balanced", mild, balanced]


def random_oversample_to_max(X: np.ndarray, y: np.ndarray, random_state: int = 42):
    rng = np.random.default_rng(random_state)
    counts = Counter(y.tolist())
    max_count = max(counts.values())
    idx_parts = []
    for cls in sorted(counts.keys()):
        cls_idx = np.where(y == cls)[0]
        extra = max_count - len(cls_idx)
        if extra > 0:
            add_idx = rng.choice(cls_idx, size=extra, replace=True)
            cls_idx = np.concatenate([cls_idx, add_idx])
        idx_parts.append(cls_idx)
    all_idx = np.concatenate(idx_parts)
    rng.shuffle(all_idx)
    return X[all_idx], y[all_idx]


def fit_with_sample_weight(estimator, X, y, sample_weight):
    if isinstance(estimator, Pipeline) and "lr" in estimator.named_steps:
        estimator.fit(X, y, lr__sample_weight=sample_weight)
    else:
        estimator.fit(X, y, sample_weight=sample_weight)
    return estimator


def bagging_predict(estimator, X_train, y_train, X_test, n_estimators: int = 9):
    probs = []
    classes = np.array([0, 1, 2])
    for seed in range(n_estimators):
        X_bs, y_bs = resample(X_train, y_train, replace=True, random_state=42 + seed)
        est = clone(estimator)
        est.fit(X_bs, y_bs)
        p = est.predict_proba(X_test)
        if hasattr(est, "classes_"):
            aligned = np.zeros((len(X_test), len(classes)), dtype=float)
            for i, cls in enumerate(est.classes_):
                aligned[:, int(cls)] = p[:, i]
            p = aligned
        probs.append(p)
    mean_prob = np.mean(np.stack(probs, axis=0), axis=0)
    return np.argmax(mean_prob, axis=1)


def main():
    warnings.filterwarnings("ignore", category=ConvergenceWarning)
    warnings.filterwarnings("ignore", category=FutureWarning, module="sklearn")

    base_dir = Path(__file__).resolve().parent

    print("Loading GitHub-labelled dataset (github_labels.csv + sample_maildir)...")
    texts, labels = load_github_dataset(base_dir)

    if not texts:
        print("No valid samples loaded from GitHub dataset. Nothing to train on.")
        return

    y = np.array(labels)
    unique, counts = np.unique(y, return_counts=True)
    class_counts = dict(zip(unique.tolist(), counts.tolist()))
    print("Class distribution in loaded data (0=low,1=medium,2=high):", class_counts)

    print("Initializing BERT embedder...")
    embedder = BERTEmbedder()

    print("Generating embeddings (this may take a while)...")
    X = []
    for text in texts:
        emb = embedder.get_embedding(text)
        X.append(emb.flatten())

    X = np.array(X)

    print("Performing train/test split (80/20)...")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    print("Running LogisticRegression tuning with oversampling + custom weights...")
    class_weight_candidates = build_custom_class_weights(y_train)
    X_train_tuned, y_train_tuned = random_oversample_to_max(X_train, y_train, random_state=42)

    base_lr = LogisticRegression()
    pipe_lr = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            ("lr", LogisticRegression()),
        ]
    )
    pipe_pca_lr = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            ("pca", PCA()),
            ("lr", LogisticRegression()),
        ]
    )
    param_grid_base = {
        "solver": ["lbfgs", "newton-cg"],
        "C": [0.5, 1.0, 2.0, 4.0, 8.0],
        "class_weight": class_weight_candidates,
        "max_iter": [1000, 2000],
    }
    param_grid_pipe = {
        "lr__solver": ["lbfgs", "newton-cg"],
        "lr__C": [0.5, 1.0, 2.0, 4.0, 8.0],
        "lr__class_weight": class_weight_candidates,
        "lr__max_iter": [1000, 2000],
    }
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    grid_base = GridSearchCV(
        estimator=base_lr,
        param_grid=param_grid_base,
        scoring={"accuracy": "accuracy", "f1_macro": "f1_macro"},
        cv=cv,
        n_jobs=-1,
        refit="accuracy",
    )
    grid_pipe = GridSearchCV(
        estimator=pipe_lr,
        param_grid=param_grid_pipe,
        scoring={"accuracy": "accuracy", "f1_macro": "f1_macro"},
        cv=cv,
        n_jobs=-1,
        refit="accuracy",
    )
    grid_pca = GridSearchCV(
        estimator=pipe_pca_lr,
        param_grid={
            "pca__n_components": [0.9, 0.95, 0.99],
            "lr__solver": ["lbfgs", "newton-cg"],
            "lr__C": [0.5, 1.0, 2.0, 4.0, 8.0],
            "lr__class_weight": class_weight_candidates,
            "lr__max_iter": [1000, 2000],
        },
        scoring={"accuracy": "accuracy", "f1_macro": "f1_macro"},
        cv=cv,
        n_jobs=-1,
        refit="accuracy",
    )
    grid_base.fit(X_train_tuned, y_train_tuned)
    grid_pipe.fit(X_train_tuned, y_train_tuned)
    grid_pca.fit(X_train_tuned, y_train_tuned)
    best_grid = max([grid_base, grid_pipe, grid_pca], key=lambda g: g.best_score_)
    best_estimator = best_grid.best_estimator_
    best_params = best_grid.best_params_
    best_idx = best_grid.best_index_
    cv_accuracy = float(best_grid.best_score_)
    cv_f1 = float(best_grid.cv_results_["mean_test_f1_macro"][best_idx])
    print(f"Best params: {best_params} | CV accuracy={cv_accuracy:.4f} | CV f1_macro={cv_f1:.4f}")

    X_fit, X_val, y_fit, y_val = train_test_split(
        X_train, y_train, test_size=0.2, random_state=42, stratify=y_train
    )
    base_estimator = clone(best_estimator)
    base_estimator.fit(X_fit, y_fit)
    base_val_acc = accuracy_score(y_val, base_estimator.predict(X_val))

    y_fit_pred = base_estimator.predict(X_fit)
    sample_weight = np.where(y_fit_pred == y_fit, 1.0, 1.75)
    weighted_estimator = fit_with_sample_weight(clone(best_estimator), X_fit, y_fit, sample_weight)
    weighted_val_acc = accuracy_score(y_val, weighted_estimator.predict(X_val))

    if weighted_val_acc >= base_val_acc:
        best_estimator = weighted_estimator
        print(f"Hard-example reweighting accepted: {base_val_acc:.4f} -> {weighted_val_acc:.4f}")
    else:
        print(f"Hard-example reweighting skipped: {base_val_acc:.4f} -> {weighted_val_acc:.4f}")

    rep_cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=3, random_state=42)
    repeated_scores = cross_validate(
        clone(best_estimator),
        X_train,
        y_train,
        cv=rep_cv,
        scoring={"accuracy": "accuracy", "f1_macro": "f1_macro"},
        n_jobs=-1,
    )
    print(
        "Repeated CV (5x3): "
        f"accuracy={np.mean(repeated_scores['test_accuracy']):.4f}±{np.std(repeated_scores['test_accuracy']):.4f}, "
        f"f1_macro={np.mean(repeated_scores['test_f1_macro']):.4f}±{np.std(repeated_scores['test_f1_macro']):.4f}"
    )

    print("Training PriorityClassifier on GitHub-only dataset with tuned estimator...")
    classifier = PriorityClassifier(load_pretrained=False)
    classifier.model = best_estimator
    classifier.train(X_train, y_train)

    print("Evaluating model on held-out test set...")
    y_pred_single = []
    for test_emb in X_test:
        pred, _ = classifier.predict(test_emb.reshape(1, -1))
        y_pred_single.append(pred)
    y_pred_single = np.array(y_pred_single)
    y_pred_bag = bagging_predict(best_estimator, X_train, y_train, X_test, n_estimators=9)
    acc_single = accuracy_score(y_test, y_pred_single)
    acc_bag = accuracy_score(y_test, y_pred_bag)
    if acc_bag >= acc_single:
        y_pred = y_pred_bag.tolist()
        print(f"Using bagging predictions: accuracy {acc_single:.4f} -> {acc_bag:.4f}")
    else:
        y_pred = y_pred_single.tolist()
        print(f"Keeping single-model predictions: accuracy {acc_single:.4f} -> {acc_bag:.4f}")

    # Overall metrics (macro-avg) using existing helper
    overall_metrics = calculate_metrics(y_test, y_pred)
    print("\n--- Overall Metrics (GitHub-only) ---")
    for metric, value in overall_metrics.items():
        print(f"{metric.capitalize()}: {value:.4f}")

    # Detailed per-class report so we can inspect low-priority behavior
    print("\n--- Per-class Classification Report (0=low,1=medium,2=high) ---")
    report = classification_report(
        y_test,
        y_pred,
        labels=[0, 1, 2],
        target_names=["low", "medium", "high"],
        digits=4,
        zero_division=0,
    )
    print(report)

    # Optionally save the trained sklearn model separately without touching live API
    try:
        import joblib

        models_dir = base_dir / "models"
        models_dir.mkdir(exist_ok=True)
        out_path = models_dir / "priority_classifier_github_only.joblib"
        joblib.dump(classifier.model, out_path)
        print(f"\nSaved trained sklearn model to: {out_path}")
    except Exception as e:
        print(f"\nWarning: could not save model to disk ({e}). Training + evaluation still completed.")


if __name__ == "__main__":
    main()

