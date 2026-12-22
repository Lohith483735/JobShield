import hashlib
import json
import os
import re

import pandas as pd
import streamlit as st

from detector import extract_emails, extract_urls
from ml.preprocessing import fields
from verification.engine import YES, NO, NA, PUBLIC
from verification.providers import COMPANIES, endpoints, public_name


def discover(message, title="", company="", email="", url=""):
    """Infer claims locally. Only reviewed legal names and public roots become lookup targets."""
    facts = fields(message)
    phrase = re.search(
        r"(?i)\b(?:hiring(?: for)?|position of|role of|offering you (?:the )?(?:role of )?)\s+"
        r"(?:(?:a|an|the)\s+)?([^\n,;.!?]{2,75}?)\s+(?:at|with|for)\s+([^\n,;.!?]{2,80})",
        message)
    facts["title"] = title.strip() or facts["title"] or (phrase[1].strip() if phrase else "")
    facts["company"] = company.strip() or facts["company"] or (phrase[2].strip() if phrase else "")
    if not facts["company"]:
        hiring = re.search(r"(?im)^\s*([\w& -]{2,55}?)\s+is hiring\b", message)
        if hiring:
            facts["company"] = hiring[1].strip()
    if not facts["title"]:
        role = re.search(r"(?im)\bhiring\s+(?:(?:a|an|for)\s+)?([^\n,;.!?]{2,70})", message)
        if role:
            facts["title"] = role[1].strip()
    claimed = facts["company"].casefold().strip(" .")
    reference = next((name for name, (legal, _, _) in COMPANIES.items()
                      if claimed in (name.casefold(), legal.casefold().rstrip("."))), "")
    emails = extract_emails(message)[:10]
    roots = [public_name(address.rsplit("@", 1)[-1]) for address in [email, *emails] if address]
    sites = [public_name(value) for value in [url, *extract_urls(message)[:10]] if value]
    domain = next((value for value in [*roots, *sites] if value and value not in PUBLIC), "")
    return reference, domain, facts


def permission(reference, domain, facts):
    if os.getenv("JOBSHIELD_ONLINE") != "1":
        st.caption("Online checks are off. You can still scan privately on this device.")
        return False
    lookups = endpoints(reference, domain)
    if not (facts["title"] or facts["job_id"]):
        lookups.pop("Greenhouse", None)
    if not lookups:
        st.caption("Local checks only. No supported company or public domain identified yet.")
        return False
    notes = []
    if "GLEIF" in lookups:
        notes.append(f"GLEIF will receive the company name {COMPANIES[reference][0]}.")
    if "Greenhouse" in lookups:
        notes.append("Greenhouse will receive a request for Cloudflare’s public vacancies.")
    if domain:
        providers = "Google DNS and Verisign" if "RDAP" in lookups else "Google DNS"
        notes.append(f"{providers} will receive the public domain {domain}.")
    st.caption(" ".join(notes) + " Your message, files and full email address stay private.")
    token = hashlib.sha256(json.dumps(lookups, sort_keys=True).encode()).hexdigest()
    return st.checkbox("Allow online checks for this scan", key="scan_consent_"+token,
                       on_change=lambda: st.session_state.pop("scan_result", None))


def findings(result):
    with st.expander("Company verification findings"):
        facts = result["facts"]
        for key, label in [("company", "Company"), ("title", "Job title"), ("job_id", "Vacancy ID"),
                           ("location", "Location"), ("employment", "Employment type"), ("posted", "Posted")]:
            if facts[key]:
                st.text(f"{label} · {facts[key]}")
        if not result["reference"]:
            st.caption("No company match in the local directory." if facts["company"] else "No company name identified.")
        else:
            st.write("Company to check", result["reference"])
        for item in result["evidence"]:
            if item["source"].startswith(("Company ·", "Vacancy ·")):
                st.text(item["source"] + " — " + item["reason"])
        st.caption("Even a matching vacancy cannot confirm who sent the offer.")
    with st.expander("External evidence and sources"):
        st.caption("Missing evidence adds no risk points. Open a source only if you want to check it yourself.")
        for item in result["evidence"]:
            color = "green" if item["status"] == YES else "red" if item["status"] == NO else "gray"
            st.badge(item["status"].capitalize(), color=color)
            st.text(item["source"] + " · " + item["reason"])
            st.caption(item["category"] + " · " + item["limitation"])
            st.caption("Retrieved " + item["retrieved"] if item["retrieved"] else
                       "No live retrieval · checked " + item["checked"])
            if item["url"]:
                st.link_button("View source", item["url"])


def performance(root):
    path = root / "evaluation"
    if not (path / "metrics.json").exists():
        st.info("Run candidate training and evaluation to generate the comparison.")
        return
    meta = json.loads((root/"models/candidate/manifest.json").read_text())
    st.write("Production · V3 logistic regression  /  Research candidate · "+meta["selected"])
    st.caption("EMSCAD grouped split · counts shown as genuine, fraud")
    st.table(pd.DataFrame({k: meta["data"][k] for k in ("train","validation","test")}, index=["Genuine", "Fraud"]))
    st.subheader("Validation · model selection")
    st.dataframe(pd.read_csv(path/"model_comparison.csv"), hide_index=True)
    st.subheader("Frozen threshold · grouped holdout")
    values = pd.DataFrame(json.loads((path/"metrics.json").read_text())).T
    st.dataframe(values.loc[values.index.str.startswith("grouped")])
    st.image(str(path/"performance.png"))
    st.caption("The reference was retrained on identical groups. The six Indian official excerpts are a separate case check, too small for performance claims.")
