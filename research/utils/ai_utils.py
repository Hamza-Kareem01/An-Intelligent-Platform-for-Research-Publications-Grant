"""
AI Text Mining Utils - Groq LLM (Llama 3.3 70B)
Provides real AI summarization and keyword extraction for research papers.
Falls back gracefully when API key is not configured.
"""

from django.conf import settings

# Initialize Groq client safely
client = None
try:
    from groq import Groq
    if hasattr(settings, 'GROQ_API_KEY') and settings.GROQ_API_KEY:
        client = Groq(api_key=settings.GROQ_API_KEY)
except ImportError:
    pass


def generate_ai_summary(abstract):
    """
    Generate a donor-friendly AI summary of the research paper abstract
    using Groq's Llama 3.3 70B model.
    """
    if not abstract or len(abstract) < 30:
        return "No sufficient abstract provided for AI summarization."

    if not client:
        # Fallback: use first 2 sentences when API not configured
        sentences = abstract.split('.')
        summary = '.'.join(sentences[:2]).strip()
        return summary if summary.endswith('.') else summary + '.'

    try:
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an expert academic assistant. Generate a clear, engaging, "
                        "and donor-friendly summary of the research paper in maximum 130 words. "
                        "Make it compelling for potential funders to understand the impact."
                    )
                },
                {
                    "role": "user",
                    "content": f"Create a summary for donors:\n\n{abstract}"
                }
            ],
            temperature=0.7,
            max_tokens=220
        )
        return completion.choices[0].message.content.strip()
    except Exception as e:
        print(f"Groq AI Summary Error: {e}")
        # Fallback to simple sentence splitting
        sentences = abstract.split('.')
        summary = '.'.join(sentences[:2]).strip()
        return summary if summary.endswith('.') else summary + '.'


def extract_keywords(text):
    """
    Extract 8-12 relevant technical keywords from research text
    using Groq's Llama 3.3 70B model.
    """
    if not text or len(text) < 50:
        return []

    if not client:
        # Fallback: extract simple words as keywords
        words = text.split()
        seen = set()
        keywords = []
        for word in words:
            cleaned = word.strip('.,!?;:()[]"\'').lower()
            if len(cleaned) > 3 and cleaned not in seen:
                seen.add(cleaned)
                keywords.append(cleaned.title())
            if len(keywords) >= 10:
                break
        return keywords

    try:
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Extract 8 to 12 most relevant technical keywords from this research text. "
                        "Return only keywords separated by commas. No numbering, no explanations."
                    )
                },
                {
                    "role": "user",
                    "content": text
                }
            ],
            temperature=0.5,
            max_tokens=80
        )
        keywords_str = completion.choices[0].message.content.strip()
        return [k.strip() for k in keywords_str.split(',') if k.strip()]
    except Exception as e:
        print(f"Groq AI Keywords Error: {e}")
        return []
