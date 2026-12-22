from pathlib import Path
from urllib.parse import urlsplit

import hashlib
import joblib
import pytesseract
import streamlit as st

from activity import COLORS, bar
from database import save_analysis
from detector import analyze_job, analyze_url
from verification.engine import decide
from verification.ui import discover, permission, findings
from report_generator import generate_report
from screening import InputError, MAX_TEXT, read_upload, ocr, validate

SCANNERS = {
    "Job Offer Scanner": ("work_outline", "Job Offer"),
    "Screenshot Scanner": ("image", "Screenshot"),
    "PDF Offer Letter Scanner": ("picture_as_pdf", "PDF"),
    "URL Scanner": ("link", "URL"),
}
ACTIONS = [
    "Find the employer’s careers page independently and confirm the vacancy.",
    "Contact the employer through a published number to verify the recruiter.",
    "Decline requests for fees, passwords, OTPs or UPI PINs.",
    "If you suspect fraud, preserve the correspondence and report it to the hiring platform.",
]
state = st.session_state


@st.cache_resource
def model_pair():
    folder = Path(__file__).parent / "models"
    for name, sha in [("fraud_model.pkl", "c8c058d4434f5e203d436b0dec0c56c485692c39526a25d4133e8f6fb4fd14b1"),
                      ("vectorizer.pkl", "1b9989f8b316a8ac9433734b91f0fca936b2199d467c762187f3bc524f4f5775")]:
        if hashlib.sha256((folder/name).read_bytes()).hexdigest() != sha:
            raise InputError("Model integrity check failed. Restore trusted V3 files.")
    return joblib.load(folder / "fraud_model.pkl"), joblib.load(folder / "vectorizer.pkl")


def reset():
    for key in list(state):
        if key.startswith("scan_"):
            del state[key]
    state.epoch = state.get("epoch", 0) + 1


def invalidate():
    state.pop("scan_result", None)
    for k in list(state):
        if k.startswith("scan_consent_"):
            state[k] = False


def file_changed():
    invalidate()
    state.pop("scan_text", None)


def document(image):
    file = st.file_uploader("Recruitment screenshot" if image else "Text-based offer letter",
                            type=["png", "jpg", "jpeg"] if image else ["pdf"],
                            key=f"scan_file{state.get('epoch', 0)}", on_change=file_changed)
    st.caption("English OCR · up to 20 megapixels" if image else "Unlocked PDF · up to 20 pages")
    if not file:
        return None
    try:
        if image:
            preview = read_upload(file.getvalue(), True)
            thumb = preview.copy()
            thumb.thumbnail((680, 360))
            st.image(thumb)
        if st.button("Extract text", icon=":material/document_scanner:", on_click=file_changed):
            with st.spinner("Reading the document…"):
                value = ocr(preview) if image else read_upload(file.getvalue(), False)
            if not value:
                st.warning("No text found. Try a clearer screenshot or paste the text below.")
            state.scan_text = value[:MAX_TEXT]
            if len(value) > MAX_TEXT:
                st.warning("Only the first 50,000 characters fit. Check the text before scanning.")
    except InputError as error:
        st.error(str(error))
        return None
    except pytesseract.TesseractNotFoundError:
        st.error("Install Tesseract with English language data or enter the text manually.")
    except Exception:
        st.error("Unable to read this file. Try a smaller, intact file or use Job Offer Scanner.")
        return None
    return st.text_area("Extracted text (editable)", key="scan_text", height=200,
                        max_chars=MAX_TEXT, on_change=invalidate)


