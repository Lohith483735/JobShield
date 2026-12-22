from html import escape
import json
import pandas as pd
import streamlit as st

from database import clear_history, get_history

COLORS = {"HIGH CONCERN": "#bd334a", "REVIEW REQUIRED": "#ad6100", "LOWER DETECTED RISK": "#00796f",
          "INSUFFICIENT EVIDENCE": "#64748b"}
FIELDS = ["ID", "Scan type", "ML (%)", "Advisory", "Risk category", "Indicators", "Time (UTC)"]


def records(path):
    df = pd.DataFrame(get_history(path), columns=FIELDS)
    df["Indicators"] = df["Indicators"].map(lambda value: " | ".join(json.loads(value)))
    return df


def bar(label, value, percent, color="#00796f"):
    st.html(f"""<div class="barlabel"><span>{escape(label)}</span><b>{value}</b></div>
    <div class="track"><i style="width:{percent}%;background:{color}"></i></div>""")


def dashboard(path, scanners, go):
    df = records(path)
    counts = df["Risk category"].value_counts()
    with st.container(key="stats"):
        for col, label, icon in zip(st.columns(4), ["Completed scans", *list(COLORS)[:3]],
                                    ["fact_check", "warning", "pending_actions", "verified_user"]):
            col.metric(f":material/{icon}: {label.capitalize()}", len(df) if label == "Completed scans" else int(counts.get(label, 0)))
    if counts.get("INSUFFICIENT EVIDENCE", 0):
        st.caption(f"Insufficient evidence · {counts['INSUFFICIENT EVIDENCE']} scans included in the total")
    st.subheader("Start a scan")
    for col, (page, (icon, source)) in zip(st.columns(4), scanners.items()):
        col.button(page, icon=f":material/{icon}:", width="stretch", on_click=go, args=(page,), key="quick"+source)
    left, right = st.columns([2, 3])
    with left, st.container(border=True):
        st.subheader("Risk distribution")
        for label, color in COLORS.items():
            n = counts.get(label, 0)
            pct = 100 * n / max(len(df), 1)
            bar(label.capitalize(), f"{n} · {pct:.0f}%", pct, color)
    with right, st.container(border=True):
        st.subheader("Recent activity")
        if df.empty:
            st.info("Your first completed scan will appear here.")
        for _, row in df.head(5).iterrows():
            color = COLORS.get(row["Risk category"], "#365375")
            st.html(f"""<div class="barlabel"><strong>{escape(row['Scan type'])} · #{row.ID}</strong>
            <small>{escape(row['Time (UTC)'])}</small>
            <b style="color:{color}">{escape(row['Risk category'].capitalize())} · {row.Advisory:g}</b></div>""")
        st.button("View analysis history", on_click=go, args=("Analysis History",))


def history(path):
    df = records(path)
    if df.empty:
        st.info("No completed screenings yet. Choose a scanner to get started.")
        return
    a, b = st.columns(2)
    query = a.text_input("Search scans", placeholder="ID, category or indicator", max_chars=128).strip()
    dates = b.date_input("Date range (UTC)", value=())
    a, b, c = st.columns(3)
    source = a.selectbox("Scan type", ["All", *df["Scan type"].unique()])
    category = b.selectbox("Risk category", ["All", *df["Risk category"].unique()])
    order = c.selectbox("Sort by", ["Newest", "Oldest", "Highest score", "Lowest score"])
    if query:
        df = df[df.astype(str).apply(lambda col: col.str.contains(query, regex=False, case=False)).any(axis=1)]
    if dates:
        days = pd.to_datetime(df["Time (UTC)"]).dt.date
        df = df[days.between(dates[0], dates[-1])]
    for field, value in [("Scan type", source), ("Risk category", category)]:
        if value != "All":
            df = df[df[field] == value]
    df = df.sort_values("Advisory" if "score" in order else "ID", ascending=order in ("Lowest score", "Oldest"))
    if df.empty:
        st.info("No matches. Broaden the search or remove a filter.")
    else:
        pages = (len(df) + 9) // 10
        page = st.selectbox("Page", range(1, pages+1), format_func=lambda n: f"{n} of {pages}", width=150)
        st.caption(f"{len(df)} matching scans · 10 per page")
        st.dataframe(df.iloc[(page-1)*10:page*10], hide_index=True)
        st.download_button("Export filtered CSV", df.to_csv(index=False).encode("utf-8-sig"), "jobshield.csv", "text/csv")
    with st.expander("Delete all history"):
        confirm = st.checkbox("Permanently delete every scan, including hidden and filtered records.")
        st.button("Delete all scans", disabled=not confirm,
                  on_click=clear_history if confirm else None, args=(path,))
