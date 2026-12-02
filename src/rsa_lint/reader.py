"""Read RSA rows from CSV/TSV files (UTF-8 / UTF-16, comma / semicolon / tab)."""
from __future__ import annotations

import codecs
import csv
import io
import re

from .checks import Ad

HEADLINE_RE = re.compile(r"^headline\s*(\d+)$", re.IGNORECASE)
DESCRIPTION_RE = re.compile(r"^description\s*(?:line\s*)?(\d+)$", re.IGNORECASE)
PATH_RE = re.compile(r"^path\s*(\d+)$", re.IGNORECASE)
URL_COLUMNS = {"final url", "final urls"}


def decode(data: bytes, encoding: str | None = None) -> str:
    if encoding:
        return data.decode(encoding)
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16")
    if data.startswith(codecs.BOM_UTF8):
        return data[3:].decode("utf-8")
    sample = data[:2000]
    if sample and sample.count(b"\x00") > len(sample) // 4:  # UTF-16 without BOM
        return data.decode("utf-16-le" if sample[1:2] == b"\x00" else "utf-16-be")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def sniff_delimiter(text: str) -> str:
    header = text.split("\n", 1)[0]
    return max("\t;,", key=header.count) if any(d in header for d in "\t;,") else ","


def parse(text: str, delimiter: str | None = None) -> list[Ad]:
    reader = csv.reader(io.StringIO(text), delimiter=delimiter or sniff_delimiter(text))
    try:
        header = [h.strip() for h in next(reader)]
    except StopIteration:
        return []
    ads = []
    for rownum, row in enumerate(reader, start=2):
        ad, has_url = Ad(row=rownum), False
        for col, value in zip(header, row):
            low, value = col.lower(), value.strip()
            if value == "--":  # Google Ads Editor's "empty" marker
                value = ""
            if low == "campaign":
                ad.campaign = value
            elif low == "ad group":
                ad.ad_group = value
            elif low in URL_COLUMNS:
                has_url, ad.final_url = True, value
            elif m := HEADLINE_RE.match(col):
                ad.headlines[f"Headline {m.group(1)}"] = value
            elif m := DESCRIPTION_RE.match(col):
                ad.descriptions[f"Description {m.group(1)}"] = value
            elif m := PATH_RE.match(col):
                ad.paths[f"Path {m.group(1)}"] = value
        if not has_url and any(c.lower() in URL_COLUMNS for c in header):
            ad.final_url = ""  # short row: column exists but value missing
        if any(ad.headlines.values()) or any(ad.descriptions.values()):
            ads.append(ad)  # skip keyword/campaign rows that carry no ad text
    return ads


def read_file(path: str, encoding: str | None = None, delimiter: str | None = None) -> list[Ad]:
    with open(path, "rb") as f:
        return parse(decode(f.read(), encoding), delimiter)
