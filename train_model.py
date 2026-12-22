import os
import joblib
import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix
)


# STEP 1: Load dataset
df = pd.read_csv("dataset/fake_job_postings.csv")

print("Dataset loaded successfully!")
print("Original dataset shape:", df.shape)


# STEP 2: Select important columns
columns = [
    "title",
    "company_profile",
    "description",
    "requirements",
    "benefits"
]


# STEP 3: Preprocess dataset
df[columns] = df[columns].fillna("")

df["text"] = df[columns].agg(" ".join, axis=1)

df["text"] = df["text"].str.lower()

df["text"] = df["text"].str.replace(
    r"\s+", " ", regex=True
).str.strip()

df = df[["text", "fraudulent"]]

df = df[
    df.groupby("text")["fraudulent"]
    .transform("nunique") == 1
]

df = df.drop_duplicates(subset=["text"])
df = df[df["text"] != ""]

print("\nProcessed dataset shape:", df.shape)


# STEP 4: Separate input and target
X = df["text"]
y = df["fraudulent"]


# STEP 5: Split dataset
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

print("\nTraining records:", len(X_train))
print("Testing records:", len(X_test))


# STEP 6: TF-IDF feature extraction
vectorizer = TfidfVectorizer(
    max_features=10000,
    ngram_range=(1, 2),
    sublinear_tf=True
)

X_train_tfidf = vectorizer.fit_transform(X_train)
X_test_tfidf = vectorizer.transform(X_test)


# STEP 7: Initialize models
models = {
    "Logistic Regression": LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=42
    ),

    "Random Forest": RandomForestClassifier(
        n_estimators=100,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1
    )
}


# STEP 8: Train and evaluate models
results = []

for name, model in models.items():

    print("\n" + "=" * 50)
    print("Training:", name)

    model.fit(X_train_tfidf, y_train)

    y_pred = model.predict(X_test_tfidf)

    accuracy = accuracy_score(y_test, y_pred)
    precision = precision_score(
        y_test, y_pred, zero_division=0
    )
    recall = recall_score(
        y_test, y_pred, zero_division=0
    )
    f1 = f1_score(
        y_test, y_pred, zero_division=0
    )

    print("\nClassification Report:")
    print(classification_report(
        y_test, y_pred, zero_division=0
    ))

    print("\nConfusion Matrix:")
    print(confusion_matrix(y_test, y_pred))

    results.append({
        "Model": name,
        "Accuracy (%)": round(accuracy * 100, 2),
        "Precision (%)": round(precision * 100, 2),
        "Recall (%)": round(recall * 100, 2),
        "F1 Score (%)": round(f1 * 100, 2)
    })


# STEP 9: Compare results
results_df = pd.DataFrame(results)

print("\nMODEL COMPARISON")
print(results_df.to_string(index=False))


# STEP 10: Select Logistic Regression
selected_model = models["Logistic Regression"]

print("\nSelected Model: Logistic Regression")


# STEP 11: Create models folder
os.makedirs("models/legacy_retrain", exist_ok=True)


# STEP 12: Save trained model
joblib.dump(
    selected_model,
    "models/legacy_retrain/fraud_model.pkl"
)


# STEP 13: Save TF-IDF vectorizer
joblib.dump(
    vectorizer,
    "models/legacy_retrain/vectorizer.pkl"
)


# STEP 14: Save evaluation results
results_df.to_csv(
    "models/legacy_retrain/model_results.csv",
    index=False
)

print("\nModel saved successfully!")
print("Vectorizer saved successfully!")
print("Evaluation results saved successfully!")

print("\nJobShield model training completed!")
