"""Find "yo im feinberg" comments in data/comments/.

Writes data/matches.csv, and docs/index.html: site/template.html with the comments embedded.

Kinds:
  exact    "yo im feinberg", any casing, spacing or punctuation
  berg     yo im + a berg/burg name or near-Feinberg ("yo im fineberg", "yo im iceberg")
  parody   yo im + something else, in a comment that mentions Feinberg
           ("feinberg if he was santa: yo im santa")
  setup    "feinberg if he was X" / "feinberg when he Y" with any other punchline
           ("feinberg if he parked illegally: yo, i gotta pay a fineberg")
  swap     the same setup about someone else ("smallant if he was a store: ...")
  no_yo    "im feinberg" without the yo
  other    yo im + something else, no Feinberg mention; often not the meme

The has_setup column marks every row using the "feinberg if/when" setup, so
has_setup=True across all kinds gives the complete set of those jokes.
"""
import csv
import json
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

DATA = Path(__file__).parent / "data"
TEMPLATE = Path(__file__).parent / "site" / "template.html"
PAGE = Path(__file__).parent / "docs" / "index.html"  # served by GitHub Pages
EXACT = re.compile(r"\by+o+\s+i\s*a?m\s+feinberg")
YO_IM = re.compile(r"\by+o+\s+i\s*a?m\s+((?:\w+\s*){1,6})")
NO_YO = re.compile(r"\bi\s*a?m\s+feinberg")
BERG = re.compile(r"b[eu]rg\b")
SEGMENT = re.compile(r"[\n.!?:;*]+")
PRONOUN = r"(?:hes|he|shes|she|theyre|they|it|his|her|their)"
SETUP = re.compile(r"^(\w+)(?: (berg|burg|sucks))? (?:if|when|whenever)\b")
TIMESTAMP = re.compile(r"\b(?:\d+:)?\d+:\d\d\b")
FILLER = re.compile(r"^(?:just|also|alternatively|no thats|no) ")
IF_NAME = re.compile(r"^if (\w+) (?:was|were)\b")
SWAP = re.compile(rf"^(\w+(?: \w+)?) if {PRONOUN} (?:was|were|is|had|got|played|did)\b")
# Ordinary sentences such as "what if he was" or "even if he had"
NOT_A_NAME = set("""what even but and as that so know imagine see like it idk sure matter because
    time wonder faster or mean well out bro especially better funny run is you maybe wr only
    think yo game cool yeah not mind be good more also nice me video honestly damn just than
    then lol cause cuz except unless ask asking tell now the a i im this him her them would
    could should crazy insane no yes oh ok okay man dude guess hope remember fact interesting
    curious case curse wondering""".split())
KINDS = ["exact", "berg", "parody", "setup", "swap", "no_yo", "other"]

# Comment ids kept in the CSV but left off the public page (accusations about real people)
HIDDEN = {"UgxcYYYsE7TxPRNa9tN4AaABAg.AU-ciujQ3AlAU-hDf021w_"}


def normalize(text):
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"['’‘`´]", "", text)
    return re.sub(r"[\W_]+", " ", text).strip()


def looks_like_feinberg(word):
    return SequenceMatcher(None, word, "feinberg").ratio() >= 0.7


def is_name(word):
    return word in ("fein", "fien", "matthew") or looks_like_feinberg(word)


def segments(text):
    """Normalized sentences, without timestamps, a leading @mention or filler."""
    text = TIMESTAMP.sub(" ", re.sub(r"^\W*@\S+", "", text))
    for part in SEGMENT.split(text):
        if part := FILLER.sub("", normalize(part)):
            yield part


def has_setup(text):
    """True for "feinberg if ...", "fein berg when ..." or "if feinberg was X: ..."."""
    for part in segments(text):
        m = SETUP.match(part)
        if m and (is_name(m.group(1)) or (m.group(1) == "fine" and m.group(2) in ("berg", "burg"))):
            return True
        m = IF_NAME.match(part)
        if m and is_name(m.group(1)) and re.search(r"[:\n]", text):
            return True
    return False


def has_swap(text):
    # A punchline follows a colon, line break or quote; plain sentences have none.
    if not re.search(r"\bif\b.*?[:\n\"“]|\byo+\b", TIMESTAMP.sub(" ", text), re.I | re.S):
        return False
    for part in segments(text):
        m = SWAP.match(part)
        if m and not NOT_A_NAME & set(m.group(1).split()):
            return True
    return False


def classify(text):
    t = normalize(text)
    if EXACT.search(t):
        return "exact"
    names = YO_IM.findall(t)
    for name in names:
        words = name.split()
        if BERG.search(name) or looks_like_feinberg("".join(words[:2])) or looks_like_feinberg(words[0]):
            return "berg"
    setup = has_setup(text)
    if names and (setup or "feinberg" in t):
        return "parody"
    if setup:
        return "setup"
    if has_swap(text):
        return "swap"
    if NO_YO.search(t):
        return "no_yo"
    return "other" if names else None


def main():
    rows, total = [], 0
    for path in (DATA / "comments").glob("*.json"):
        video = json.loads(path.read_text())
        for c in video["comments"]:
            total += 1
            kind = classify(c["text"] or "")
            if kind:
                ts = c["timestamp"]
                rows.append({
                    "kind": kind, "has_setup": has_setup(c["text"]), "text": c["text"], "author": c["author"],
                    "likes": c["like_count"] or 0,
                    "approx_date": datetime.fromtimestamp(ts, timezone.utc).date() if ts else "",
                    "is_reply": c["parent"] != "root", "video_title": video["title"],
                    "url": f"https://www.youtube.com/watch?v={video['video_id']}&lc={c['id']}",
                })
    rows.sort(key=lambda r: (KINDS.index(r["kind"]), -r["likes"]))
    with open(DATA / "matches.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, ["kind", "has_setup", "text", "author", "likes", "approx_date",
                               "is_reply", "video_title", "url"])
        w.writeheader()
        w.writerows(rows)
    # "<" is escaped so no comment can close the script tag
    # The page is public, so usernames stay in the CSV only
    public = [{k: v for k, v in r.items() if k not in ("author", "is_reply")}
              for r in rows if r["url"].split("&lc=")[1] not in HIDDEN]
    for r in public:
        text = re.sub(r"^\W*@[\w.\-]+\s*", "", r["text"])
        r["text"] = re.sub(r"(?<!\w)@[\w.\-]{3,}", "@someone", text)
    embedded = json.dumps(public, ensure_ascii=False, default=str).replace("<", "\\u003c")
    PAGE.parent.mkdir(exist_ok=True)
    PAGE.write_text(TEMPLATE.read_text().replace("/*COMMENTS*/[]", embedded, 1))
    counts = Counter(r["kind"] for r in rows)
    print(f"{total} comments scanned;", ", ".join(f"{k}: {counts[k]}" for k in KINDS))
    print("feinberg if/when setups, all kinds:", sum(r["has_setup"] for r in rows))


if __name__ == "__main__":
    main()
