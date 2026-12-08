import logging
import math
import re
import threading
import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from opencc import OpenCC

LOG = logging.getLogger(__name__)
TO_SIMPLIFIED = OpenCC("t2s")
TO_TRADITIONAL = OpenCC("s2twp")
TOKEN_PATTERN = re.compile(r"[a-z]+[a-z0-9]*|[0-9]+(?:\.[0-9]+)?|[\u3400-\u9fff]+")
STOP = {
    "老师", "同学", "哪里", "哪一", "一段", "一下", "什么", "时候", "有提", "有讲",
    "这里", "那个", "怎么", "怎样", "可以", "请问", "课堂", "上课", "想找",
    "我想", "影片", "录音", "的例", "例子", "的时", "提到", "讲过", "如何",
    "the", "and", "what", "where", "is", "of", "a", "to", "in", "does", "did", "when",
}
SEMANTIC_FLOOR = 0.50
RRF_K = 60
NLP_LOCK = threading.RLock()


def normalize(text):
    return TO_SIMPLIFIED.convert(unicodedata.normalize("NFKC", text).lower())


def keywords(text):
    tokens = []
    for token in TOKEN_PATTERN.findall(normalize(text)):
        if "\u3400" <= token[0] <= "\u9fff" and len(token) > 1:
            tokens.extend(token[index:index + 2] for index in range(len(token) - 1))
        else:
            tokens.append(token)
    return [token for token in tokens if token not in STOP]


@lru_cache(maxsize=1)
def embedding_model():
    try:
        import spacy

        return spacy.load("zh_core_web_md", enable=[])
    except (ImportError, OSError) as error:
        LOG.warning("Embedding model unavailable: %s", error)
        return None


def semantic_ready():
    with NLP_LOCK:
        return embedding_model() is not None


def encode(text):
    with NLP_LOCK:
        model = embedding_model()
        if model is None:
            return None
        doc = model.make_doc(normalize(text))
        vectors = [
            token.vector / token.vector_norm
            for token in doc
            if token.has_vector and token.vector_norm > 0 and not token.is_punct
            and not token.is_stop and token.text not in STOP
        ]
        if not vectors:
            return None
        mean = np.mean(vectors, axis=0)
        magnitude = np.linalg.norm(mean)
        return (mean / magnitude).tolist() if magnitude else None


@dataclass(frozen=True)
class Document:
    id: str
    lecture_id: str
    lecture_title: str
    start_ms: int
    end_ms: int
    text: str
    embedding: list[float] | None


def lexical_scores(query, docs):
    query_terms = set(keywords(query))
    counts = [Counter(keywords(doc.text)) for doc in docs]
    if not query_terms or not counts:
        return {}
    lengths = [sum(count.values()) for count in counts]
    average_length = max(1, sum(lengths) / len(lengths))
    df = Counter(term for count in counts for term in query_terms.intersection(count))
    scores = {}
    for doc, count, length in zip(docs, counts, lengths):
        norm = 1.2 * (0.25 + 0.75 * length / average_length)
        score = sum(
            math.log1p((len(docs) - df[term] + 0.5) / (df[term] + 0.5))
            * count[term] * 2.2 / (count[term] + norm)
            for term in sorted(query_terms.intersection(count))
        )
        if score > 0:
            scores[doc.id] = score
    return scores


def semantic_scores(query, docs):
    query_vector = encode(query)
    if not query_vector:
        return {}
    scores = {}
    for doc in docs:
        if doc.embedding and len(doc.embedding) == len(query_vector):
            score = float(np.dot(query_vector, doc.embedding))
            if score >= SEMANTIC_FLOOR:
                scores[doc.id] = score
    return scores


def ordered(scores):
    return sorted(scores, key=lambda key: (-scores[key], key))


def rank(query, docs, mode, limit=5):
    lexical = lexical_scores(query, docs) if mode != "semantic" else {}
    semantic = semantic_scores(query, docs) if mode != "keyword" else {}
    if mode == "hybrid":
        scores = {}
        for channel in (lexical, semantic):
            for position, key in enumerate(ordered(channel), start=1):
                scores[key] = scores.get(key, 0.0) + 1 / (RRF_K + position)
    else:
        scores = lexical if mode == "keyword" else semantic
    by_id = {doc.id: doc for doc in docs}
    return [
        {"document": by_id[key], "score": scores[key], "keyword": lexical.get(key),
         "semantic": semantic.get(key)}
        for key in ordered(scores)[:limit]
    ]
