from io import BytesIO
import json
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest
from pypdf import PdfReader

from database import get_history, save_analysis
from detector import analyze_job
from ml.data import groups, split
from ml.evaluate import calibrated, verify
from ml.preprocessing import clean, fields, redact, features, signals
from ml.train import threshold
from report_generator import generate_report
from screening import validate, InputError
from verification import providers as p
from verification.engine import (YES, NO, NA, MANUAL, ABSENT, collect, consistency,
                                 decide, employer_match, vacancy, interpret)


def test_preprocessing():
    assert clean(None) == ""
    assert clean("Ａ <b>job</b> \n &amp; fee") == "A job & fee"
    assert not any(signals("Do not pay a registration fee."))
    assert signals("Pay a registration fee.")[0]
    assert features(["Send your OTP", "no interview"]).shape == (2, 13)


def test_fields_and_redaction():
    info = fields("Company: Example\nJob title: Analyst\nJob ID: 75\nSalary: INR 50,000\nFee: 100")
    assert info["title"] == "Analyst" and info["job_id"] == "75"
    assert "50,000" in info["salary"] and "100" in info["fee"]
    output = redact("alice@example.org OTP: ABC123 https://example.org/?private=yes 9123456789")
    assert output == "contact@example.org [private] https://example.org [number]"


def test_group_separation():
    common = " ".join("token"+str(i) for i in range(60))
    g, n = groups([common, common+" hi", "abc", "def"], ["", "", "ABC"*35, "ABC"*35])
    assert g[0] == g[1] and g[2] == g[3] and n
    g = np.repeat(np.arange(60), 2)
    a,b,c = split(np.arange(120)%2, g)
    assert not set(g[a]) & set(g[b])
    assert not set(g[c]) & set(g[np.r_[a,b]])
    assert len(set(np.r_[a,b,c])) == 120


def test_candidate_threshold():
    meta = json.loads(Path("models/candidate/manifest.json").read_text())
    model = verify(Path("models/candidate/winner.pkl"), meta["files"]["winner.pkl"])
    scores = model.predict_proba(["software engineer", "pay a registration fee"])[:, 1]
    assert np.all((scores>=0)&(scores<=1))
    assert threshold([0,1], [.1,.6]) == .6
    assert np.all(np.diff(calibrated(np.arange(5), meta)) > 0)
    with pytest.raises(ValueError):
        verify(Path("models/candidate/winner.pkl"), "wrong")


@pytest.mark.parametrize("input", ["file:///secret", "http://127.0.0.1", "localhost",
                                    "https://[::1]", "abc123456.com", "foo.internal"])
def test_no_network_destination(input):
    assert not p.public_name(input)
    with pytest.raises(p.Unavailable):
        p.fetch(input)


def test_domains():
    assert p.normalize("https://Bücher.de") == "xn--bcher-kva.de"
    assert p.public_name("https://sub.example.co.uk/p?q=x") == "example.co.uk"
    assert "subdomain" in consistency("team.infosys.com","infosys.com")
    assert "lookalike" in consistency("infosys.com.attacker.org","infosys.com")
    assert "Public" in consistency("gmail.com","infosys.com")
    with pytest.raises(InputError):
        validate("hello", "x..y@example.com", "")


def test_rebinding(monkeypatch):
    monkeypatch.setattr(p.socket, "getaddrinfo", lambda *a, **kw: [(0,0,0,0,(v,443)) for v in ("8.8.8.8","127.0.0.1")])
    with pytest.raises(p.Unavailable, match="Blocked"):
        p.fetch(p.BOARD)


@pytest.mark.parametrize("status", [429,302,503,408])
def test_http_failure(status, monkeypatch):
    pool = MagicMock()
    client = pool.return_value.__enter__.return_value
    client.urlopen.return_value.status = status
    monkeypatch.setattr(p.urllib3, "HTTPSConnectionPool", pool)
    monkeypatch.setattr(p.socket, "getaddrinfo", lambda *a, **kw: [(0,0,0,0,("8.8.8.8",443))])
    with pytest.raises(p.Unavailable):
        p.fetch(p.BOARD)
    assert client.urlopen.call_count == (2 if status == 503 else 1)
    assert client.urlopen.call_args.kwargs["redirect"] is False
    assert pool.call_args.args[0] == "8.8.8.8"


def test_company():
    row = {"attributes":{"entity":{"legalName":{"name":"Infosys Limited"}}}}
    for rows, expected in [([],ABSENT),([row],YES),([row,row],MANUAL)]:
        assert employer_match({"data":rows},"Infosys")[0] == expected


def test_matching():
    job = {"id":1, "title":"Sales engineer","location":{"name":"Delhi"}}
    assert vacancy([job], {"title":"Sales engineer","location":"Delhi"}, "")[0] == YES
    assert vacancy([job], {"title":"Sales engineer"}, "")[0] == MANUAL
    assert vacancy([job], {"title":"Manager", "job_id":"1"}, "")[0] == NO
    assert vacancy([], {"title":"Manager"}, "")[0] == ABSENT


