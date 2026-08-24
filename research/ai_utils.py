import spacy
from transformers import pipeline

nlp = None
summarizer = None


def load_spacy():
    global nlp
    if nlp is None:
        nlp = spacy.load("en_core_web_sm")
    return nlp


def load_summarizer():
    global summarizer
    if summarizer is None:
        summarizer = pipeline("summarization")
    return summarizer


# def extract_keywords(text):
#     nlp_model = load_spacy()
#     doc = nlp_model(text)
#     keywords = [token.text for token in doc if token.is_alpha and not token.is_stop]
#     return ", ".join(keywords[:10])

def extract_keywords(text):
    nlp_model = load_spacy()
    if nlp_model is None:
        return []
    doc = nlp_model(text)
    return [token.text for token in doc if token.pos_ in ["NOUN", "PROPN"]][:10]



# def generate_summary(text):
#     try:
#         summarizer_model = load_summarizer()
#         summary = summarizer_model(text, max_length=50, min_length=20, do_sample=False)
#         return summary[0]['summary_text']
#     except Exception as e:
#         return text[:200]


def generate_summary(text):
    sentences = text.split('.')
    summary = '.'.join(sentences[:2]).strip()
    return summary if summary.endswith('.') else summary + '.'