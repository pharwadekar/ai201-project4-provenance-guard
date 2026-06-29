import os
import re
import string
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
client = Groq(api_key=api_key) if api_key and api_key != "your_key_here" else None

def evaluate_with_llm(text):
    if not client:
        print("Warning: GROQ_API_KEY not set. Using mock LLM score.")
        return 0.5
        
    prompt = f"""
    Analyze the following text and determine if it reads as human-written or AI-generated.
    Focus on semantic coherence, narrative flow, and common AI tropes (e.g., "In conclusion", "It is important to note", overly balanced phrasing).
    
    Return ONLY a single float value between 0.0 and 1.0, where 0.0 is completely human-written and 1.0 is completely AI-generated.
    Do not include any other text, explanation, or formatting in your response.
    
    Text to analyze:
    {text}
    """
    
    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=10
        )
        
        result_text = response.choices[0].message.content.strip()
        match = re.search(r'(0\.\d+|1\.0+|0|1)', result_text)
        if match:
            return float(match.group(1))
        return 0.5 # fallback
    except Exception as e:
        print(f"Error calling Groq API: {e}")
        return 0.5

def evaluate_with_stylometrics(text):
    if not text or len(text.strip()) == 0:
        return 0.5
        
    # Basic tokenization
    sentences = [s.strip() for s in re.split(r'[.!?]+', text) if len(s.strip()) > 0]
    if not sentences:
        return 0.5
        
    words = [w.strip(string.punctuation).lower() for w in text.split() if w.strip(string.punctuation)]
    if not words:
        return 0.5
        
    # 1. Type-Token Ratio (TTR)
    unique_words = set(words)
    ttr = len(unique_words) / len(words)
    # Higher AI score for lower TTR (less diversity)
    ttr_score = 1.0 - ttr
    
    # 2. Sentence Length Variance
    sentence_lengths = [len(s.split()) for s in sentences]
    mean_len = sum(sentence_lengths) / len(sentence_lengths)
    variance = sum((l - mean_len) ** 2 for l in sentence_lengths) / len(sentence_lengths) if len(sentence_lengths) > 1 else 0
    
    if variance < 5:
        variance_score = 0.9
    elif variance > 50:
        variance_score = 0.1
    else:
        variance_score = 1.0 - ((variance - 5) / 45.0)
        
    if len(sentences) == 1:
        stylometric_score = ttr_score
    else:
        stylometric_score = (ttr_score * 0.5) + (variance_score * 0.5)
        
    return max(0.0, min(1.0, stylometric_score))