def test_lookup_dates_and_null_mx():
    data = {"ldhName":"example.com","events":[{"eventAction":"registration","eventDate":"1995-08-14T00:00:00Z"}]}
    assert "1995-08-14" in p.registration(data,"example.com")
    assert interpret("MX", {"Status":0,"Answer":[{"type":15,"data":"0 ."}]}, "", "", {}, "")[0] == ABSENT


def test_consent_and_privacy(monkeypatch):
    getter = MagicMock(side_effect=TimeoutError)
    monkeypatch.setenv("JOBSHIELD_ONLINE","1")
    args = ("Cloudflare","example.com",{"title":"SECRET"},"name@example.com password: PRIVATE")
    collect(*args, False, getter)
    getter.assert_not_called()
    rows = collect(*args, True, getter)
    assert getter.call_count == 5
    assert not any(v in str(getter.call_args_list) for v in ["SECRET","PRIVATE","name@"])
    assert all(x["status"] in (NA, MANUAL) for x in rows)
    assert all(x["checked"] and x["limitation"] and x["reason"] for x in rows)


def test_critical_and_missing():
    sample = analyze_job("", None, None)
    empty = decide(sample, "")
    assert empty["risk_level"] == "INSUFFICIENT EVIDENCE" and empty["hybrid_score"] == 0
    assert decide(analyze_job("",None,None),"send your CVV")["hybrid_score"] >= 80


def test_history_and_report(tmp_path):
    db = tmp_path/"v4.db"
    original = analyze_job("", None, None)
    save_analysis("URL",original,db)
    first = get_history(db)[0]
    result = decide(analyze_job("",None,None,"private@infosys.com"),"NRDRM","Infosys","example.com")
    save_analysis("Advanced",result,db)
    assert get_history(db)[-1] == first and "private@" not in str(get_history(db))
    result["evidence"] *= 3
    report = PdfReader(BytesIO(generate_report(result,"Advanced")))
    content = " ".join(page.extract_text() for page in report.pages)
    assert result["report_id"] in content and "private@" not in content and "PIB" in content
    assert len(report.pages)>1 and any(page.get("/Annots") for page in report.pages)


def test_scanner_consent_reset(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("JOBSHIELD_DB",str(tmp_path/"qa.db"))
    monkeypatch.setenv("JOBSHIELD_ONLINE","1")
    app = AppTest.from_file("app.py",default_timeout=60)
    app.session_state.page = "URL Scanner"
    app.run()
    app.text_input[0].input("https://example.com/a").run()
    assert len(app.checkbox) == 1 and not app.checkbox[0].value
    app.checkbox[0].check().run()
    app.text_input[0].input("https://example.com/b").run()
    assert not app.checkbox[0].value
    assert not app.exception


def test_automatic_details():
    from verification.ui import discover
    company, domain, facts = discover("We are hiring a Sales Engineer at Cloudflare. Contact hr@cloudflare.com")
    assert (company, domain, facts["title"]) == ("Cloudflare","cloudflare.com","Sales Engineer")
    company, domain, facts = discover("Company: Infosys Limited\nPosition: Analyst\nhttps://jobs.infosys.com")
    assert company == "Infosys" and facts["title"] == "Analyst" and domain == "infosys.com"


@pytest.mark.parametrize("enabled,allow,fails", [(False, False, False), (True, False, False),
                                                  (True, True, True), (True, True, False)])
def test_job_checks(tmp_path, monkeypatch, enabled, allow, fails):
    from streamlit.testing.v1 import AppTest
    from verification import engine
    db = tmp_path/"private.db"
    monkeypatch.setenv("JOBSHIELD_DB", str(db))
    monkeypatch.setenv("JOBSHIELD_ONLINE", "1" if enabled else "0")
    mock = MagicMock(side_effect=TimeoutError if fails else None,
                     return_value={"data":[{"attributes":{"entity":{"legalName":{"name":"Infosys Limited"}}}}]})
    monkeypatch.setattr(engine, "fetch", mock)
    app = AppTest.from_file("app.py", default_timeout=60)
    app.session_state.page = "Job Offer Scanner"
    app.run()
    app.text_area[0].input("Company: Infosys\nJob title: Developer\nPlease send your OTP.").run()
    assert len(app.checkbox) == int(enabled)
    if allow:
        app.checkbox[0].check().run()
    mock.assert_not_called()
    next(b for b in app.button if b.label=="Analyse Job Offer").click().run()
    assert not app.exception and mock.call_count == int(allow)
    result = app.session_state["scan_result"][1]
    assert result["risk_level"] == "HIGH CONCERN" and result["ml_score"] is not None
    assert result["facts"]["title"] == "Developer" and result["reference"] == "Infosys"
    row = next(r for r in result["evidence"] if r["source"].startswith("Company ·"))
    assert row["status"] == (YES if allow and not fails else NA)
    assert len(get_history(db)) == 1
