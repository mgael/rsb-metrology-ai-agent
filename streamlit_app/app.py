import streamlit as st
st.title('RSB Metrology AI Agent Demo')
st.write('This is a demo placeholder for the Streamlit dashboard.')
import streamlit as st
import os
import re
from datetime import date, timedelta
import pandas as pd
from pathlib import Path

# ---------- PATHS ----------
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "metrology_logs.xlsx"
SCOPE_PATH = BASE_DIR / "data" / "rsb_scope_of_services.csv"
REPORTS_DIR = BASE_DIR / "reports"
os.makedirs(REPORTS_DIR, exist_ok=True)

st.set_page_config(page_title="RSB Metrology AI Agent", layout="wide")
st.title("⚙️ RSB Metrology — Operations Assistant")

# ---------- SCOPE CHECKER ----------
st.header("1️⃣ Check if Instrument is within Scope")

if os.path.exists(SCOPE_PATH):
    scope_df = pd.read_csv(SCOPE_PATH)
else:
    st.warning("Scope file not found! Please upload 'rsb_scope_of_services.csv' in /data.")
    scope_df = pd.DataFrame(columns=["Instrument", "Category", "Scope", "Notes"])

with st.form("scope_check_form"):
    instr = st.text_input("Instrument name", placeholder="e.g., Pressure Gauge")
    model = st.text_input("Model (optional)")
    submitted = st.form_submit_button("Check Scope")

    if submitted:
        match = scope_df[scope_df["Instrument"].str.contains(instr, case=False, na=False)]
        if not match.empty:
            row = match.iloc[0]
            if row["Scope"].lower() == "within":
                st.success(f"✅ {instr} is WITHIN scope — {row['Notes']}")
            else:
                st.error(f"❌ {instr} is OUT OF SCOPE — {row['Notes']}")
        else:
            st.warning("Instrument not found in the scope file.")

# ---------- REPORT GENERATOR ----------
st.header("2️⃣ Generate Weekly or Monthly Report")

if os.path.exists(DATA_PATH):
    df = pd.read_excel(DATA_PATH)
else:
    st.warning("Metrology logs not found! Please upload 'metrology_logs.xlsx' in /data.")
    df = pd.DataFrame(columns=["Date", "Instrument", "Type", "Result"])

start = st.date_input("Start date", value=date.today() - timedelta(days=7))
end = st.date_input("End date", value=date.today())

if st.button("Generate Report"):
    mask = (pd.to_datetime(df["Date"]) >= pd.Timestamp(start)) & (pd.to_datetime(df["Date"]) <= pd.Timestamp(end))
    subset = df.loc[mask]

    if subset.empty:
        st.warning("No data found for that period.")
    else:
        total = len(subset)
        passed = (subset["Result"].str.lower() == "pass").sum()
        failed = total - passed

        report_text = (
            f"RSB Metrology Report ({start} to {end})\\n"
            f"Total instruments processed: {total}\\n"
            f"✅ Passed: {passed}\\n"
            f"❌ Failed: {failed}\\n\\n"
            "Breakdown by instrument:\\n"
        )

        for instr_name, grp in subset.groupby("Instrument"):
            report_text += f" - {instr_name}: {len(grp)} entries\\n"

        report_name = f"report_{start}_{end}.txt"
        report_path = REPORTS_DIR / report_name
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report_text)

        st.success(f"Report generated and saved as {report_name}")
        st.text_area("📄 Report Preview", report_text, height=300)

# ---------- CHAT RETRIEVAL ----------
st.header("3️⃣ Retrieve Past Reports via Chat")

if "chat_history" not in st.session_state:
    st.session_state["chat_history"] = []

query = st.text_input("Ask about reports (e.g., 'Show last report' or 'List all reports')")
if st.button("Send"):
    files = sorted(os.listdir(REPORTS_DIR))
    response = ""

    if not files:
        response = "No reports found yet."
    elif "list" in query.lower():
        response = "📁 Available reports:\\n" + "\\n".join(files)
    elif "last" in query.lower() or "recent" in query.lower():
        latest = files[-1]
        response = f"📄 Latest report: {latest}\\n"
        with open(REPORTS_DIR / latest, "r", encoding="utf-8") as f:
            preview = f.read(300)
        response += f"\\nPreview:\\n{preview}..."
    elif re.search(r"\\d{4}-\\d{2}", query):
        pattern = re.search(r"(\\d{4}-\\d{2})", query).group(1)
        matches = [f for f in files if pattern in f]
        if matches:
            fname = matches[-1]
            response = f"Report found: {fname}\\n"
            with open(REPORTS_DIR / fname, "r", encoding="utf-8") as f:
                preview = f.read(300)
            response += f"\\nPreview:\\n{preview}..."
        else:
            response = f"No report found for {pattern}."
    else:
        response = "Try: 'List reports' or 'Show September 2025 report'."

    st.session_state["chat_history"].append(("You", query))
    st.session_state["chat_history"].append(("Agent", response))

for sender, msg in st.session_state["chat_history"]:
    if sender == "You":
        st.markdown(f"**🧍‍♂️ {sender}:** {msg}")
    else:
        st.markdown(f"**🤖 {sender}:** {msg}")

# ---------- DATA UPLOAD ----------
st.markdown("---")
st.subheader("📤 Upload Updated Data Files")

uploaded = st.file_uploader("Upload metrology_logs.xlsx or rsb_scope_of_services.csv", type=["xlsx", "csv"])
if uploaded:
    save_path = BASE_DIR / "data" / uploaded.name
    with open(save_path, "wb") as f:
        f.write(uploaded.read())
    st.success(f"{uploaded.name} uploaded successfully.")

