"""Parsing accuracy on real Hinglish sentences (PRD 15.1 targets, 16.3 Friday). Owner: P3.

    cd backend
    python -m app.call.parse_eval               # uses the configured LLM (keyword parser if it fails)
    python -m app.call.parse_eval --keywords    # keyword parser only, no LLM calls
    python -m app.call.parse_eval --verbose     # also list every sentence that wasn't fully right

Reads data/test_utterances.jsonl, one JSON object per line:
    {"text": "atta do kilo hai, chawal bhi kaafi hai",
     "expected": [{"item_id": "atta", "qty": 2, "unit": "kg"}, {"item_id": "rice", "level": "enough"}],
     "source": "real"}

`source` says where the sentence came from: "real" (a real person's speech, e.g. a transcribed voice
note), "team-written" or "PRD example". The report shows accuracy per source; only "real" sentences
make the number quotable as real-speech accuracy.

An expected item counts as correct when parse_stock returns that item_id and every other field given
(level, or qty + unit) matches. Quantities are compared in the item's base unit, so "500 g" atta matches
0.5 kg. Items the parser returns that weren't expected count as extras (for example, a request like
"10 kilo ghee mangwa do" turned into stock). The headline number for the slide is item accuracy:
correct expected items / all expected items. The PRD target is 85% or more.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

from app.call import parse
from app.config import DATA_DIR
from app.contracts import StockReport
from app.db import repo

UTTERANCES = DATA_DIR / "test_utterances.jsonl"
TARGET = 0.85
QTY_TOLERANCE = 0.01  # 1% in the base unit


@dataclass
class Case:
    line: int
    text: str
    expected: list[dict]
    source: str = "real"
    got: list[StockReport] = field(default_factory=list)
    parser: str = ""
    correct: int = 0
    missed: list[str] = field(default_factory=list)   # expected items not found, or found with wrong values
    extras: list[str] = field(default_factory=list)   # items returned that weren't expected

    @property
    def exact(self) -> bool:
        return self.correct == len(self.expected) and not self.extras


def load(path: Path = UTTERANCES) -> list[Case]:
    cases = []
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        try:
            row = json.loads(raw)
            cases.append(Case(line=n, text=str(row["text"]), expected=list(row.get("expected", [])),
                              source=str(row.get("source", "real"))))
        except (ValueError, KeyError, TypeError) as e:
            raise SystemExit(f"{path.name} line {n}: {e}")
    return cases


def _matches(report: StockReport, want: dict, item: dict) -> bool:
    if "level" in want and report.level != want["level"]:
        return False
    if "qty" in want:
        want_qty, _ = parse._to_base(want["qty"], want.get("unit"), item)
        if want_qty is None or report.qty is None:
            return False
        return abs(report.qty - want_qty) <= max(QTY_TOLERANCE * abs(want_qty), 1e-9)
    return True


def score(case: Case, meta: dict) -> Case:
    got = {r.item_id: r for r in case.got}
    expected_ids = set()
    for want in case.expected:
        item_id = want.get("item_id", "?")
        expected_ids.add(item_id)
        report = got.get(item_id)
        if report is not None and _matches(report, want, meta.get(item_id, {})):
            case.correct += 1
        else:
            case.missed.append(_describe_want(want) + (f" (got {_describe(report)})" if report else " (not found)"))
    case.extras = [_describe(r) for r in case.got if r.item_id not in expected_ids]
    return case


def run(cases: list[Case], keywords_only: bool = False) -> dict:
    meta = repo.get_items_meta()
    for case in cases:
        result = parse._parse_with_keywords(case.text, meta) if keywords_only else parse.parse_stock_detailed(case.text)
        case.got, case.parser = result.reports, result.source
        score(case, meta)
    total = sum(len(c.expected) for c in cases)
    correct = sum(c.correct for c in cases)
    return {
        "sentences": len(cases),
        "items_expected": total,
        "items_correct": correct,
        "item_accuracy": correct / total if total else 0.0,
        "sentences_exact": sum(c.exact for c in cases),
        "extras": sum(len(c.extras) for c in cases),
        "llm_used": sum(c.parser.startswith("llm") for c in cases),
        "keyword_used": sum(c.parser.startswith("keywords") for c in cases),
        "by_source": {src: _subtotal([c for c in cases if c.source == src])
                      for src in sorted({c.source for c in cases})},
    }


def _subtotal(cases: list[Case]) -> dict:
    total = sum(len(c.expected) for c in cases)
    correct = sum(c.correct for c in cases)
    return {"sentences": len(cases), "items_expected": total, "items_correct": correct,
            "item_accuracy": correct / total if total else 0.0, "sentences_exact": sum(c.exact for c in cases)}


def _describe(r: StockReport) -> str:
    amount = f"{r.qty:g} {r.unit}" if r.qty is not None and r.level != "empty" else (r.level or "?")
    return f"{r.item_id} {amount}"


def _describe_want(w: dict) -> str:
    amount = f"{w['qty']:g} {w.get('unit', '')}".strip() if "qty" in w else w.get("level", "mentioned")
    return f"{w.get('item_id', '?')} {amount}"


def report(totals: dict, cases: list[Case], verbose: bool) -> str:
    lines = [
        f"Parsing accuracy: {totals['items_correct']}/{totals['items_expected']} items = "
        f"{totals['item_accuracy']:.0%}  (target {TARGET:.0%}: "
        f"{'met' if totals['item_accuracy'] >= TARGET else 'NOT met'})",
        f"Sentences fully right: {totals['sentences_exact']}/{totals['sentences']}   "
        f"Extra items returned: {totals['extras']}   "
        f"Parser used: LLM {totals['llm_used']}, keywords {totals['keyword_used']}",
    ]
    for src, sub in totals["by_source"].items():
        lines.append(f"  {src}: {sub['items_correct']}/{sub['items_expected']} items = {sub['item_accuracy']:.0%}, "
                     f"{sub['sentences_exact']}/{sub['sentences']} sentences fully right")
    real = totals["by_source"].get("real", {}).get("sentences", 0)
    if real < 30:
        lines.append(f"Note: {real} real sentences. Quote this as accuracy on test sentences written by the team, "
                     "not on real speech, until there are 30+ real ones (PRD 16.3).")
    if verbose:
        for c in cases:
            if not c.exact:
                lines.append(f"\n  line {c.line} [{c.source}, {c.parser}]: {c.text}")
                lines += [f"    missed: {m}" for m in c.missed]
                lines += [f"    extra:  {x}" for x in c.extras]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Measure parse_stock accuracy on data/test_utterances.jsonl")
    ap.add_argument("--keywords", action="store_true", help="keyword parser only (no LLM calls)")
    ap.add_argument("--verbose", "-v", action="store_true", help="list every sentence that wasn't fully right")
    ap.add_argument("--file", type=Path, default=UTTERANCES, help="a different .jsonl file")
    args = ap.parse_args(argv)
    cases = load(args.file)
    totals = run(cases, keywords_only=args.keywords)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Hindi text on Windows consoles
    print(report(totals, cases, args.verbose))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
