
import re
import ipaddress

from urllib.parse import urlsplit


# Automatic email extraction
def extract_emails(text):

    pattern = (
        r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@"
        r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.){1,30}"
        r"[A-Za-z]{2,63}\b"
    )

    return list(dict.fromkeys(
        re.findall(pattern, text)
    ))


# Automatic URL extraction
def extract_urls(text):

    pattern = r"(?:https?://|www\.)[^\s<>\"']+"

    urls = re.findall(
        pattern,
        text,
        re.IGNORECASE
    )

    return list(dict.fromkeys(
        url.rstrip(".,;!?) ]")
        for url in urls
    ))


# URL analysis
def analyze_url(url):

    warnings = []

    url = url.strip()

    if not url:

        return warnings

    if "://" not in url:

        url = "https://" + url

    try:

        parsed = urlsplit(url)

        domain = (parsed.hostname or "").rstrip(".")
        _ = parsed.port  # Reject malformed or out-of-range ports.

        if not domain or " " in domain:

            raise ValueError("Invalid URL")

        if parsed.scheme not in ("http", "https"):

            warnings.append(
                "Unsupported URL protocol"
            )

        if parsed.scheme == "http":

            warnings.append(
                "Unencrypted HTTP URL"
            )

        try:

            ipaddress.ip_address(domain)

            warnings.append(
                "Raw IP address used as domain"
            )

        except ValueError:
            pass

        shorteners = [
            "bit.ly",
            "tinyurl.com",
            "t.co",
            "cutt.ly",
            "is.gd"
        ]

        if domain in shorteners:

            warnings.append(
                "Shortened URL detected"
            )

        if parsed.username or parsed.password:

            warnings.append(
                "Embedded credentials in URL"
            )

        if "xn--" in domain or not domain.isascii():

            warnings.append(
                "Possible lookalike domain"
            )

        if len(url) > 150:

            warnings.append(
                "Unusually long URL"
            )

        if "registration-fee" in url.lower():

            warnings.append(
                "Registration fee mentioned in URL"
            )

    except ValueError:

        warnings.append(
            "Invalid URL format"
        )

    return warnings


# Contextual scam detection
def detect_warning_signs(text):

    text = text.lower()

    rules = [

        (
            r"\b(?:pay|submit|transfer|deposit|send)\b"
            r"[^.!?\n]{0,70}"
            r"\b(?:registration fee|training fee|"
            r"joining fee|processing fee|security deposit)\b",
            "Possible upfront payment request",
            40,
            True
        ),

        (
            r"\b(?:share|send|provide)\s+"
            r"(?:your\s+)?(?:otp|upi pin|password)\b",
            "Possible sensitive credential request",
            50,
            True
        ),

        (
            r"\b(?:no interview|without interview|"
            r"direct selection|guaranteed job)\b",
            "Unusual selection process",
            20,
            False
        ),

        (
            r"\b(?:limited slots|pay immediately|"
            r"transfer now|pay today|act now)\b",
            "Potential urgency or payment pressure",
            15,
            False
        ),

        (
            r"\brefundable deposit\b",
            "Refundable deposit mentioned",
            15,
            False
        )

    ]

    warnings = []

    for pattern, message, weight, critical in rules:

        for match in re.finditer(pattern, text):

            # Avoid obvious negated requests
            before = text[
                max(0, match.start() - 35):
                match.start()
            ]

            if re.search(
                r"\b(?:never|do not|don['’]t|not required to|must not|avoid|no need to|not to)"
                r"\s+(?:ever\s+)?$",
                before
            ):

                continue

            warnings.append({

                "message": message,
                "weight": weight,
                "critical": critical

            })

            break

    return warnings


# Hybrid advisory risk scoring
def calculate_risk(ml_score, warnings):

    rule_score = min(

        sum(
            warning["weight"]
            for warning in warnings
        ),

        100

    )

    if ml_score is None:

        hybrid_score = rule_score

    else:

        hybrid_score = (
            0.70 * ml_score +
            0.30 * rule_score
        )

    # Critical warnings override lower ML scores
    if any(
        warning["critical"]
        for warning in warnings
    ):

        hybrid_score = max(
            hybrid_score,
            80
        )

    hybrid_score = min(
        100,
        max(0, hybrid_score)
    )

    if hybrid_score >= 70:

        level = "HIGH CONCERN"

    elif hybrid_score >= 40:

        level = "REVIEW REQUIRED"

    else:

        level = "LOWER DETECTED RISK"

    return {

        "score": round(hybrid_score, 2),

        "rule_score": rule_score,

        "level": level

    }


# Complete detection function
def analyze_job(text, model, vectorizer,
                supplied_email="", supplied_url=""):

    text = text.strip()

    emails = extract_emails(
        text + " " + supplied_email
    )

    urls = extract_urls(text)

    if supplied_url.strip():

        urls.append(supplied_url.strip())

    urls = list(dict.fromkeys(urls))

    warnings = detect_warning_signs(text)

    # Evaluate recruiter email domains
    public_domains = [
        "gmail.com",
        "yahoo.com",
        "outlook.com",
        "hotmail.com"
    ]

    for email in emails:

        domain = email.rsplit("@", 1)[-1].lower()

        if domain in public_domains:

            warnings.append({

                "message":
                    "Public recruiter email provider; "
                    "verify recruiter independently",

                "weight": 5,

                "critical": False

            })

            break

    # URL warnings
    url_warnings = []

    for url in urls[:10]:

        url_warnings.extend(
            analyze_url(url)
        )

    for warning in dict.fromkeys(url_warnings):

        warnings.append({

            "message": warning,

            "weight": 10,

            "critical": False

        })

    ml_score = None

    explanation = []

    if text:

        clean_text = re.sub(
            r"\s+",
            " ",
            text.lower()
        ).strip()

        transformed = vectorizer.transform(
            [clean_text]
        )

        if transformed.nnz > 0:

            fraud_index = list(
                model.classes_
            ).index(1)

            ml_score = float(

                model.predict_proba(
                    transformed
                )[0][fraud_index] * 100

            )

            words = (
                vectorizer.get_feature_names_out()
            )

            coefficients = model.coef_[0]

            for index, value in zip(

                transformed.indices,
                transformed.data

            ):

                contribution = float(
                    coefficients[index] * value
                )

                if contribution > 0:

                    explanation.append({

                        "Word or Phrase": words[index],

                        "Contribution": contribution

                    })

            explanation.sort(

                key=lambda item:
                    item["Contribution"],

                reverse=True

            )

    risk = calculate_risk(
        ml_score,
        warnings
    )

    return {

        "ml_score": (
            round(ml_score, 2)
            if ml_score is not None
            else None
        ),

        "hybrid_score": risk["score"],

        "rule_score": risk["rule_score"],

        "risk_level": risk["level"],

        "warnings": warnings,

        "emails": emails,

        "urls": urls,

        "explanation": explanation[:10]

    }
