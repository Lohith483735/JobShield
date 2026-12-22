"""JobShield Streamlit entry point."""
import os
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

from activity import dashboard, history
from database import DB_PATH
from landing import ABOUT, BRAND, PRIVACY, landing
from scanners import ACTIONS, SCANNERS, reset, scanner
from verification.ui import performance

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get("JOBSHIELD_DB", DB_PATH))
PAGES = {
    "Dashboard": "dashboard",
    **{name: details[0] for name, details in SCANNERS.items()},
    "Analysis History": "history",
    "Model Performance": "monitoring",
    "Safety Centre": "health_and_safety",
    "About JobShield": "info",
}


def navigate(page):
    reset()
    st.session_state.page = page


def workspace(page):
    with st.container(key="mobile"):
        with st.popover("JobShield menu", icon=":material/menu:", width="stretch"):
            for name, icon in {**PAGES, "Home": "home"}.items():
                st.button(name, key="mobile_"+name, icon=f":material/{icon}:",
                          type="primary" if name == page else "secondary",
                          width="stretch", on_click=navigate, args=(name,))
    with st.sidebar:
        st.html(BRAND)
        st.write("SCREENING WORKSPACE")
        for name, icon in PAGES.items():
            st.button(name, icon=f":material/{icon}:", type="primary" if name == page else "secondary",
                      width="stretch", on_click=navigate, args=(name,))
        st.divider()
        st.button("Back to home", icon=":material/home:", on_click=navigate, args=("Home",))
    st.title(page, anchor=False)
    if page == "Dashboard":
        dashboard(DB, SCANNERS, navigate)
    elif page in SCANNERS:
        scanner(SCANNERS[page][1], DB)
    elif page == "Analysis History":
        history(DB)
    elif page == "Model Performance":
        st.write("Saved test split metrics · Logistic Regression powers the text scanner.")
        results = pd.read_csv(ROOT / "models" / "model_results.csv").set_index("Model")
        st.dataframe(results)
        st.bar_chart(results, stack=False)
        st.caption("Recall measures how many fraudulent postings were detected. Precision measures how many flagged postings were fraudulent. These results exclude hybrid rules.")
        with st.expander("Compare research models"):
            performance(ROOT)
    elif page == "Safety Centre":
        for index, action in enumerate(ACTIONS, 1):
            st.write(f"{index}. {action}")
        st.subheader("If you already shared details")
        st.write("Contact your bank or account provider through a verified channel. Change exposed passwords and report suspected fraud to local authorities.")
    else:
        st.write(ABOUT)
        st.subheader("Privacy & storage")
        st.write(PRIVACY)
        st.subheader("How screening works")
        st.write("TF-IDF features feed a logistic regression model. Separate checks detect payment requests, credential requests, pressure tactics and unusual links. Results are advisory.")


st.set_page_config(page_title="JobShield | Recruitment security", page_icon=":material/shield:",
                   layout="wide", initial_sidebar_state="auto")
st.html(ROOT / "style.css")
headers = st.context.headers
host = headers.get("Host", "localhost").split(":")[0].lower()
if (st.get_option("server.address") not in ("localhost", "127.0.0.1", "::1")
        or host not in ("localhost", "127.0.0.1")
        or any(h in headers for h in ("Forwarded", "X-Forwarded-For", "X-Forwarded-Host"))):
    st.error("Shared history is disabled on public interfaces. Start the local app on 127.0.0.1.")
    st.stop()
page = st.session_state.get("page", "Home")
if page != "Home" and page not in PAGES:
    navigate("Dashboard")
    page = "Dashboard"
if page == "Home":
    landing(navigate)
else:
    try:
        workspace(page)
    except sqlite3.Error:
        st.error("History is unavailable. Check database permissions and close any application locking the file.")
    except (OSError, pd.errors.ParserError):
        st.error("A required file is unavailable. Check the installation and model results file.")
