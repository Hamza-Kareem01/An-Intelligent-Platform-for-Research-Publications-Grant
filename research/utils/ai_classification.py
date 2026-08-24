import logging

logger = logging.getLogger(__name__)

def classify_research_domain(text: str) -> str:
    """
    Classify research domain based on keywords in the text.
    Returns 'Other' if no match is found or if classification fails.
    """
    if not text:
        return "Other"

    categories = {
        "Artificial Intelligence": ["neural", "deep learning", "ai", "nlp"],
        "Machine Learning": ["regression", "classification", "model training"],
        "Cybersecurity": ["encryption", "malware", "security", "attack"],
        "Healthcare": ["medical", "disease", "patient", "clinical"],
        "Physics": ["quantum", "particle", "energy"],
        "Mathematics": ["algebra", "theorem", "calculus"]
    }
    
    try:
        text_lower = text.lower()
        for domain, keywords in categories.items():
            for keyword in keywords:
                if keyword.lower() in text_lower:
                    return domain
        return "Other"
    except Exception as e:
        logger.warning(f"Classification failed: {e}")
        return "Other"
