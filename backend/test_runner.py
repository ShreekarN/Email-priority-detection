import os
import pandas as pd
from models.bert_embedder import BERTEmbedder
from models.priority_classifier import PriorityClassifier
from utils.metrics import calculate_metrics
from utils.plots import save_plots

# Execute training and evaluation pipeline locally
def run_evaluation():
    # Define relative path to raw datasets
    dataset_path = 'datasets/raw/'
    
    # Check if dataset directory is empty
    if not os.path.exists(dataset_path) or not os.listdir(dataset_path):
        print("Warning: No datasets found in datasets/raw/")
        return

    print("Datasets found. Starting processing and evaluation...")
    
    all_texts = []
    all_labels = []
    
    # Load BERT component for feature extraction
    embedder = BERTEmbedder()
    # Initialize classifier
    classifier = PriorityClassifier()

    for filename in os.listdir(dataset_path):
        if filename.endswith('.csv'):
            file_path = os.path.join(dataset_path, filename)
            print(f"Processing {filename}...")
            
            try:
                # Handle different CSV structures
                if 'github' in filename or 'labels' in filename:
                    df = pd.read_csv(file_path, on_bad_lines='skip', skipinitialspace=True)
                    # Strip spaces from column names
                    df.columns = [c.strip() for c in df.columns]
                    
                    label_col = 'priority'
                    name_col = 'email'
                    
                    maildir_path = os.path.join(dataset_path, 'sample_maildir')
                    
                    texts = []
                    labels = []
                    
                    # Map GitHub priorities: '1'/'2' -> High (2), '3' -> Med (1), '4' -> Low (0)
                    for _, row in df.iterrows():
                        file_name = str(row[name_col]).strip()
                        p_val = str(row[label_col]).strip()
                        
                        # Load file content
                        full_file_path = os.path.join(maildir_path, file_name)
                        if os.path.exists(full_file_path):
                            try:
                                with open(full_file_path, 'r', encoding='utf-8', errors='ignore') as f:
                                    content = f.read()
                                    texts.append(content)
                                    
                                    # Logic mapping
                                    if p_val in ['1', '2']: labels.append(2)
                                    elif p_val == '3': labels.append(1)
                                    elif p_val == '4': labels.append(0)
                                    else: labels.append(1) # Default
                            except:
                                continue
                    
                    all_texts.extend(texts)
                    all_labels.extend(labels)
                    print(f"Added {len(texts)} samples from GitHub dataset.")
                else:
                    df = pd.read_csv(file_path)
                    # Standard dataset: mail, category, priority
                    text_col = 'mail'
                    label_col = 'priority'
                    
                    texts = df[text_col].astype(str).tolist()
                    labels = []
                    
                    # Map standard dataset: 'Normal' -> 1, 'Urgent'/'High' -> 2
                    for p in df[label_col]:
                        p_str = str(p).lower().strip()
                        if 'high' in p_str or 'urgent' in p_str: labels.append(2)
                        elif 'normal' in p_str or 'medium' in p_str: labels.append(1)
                        else: labels.append(0)
                        
                    all_texts.extend(texts)
                    all_labels.extend(labels)
                    print(f"Added {len(labels)} samples from standard dataset.")
                
            except Exception as e:
                print(f"Error loading {filename}: {e}")

    if not all_texts:
        print("No valid data extracted from CSVs.")
        return

    print(f"Total samples collected: {len(all_texts)}")
    print("Generating embeddings (this may take a while)...")
    
    X = []
    for text in all_texts:
        emb = embedder.get_embedding(text)
        X.append(emb.flatten())
    
    X = np.array(X)
    y = np.array(all_labels)

    # Simple train-test split for evaluation (80-20)
    from sklearn.model_selection import train_test_split
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    print("Training classifier...")
    classifier.train(X_train, y_train)

    print("Evaluating model...")
    y_pred = []
    for test_emb in X_test:
        pred, _ = classifier.predict(test_emb.reshape(1, -1))
        y_pred.append(pred)

    metrics = calculate_metrics(y_test, y_pred)
    print("\n--- Evaluation Metrics ---")
    for metric, value in metrics.items():
        print(f"{metric.capitalize()}: {value:.4f}")

    # Ensure results directory exists
    output_dir = 'results'
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    # Generate and save plots
    save_plots(y_test, y_pred, output_dir)
    print(f"\nResults (plots) saved to {output_dir}/ directory.")

if __name__ == '__main__':
    import numpy as np
    run_evaluation()
