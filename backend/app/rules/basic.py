"""Rule-based checks R1-R8. Each rule returns defect dicts with spans relative to the requirement text."""
import re
from ..nlp import parse

VAGUE = ["user-friendly", "user friendly", "easy to use", "easy", "fast", "quickly", "quick", "efficient", "efficiently",
         "flexible", "robust", "reliable", "secure", "scalable", "appropriate", "adequate", "adequately", "appropriately", "reliably", "sufficient", "reasonable",
         "as soon as possible", "asap", "minimal", "maximum", "optimal", "intuitive", "seamless", "good", "better",
         "best", "high performance", "modern", "simple", "normal", "acceptable", "timely", "enough", "large", "small",
         "many", "several", "some", "few", "various", "high", "short", "maintainable", "portable", "responsive", "convenient", "state-of-the-art", "multiple", "most", "significant", "significantly", "extensible", "peak"]
WEAK_MODALS = ["should", "may", "might", "could", "would"]
OPEN_ENDED = ["etc.", "etc", "and so on", "and so forth", "and/or", "such as", "including but not limited to",
              "as needed", "if necessary", "as appropriate", "and more", "or similar"]
COMPARATIVES = ["faster", "better", "more", "less", "higher", "lower", "greater", "smaller", "larger", "improved",
                "easier", "quicker", "shorter", "longer", "fewer", "reduced", "increased", "enhanced"]
MEASURABLE_ADJ = re.compile(r"\b(performance|speed|time|latency|response|load|capacity|availability|uptime|throughput|"
                            r"memory|accuracy|bandwidth|storage)\b", re.I)
NUMBER_UNIT = re.compile(r"\b\d+(?:[.,]\d+)?\s*%|\b\d+(?:[.,]\d+)?\s*(?:ms|s|sec(?:onds?)?|min(?:utes?)?|hours?|days?|users?|requests?|mb|gb|kb|tb|"
                         r"fps|mbps|kbps|characters?|items?|records?|transactions?|tps|rps|x|times|bytes?)\b", re.I)
PRONOUNS = ["it", "they", "them", "its", "their"]
BE_PARTICIPLE = re.compile(r"\b(?:is|are|be|been|being|was|were|shall be|must be|should be|will be)\s+(\w+(?:ed|en|wn|nt))\b", re.I)
ACTOR_BY = re.compile(r"\bby\s+(?!(?:the\s+)?(?:end|start|beginning|week|month|year|day|\d))(?:the\s+)?\w+", re.I)


def _find(text: str, words: list[str], whole=True):
    hits = []
    low = text.lower()
    for w in sorted(words, key=len, reverse=True):
        pat = r"(?<![\w-])" + re.escape(w.lower()) + (r"(?![\w-])" if not w.endswith(".") else "")
        for m in re.finditer(pat, low):
            if any(s <= m.start() < e for s, e in [(h[0], h[1]) for h in hits]):
                continue
            hits.append((m.start(), m.end(), text[m.start():m.end()]))
    return sorted(hits)


def _d(rule, type_, char, span, text, msg, sug=""):
    return {"rule": rule, "type": type_, "characteristic": char, "span": [span[0], span[1]],
            "text": text[span[0]:span[1]], "message": msg, "suggestion": sug, "source": "rule"}


def r1_vague(text):
    return [_d("R1", "vague_term", "unambiguous", (s, e), text,
               f"'{w}' is vague and cannot be tested.", "Replace with a measurable value, e.g. 'within 2 seconds'.")
            for s, e, w in _find(text, VAGUE)]


def r2_weak_modal(text):
    return [_d("R2", "weak_modal", "verifiable", (s, e), text,
               f"'{w}' is not binding, so it is unclear whether this is mandatory.", "Use 'shall' for mandatory requirements.")
            for s, e, w in _find(text, WEAK_MODALS)]


def r3_open_ended(text):
    return [_d("R3", "open_ended", "complete", (s, e), text,
               f"'{w}' leaves the list open, so nobody knows when it is finished.", "List every item explicitly.")
            for s, e, w in _find(text, OPEN_ENDED)]


