# QA record · 22 December 2026

- Windows Python 3.11.9, Tesseract 5.4.0, Streamlit 1.57.0 and scikit-learn 1.6.1. The existing environment satisfied requirements-dev.txt in offline pip installation. pip check reported no broken requirements.
- Before V4, all 25 tests passed. After V4, 48 passed in 8.58 seconds in the final workspace pytest run. Coverage includes the original 25, actual OCR and model predictions, grouped separation, calibration, domain restrictions, mocked HTTP failures, source matching, redaction, old database rows, report links and consent changes.
- Microsoft Edge through Playwright completed the screenshot and PDF workflows with generated fixtures. Both report downloads had PDF headers. Edited text invalidated the earlier result. Mobile navigation, CSV contents and all four new pages passed. Main container width checks found no horizontal overflow at 390, 820 and 1440 pixels for home, dashboard, results and advanced screening. Viewport emulation does not cover every physical device or every control.
- Live requests used public Cloudflare and example.com metadata only. See [live results](live_check.json) for the actual timestamp and limitations. Mock responses do not count as live coverage.
- SHA-256 equality was verified between the working and backup copies of jobshield.db, fraud_model.pkl and vectorizer.pkl. No production records were used as test inputs.
- These checks do not certify public deployment security, validate the hybrid policy statistically or guarantee that third-party services remain available.

## Simplified scanner follow-up

All 53 tests passed in 22.08 seconds. This includes 48 tests adapted to the revised navigation plus five extraction and consent cases. Mocked responses covered opted-in success, timeout, offline and declined consent. Live requests were not repeated for this UI update.

Edge completed the four scanners, mobile menu navigation, PDF downloads for both uploads, history CSV verification and the model comparison under Model Performance. Horizontal overflow checks were zero at widths of 390, 820 and 1440 pixels for home, dashboard, upload results, the empty job form, the job result and the URL result. The app database, production model and vectorizer matched their pre-change digests.
