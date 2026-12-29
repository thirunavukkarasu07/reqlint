"""Compare ReqLint's findings with the expected defects in samples/requirements.csv.

python -m app.check_samples [--split dev|test|all] [--mode rules|hybrid] [--csv PATH] [--quiet]
"""
import argparse, csv
from pathlib import Path
from .engine import analyze

DEFAULT_CSV = Path(__file__).resolve().parents[2] / "samples" / "requirements.csv"


def evaluate(rows, mode="rules"):
    tp = fp = fn = 0
    details = []
    for row in rows:
        text = row["text"]
        res = analyze(f"{row['id']} {text}", mode)
        found = {d["type"] for r in res["requirements"] for d in r["defects"]}
        expected = {x for x in row["expected"].split(";") if x}
        if not res["requirements"]:
            found = {"__not_split__"}
        t, f_, m = found & expected, found - expected, expected - found
        tp, fp, fn = tp + len(t), fp + len(f_), fn + len(m)
        details.append((row, sorted(m), sorted(f_)))
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": p, "recall": r, "f1": f1, "tp": tp, "fp": fp, "fn": fn, "details": details}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=["dev", "test", "fresh", "all"])
    ap.add_argument("--mode", default="rules")
    ap.add_argument("--csv", default=str(DEFAULT_CSV))
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    rows = [r for r in csv.DictReader(open(a.csv)) if a.split == "all" or r["split"] == a.split]
    out = evaluate(rows, a.mode)
    if not a.quiet:
        for row, missed, extra in out["details"]:
            if missed or extra:
                print(f"{row['id']}  {row['text'][:70]}\n      missed: {missed or '-'}   extra: {extra or '-'}")
    print(f"\n{len(rows)} requirements ({a.split}, {a.mode})  found {out['tp']}  missed {out['fn']}  extra {out['fp']}")
    print(f"precision {out['precision']:.2f}  recall {out['recall']:.2f}  F1 {out['f1']:.2f}")


if __name__ == "__main__":
    main()
