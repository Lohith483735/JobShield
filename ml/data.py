import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold, train_test_split
from ml.preprocessing import clean, redact

DATA = Path("dataset/fake_job_postings.csv")
COLS = ["title", "company_profile", "description", "requirements", "benefits"]


def groups(descriptions, profiles):
    """Union matching profiles, repeated descriptions and near-identical campaigns."""
    parent = list(range(len(descriptions)))

    def root(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    seen, buckets, tokens = {}, {}, []
    near = 0
    for i, (desc, profile) in enumerate(zip(descriptions, profiles)):
        for key in (("company", profile), ("description", desc)):
            if len(key[1]) >= 80:
                parent[root(i)] = root(seen.setdefault(key, i))
        words = set(re.findall(r"\w+", desc))
        tokens.append(words)
        if len(words) < 10:
            continue
        # Four locality-sensitive buckets. Compare actual token sets before merging.
        rare = sorted(words, key=lambda w: (len(w), w), reverse=True)[:12]
        for offset in range(4):
            key = tuple(rare[offset::4])
            bucket = buckets.setdefault(key, [])
            for j in bucket:
                if root(i) == root(j):
                    break
                if len(words & tokens[j]) >= .86 * len(words | tokens[j]):
                    parent[root(i)] = root(j)
                    near += 1
                    break
            else:
                bucket.append(i)
    return np.array([root(i) for i in range(len(parent))]), near


def split(y, g):
    # Fixed grouped stratification, approximately 67/17/17.
    folds = StratifiedGroupKFold(6, shuffle=True, random_state=42)
    parts = [idx for _, idx in folds.split(np.zeros(len(y)), y, g)]
    # Choose the two folds closest to one sixth of each class by support alone.
    target = np.bincount(y) / 6
    parts.sort(key=lambda ids: np.linalg.norm(np.bincount(y[ids], minlength=2)/target - 1))
    train, valid, test = np.concatenate(parts[2:]), parts[1], parts[0]
    assert len(set(g[train]) & set(g[valid])) == 0
    assert not set(g[test]) & (set(g[valid]) | set(g[train]))
    return train, valid, test


def prepare():
    raw = pd.read_csv(DATA).fillna("")
    old = raw[COLS].agg(" ".join, axis=1).str.lower().str.replace(r"\s+", " ", regex=True).str.strip()
    legacy = pd.DataFrame({"text": old, "y": raw.fraudulent})
    legacy = legacy[legacy.groupby("text").y.transform("nunique").eq(1) & old.ne("")].drop_duplicates("text")
    a, b = train_test_split(legacy.index, test_size=.2, random_state=42, stratify=legacy.y)
    summary = dict(raw=len(raw), historical_counts=legacy.y.value_counts().to_dict(),
                   historical_train=len(a), historical_test=len(b), sha256=hashlib.sha256(DATA.read_bytes()).hexdigest())
    frame = raw[COLS].map(lambda s: redact(clean(s).lower()))
    frame["text"] = frame.agg(" ".join, axis=1).str.split().str.join(" ")
    frame["y"] = raw.fraudulent
    conflict = frame.groupby("text").y.transform("nunique").gt(1)
    unique = frame[~conflict & frame.text.ne("")].drop_duplicates("text")
    group, near = groups(unique.description.to_list(), unique.company_profile.to_list())
    y = unique.y.to_numpy()
    train, valid, test = split(y, group)
    summary.update(conflicting_rows=int(conflict.sum()), empty=int(frame.text.eq("").sum()),
                   retained=len(y), groups=len(set(group)), near_merges=near,
                   historical_training_overlap=int(unique.index[test].isin(a).sum()))
    for name, idx in zip(("train", "validation", "test"), (train, valid, test)):
        summary[name] = np.bincount(y[idx], minlength=2).tolist()
    Path("evaluation/quality.json").write_text(json.dumps(summary, indent=2))
    print(summary, flush=True)
    return unique.text.to_numpy(), y, train, valid, test


if __name__ == "__main__":
    prepare()
