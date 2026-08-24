import re

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False

try:
    import fitz  # PyMuPDF
    HAS_FITZ = True
except ImportError:
    HAS_FITZ = False

def extract_text_from_pdf(pdf_file):
    """Extract text from uploaded PDF file safely."""
    if not HAS_FITZ or not pdf_file:
        return ""
    
    try:
        pdf_file.seek(0)
        doc = fitz.open(stream=pdf_file.read(), filetype="pdf")
        text = ""
        # Extract from first 10 pages to avoid excessive processing
        for page in doc[:10]:
            text += page.get_text() + " "
        return text.strip()
    except Exception as e:
        print(f"PDF extraction error: {e}")
        return ""

def calculate_similarity(text1, text2):
    """Calculate similarity percentage between two texts."""
    if not text1 or not text2:
        return 0.0
        
    if HAS_SKLEARN:
        try:
            vectorizer = TfidfVectorizer(stop_words='english')
            tfidf_matrix = vectorizer.fit_transform([text1, text2])
            similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
            return float(similarity * 100)
        except Exception as e:
            print(f"Sklearn similarity error: {e}")
            # Fallback to Jaccard if Sklearn fails
            pass
            
    # Fallback: Simple keyword overlap (Jaccard similarity) on words > 3 chars
    words1 = set(w for w in re.findall(r'\w+', text1.lower()) if len(w) > 3)
    words2 = set(w for w in re.findall(r'\w+', text2.lower()) if len(w) > 3)
    if not words1 or not words2:
        return 0.0
        
    intersection = words1.intersection(words2)
    union = words1.union(words2)
    return float(len(intersection) / len(union) * 100)

def detect_suspicious_submission(new_paper, existing_papers, pdf_file=None):
    """
    Compare new paper with existing papers and return best match.
    Returns: (max_similarity_score, most_similar_paper, is_suspicious)
    """
    try:
        # Get text for the new paper
        new_text = ""
        if pdf_file:
            new_text = extract_text_from_pdf(pdf_file)
            
        # Fallback to abstract if PDF extraction failed or empty
        if not new_text or len(new_text.split()) < 50:
            new_text = (new_paper.title or "") + " " + (new_paper.abstract or "")
            
        max_sim = 0.0
        best_match = None
        
        for paper in existing_papers:
            # Create comparison text from existing paper
            # We use title + abstract since reading all PDFs from DB is too heavy
            existing_text = (paper.title or "") + " " + (paper.abstract or "")
            
            sim = calculate_similarity(new_text, existing_text)
            if sim > max_sim:
                max_sim = sim
                best_match = paper
                
        # Define thresholds:
        # > 70% is Suspicious
        is_suspicious = max_sim > 70.0
        
        return max_sim, best_match, is_suspicious
        
    except Exception as e:
        print(f"Similarity detection error: {e}")
        return 0.0, None, False
