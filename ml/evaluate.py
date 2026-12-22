import json
import os
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
from scipy.special import expit
from sklearn import metrics as m
from sklearn.calibration import calibration_curve
from threadpoolctl import threadpool_limits

from ml.data import prepare
from ml.preprocessing import clean, redact
from ml.train import DEST, OUT, digest, measure, raw


def verify(path, expected):
    if digest(path) != expected:
        raise ValueError("Unexpected artifact digest")
    return joblib.load(path)


def calibrated(values, manifest):
    return expit(values * manifest["slope"] + manifest["intercept"])


def evaluate():
    os.environ.setdefault("MPLCONFIGDIR", str(Path(".mpl").resolve()))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    meta = json.loads((DEST/"manifest.json").read_text())
    winner, ref = [verify(DEST/name, meta["files"][name]) for name in ("winner.pkl", "reference.pkl")]
    texts, y, _, _, test = prepare()
    assert json.loads((OUT/"quality.json").read_text()) == meta["data"]
    evidence = json.loads(open("datasets/independent_test/official.json", encoding="utf8").read())
    excerpts = [v for v in evidence if v["label"] == 0] + json.loads(
        Path("datasets/independent_test/campus.json").read_text(encoding="utf8"))
    direct = [clean(row["text"]).lower() for row in excerpts]
    labels = np.array([row["label"] for row in excerpts])
    assert set(direct).isdisjoint(set(texts))
    recent = [clean(row["text"]).lower() for row in evidence]
    assert set(recent).isdisjoint(set(texts))
    production = [verify(Path("models")/name, sha) for name, sha in [
        ("fraud_model.pkl", "c8c058d4434f5e203d436b0dec0c56c485692c39526a25d4133e8f6fb4fd14b1"),
        ("vectorizer.pkl", "1b9989f8b316a8ac9433734b91f0fca936b2199d467c762187f3bc524f4f5775")]]
    rows, errors = {}, []
    fig, ax = plt.subplots(2, 3, figsize=(14, 8), layout="constrained")
    for key, model, samples, truth, cut, file in [
        ("grouped_reference", ref, texts[test], y[test], .5, "reference.pkl"),
        ("grouped_candidate", winner, texts[test], y[test], meta["threshold"], "winner.pkl"),
        ("india_proxy_saved", None, recent, np.array([v["label"] for v in evidence]), .5, None),
        ("india_proxy_candidate", winner, recent, np.array([v["label"] for v in evidence]), meta["threshold"], "winner.pkl"),
        ("excerpt_saved", None, direct, labels, .5, None),
        ("excerpt_candidate", winner, direct, labels, meta["threshold"], "winner.pkl"),
    ]:
        start = perf_counter()
        p = raw(model, samples) if model is not None else raw(production[0], production[1].transform(samples))
        elapsed = 1000*(perf_counter()-start)/len(samples)
        size = (DEST/file).stat().st_size if file else sum(v.stat().st_size for v in DEST.parent.glob("*.pkl"))
        rows[key] = measure(truth, p, cut, elapsed, size)
        if key.startswith("grouped"):
            j = int(model is winner)
            m.ConfusionMatrixDisplay.from_predictions(truth, p>=cut, ax=ax[0,j], colorbar=False, cmap="GnBu")
            ax[0,j].set_title(key)
            m.PrecisionRecallDisplay.from_predictions(truth, p, ax=ax[1,0], name=key)
            m.RocCurveDisplay.from_predictions(truth, p, ax=ax[1,1], name=key)
            prob = calibrated(p, meta) if j else p
            frac, avg = calibration_curve(truth, prob, n_bins=8, strategy="quantile")
            ax[1,2].plot(avg, frac, "o-", label=key)
            rows[key]["brier"] = m.brier_score_loss(truth, prob)
            for kind, mask in [("FP", (p>=cut)&(truth==0)), ("FN", (p<cut)&(truth==1))]:
                lengths = [len(x.split()) for x in samples[mask]]
                errors.append(f"- {key} {kind} — {len(lengths)} rows, median words {np.median(lengths) if lengths else 0:g}")
        else:
            source = excerpts if key.startswith("excerpt") else evidence
            errors.append(f"- {key} mistakes — " + ", ".join(source[i]["id"] for i in np.where((p>=cut)!=truth)[0]))
    ax[1,2].plot([0,1],[0,1],"--")
    ax[1,2].legend()
    ax[1,2].set_title("Calibration · mean score vs observed rate")
    board = pd.read_csv(OUT/"model_comparison.csv")
    board.set_index("model")[["f1","recall","pr_auc"]].plot.barh(ax=ax[0,2], title="Validation")
    ax[0,2].set_xlim(0, 1)
    ax[0,2].legend(loc="center right", fontsize=8)
    fig.savefig(OUT/"performance.png", dpi=145)
    (OUT/"metrics.json").write_text(json.dumps(rows, indent=2))
    (OUT/"errors.md").write_text("# Error audit\n\n"+"\n".join(errors), encoding="utf8")
    print(pd.DataFrame(rows).T[["precision","recall","f1","pr_auc"]])


if __name__ == "__main__":
    with threadpool_limits(2):
        evaluate()
