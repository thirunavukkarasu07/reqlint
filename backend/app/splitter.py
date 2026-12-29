"""Split raw document text into individual requirements."""
import re

ID_RE = re.compile(r"^\s*((?:[A-Z]{2,6}[-_ ]?\d+(?:\.\d+)*)|(?:\d+(?:\.\d+)+)|(?:\d+[.)]))\s*[:\-–.)]?\s+(.*)$")
MODAL_RE = re.compile(r"\b(shall|must|should|will|may|might|could|can|needs? to|is required to|are required to)\b", re.I)
BULLET_RE = re.compile(r"^\s*(?:[-*•▪●]|\(\w\))\s+")


def split_requirements(text: str) -> list[dict]:
    """Return [{id, position, text}]. Lines with an ID start a requirement;
    continuation lines are joined. Lines without IDs are kept if they contain a modal verb."""
    blocks: list[tuple[str | None, str]] = []
    for raw in text.replace("\r", "").split("\n"):
        line = raw.strip()
        if not line:
            continue
        m = ID_RE.match(line)
        if m and len(m.group(2)) > 3:
            blocks.append((m.group(1).rstrip(".)"), m.group(2).strip()))
        elif BULLET_RE.match(line):
            blocks.append((None, BULLET_RE.sub("", line).strip()))
        elif blocks and not blocks[-1][1].rstrip().endswith((".", "?", "!")) and not line.isupper():
            blocks[-1] = (blocks[-1][0], blocks[-1][1] + " " + line)
        else:
            blocks.append((None, line))

    out: list[dict] = []
    for rid, body in blocks:
        # Split plain paragraphs into sentences when no id given
        parts = [body] if rid else re.split(r"(?<=[.!?])\s+(?=[A-Z])", body)
        for part in parts:
            part = part.strip()
            if len(part.split()) < 4 or not MODAL_RE.search(part):
                continue  # headings / prose that are not requirements
            out.append({"id": rid or f"R{len(out) + 1}", "position": len(out) + 1, "text": part})
    # ensure unique ids
    seen: dict[str, int] = {}
    for r in out:
        n = seen.get(r["id"], 0)
        seen[r["id"]] = n + 1
        if n:
            r["id"] = f"{r['id']}-{n + 1}"
    return out
