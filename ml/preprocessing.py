"""Shared, deterministic local transformations. No learned corpus statistics."""
import html
import re
import unicodedata
from urllib.parse import urlsplit

import numpy as np
from detector import extract_emails, extract_urls


def clean(value):
    if value is None or str(value) in ("nan", "<NA>"):
        return ""
    value = unicodedata.normalize("NFKC", html.unescape(str(value)))
    value = re.sub(r"</?[a-zA-Z][^<>\n]{0,500}>", " ", value)
    return " ".join(value.replace("\u200b", "").split())


def redact(text):
    text = re.sub(r"(?i)\b(?:password|OTP|PIN|aadhaar|account number)\s*[:=]\s*\S+", "[private]", text)
    text = re.sub(r"[\w.+%-]{1,64}@(?=[\w.-]+\.)", "contact@", text)
    text = re.sub(r"(?i)(https?://)[^/\s]+@", r"\1", text)
    text = re.sub(r"(?i)(https?://[^/\s?#]+)\S*", r"\1", text)
    return re.sub(r"(?:\d[ .()-]?){8,}", "[number]", text)


def fields(text):
    values = {}
    for field, pattern in {
        "company": "employer|company(?: name)?|organization",
        "title": "position|role|job title|title",
        "location": "location|city",
        "employment": "employment type|job type",
        "job_id": "job id|requisition id|vacancy id",
        "posted": "posted|posting date",
    }.items():
        match = re.search(rf"(?im)^\s*(?:{pattern})\s*[:#-]\s*([^\n|;]{{1,120}})", text)
        values[field] = clean(match[1]) if match else ""
    for field, pattern in {"salary": "salary|stipend|compensation", "fee": "fee|deposit"}.items():
        match = re.search(rf"(?i)\b(?:{pattern})\b[^\n.!?]{{0,36}}\d[\d,]*", text)
        values[field] = match[0] if match else ""
    return values


PATTERNS = {
    "Upfront recruitment payment": r"\b(?:pay|send|deposit|transfer|submit|remit)\b.{0,55}\b(?:fees?|deposit|payment|money)\b",
    "Registration fee": r"\bregistration fees?\b",
    "Security deposit": r"\bsecurity deposit\b",
    "Unusual earnings claim": r"(?:earn|salary|income).{0,24}(?:per day|daily|unlimited|without work)",
    "Guaranteed employment": r"guaranteed (?:employment|job|placement)",
    "Selection without assessment": r"(?:no|without) (?:assessment|interview|test)|direct selection",
    "Banking or credential request": r"\b(?:share|provide|send|enter|disclose|submit|give)\b.{0,36}\b(?:otp|password|upi pin|bank details|cvv|banking pin|one.time password)\b",
    "Urgency": r"immediately|limited slots|act now|within \d+ hours|today only",
    "Unusual requirement": r"(?:whatsapp|telegram) only|buy (?:equipment|a kit)|purchase gift cards",
    "Possible impersonation": r"(?:official|verified) (?:agent|representative).{0,40}(?:gmail|yahoo)|xn--",
}
RULES = [re.compile(pattern, re.I) for pattern in PATTERNS.values()]
NEGATIVE = re.compile(r"(?:never|do not|don['’]t|not required to|no need to|must not|will not|avoid|not to|no)\s+(?:ever\s+)?$", re.I)


def positive(text, match):
    previous = text[max(0, match.start()-45):match.start()]
    return not NEGATIVE.search(previous) and not re.search(
        r"(?:never|do not|don['’]t|no need to) pay (?:a |any )?$", previous, re.I)


def signals(text):
    return [int(any(positive(text, m) for m in rule.finditer(text))) for rule in RULES]


def features(texts):
    rows = []
    for text in texts:
        domains = {v.split("@")[-1].lower() for v in extract_emails(text)}
        links = set()
        for url in extract_urls(text)[:10]:
            try:
                links.add(urlsplit(url if "://" in url else "https://"+url).hostname or "")
            except ValueError:
                continue
        public = bool(domains & {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com"})
        mismatch = bool(domains and links and not any(
            host == d or host.endswith("." + d) for host in links for d in domains))
        rows.append(signals(text) + [public, mismatch, len(text.split()) < 30])
    return np.array(rows, dtype=np.float32)