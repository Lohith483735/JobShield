from base64 import b64encode

import streamlit as st


def artwork(svg, name):
    svg = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    encoded = b64encode(svg.encode()).decode()
    return f'<img alt="" class="{name}" src="data:image/svg+xml;base64,{encoded}">'

SHIELD = """<path d="M50 4 91 19v30Q89 80 50 97 11 80 9 49V19Z" fill="#00a995"/>
<path d="M50 4 91 19v30Q89 80 50 97Z" fill="#007c78"/>
<path d="m29 49 14 14 29-32" fill="none" stroke="white" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>"""
LOGO = artwork(f'<svg viewBox="0 0 100 100">{SHIELD}</svg>', "logo")
BRAND = f'<div class="brand">{LOGO}JobShield</div>'
ART = f"""<svg class="art" viewBox="0 0 440 380" aria-hidden="true">
<g fill="none" stroke="#65ebdc" opacity=".37">
<circle cx="220" cy="190" r="166" stroke-dasharray="3 8"/>
<circle cx="220" cy="190" r="137"/><circle cx="220" cy="190" r="113"/>
<path d="M0 120h75l50 50h180l65-65h70M0 260h89l45-45h175l50 50h81M220 0v380"/>
</g><g fill="#66efdb"><circle cx="75" cy="120" r="5"/><circle cx="360" cy="265" r="5"/>
<circle cx="220" cy="53" r="5"/><circle cx="89" cy="260" r="5"/></g>
<g transform="translate(122 92) scale(1.96)" stroke="#82f6e6" stroke-width="1">{SHIELD}</g>
<g stroke="#86ebde" stroke-width="3" fill="#113658">
<rect x="45" y="60" width="60" height="43" rx="9"/><path d="m48 66 27 21 27-21"/>
<rect x="320" y="278" width="46" height="35" rx="7"/><path d="M330 278v-9a13 13 0 0 1 26 0v9M343 290v10"/></g></svg>"""

ABOUT = "Lohith V developed JobShield V4 as an MCA project on intelligent recruitment fraud detection and multi-source verification using machine learning and explainable AI."
PRIVACY = ("The app processes files on the Streamlit host. History stores the scan type, scores, warning labels and time. "
           "Anyone with workspace access can view or clear that history. Remove personal details before scanning. "
           "External checks require consent and send only selected public lookup values. Files and messages stay on the host.")


def landing(go):
    st.html(f"""<div class="top">{BRAND}<nav class="links">
    <a href="#features">Features</a><a href="#process">How it works</a>
    <a href="#privacy">Privacy</a><a href="#faq">FAQ</a><a href="#about">About</a></nav></div>""")
    with st.container(key="hero"):
        st.html(f"""{artwork(ART, "art")}<div class="pitch"><div class="kicker">Recruitment fraud screening</div>
        <h1>Check the offer.<br><span>Spot the risks.</span></h1>
        <p>Screen a job message, screenshot, offer letter or link for warning signs before you share your details.</p></div>""")
        st.button("Start Screening", icon=":material/arrow_forward:", type="primary",
                  on_click=go, args=("Dashboard",))
    st.subheader("Features", anchor="features")
    st.html("""<div class="tiles">
    <div class="tile"><b>01 / SCREEN</b><strong>Four ways to check</strong>Paste an offer or link, read a screenshot with OCR or extract a PDF’s text.</div>
    <div class="tile"><b>02 / UNDERSTAND</b><strong>Evidence behind the score</strong>See which phrases influenced the model and which rules flagged the offer.</div>
    <div class="tile"><b>03 / FOLLOW UP</b><strong>A record of your review</strong>Save a PDF summary or compare previous screenings in your dashboard.</div></div>""")
    st.subheader("How it works", anchor="process")
    st.write("Choose a scanner → Check the extracted details → Run the scan → Verify the findings with the employer.")
    st.subheader("Privacy & security", anchor="privacy")
    st.write(PRIVACY)
    st.subheader("Frequently asked questions", anchor="faq")
    for question, answer in [
        ("Does a lower score prove the job is genuine?", "No. Confirm the vacancy through an independently located company contact."),
        ("Will JobShield open my link?", "No. It checks the address structure without contacting the website."),
        ("Can I scan a photographed offer?", "Yes. Use Screenshot Scanner with an English PNG or JPEG and correct any transcription errors."),
    ]:
        with st.expander(question):
            st.write(answer)
    st.subheader("About JobShield", anchor="about")
    st.write(ABOUT)
    st.divider()
    st.caption("JobShield   /   Lohith V   ·   MCA portfolio project   ·   Advisory screening only")