def scanner(source, path):
    st.caption("Remove private details before scanning. We never open links in your message.")
    title = company = email = url = message = requirements = benefits = ""
    with st.container(border=True):
        if source == "URL":
            url = st.text_input("Website address", placeholder="https://careers.example.com",
                                key="scan_url", max_chars=2048, on_change=invalidate).strip()
        else:
            if source == "Job Offer":
                title = st.text_input("Job title (optional)", key="scan_title", max_chars=200, on_change=invalidate)
                message = st.text_area("Recruitment message", height=190, max_chars=MAX_TEXT,
                                       key="scan_message", on_change=invalidate,
                                       placeholder="Paste the job offer or recruiter’s message here.")
            else:
                message = document(source == "Screenshot")
                if message is None:
                    st.button("Clear inputs", on_click=reset)
                    return
            with st.expander("Optional details"):
                st.caption("We look for these details automatically. Add anything missing.")
                company = st.text_input("Company name", key="scan_company", max_chars=200, on_change=invalidate)
                email = st.text_input("Recruiter email", key="scan_email", max_chars=254, on_change=invalidate).strip()
                url = st.text_input("Recruitment URL", key="scan_url", max_chars=2048, on_change=invalidate).strip()
                if source == "Job Offer":
                    requirements = st.text_area("Requirements", key="scan_req", max_chars=5000, on_change=invalidate)
                    benefits = st.text_area("Salary and benefits", key="scan_pay", max_chars=5000, on_change=invalidate)
        text = "\n".join(filter(None, [title, company, message, requirements, benefits])) if message.strip() else ""
        reference, domain, facts = discover("\n".join([message, requirements, benefits]), title, company, email, url)
        consent = permission(reference, domain, facts)
        label = {"Job Offer":"Analyse Job Offer", "Screenshot":"Analyse Screenshot",
                 "PDF":"Analyse PDF", "URL":"Check URL"}[source]
        submit = st.button(label, icon=":material/radar:", type="primary", width="stretch",
                           disabled="scan_result" in state)
        st.button("Clear inputs", icon=":material/restart_alt:", on_click=reset)
        if submit:
            try:
                validate(text, email, url, source == "URL")
                with st.spinner("Checking for warning signs…"):
                    pair = model_pair() if text else (None, None)
                    result = analyze_job(text, *pair, email, url)
                    result = decide(result, text, reference, domain, facts, consent)
                    result.update(facts=facts, reference=reference, online=consent)
                    state.scan_result = (save_analysis(source, result, path), result)
                st.rerun()
            except InputError as error:
                st.error(str(error))
            except Exception:
                st.error("Scan failed. Check the model files, installed versions and database write access.")
    if "scan_result" in state:
        with st.container(key="findings"):
            show_result(source, *state.scan_result)


def show_result(source, number, result):
    level = result["risk_level"]
    color = COLORS[level]
    score = result["hybrid_score"]
    ml = result["ml_score"]
    with st.container(border=True):
        a, b = st.columns([1, 3])
        a.html(f"""<div class="gauge" style="background:conic-gradient({color} {score}%,#e4edf5 0)">
        <b>{score:g}/100</b></div>""")
        b.html(f'<strong style="color:{color}">SCAN #{number} · {level}</strong>')
        b.write("Advisory risk score")
        b.caption("A low score cannot prove that an offer is genuine.")
    if result["online"]:
        received = [v for v in result["evidence"] if v["retrieved"] and v["status"] != "UNAVAILABLE"]
        if not received:
            st.info("Online checks were unavailable. This result uses local checks only.")
        else:
            st.caption("Some public records were checked. See the evidence below for coverage and limitations.")
    st.subheader("Reasons for concern")
    for item in result["warnings"]:
        (st.error if item["critical"] else st.warning)(item["message"])
    if not result["warnings"]:
        if ml is not None and level in ("HIGH CONCERN", "REVIEW REQUIRED"):
            st.warning("The wording resembles messages in past fraud reports. Verify the offer before acting.")
        elif level == "INSUFFICIENT EVIDENCE":
            st.info("There is too little information to judge this offer. Check the full message and sender.")
        else:
            st.info("No specific warning signs found. Verify the employer independently.")
    st.subheader("Recommended actions")
    for action in ACTIONS:
        st.write("• " + action)
    st.download_button("Download Report", generate_report(result, source),
                       f"JobShield-{number}.pdf", "application/pdf", icon=":material/download:")
    with st.expander("Machine learning explanation"):
        st.write(f"Model score · {ml:.2f}%" if ml is not None else "No usable text for a model prediction.")
        st.caption(f"The experimental score adds {result['rule_score']} warning points to 60% of the available model score, up to 100. Critical requests raise it to at least 80. Any warning requires review. This is not a probability.")
        for flag in result["warnings"]:
            st.caption(f"+{flag['weight']} · {flag['message']}")
        terms = result["explanation"]
        if terms:
            st.caption("Words that raised the model score, relative to the strongest term.")
            for item in terms:
                weight = item["Contribution"]
                bar(item["Word or Phrase"], f"+{weight:.3f}", 100 * weight / terms[0]["Contribution"])
        else:
            st.caption("No positive model terms to display.")
    with st.expander("Email and domain analysis"):
        for note in result["domain_notes"]:
            st.write(note)
        a, b = st.columns(2)
        a.subheader("Recruiter email")
        b.subheader("Links & domains")
        if not result["emails"]:
            a.caption("No email detected.")
        for address in result["emails"][:10]:
            a.code(address, language=None, wrap_lines=True)
            a.caption("Compare this domain with the employer’s official domain.")
        if not result["urls"]:
            b.caption("No link detected.")
        for url in result["urls"][:10]:
            try:
                host = urlsplit(url if "://" in url else "https://" + url).hostname
            except ValueError:
                host = None
            b.code(host or "Malformed address", language=None, wrap_lines=True)
            b.caption(" · ".join(analyze_url(url)) or "No matching URL rules.")
        if len(result["urls"]) > 10 or len(result["emails"]) > 10:
            st.caption("First 10 entries shown per list. URL checks cover only the first 10 links.")
    findings(result)
