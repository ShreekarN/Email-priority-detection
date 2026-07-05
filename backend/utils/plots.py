import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import confusion_matrix

# Generate and save evaluation plots for results
def save_plots(y_true, y_pred, output_dir):
    # Create confusion matrix from the results
    cm = confusion_matrix(y_true, y_pred)
    # Configure plot size for better visibility
    plt.figure(figsize=(10, 7))
    # Draw heatmap to visualize confusion matrix
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues')
    # Label the x axis as predicted
    plt.xlabel('Predicted Label Class')
    # Label the y axis as true
    plt.ylabel('True Label Class')
    # Save the generated confusion matrix image
    plt.savefig(f"{output_dir}/confusion_matrix.png")
    # Close plot to free system memory
    plt.close()
