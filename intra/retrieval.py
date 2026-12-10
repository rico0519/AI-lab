import math
import re
import threading
import unicodedata
from collections import Counter
from functools import lru_cache

import numpy as np
from opencc import OpenCC

SIMPLIFIED = OpenCC("t2s")
MODEL_LOCK = threading.RLock()
TOKEN_PATTERN = re.compile(r"[a-z0-9]+(?:[.\-][a-z0-9]+)*|[\u3400-\u9fff]+")
STOP = frozenset({
    "请问", "想问", "我的", "老师", "助教", "同学", "哪里", "什么", "哪裡", "有没",
    "可以", "需要", "时候", "怎么", "一下", "那个", "这里", "怎样", "一下", "的事",
    "要怎", "要到", "在哪", "问一", "哪一", "吗", "呢", "的", "是", "要",
    "is", "it", "what", "where", "a", "the", "to", "do",
})


def normalize(text):
    return SIMPLIFIED.convert(unicodedata.normalize("NFKC", text).casefold())


def compact(text):
    return "".join(TOKEN_PATTERN.findall(normalize(text)))


def tokens(text):
    found = []
    for token in TOKEN_PATTERN.findall(normalize(text)):
        if "\u3400" <= token[0] <= "\u9fff" and len(token) > 1:
            found.extend(token[index:index + 2] for index in range(len(token) - 1))
        else:
            found.append(token)
    return [token for token in found if token not in STOP]


def split_questions(text):
    pieces = re.split(r"[?!！？。；;\n]+", text)
    return list(dict.fromkeys(piece.strip(" ，,") for piece in pieces if piece.strip(" ，,")))[:8]


@lru_cache(maxsize=1)
def model():
    try:
        import spacy
        return spacy.load("zh_core_web_md", enable=[])
    except (OSError, ImportError):
        return None


def embed(text):
    with MODEL_LOCK:
        nlp = model()
        if nlp is None:
            return None
        doc = nlp.make_doc(normalize(text))
        units = [
            word.vector / word.vector_norm
            for word in doc
            if word.has_vector and word.vector_norm > 0 and not word.is_stop
            and not word.is_punct and word.text not in STOP
        ]
        if not units:
            return None
        mean = np.mean(units, axis=0)
        length = np.linalg.norm(mean)
        return (mean / length).tolist() if length else None


def bm25(query_terms, documents):
    term_counts = [Counter(document) for document in documents]
    lengths = [sum(count.values()) for count in term_counts]
    average = max(1, sum(lengths) / len(lengths))
    frequencies = Counter(term for count in term_counts for term in query_terms.intersection(count))
    scores = []
    for count, length in zip(term_counts, lengths, strict=True):
        norm = 1.2 * (0.25 + 0.75 * length / average)
        value = sum(
            math.log1p((len(documents) - frequencies[term] + 0.5) / (frequencies[term] + 0.5))
            * count[term] * 2.2 / (count[term] + norm)
            for term in sorted(query_terms.intersection(count))
        )
        scores.append(value)
    return scores


def reciprocal_ranks(scores):
    order = sorted(range(len(scores)), key=lambda index: (-scores[index], index))
    return {index: 1 / (60 + rank) for rank, index in enumerate(order, 1) if scores[index] > 0}


def best_source(question, sources):
    query_terms = set(tokens(question))
    if not query_terms or not sources:
        return None
    key = compact(question)
    titles = [set(tokens(source["title"] + " " + source["prompt"])) for source in sources]
    text = [
        tokens(" ".join([source["title"], source["prompt"], " ".join(source["tags"]), source["body"]]))
        for source in sources
    ]
    lexical = bm25(query_terms, text)
    vector = embed(question)
    dense = [
        float(np.dot(vector, source["vector"]))
        if vector and source["vector"] and len(vector) == len(source["vector"]) else 0.0
        for source in sources
    ]
    lexical_ranks, semantic_ranks = reciprocal_ranks(lexical), reciprocal_ranks(dense)
    candidates = []
    for i, source in enumerate(sources):
        anchors = {compact(tag) for tag in source["tags"]}
        matches = [len(tag) for tag in anchors if tag and tag in key]
        precision = len(query_terms & titles[i]) / len(query_terms)
        if not matches and not (precision >= 0.54 and dense[i] >= 0.72):
            continue
        score = lexical_ranks.get(i, 0) + semantic_ranks.get(i, 0)
        candidates.append((bool(matches), max(matches, default=0), score, i))
    if not candidates:
        return None
    return sources[max(candidates)[-1]]


def match_parts(text, sources):
    return [(part, best_source(part, sources)) for part in split_questions(text)]
