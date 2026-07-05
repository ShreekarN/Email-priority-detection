from transformers import AutoTokenizer, AutoModel
import torch

# Generate semantic embeddings using BERT model
class BERTEmbedder:
    def __init__(self):
        # Load pre trained mini lm model tokenizer
        self.tokenizer = AutoTokenizer.from_pretrained('sentence-transformers/all-MiniLM-L6-v2')
        # Load pre trained mini lm model weights
        self.model = AutoModel.from_pretrained('sentence-transformers/all-MiniLM-L6-v2')

    def get_embedding(self, text):
        # Tokenize input text for bert model processing
        inputs = self.tokenizer(text, return_tensors='pt', truncation=True, padding=True, max_length=128)
        # Perform forward pass to get embeddings
        with torch.no_grad():
            outputs = self.model(**inputs)
        # Extract mean pooling from model output hidden state
        return outputs.last_hidden_state.mean(dim=1).numpy()