def r4_no_measure(text):
    if NUMBER_UNIT.search(text):
        return []
    m = MEASURABLE_ADJ.search(text)
    low = text.lower()
    if m and re.search(r"\b(at a|one at a|per|each|every|real)[- ]time\b|\bdate and time\b|\btimestamps?\b", low):
        m = None  # 'at a time', 'real-time' are not timing targets
    if m and ("shall" in low or "must" in low or "should" in low):
        return [_d("R4", "no_measurable_value", "verifiable", (m.start(), m.end()), text,
                   f"'{m.group(0)}' is mentioned but no number or unit is given.",
                   "Add a target value with a unit, e.g. '95% of requests in under 2 seconds'.")]
    return []


def r5_compound(text):
    doc = parse(text)
    low = text.lower()
    out = []
    # two modal verbs joined by 'and'/'or'
    for m in re.finditer(r"\b(shall|must|should|will)\b[^.;]*?\b(and|or)\b[^.;]*?\b(shall|must|should|will)\b", low):
        a = re.search(r"\b(and|or)\b", low[m.start():m.end()])
        s = m.start() + a.start()
        out.append(_d("R5", "compound", "singular", (s, s + len(a.group(0))), text,
                      "This sentence contains more than one requirement.", "Split into separate requirements."))
        return out
    if doc is not None:
        for tok in doc:
            if tok.dep_ == "cc" and tok.lower_ in ("and", "or") and tok.head.pos_ == "VERB":
                conj = [c for c in tok.head.children if c.dep_ == "conj" and c.pos_ == "VERB"]
                if any(c.i > tok.i for c in conj):
                    out.append(_d("R5", "compound", "singular", (tok.idx, tok.idx + len(tok)), text,
                                  "Two different actions are joined, so this may be two requirements.",
                                  "Split into one requirement per action."))
                    break
    if not out and doc is not None:
        for tok in doc:
            nxt = doc[tok.i + 1] if tok.i + 1 < len(doc) else None
            if tok.lower_ in ("and", "or") and tok.i > 0 and doc[tok.i - 1].text == "," and nxt is not None \
                    and nxt.tag_ in ("VB", "VBP") and any(t.tag_ in ("VB", "VBP") and t.i < tok.i and t.text != "be" for t in doc[:tok.i]
                                                          if t.lower_ not in ("shall", "must", "will", "should")):
                out.append(_d("R5", "compound", "singular", (tok.idx, tok.idx + len(tok)), text,
                              "A list of actions is joined, so this may be several requirements.",
                              "Split into one requirement per action."))
                return out
    if doc is None and re.search(r"\bshall\b\s+\w+\s+\w+[^,.]*\b(and|or)\s+\w+(?:e|s|ed)?\b", low):
        m = re.search(r"\b(and|or)\b", low)
        out.append(_d("R5", "compound", "singular", (m.start(), m.end()), text,
                      "This sentence may contain more than one requirement.", "Split into separate requirements."))
    return out


def r6_passive(text):
    m = BE_PARTICIPLE.search(text)
    if not m:
        return []
    modal = re.search(r"\b(shall|must|should|will)\b", text, re.I)
    if modal and m.start() < modal.start():
        return []  # passive inside a condition clause ("Where X is enabled, the system shall ...")
    after = text[m.end():m.end() + 40]
    if re.match(r"\s*(using|with)\b", after, re.I):
        return []  # 'stored using bcrypt', 'logged in the audit table' describe how/where, actor is the system
    if ACTOR_BY.match(after.strip()):
        return []
    return [_d("R6", "passive_no_actor", "unambiguous", (m.start(), m.end()), text,
               "Passive voice hides who or what performs the action.", "Name the actor, e.g. 'The system shall ...'.")]


