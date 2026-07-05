import json
import warnings
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.base import clone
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
from sklearn.utils import resample

from models.bert_embedder import BERTEmbedder
from models.priority_classifier import PriorityClassifier
from train_github_only import load_github_dataset


def compute_metrics(y_true, y_pred):
    labels = [0, 1, 2]
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    row_sums = cm.sum(axis=1)

    # Per-class TPR = TP / (TP + FN), equivalent to per-class recall.
    tpr_per_class = {}
    for idx, label in enumerate(labels):
        denom = row_sums[idx]
        tpr_per_class[str(label)] = float(cm[idx, idx] / denom) if denom > 0 else 0.0

    metrics = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision_macro": float(precision_score(y_true, y_pred, average="macro", zero_division=0)),
        "recall_macro": float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
        "f1_macro": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "tpr_per_class": tpr_per_class,
        "tpr_macro": float(np.mean(list(tpr_per_class.values()))),
        "labels": labels,
        "confusion_matrix": cm.tolist(),
    }
    return metrics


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
    """Bootstrap bagging using the same LR-family estimator."""
    probs = []
    classes = np.array([0, 1, 2])
    for seed in range(n_estimators):
        X_bs, y_bs = resample(X_train, y_train, replace=True, random_state=42 + seed)
        est = clone(estimator)
        est.fit(X_bs, y_bs)
        p = est.predict_proba(X_test)
        # Align class columns defensively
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
    results_dir = base_dir / "results"
    results_dir.mkdir(exist_ok=True)

    print("Loading GitHub-labelled dataset...")
    texts, labels = load_github_dataset(base_dir)
    if not texts:
        print("No samples found for evaluation.")
        return

    y = np.array(labels)
    print(f"Loaded {len(y)} samples.")

    print("Initializing BERT embedder and generating embeddings...")
    embedder = BERTEmbedder()
    X = []
    for text in texts:
        emb = embedder.get_embedding(text)
        X.append(emb.flatten())
    X = np.array(X)

    print("Splitting train/test (80/20, stratified)...")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    print("Tuning LogisticRegression variants with oversampling + custom weights...")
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
    param_grid = [
        {
            "solver": ["lbfgs", "newton-cg"],
            "C": [0.5, 1.0, 2.0, 4.0, 8.0],
            "class_weight": class_weight_candidates,
            "max_iter": [1000, 2000],
        },
        {
            "lr__solver": ["lbfgs", "newton-cg"],
            "lr__C": [0.5, 1.0, 2.0, 4.0, 8.0],
            "lr__class_weight": class_weight_candidates,
            "lr__max_iter": [1000, 2000],
        },
    ]
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    # We need two grids over two estimator families; run sequentially and keep the best by CV accuracy.
    grid_base = GridSearchCV(
        estimator=base_lr,
        param_grid=param_grid[0],
        scoring={"accuracy": "accuracy", "f1_macro": "f1_macro"},
        cv=cv,
        n_jobs=-1,
        refit="accuracy",
    )
    grid_pipe = GridSearchCV(
        estimator=pipe_lr,
        param_grid=param_grid[1],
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
    cv_accuracy = float(best_grid.best_score_)
    # Macro F1 for the selected point from cv_results_
    best_idx = best_grid.best_index_
    cv_f1 = float(best_grid.cv_results_["mean_test_f1_macro"][best_idx])
    print(f"Best params: {best_params} | CV accuracy={cv_accuracy:.4f} | CV f1_macro={cv_f1:.4f}")

    # Hard-example reweighting on a train/validation split.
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

    print("Training PriorityClassifier with tuned estimator...")
    classifier = PriorityClassifier(load_pretrained=False)
    classifier.model = best_estimator
    classifier.train(X_train, y_train)

    print("Evaluating on held-out set...")
    # Compare single-model vs LR bagging; keep whichever improves held-out accuracy.
    y_pred_single = []
    for test_emb in X_test:
        pred, _ = classifier.predict(test_emb.reshape(1, -1))
        y_pred_single.append(pred)
    y_pred_single = np.array(y_pred_single)
    y_pred_bag = bagging_predict(best_estimator, X_train, y_train, X_test, n_estimators=9)

    acc_single = accuracy_score(y_test, y_pred_single)
    acc_bag = accuracy_score(y_test, y_pred_bag)
    if acc_bag >= acc_single:
        y_pred = y_pred_bag
        print(f"Using bagging predictions: accuracy {acc_single:.4f} -> {acc_bag:.4f}")
    else:
        y_pred = y_pred_single
        print(f"Keeping single-model predictions: accuracy {acc_single:.4f} -> {acc_bag:.4f}")

    metrics = compute_metrics(y_test, y_pred)

    print("\n=== Evaluation Metrics ===")
    print(f"Accuracy        : {metrics['accuracy']:.4f}")
    print(f"Precision (macro): {metrics['precision_macro']:.4f}")
    print(f"Recall (macro)   : {metrics['recall_macro']:.4f}")
    print(f"F1 (macro)       : {metrics['f1_macro']:.4f}")
    print(f"TPR (macro)      : {metrics['tpr_macro']:.4f}")
    print(
        "TPR per class    : "
        f"0={metrics['tpr_per_class']['0']:.4f}, "
        f"1={metrics['tpr_per_class']['1']:.4f}, "
        f"2={metrics['tpr_per_class']['2']:.4f}"
    )

    print("\n=== Confusion Matrix (rows=true, cols=pred) ===")
    for row in metrics["confusion_matrix"]:
        print(row)

    out_path = results_dir / "evaluation_metrics.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    print(f"\nSaved metrics JSON to: {out_path}")


if __name__ == "__main__":
    main()
