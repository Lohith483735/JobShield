
from io import BytesIO
from datetime import datetime, timezone

from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth
from urllib.parse import urlsplit
from verification.providers import ALLOWED


def generate_report(result, scan_type):

    buffer = BytesIO()

    pdf = canvas.Canvas(
        buffer,
        pagesize=A4
    )

    width, height = A4

    pdf.setTitle(
        "JobShield Fraud Analysis Report"
    )

    page_number = 0
    y = 0

    def new_page():

        nonlocal page_number, y

        if page_number:

            pdf.showPage()

        page_number += 1

        pdf.setFillColor(
            HexColor("#172554")
        )

        pdf.rect(
            0, height - 100,
            width, 100,
            fill=1, stroke=0
        )

        pdf.setFillColor(white)

        pdf.setFont("Helvetica-Bold", 24)

        pdf.drawString(
            40, height - 42,
            "JobShield"
        )

        pdf.setFont("Helvetica", 12)

        pdf.drawString(
            40, height - 65,
            "Recruitment Fraud Analysis Report"
        )

        pdf.setFillColor(
            HexColor("#64748b")
        )

        pdf.setFont("Helvetica", 9)

        pdf.drawString(
            40, 30,
            "Advisory screening only | Page "
            + str(page_number)
        )

        y = height - 130

    def write_line(text, bold=False, link=None):

        nonlocal y

        font = (
            "Helvetica-Bold"
            if bold
            else "Helvetica"
        )

        # Ensure standard PDF font compatibility
        text = str(text).encode(
            "latin-1", errors="replace"
        ).decode("latin-1")

        chunks, token = [], ""
        for character in text:
            if stringWidth(token + character, font, 11) > width - 85:
                chunks.append(token)
                token = ""
            token += character
        chunks.append(token)
        for line in simpleSplit(
            "\n".join(chunks), font, 11, width - 80
        ):

            if y < 60:

                new_page()

            pdf.setFont(font, 11)

            pdf.setFillColor(
                HexColor("#1e293b")
            )

            pdf.drawString(
                40, y, line
            )

            if link:
                pdf.linkURL(link, (40, y-2, 40+stringWidth(line, font, 11), y+12), relative=0)
            y -= 17

        y -= 5

    new_page()
    if "report_id" in result:
        write_line("V4 | Report " + result["report_id"], True)
        write_line("Scanned " + result["scanned"] + " | " + result["version"])

    write_line(
        "Scan Type: " + scan_type,
        True
    )

    write_line(

        "Generated: " +
        datetime.now(timezone.utc).strftime(
            "%Y-%m-%d %H:%M UTC"
        )

    )

    write_line("ANALYSIS RESULTS", True)

    write_line(
        ("Experimental Hybrid Risk Score: " if result["ml_score"] is not None
         else "Rules-only Risk Score: ")
        + str(result["hybrid_score"])
        + "/100"
    )

    write_line(
        "ML Score: " +
        (
            str(result["ml_score"])
            if result["ml_score"] is not None
            else "Unavailable"
        )
    )

    write_line(
        "Risk Level: " +
        result["risk_level"]
    )

    write_line("DETECTED INDICATORS", True)

    if result["warnings"]:

        for warning in result["warnings"]:

            write_line(
                "- " + warning["message"]
            )

    else:

        write_line(
            "No predefined warning signs detected."
        )

    if "evidence" in result:
        write_line("DOMAIN AND EMAIL CONSISTENCY", True)
        for note in result["domain_notes"] or ["No domain supplied."]:
            write_line(note)
        write_line("EVIDENCE | SOURCE AND STATUS", True)
        for row in result["evidence"]:
            if y < 175:
                new_page()
            write_line(row["source"] + " | " + row["status"], True)
            write_line(row["category"] + " | " + row["reason"])
            write_line("Retrieved " + row["retrieved"] if row["retrieved"] else
                       "No live retrieval. Checked " + row["checked"])
            write_line(row["limitation"])
            url = row["url"]
            parts = urlsplit(url)
            if parts.scheme == "https" and parts.netloc in ALLOWED | {
                    "www.mca.gov.in", "cybercrime.gov.in", "www.pib.gov.in",
                    "www.cloudflare.com", "www.infosys.com"}:
                write_line(url, link=url)
        write_line("Experimental points, not probabilities. Missing checks add no points. A matching vacancy does not authenticate the sender.")
    write_line("RECOMMENDED ACTIONS", True)

    recommendations = [

        "Verify the employer's official career website.",

        "Do not make upfront recruitment payments.",

        "Confirm the recruiter independently.",

        "Never disclose passwords, OTPs or UPI PINs.",

        "Report suspected fraud through official channels."

    ]

    for recommendation in recommendations:

        write_line("- " + recommendation)

    write_line("LIMITATIONS", True)

    write_line(
        "This report is an advisory assessment. "
        "Scores are not calibrated probabilities "
        "and do not establish employer legitimacy."
    )

    pdf.save()

    buffer.seek(0)

    return buffer.getvalue()
