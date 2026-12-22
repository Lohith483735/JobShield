"""Run as python -m ml.train from the repository root."""
import io
import json
import hashlib
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn import metrics as m
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import SelectKBest, chi2
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import FunctionTransformer
from sklearn.svm import LinearSVC
from threadpoolctl import threadpool_limits

from ml.data import prepare
from ml.preprocessing import features

OUT = Path("evaluation")
DEST = Path("models/candidate")


def vectorizer():
    return TfidfVectorizer(ngram_range=(1, 2), max_features=10000, sublinear_tf=True)


def threshold(y, scores):
    precision, recall, cuts = m.precision_recall_curve(y, scores)
    f1 = 2 * precision * recall / np.maximum(precision+recall, 1e-10)
    return float(cuts[np.argmax(f1[:-1])])


def measure(y, p, cut, ms, size):
    pred = p >= cut
    tn, fp, fn, tp = m.confusion_matrix(y, pred, labels=[0, 1]).ravel().tolist()
    precision, recall, _ = m.precision_recall_curve(y, p)
    return dict(n=len(y), fraud=fn+tp, genuine=tn+fp, threshold=cut,
                accuracy=m.accuracy_score(y, pred), precision=m.precision_score(y, pred, zero_division=0),
                recall=m.recall_score(y, pred), f1=m.f1_score(y, pred),
                macro_f1=m.f1_score(y, pred, average="macro"), roc_auc=m.roc_auc_score(y, p),
                pr_auc=m.auc(recall, precision), average_precision=m.average_precision_score(y, p),
                specificity=tn/(tn+fp), fpr=fp/(tn+fp), fnr=fn/(tp+fn),
                tn=tn, fp=fp, fn=fn, tp=tp, batch_ms_per_row=ms, bytes=size)


def raw(model, x):
    if hasattr(model, "predict_proba"):
        return model.predict_proba(x)[:, 1]
    return model.decision_function(x)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def train():
    OUT.mkdir(exist_ok=True)
    DEST.mkdir(parents=True, exist_ok=True)
    texts, y, tr, va, _ = prepare()
    base = vectorizer()
    rich = Pipeline([
        ("combined", FeatureUnion([
            ("word", TfidfVectorizer(ngram_range=(1, 3), min_df=4, max_features=14000,
                                     sublinear_tf=True, dtype=np.float32)),
            ("character", TfidfVectorizer(ngram_range=(3, 3), analyzer="char_wb", max_features=3500,
                                          min_df=6, sublinear_tf=True, dtype=np.float32)),
            ("structured", FunctionTransformer(features)),
        ])),
        ("selection", SelectKBest(chi2, k=4000)),
    ])
    rows = []
    champion = None
    for transform in [base, rich]:
        print("Fitting", type(transform).__name__, flush=True)
        a = transform.fit_transform(texts[tr], y[tr])
        start = time.perf_counter()
        b = transform.transform(texts[va])
        cost = time.perf_counter()-start
        lr = lambda c: LogisticRegression(C=c, max_iter=1000, class_weight="balanced", random_state=42)
        if transform is base:
            candidates = {"V3_refit": lr(1)}
        else:
            candidates = {"LR_1": lr(1), "LR_4": lr(4),
                          "LinearSVC": LinearSVC(class_weight="balanced", random_state=42, max_iter=5000),
                          "ComplementNB": ComplementNB(alpha=.2),
                          "RandomForest": RandomForestClassifier(n_estimators=70, class_weight="balanced",
                                                                 n_jobs=2, random_state=42)}
            ratio = (y[tr] == 0).sum() / y[tr].sum()
            try:
                from xgboost import XGBClassifier
                candidates["XGBoost"] = XGBClassifier(n_estimators=60, max_depth=4, n_jobs=2,
                                                       scale_pos_weight=ratio, random_state=42)
            except ImportError:
                print("XGBoost unavailable")
            try:
                from lightgbm import LGBMClassifier
                candidates["LightGBM"] = LGBMClassifier(n_estimators=60, num_leaves=15, n_jobs=2,
                                                       class_weight="balanced", verbosity=-1, random_state=42)
            except ImportError:
                print("LightGBM unavailable")
        for name, model in candidates.items():
            print("Fitting", name, flush=True)
            model.fit(a, y[tr])
            start = time.perf_counter()
            scores = raw(model, b)
            latency = (cost+time.perf_counter()-start)*1000/len(va)
            cut = .5 if transform is base else threshold(y[va], scores)
            pipe = Pipeline([("features", transform), ("classifier", model)])
            buf = io.BytesIO()
            joblib.dump(pipe, buf, compress=3)
            entry = dict(model=name, **measure(y[va], scores, cut, latency, buf.tell()))
            rows.append(entry)
            print(name, entry["f1"], flush=True)
            pd.DataFrame(rows).to_csv(OUT/"model_comparison.csv", index=False)
            if transform is base:
                (DEST/"reference.pkl").write_bytes(buf.getvalue())
            else:
                rank = (entry["f1"], entry["pr_auc"], entry["recall"], -entry["bytes"])
                if champion is None or rank > champion:
                    champion, best = rank, entry
                    (DEST/"winner.pkl").write_bytes(buf.getvalue())
    # Freeze sigmoid on validation only. Monotone calibration preserves the chosen boundary.
    winner = joblib.load(DEST/"winner.pkl")
    z = raw(winner, texts[va]).reshape(-1, 1)
    sigmoid = LogisticRegression(C=1000).fit(z, y[va])
    manifest = dict(version="4.0-candidate", production="V3 Logistic Regression",
                    selected=best["model"], threshold=best["threshold"],
                    slope=float(sigmoid.coef_[0, 0]), intercept=float(sigmoid.intercept_[0]),
                    data=json.loads((OUT/"quality.json").read_text()), files={
                        name: digest(DEST/name) for name in ["winner.pkl", "reference.pkl"]})
    (DEST/"manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    with threadpool_limits(2):
        train()
