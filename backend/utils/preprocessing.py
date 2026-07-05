import re

# Clean email text for model processing
def clean_text(text):
    # Remove all special characters from text
    text = re.sub(r'[^\w\s]', '', text)
    # Convert input text to lower case
    text = text.lower()
    # Remove extra whitespace from the text
    text = re.sub(r'\s+', ' ', text).strip()
    return text
