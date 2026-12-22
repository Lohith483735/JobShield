# JobShield V4

**Intelligent Recruitment Fraud Detection and Multi-Source Verification Using Machine Learning and Explainable AI**

Lohith V · MCA project and portfolio · Windows 11 · Python 3.11

## Application preview

![JobShield home screen](screenshots/home-1440.png)

| Dashboard | Example risk assessment |
| --- | --- |
| ![Dashboard](screenshots/dashboard-1440.png) | ![Results](screenshots/results-1440.png) |

[URL scanner preview](screenshots/url-result-1440.png) · [Recorded QA results](evaluation/QA.md)

## Start locally

Clone this repository and run PowerShell from its root. Use Python 3.11 and a fresh virtual environment. Use the Python executable directly if activation is restricted.

~~~powershell
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
python -m streamlit run app.py
~~~

Open http://127.0.0.1:8501, select **Start Screening** and use the scanner cards or menu. Stop with Ctrl+C. Tesseract with English data is required for OCR. Install in C:\Program Files\Tesseract-OCR or add tesseract.exe to PATH. Windows testing used Python 3.11.9 and Tesseract 5.4.0. No training is needed to launch; the trusted project model artifacts are included. A fresh local SQLite database is created automatically.

## Workflows

- Dashboard shows SQLite totals, distribution and recent activity. Historical scores used a different policy. The database schema is unchanged and cannot distinguish policy versions for older rows.
- Job Offer Scanner needs only a recruitment message. Add an optional title and use Optional details to supply missing company, email, link, requirements or benefits. The message, screenshot and PDF scanners share local extraction and safety checks.
- Screenshot Scanner reads English PNG or JPEG with Tesseract. PDF Scanner reads unlocked text PDFs. Extract and review text before submitting. Image-only PDFs require a screenshot. Limits are 8 MB, 20 megapixels, 20 pages and 50,000 characters.
- URL Scanner checks address structure without visiting the website. External verification is optional in all four scanners. JobShield recognizes labelled details such as Company, Job title, Job ID and Location, plus some common hiring phrases. Detection can miss names or misread wording. Confirm the details in the results.
- Change a field and commit it to invalidate a previous result. Reset clears inputs. Ordinary reruns do not save duplicate scans. Intentional resubmission after reset creates another record. The downloadable PDF contains advisory findings and evidence, without raw messages or attachments.
- History offers search, UTC dates, filters, sorting, pagination, filtered CSV and confirmed deletion of all records. The optional JOBSHIELD_DB environment variable selects a separate local database.
- Model Performance shows historical records. Expand Compare research models there to see validation and grouped test results. Safety Centre provides follow-up steps.

## How scoring works

The preserved V3 logistic regression and TF-IDF artifacts power the live score. Positive feature contributions are model log-odds contributions. The V4 research candidate failed promotion. See [evaluation](evaluation/validation_report.md), [charts](evaluation/performance.png) and [provenance](datasets/PROVENANCE.md).

The V4 advisory policy adds 60% of the available ML percentage to manually assigned indicator points, caps the total at 100 and sets a minimum of 80 for critical payment or credential requests. An employer domain inconsistency adds 15, a matched advisory name 10 and a conflicting vacancy 25. Missing checks add zero. Supporting results never cancel safety warnings. Scores of 70 or more indicate high concern. Any warning or a score of 40 or more requires at least review. Unflagged cases with no model signal or fewer than eight words have insufficient evidence. Other results have lower detected risk. These experimental rules have no measured probability interpretation. Independently verify the employer.

## External verification and data

Offline by default. To offer external lookups, set the following variable before launch and check the public values shown and select Allow online checks for this scan. The example environment file is documentation only.

~~~powershell
$env:JOBSHIELD_ONLINE = '1'
python -m streamlit run app.py
~~~

Read [provider capabilities and privacy limitations](verification/PROVIDERS.md). The app is for a trusted local workspace. Never expose the shared SQLite file through a tunnel. Remove personal details before scanning. Do not load untrusted serialized models. Keep manifests and artifacts under trusted local control.

## Architecture

- app.py, landing.py, style.css and activity.py provide navigation, branding, statistics and history.
- screening.py, scanners.py, detector.py and verification/ui.py validate documents, run OCR and inference and display evidence.
- verification/providers.py contains network policy. verification/engine.py matches public facts, evaluates indicators and assigns the final classification.
- database.py writes parameterized SQLite records. report_generator.py generates in-memory multipage reports.
- ml/preprocessing.py, ml/data.py, ml/train.py and ml/evaluate.py handle grouping, transforms, validation, calibration and evaluation. models/candidate/manifest.json tracks research versions and digests. Only the V3 files directly under models power the app.

## Training and quality assurance

Install the development set for training, evaluation and tests. Training uses the EMSCAD dataset at `dataset/fake_job_postings.csv`. Obtain it from an authorized source; it is intentionally excluded from this public repository. The two restricted independent test excerpt files are also excluded. To reproduce the full evaluation, supply authorized copies of both independent test files described in the provenance document; the archived aggregate evaluation reports remain available here. It must match the digest in evaluation/quality.json for reproduction. The legacy train_model.py now writes only under models/legacy_retrain. Research commands overwrite candidate outputs and evaluation reports, so copy them first if needed.

~~~powershell
python -m pip install -r requirements-dev.txt
python -m ml.train
python -m ml.evaluate
python -m pytest -q
python tests/browser_check.py
~~~

The tests use temporary databases. The browser test uses installed Microsoft Edge, Tesseract and local port 18571. The live check below is optional and makes separate approved public requests. It records a fresh report in evaluation/live_check.json.

~~~powershell
$env:JOBSHIELD_ONLINE = '1'
python -m verification.live_check
$env:JOBSHIELD_ONLINE = '0'
~~~

## Public repository scope

This source release excludes the original dataset, restricted independent excerpts, private backup archives, virtual environment, and scan history database. Evaluation results are archived measurements, not a guarantee of fraud detection.
