"""Find similar past risks. Small, local and free: TF-IDF over a JSON file."""
import json

from sklearn.feature_extraction.text import TfidfVectorizer

from .sprint import DATA


def similar(text: str, k: int = 2, floor: float = 0.1) -> list[dict]:
    past = json.loads((DATA / "past_risks.json").read_text(encoding="utf-8"))
    m = TfidfVectorizer(stop_words="english").fit_transform([p["risk"] for p in past] + [text])
    scores = (m[:-1] @ m[-1].T).toarray().ravel()
    best = sorted(zip(scores, past), key=lambda p: -p[0])[:k]
    return [dict(p, score=round(float(s), 2)) for s, p in best if s >= floor]