def r7_pronoun(text):
    out = []
    for s, e, w in _find(text, PRONOUNS):
        out.append(_d("R7", "ambiguous_pronoun", "unambiguous", (s, e), text,
                      f"'{w}' may refer to more than one thing.", "Repeat the noun instead of using a pronoun."))
    # only flag if there are at least two candidate nouns before the pronoun
    if not out:
        return []
    doc = parse(text)
    if doc is not None:
        keep = []
        for d in out:
            plural = d["text"].lower() in ("they", "them", "their")
            nouns = [t for t in doc if t.pos_ in ("NOUN", "PROPN") and t.idx < d["span"][0]
                     and (t.tag_ in ("NNS", "NNPS")) == plural]
            anynoun = [t for t in doc if t.pos_ in ("NOUN", "PROPN") and t.idx < d["span"][0] and not re.fullmatch(r"[A-Z]*-?\d+[.\d]*", t.text)]
            if len(nouns) >= 2 or (not anynoun and d["text"].lower() == "it"):
                keep.append(d)  # 'It shall ...' at the start has nothing to refer to
        return keep[:1]
    return out[:1] if len(re.findall(r"\b[A-Za-z]{4,}\b", text[:out[0]["span"][0]])) > 5 else []


def r8_comparative(text):
    out = []
    for s, e, w in _find(text, COMPARATIVES):
        tail = text[e:].lower()
        if re.search(r"\bthan\b|\bcompared (?:to|with)\b|\bfrom\b.*\bto\b|\bby\s+\d", tail):
            continue
        if w.lower() == "more" and re.match(r"\s+than", tail):
            continue
        out.append(_d("R8", "comparative_no_baseline", "verifiable", (s, e), text,
                      f"'{w}' is relative but gives no baseline to compare with.",
                      "State the baseline and target, e.g. 'at least 30% faster than version 1.0'."))
    return out[:1]


ABSOLUTE = ["always", "never", "100%", "completely", "entirely", "no errors", "without fail",
            "under all circumstances", "at all times"]
PLACEHOLDER_RE = re.compile(r"\b(?:TBD|TBC|TBA|to be (?:determined|confirmed|decided|defined|announced)|XXX)\b|\?\?\?|<[^>]+>|\[[^\]]+\]", re.I)
ESCAPE = ["where possible", "if possible", "as far as possible", "if feasible", "when feasible", "as appropriate",
          "unless otherwise", "to the extent possible", "if practical", "where appropriate", "wherever possible",
          "insofar as", "when possible", "as required", "as needed"]


def r9_absolute(text):
    return [_d("R9", "absolute_claim", "feasible", (s, e), text,
               f"'{w}' is an absolute claim that is rarely achievable or testable.",
               "Limit the claim, e.g. 'for at least 99.9% of requests'.")
            for s, e, w in _find(text, ABSOLUTE)][:1]


def r10_placeholder(text):
    m = PLACEHOLDER_RE.search(text)
    if not m:
        return []
    return [_d("R10", "placeholder", "complete", (m.start(), m.end()), text,
               f"'{m.group(0)}' is a placeholder, so the requirement is unfinished.", "Fill in the real value before approval.")]


def r11_escape(text):
    return [_d("R11", "escape_clause", "verifiable", (s, e), text,
               f"'{w}' lets the developer decide whether to comply.", "Remove the clause or state the exact condition.")
            for s, e, w in _find(text, ESCAPE)][:1]


def r12_long(text):
    words = list(re.finditer(r"\S+", text))
    if len(words) <= 40:
        return []
    return [_d("R12", "over_long", "singular", (words[40].start(), len(text)), text,
               f"This requirement has {len(words)} words, which makes it hard to read and test.",
               "Split it into shorter requirements of one idea each.")]


RULES = [r1_vague, r2_weak_modal, r3_open_ended, r4_no_measure, r5_compound, r6_passive, r7_pronoun, r8_comparative,
         r9_absolute, r10_placeholder, r11_escape, r12_long]


def run_rules(text: str) -> list[dict]:
    out = []
    for rule in RULES:
        out.extend(rule(text))
    out.sort(key=lambda d: d["span"][0])
    return out
