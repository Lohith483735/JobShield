"""Local file and input boundaries for the four scanners."""
import ipaddress
import re
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

import pytesseract
from PIL import Image, ImageOps
from pypdf import PdfReader

from detector import extract_emails

MAX_TEXT = 50000
TESSERACT = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
if TESSERACT.exists():
    pytesseract.pytesseract.tesseract_cmd = str(TESSERACT)


class InputError(ValueError):
    pass


def validate(text, email, url, link_only=False):
    if not link_only and not text.strip():
        raise InputError("Enter the recruitment message or review the extracted text first.")
    if len(text) > MAX_TEXT:
        raise InputError("Shorten the message to 50,000 characters.")
    if email and (len(email) > 254 or extract_emails(email) != [email] or ".." in email
                  or email.startswith(".") or ".@" in email):
        raise InputError("Enter one recruiter email address.")
    if url or link_only:
        try:
            if len(url) > 2048 or re.search(r"[\s\\\x00-\x1f\x7f]", url):
                raise ValueError
            parts = urlsplit(url if "://" in url else "https://" + url)
            host = (parts.hostname or "").rstrip(".").encode("idna").decode()
            if parts.scheme not in ("https", "http") or not host or parts.port == 0:
                raise ValueError
            if ":" in host:
                ipaddress.IPv6Address(host)
            elif "." not in host or not all(
                re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?", label)
                for label in host.split(".")
            ):
                raise ValueError
        except ValueError:
            raise InputError("Enter a valid HTTP or HTTPS address, such as careers.example.com.") from None


def read_upload(data, image):
    if not 0 < len(data) <= 8 * 1024**2:
        raise InputError("Choose a nonempty file up to 8 MB.")
    if image:
        with Image.open(BytesIO(data), formats=["PNG", "JPEG"]) as original:
            if original.width * original.height > 20_000_000:
                raise InputError("Resize the screenshot to 20 megapixels or less.")
            return ImageOps.exif_transpose(original).convert("RGB")
    if not data.startswith(b"%PDF-"):
        raise InputError("The file does not have a PDF header.")
    reader = PdfReader(BytesIO(data), strict=True)
    if reader.is_encrypted or not 1 <= len(reader.pages) <= 20:
        raise InputError("Use an unlocked PDF with 1 to 20 pages.")
    text = ""
    for page in reader.pages:
        content = page.get_contents()
        if content and len(content.get_data()) > 10_000_000:
            raise InputError("This page is too complex. Try a smaller document.")
        text += (page.extract_text() or "") + "\n"
        if len(text) > MAX_TEXT:
            raise InputError("Use a shorter document with up to 50,000 characters.")
    return text.strip()


def ocr(image):
    return pytesseract.image_to_string(image, lang="eng", config="--psm 6", timeout=30).strip()
