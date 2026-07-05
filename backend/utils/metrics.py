from sklearn.metrics import accuracy_score, precision_recall_fscore_support

# Calculate various classification metrics for evaluation
def calculate_metrics(y_true, y_pred):
    # Compute accuracy score for the predictions
    accuracy = accuracy_score(y_true, y_pred)
    # Get precision recall and f1 scores
    precision, recall, f1, _ = precision_recall_fscore_support(y_true, y_pred, average='macro', zero_division=0)
    
    return {
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1
    }
