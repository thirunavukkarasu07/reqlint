"""spaCy loader with graceful fallback when the model is missing."""
from functools import lru_cache


@lru_cache(maxsize=1)
def get_nlp():
    try:
        import spacy
        return spacy.load("en_core_web_sm")
    except Exception:
        return None


def parse(text: str):
    nlp = get_nlp()
    return nlp(text) if nlp else None
