"""Compare retrieval modes on the same time-anchored, authored corpus."""

import argparse
import json
import statistics
import sys
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from listenlab import config
from listenlab.search import Document, encode, rank, semantic_ready

MODES = ("keyword", "semantic", "hybrid")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write measured counts and individual results")
    args = parser.parse_args()
    if not semantic_ready():
        raise SystemExit("Install the spaCy model before comparing the three modes.")
    corpus = json.loads((config.ROOT / "demo/lectures.json").read_text(encoding="utf-8"))
    questions = json.loads((config.ROOT / "evaluation/questions.json").read_text(encoding="utf-8"))
    docs = [
        Document(
            segment["key"], lecture["id"], lecture["title"], segment["start_ms"], segment["end_ms"],
            segment["text"], encode(segment["text"]),
        )
        for lecture in corpus["lectures"] for segment in lecture["segments"]
    ]
    by_mode = {}
    for mode in MODES:
        cases = []
        durations = []
        for question in questions:
            start = perf_counter()
            hits = rank(question["question"], docs, mode, limit=3)
            durations.append((perf_counter() - start) * 1000)
            predicted = [hit["document"].id for hit in hits]
            expected = question["expected"]
            position = predicted.index(expected) + 1 if expected in predicted else None
            cases.append({**question, "results": predicted, "rank": position})
        positive = [case for case in cases if case["expected"]]
        absent = [case for case in cases if not case["expected"]]
        by_mode[mode] = {
            "hit_at_1": sum(case["rank"] == 1 for case in positive),
            "hit_at_3": sum(case["rank"] is not None for case in positive),
            "term_hit_at_1": sum(case["rank"] == 1 for case in positive if case["type"] == "term"),
            "paraphrase_hit_at_1": sum(case["rank"] == 1 for case in positive
                                       if case["type"] == "paraphrase"),
            "miss_on_absent": sum(not case["results"] for case in absent),
            "median_ms": round(statistics.median(durations), 2),
            "cases": cases,
        }
    result = {
        "corpus": "三段自編合成錄音，參考逐字稿",
        "segments": len(docs),
        "answerable_count": len(positive),
        "absent_count": len(absent),
        "modes": by_mode,
    }
    if args.output:
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for mode, metrics in by_mode.items():
        print(f"{mode:8} Hit@1 {metrics['hit_at_1']:2}/{len(positive)}, "
              f"Hit@3 {metrics['hit_at_3']:2}/{len(positive)}, "
              f"absent correctly empty {metrics['miss_on_absent']}/{len(absent)}, "
              f"median {metrics['median_ms']} ms")


if __name__ == "__main__":
    main()
