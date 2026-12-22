"""Run from the repository root with Playwright and Microsoft Edge installed."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
from reportlab.pdfgen.canvas import Canvas

url = "http://127.0.0.1:18571"


def check(page, folder):
    page.set_default_timeout(45000)
    page.goto(url)
    main = page.locator('[data-testid="stMain"]')

    def button(name):
        return main.get_by_role("button").filter(has_text=name).first

    def responsive(label):
        for width in (1440, 820, 390):
            page.set_viewport_size({"width": width, "height": 920})
            page.wait_for_timeout(500)
            diff = main.evaluate("e=>e.scrollWidth-e.clientWidth")
            print(label, width, diff, flush=True)
            assert diff <= 1
            if label.startswith("offer"):
                artifacts = {"svg", "{}", "open"}
                assert not artifacts.intersection(line.strip().lower() for line in main.inner_text().splitlines())
                assert main.locator('[data-testid="stJson"], svg[title="open"]').count() == 0
            if os.getenv("JOBSHIELD_PREVIEW"):
                page.screenshot(path=f"{label}-{width}.png")
        page.set_viewport_size({"width": 1440, "height": 920})
        page.wait_for_timeout(600)

    button("Start Screening").wait_for()
    responsive("home")
    button("Start Screening").click()
    button("Screenshot Scanner").wait_for()
    responsive("dashboard")
    button("Screenshot Scanner").click()
    image = Image.new("RGB", (800, 100), "white")
    ImageDraw.Draw(image).text((20, 20), "Pay a registration fee", fill="black", font=ImageFont.load_default(size=42))
    image.save(folder / "job.png")
    pdf = Canvas(str(folder / "job.pdf"))
    pdf.drawString(40, 720, "Software engineer. Pay a registration fee")
    pdf.save()
    for ext in ("png", "pdf"):
        page.locator('input[type=file]').set_input_files(folder / f"job.{ext}")
        button("Extract text").click()
        page.wait_for_function("()=>document.querySelector('textarea')?.value.includes('registration')")
        button("Analyse Screenshot" if ext == "png" else "Analyse PDF").click()
        button("Download Report").wait_for()
        with page.expect_download() as event:
            button("Download Report").click()
        assert event.value.path().read_bytes().startswith(b"%PDF")
        print(ext, "download passed", flush=True)
        if ext == "png":
            responsive("results")
            page.locator("textarea").fill("Updated job")
            page.locator("textarea").press("Tab")
            button("Download Report").wait_for(state="hidden")
            page.set_viewport_size({"width": 390, "height": 920})
            button("JobShield menu").click()
            page.get_by_role("button").filter(has_text="PDF Offer Letter Scanner", visible=True).first.click()
            main.locator("h1").filter(has_text="PDF Offer Letter Scanner").wait_for()
            page.keyboard.press("Escape")
            page.set_viewport_size({"width": 1440, "height": 920})
    page.locator('[data-testid="stSidebar"]').get_by_text("Analysis History", exact=True).click()
    with page.expect_download() as event:
        button("Export filtered CSV").click()
    rows = event.value.path().read_text(encoding="utf-8-sig").splitlines()
    assert len(rows) == 3 and "Screenshot" in rows[2] and "PDF" in rows[1]
    print("CSV download passed")
    sidebar = page.locator('[data-testid="stSidebar"]')
    for removed in ["Advanced Verification Scanner", "Company Verification", "Domain Intelligence", "ML Model Comparison"]:
        assert not sidebar.get_by_text(removed, exact=True).count()
    sidebar.get_by_text("Job Offer Scanner", exact=True).click()
    button("Analyse Job Offer").wait_for()
    assert not main.get_by_label("Company name", exact=True).is_visible()
    responsive("offer-empty")
    message = main.locator("textarea").first
    message.fill("Company: Infosys\nJob title: Analyst\nPay a registration fee. Contact hr@infosys.com")
    message.press("Tab")
    button("Analyse Job Offer").click()
    button("Download Report").wait_for()
    main.get_by_text("Company verification findings", exact=True).click()
    main.get_by_text("Job title · Analyst", exact=True).wait_for()
    responsive("offer-result")
    sidebar.get_by_text("URL Scanner", exact=True).click()
    main.get_by_label("Website address", exact=True).fill("http://bit.ly/example")
    main.get_by_label("Website address", exact=True).press("Tab")
    button("Check URL").click()
    button("Download Report").wait_for()
    responsive("url-result")
    sidebar.get_by_text("Model Performance", exact=True).click()
    main.get_by_text("Compare research models", exact=True).click()
    main.get_by_text("Validation · model selection", exact=True).wait_for()
    print("V4 pages passed")
    assert not page.locator('[data-testid="stException"]').count()


with tempfile.TemporaryDirectory() as name, sync_playwright() as playwright:
    folder = Path(name)
    server = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py",
                               "--server.headless=true", "--server.port=18571"],
                              env=dict(os.environ, JOBSHIELD_DB=str(folder / "qa.db"), JOBSHIELD_ONLINE="0"))
    try:
        for _ in range(60):
            try:
                with urlopen(url + "/_stcore/health", timeout=1):
                    break
            except OSError:
                time.sleep(0.5)
        assert server.poll() is None
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        try:
            page = browser.new_page()
            check(page, folder)
            page.goto('about:blank')
            page.wait_for_timeout(1000)
            page.close()
        finally:
            browser.close()
    finally:
        server.terminate()
        server.wait()

