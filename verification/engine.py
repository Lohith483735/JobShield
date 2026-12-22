"""Separate provider observations, local inference and experimental policy."""
import os
import re
from datetime import datetime, timezone
from uuid import uuid4

from rapidfuzz import fuzz
from ml.preprocessing import PATTERNS, clean, signals
from verification.providers import COMPANIES, endpoints, fetch, normalize, now, registration, Unavailable

YES, NO, ABSENT = "CORROBORATED", "CONFLICTING EVIDENCE", "NOT FOUND"
NA, MANUAL = "UNAVAILABLE", "MANUAL VERIFICATION REQUIRED"
PUBLIC = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "proton.me", "icloud.com"}
CASES = {
    "nrdrm": ("2104089", "Rural Development disavowed the claimed ministry affiliation."),
    "jg building group": ("2260999", "Housing and Urban Affairs denied authorizing the referenced recruitment."),
}


def evidence(source, url, status, reason, category, limit, detail="", retrieved=None):
    return dict(source=source, url=url, status=status, reason=reason, category=category,
                limitation=limit, detail=detail, checked=now(), retrieved=retrieved)


def employer_match(data, company):
    names = [x["attributes"]["entity"]["legalName"]["name"] for x in data["data"]]
    if not names:
        return ABSENT, "No company record found in the returned LEI data."
    exact = [v for v in names if v.casefold() == COMPANIES[company][0].casefold()]
    if len(exact) == 1:
        return YES, "Company record found for the exact legal name."
    return MANUAL, "Ambiguous company match. Compare the legal name and registration details."


def vacancy(jobs, facts, text):
    choices = []
    for item in jobs:
        title = fuzz.token_sort_ratio(facts.get("title", "").lower(), item["title"].lower())
        same_id = facts.get("job_id") and facts["job_id"] in (str(item["id"]), str(item.get("requisition_id")))
        matched, conflicts = [], []
        for key, other in [("location", (item.get("location") or {}).get("name")),
                           ("employment", item.get("employment_type")), ("posted", item.get("first_published"))]:
            value = facts.get(key)
            if value and other:
                if key == "posted":
                    other = other[:10]
                (matched if fuzz.partial_ratio(value.lower(), other.lower()) >= 85 else conflicts).append(key)
        if item.get("content") and text:
            score = fuzz.token_set_ratio(clean(item["content"])[:5000].lower(), clean(text)[:5000].lower())
            if score > 80:
                matched.append("description")
        if same_id and facts.get("title") and title < 50:
            conflicts.append("title")
        if same_id or (facts.get("title") and title >= 72):
            strong = bool(same_id or (title >= 94 and matched and not facts.get("job_id")))
            status = NO if same_id and conflicts else YES if strong and not conflicts else MANUAL
            detail = ("Conflicting vacancy information: " + ", ".join(conflicts) if status == NO else
                      "Matching vacancy found." if status == YES else "Possible matching vacancy.")
            ident = str(item["id"])
            if re.fullmatch(r"\d{1,15}", ident):
                detail += " Board ID " + ident
            if matched:
                detail += " · aligns on " + ", ".join(matched)
            choices.append((bool(same_id), strong and not conflicts, title, status, detail))
    return max(choices)[-2:] if choices else (ABSENT, "No matching vacancy located on this board.")


def consistency(host, official):
    if not host:
        return "No valid domain."
    if official and (host == official or host.endswith("."+official)):
        return "Matches listed domain" + (" (subdomain)." if host != official else ".")
    if host in PUBLIC:
        return "Public mail service. Check identity separately."
    if official:
        lookalike = "xn--" in host or fuzz.ratio(host, official) >= 78 or official in host
        return "Possible lookalike domain." if lookalike else "Different domain. Check agency authorization."
    return "No reference domain available."


def interpret(key, data, company, domain, facts, text):
    if key == "GLEIF":
        return employer_match(data, company)
    if key == "Greenhouse":
        return vacancy(data["jobs"], facts, text)
    if key == "RDAP":
        return YES, registration(data, domain)
    if data.get("Status") not in (0, 3) or data.get("TC"):
        return NA, "DNS response inconclusive."
    answers = [x for x in data.get("Answer", []) if x["type"] == (1 if key=="A" else 15)]
    if not answers or (key=="MX" and all(x["data"].endswith(" .") for x in answers)):
        return ABSENT, f"No usable {key} answer."
    return YES, f"{key} record returned for the approved domain."


