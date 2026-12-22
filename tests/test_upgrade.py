from io import BytesIO
from pathlib import Path
import shutil

import joblib
import pytest
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader

from database import get_history
from detector import analyze_job
from report_generator import generate_report
from screening import InputError, TESSERACT, ocr, read_upload, validate

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("url", ["file:///test", "https://", "bad host", "https://example.org:99999", "javascript:alert(1)", ""])
def test_invalid_address(url):
    with pytest.raises(InputError):
        validate("", "", url, True)


def test_model_and_pdf():
    model, vector = [joblib.load(ROOT / "models" / name) for name in ("fraud_model.pkl", "vectorizer.pkl")]
    message = "Software engineer job. Pay a registration fee. Apply at https://example.org"
    result = analyze_job(message, model, vector)
    expected = model.predict_proba(vector.transform([message.lower()]))[0, 1]
    assert result["ml_score"] == round(expected * 100, 2)
    assert result["hybrid_score"] >= 80
    pdf = generate_report(result, "Job Offer")
    assert "HIGH CONCERN" in read_upload(pdf, False)
    assert "example.org" not in PdfReader(BytesIO(pdf)).pages[0].extract_text()


def test_invalid_files():
    for data in (b"", b"hello", bytes(8 * 1024**2 + 1)):
        with pytest.raises(InputError):
            read_upload(data, False)


@pytest.mark.skipif(not TESSERACT.exists() and not shutil.which("tesseract"), reason="Tesseract missing")
def test_real_ocr():
    image = Image.new("RGB", (800, 100), "white")
    ImageDraw.Draw(image).text((20, 20), "Pay a registration fee", fill="black", font=ImageFont.load_default(size=42))
    data = BytesIO()
    image.save(data, "PNG")
    assert "registration" in ocr(read_upload(data.getvalue(), True)).lower()


def test_navigation_and_history(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    db = tmp_path / "history.db"
    monkeypatch.setenv("JOBSHIELD_DB", str(db))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45).run()

    def click(label):
        next(button for button in app.button if button.label == label).click().run()
        assert not app.exception

    click("Start Screening")
    for name in ("Screenshot Scanner", "PDF Offer Letter Scanner", "Model Performance",
                 "Safety Centre", "About JobShield", "URL Scanner"):
        click(name)
        assert app.title[0].value == name
    app.text_input[0].input("http://bit.ly/example").run()
    click("Check URL")
    assert len(get_history(db)) == 1
    app.run()
    assert len(get_history(db)) == 1
    app.text_input[0].input("https://example.org").run()
    assert "scan_result" not in app.session_state
    click("Clear inputs")
    assert app.text_input[0].value == ""
    click("Job Offer Scanner")
    app.text_area[0].input("Software developer. Send your OTP.").run()
    click("Analyse Job Offer")
    assert len(get_history(db)) == 2
    click("Analysis History")
    app.text_input[0].input("credential").run()
    assert len(app.dataframe[0].value) == 1
    app.checkbox[0].check().run()
    click("Delete all scans")
    assert not get_history(db)
    click("Back to home")

def test_history_pagination_filters_and_sort(tmp_path, monkeypatch):
    from datetime import datetime, timezone
    from streamlit.testing.v1 import AppTest
    from database import save_analysis

    db = tmp_path / "test.db"
    monkeypatch.setenv("JOBSHIELD_DB", str(db))
    for i in range(12):
        result = analyze_job("", None, None, supplied_url="http://bit.ly/test")
        save_analysis("URL" if i % 2 else "Screenshot", result, db)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    app.session_state.page = "Analysis History"
    app.run()
    assert len(app.dataframe[0].value) == 10
    app.selectbox[3].select(2).run()
    assert len(app.dataframe[0].value) == 2
    app.selectbox[0].select("URL").run()
    app.selectbox[1].select("LOWER DETECTED RISK").run()
    app.selectbox[2].select("Oldest").run()
    today = datetime.now(timezone.utc).date()
    app.date_input[0].set_value((today, today)).run()
    assert list(app.dataframe[0].value["ID"]) == [2, 4, 6, 8, 10, 12]
    assert not app.exception
