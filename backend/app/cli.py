"""python -m app.cli FILE [--mode rules|hybrid] [--json]"""
import argparse, json
from .reader import read_file
from .engine import analyze


def main():
    p = argparse.ArgumentParser()
    p.add_argument("file")
    p.add_argument("--mode", default="rules")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    res = analyze(read_file(a.file), a.mode)
    if a.json:
        print(json.dumps(res, indent=2))
        return
    print(f"Document score: {res['score']}/100  ({len(res['requirements'])} requirements)\n")
    for r in res["requirements"]:
        print(f"[{r['id']}] score {r['score']}: {r['text']}")
        for d in r["defects"]:
            print(f"    - {d['type']}: '{d['text']}' -> {d['message']}")


if __name__ == "__main__":
    main()