def collect(company, domain, facts, text, consent=False, getter=None):
    result = []
    getter = getter or fetch
    live = consent and os.getenv("JOBSHIELD_ONLINE") == "1"
    urls = endpoints(company, domain)
    if company in COMPANIES:
        _, official, link = COMPANIES[company]
        result.append(evidence(company, link, MANUAL, "Reference domain: "+official, "Employer reference",
                               "Curated on 2026-12-22. Check current contact guidance directly."))
    for key, label, limit in [
        ("GLEIF", "Company · GLEIF", "LEI coverage is partial. Not proof of a recruiter."),
        ("Greenhouse", "Vacancy · Greenhouse", "Cloudflare board only. Missing fields ignored. Verify the sender separately."),
        ("MX", "Mail · Google DNS", "A mail route cannot prove mailbox control."),
        ("A", "Domain · Google DNS", "DNS resolution does not validate a website."),
        ("RDAP", "Registration · Verisign", "COM and NET only. Age is not proof of legitimacy."),
    ]:
        url = urls.get(key, "")
        stamp = None
        category = {"GLEIF":"LEI registry", "Greenhouse":"Employer ATS", "RDAP":"Domain registry"}.get(key, "DNS resolver")
        if not url or not live or (key=="Greenhouse" and not (facts.get("title") or facts.get("job_id"))):
            status, reason = NA, "Offline, no consent or no supported input."
        else:
            try:
                data = getter(url)
                stamp = now()
                status, reason = interpret(key, data, company, domain, facts, text)
            except Unavailable as error:
                status, reason = NA, str(error)
            except (ValueError, AttributeError, KeyError, TypeError, IndexError, StopIteration, OSError, RecursionError):
                status, reason = NA, "Source unavailable or invalid response."
        result.append(evidence(label, url, status, reason, category, limit, retrieved=stamp))
    for phrase, (number, reason) in CASES.items():
        if phrase in clean(text+" "+facts.get("company","")).casefold():
            result.append(evidence("PIB · "+number, "https://www.pib.gov.in/PressReleasePage.aspx?PRID="+number,
                                   MANUAL, reason, "Official advisory", "Name match only. Confirm the specific incident. Curated 2026-12-22."))
    result.extend([
        evidence("MCA", "https://www.mca.gov.in/", MANUAL, "Look up Indian company master data.", "Government",
                 "Manual access. Not every business is incorporated."),
        evidence("I4C", "https://cybercrime.gov.in/Webform/suspect_search_repository.aspx", MANUAL,
                 "Check suspect identifiers manually.", "Government", "Reports can be allegations."),
        evidence("Threat reputation", "", NA, "No licensed reputation feed configured.", "Unavailable",
                 "No conclusion about safety."),
    ])
    return list({(x["source"], x["url"]): x for x in result}.values())


def decide(result, text, company="", domain="", facts=None, consent=False):
    facts = facts or {}
    official = COMPANIES.get(company, ("","",""))[1]
    result.update(report_id=uuid4().hex, scanned=now(), version="V3 LR + V4 advisory 1",
                  evidence=collect(company, domain, facts, text, consent))
    notes = []
    for kind, hosts in [("Email", [normalize(v.rsplit("@",1)[-1]) for v in result["emails"][:10]]),
                        ("Website", [normalize(v) for v in result["urls"][:10]])]:
        notes.extend(kind+" · "+consistency(host, official) for host in hosts)
    result["domain_notes"] = list(dict.fromkeys(notes))
    flags = result["warnings"]

    def add(label, weight, critical=False):
        flags.append(dict(message=label, weight=weight, critical=critical))

    for index, (name, hit) in enumerate(zip(PATTERNS, signals(clean(text)))):
        if hit and index in (0, 6) and not any(f["critical"] for f in flags):
            add(name, 45, True)
        elif hit and index in (3, 8, 9):
            add(name, 15)
    if any("lookalike" in x or "Different domain" in x for x in notes):
        add("Domain inconsistency with the selected employer", 15)
    if any("Public mail" in x for x in notes) and not any(
            "Public recruiter" in f["message"] for f in flags):
        add("Public email service. Verify the sender independently", 5)
    if any(x["status"] == NO for x in result["evidence"]):
        add("Conflicting official vacancy details", 25)
    if any(x["source"].startswith("PIB") for x in result["evidence"]):
        add("Compare the claimed affiliation with an official advisory", 10)
    ml = result["ml_score"]
    points = min(100, sum(x["weight"] for x in flags))
    critical = any(x["critical"] for x in flags)
    score = max(80 if critical else 0, min(100, points + .60*(ml or 0)))
    level = ("HIGH CONCERN" if score >= 70 else
             "REVIEW REQUIRED" if score >= 40 or flags else
             "INSUFFICIENT EVIDENCE" if ml is None or len(text.split()) < 8 else
             "LOWER DETECTED RISK")
    result.update(rule_score=points, hybrid_score=round(score, 2), risk_level=level)
    return result
