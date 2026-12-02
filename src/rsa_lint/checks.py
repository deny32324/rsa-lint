"""Validation rules for Google Ads Responsive Search Ads."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field

HEADLINE_MAX, DESCRIPTION_MAX, PATH_MAX = 30, 90, 15
MIN_HEADLINES, MIN_DESCRIPTIONS = 3, 2

KEYWORD_RE = re.compile(r"\{keyword:([^}]*)\}", re.IGNORECASE)
CAPS_WORD_RE = re.compile(r"\b[^\W\d_]{4,}\b")


@dataclass
class Issue:
    severity: str  # "error" | "warning"
    rule: str
    field: str
    message: str


@dataclass
class Ad:
    row: int
    campaign: str = ""
    ad_group: str = ""
    headlines: dict[str, str] = field(default_factory=dict)
    descriptions: dict[str, str] = field(default_factory=dict)
    paths: dict[str, str] = field(default_factory=dict)
    final_url: str | None = None  # None = column absent

    @property
    def label(self) -> str:
        return " / ".join(p for p in (self.campaign, self.ad_group) if p) or "(unnamed)"


@dataclass
class Result:
    ad: Ad
    issues: list[Issue]

    def to_dict(self) -> dict:
        return {"row": self.ad.row, "campaign": self.ad.campaign, "ad_group": self.ad.ad_group,
                "issues": [asdict(i) for i in self.issues]}


def char_width(ch: str) -> int:
    """Google Ads counts full-width / wide (CJK) characters as 2."""
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def ad_length(text: str) -> int:
    """Displayed length: keyword insertion counts as its default text."""
    text = unicodedata.normalize("NFC", KEYWORD_RE.sub(lambda m: m.group(1), text))
    return sum(char_width(c) for c in text)


def normalize(text: str) -> str:
    text = KEYWORD_RE.sub(lambda m: m.group(1), text).casefold()
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def check_text(name: str, text: str, limit: int, kind: str) -> list[Issue]:
    issues = []
    for m in KEYWORD_RE.finditer(text):
        n = ad_length(m.group(1))
        if not m.group(1).strip():
            issues.append(Issue("error", "keyword-default-missing", name,
                                f"keyword insertion {m.group(0)} has no default text"))
        elif n > limit:
            issues.append(Issue("error", "keyword-default-too-long", name,
                                f"keyword default text {m.group(1)!r} is {n} chars (max {limit})"))
    n = ad_length(text)
    if n > limit and not issues:  # don't repeat an over-long keyword default
        issues.append(Issue("error", f"{kind}-too-long", name,
                            f"{text!r} is {n} chars (max {limit})"))
    if "!!" in text.replace(" ", ""):
        issues.append(Issue("error", "repeated-exclamation", name, f"repeated '!' in {text!r}"))
    elif kind == "headline" and "!" in text:
        issues.append(Issue("warning", "headline-exclamation", name,
                            "Google disapproves '!' in headlines"))
    plain = KEYWORD_RE.sub(lambda m: m.group(1), text)
    letters = [c for c in plain if c.isalpha()]
    caps_words = [w for w in CAPS_WORD_RE.findall(plain) if w.isupper()]
    if len(letters) >= 8 and sum(c.isupper() for c in letters) / len(letters) > 0.6:
        issues.append(Issue("warning", "excessive-caps", name, f"mostly capital letters: {text!r}"))
    elif caps_words:
        issues.append(Issue("warning", "all-caps-word", name,
                            f"ALL CAPS word(s): {', '.join(caps_words)}"))
    return issues


def check_ad(ad: Ad) -> Result:
    issues: list[Issue] = []
    heads = {k: v for k, v in ad.headlines.items() if v.strip()}
    descs = {k: v for k, v in ad.descriptions.items() if v.strip()}
    if len(heads) < MIN_HEADLINES:
        issues.append(Issue("error", "too-few-headlines", "headlines",
                            f"{len(heads)} headline(s), at least {MIN_HEADLINES} required"))
    if len(descs) < MIN_DESCRIPTIONS:
        issues.append(Issue("error", "too-few-descriptions", "descriptions",
                            f"{len(descs)} description(s), at least {MIN_DESCRIPTIONS} required"))
    for k, v in heads.items():
        issues += check_text(k, v, HEADLINE_MAX, "headline")
    for k, v in descs.items():
        issues += check_text(k, v, DESCRIPTION_MAX, "description")
    for k, v in ad.paths.items():
        if v.strip():
            issues += [i for i in check_text(k, v, PATH_MAX, "path") if i.severity == "error"]
    issues += _duplicates(heads, "headline") + _duplicates(descs, "description")
    if ad.final_url is not None and not ad.final_url.strip():
        issues.append(Issue("error", "missing-final-url", "Final URL", "final URL is empty"))
    return Result(ad, issues)


def _duplicates(texts: dict[str, str], kind: str) -> list[Issue]:
    issues, seen_exact, seen_norm, seen_words = [], {}, {}, {}
    for name, text in texts.items():
        exact, norm = text.strip().casefold(), normalize(text)
        words = frozenset(norm.split())
        if exact in seen_exact:
            issues.append(Issue("error", f"duplicate-{kind}", name,
                                f"duplicate of {seen_exact[exact]}: {text!r}"))
        elif norm in seen_norm:
            issues.append(Issue("warning", f"near-duplicate-{kind}", name,
                                f"same as {seen_norm[norm]} except case/punctuation: {text!r}"))
        elif words in seen_words:
            issues.append(Issue("warning", f"near-duplicate-{kind}", name,
                                f"same words as {seen_words[words]} in a different order: {text!r}"))
        seen_exact.setdefault(exact, name)
        seen_norm.setdefault(norm, name)
        seen_words.setdefault(words, name)
    return issues
