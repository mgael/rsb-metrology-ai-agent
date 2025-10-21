import streamlit as st
st.title('RSB Metrology AI Agent Demo')
st.write('This is a demo placeholder for the Streamlit dashboard.')
import streamlit as st
import os
import re
from datetime import date, timedelta
import pandas as pd
from pathlib import Path
import matplotlib.pyplot as plt
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch

# ---------- PATHS ----------
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "metrology_logs.xlsx"
SCOPE_PATH = BASE_DIR / "data" / "rsb_scope_of_services.csv"
REPORTS_DIR = BASE_DIR / "reports"
LOGO_PATH = Path(__file__).resolve().parent / "logo.png"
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

        # ---------- PIE CHART ----------
        st.subheader("📊 Results Summary")
        fig, ax = plt.subplots(figsize=(4, 4))
        ax.pie(
            [passed, failed],
            labels=["Passed", "Failed"],
            autopct="%1.1f%%",
            startangle=90,
            explode=(0.05, 0.05),
            shadow=True,
        )
        ax.set_title("Pass/Fail Distribution")
        chart_path = REPORTS_DIR / "temp_chart.png"
        fig.savefig(chart_path)
        st.pyplot(fig)

        # ---------- TEXT REPORT ----------
        report_text = (
            f"RSB Metrology Report ({start} to {end})\n"
            f"Total instruments processed: {total}\n"
            f"✅ Passed: {passed}\n"
            f"❌ Failed: {failed}\n\n"
            "Breakdown by instrument:\n"
        )

        for instr_name, grp in subset.groupby("Instrument"):
            report_text += f" - {instr_name}: {len(grp)} entries\n"

        report_name = f"report_{start}_{end}"
        txt_path = REPORTS_DIR / f"{report_name}.txt"
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(report_text)

        st.success(f"Report generated and saved as {report_name}.txt")
        st.text_area("📄 Report Preview", report_text, height=300)

        # ---------- EXPORT TO PDF ----------
        st.subheader("📄 Export Report to PDF")

        def export_to_pdf():
            pdf_path = REPORTS_DIR / f"{report_name}.pdf"
            doc = SimpleDocTemplate(pdf_path, pagesize=A4)
            styles = getSampleStyleSheet()
            story = []

            # Add header with logo
            if os.path.exists(LOGO_PATH):
                story.append(Image(str(LOGO_PATH), width=1.5 * inch, height=1.5 * inch))
            story.append(Paragraph("<b>Rwanda Standards Board (RSB)</b>", styles["Title"]))
            story.append(Paragraph("National Metrology Department", styles["Normal"]))
            story.append(Spacer(1, 12))

            # Report Summary
            story.append(Paragraph(f"<b>Reporting Period:</b> {start} to {end}", styles["Normal"]))
            story.append(Spacer(1, 12))
            story.append(Paragraph(f"Total Instruments Processed: <b>{total}</b>", styles["Normal"]))
            story.append(Paragraph(f"✅ Passed: <b>{passed}</b>", styles["Normal"]))
            story.append(Paragraph(f"❌ Failed: <b>{failed}</b>", styles["Normal"]))
            story.append(Spacer(1, 12))

            # Pie chart
            story.append(Image(str(chart_path), width=300, height=300))
            story.append(Spacer(1, 12))

            # Breakdown Table
            story.append(Paragraph("<b>Breakdown by Instrument:</b>", styles["Heading3"]))
            data = [["Instrument", "Entries"]]
            for instr_name, grp in subset.groupby("Instrument"):
                data.append([instr_name, len(grp)])
            table = Table(data)
            story.append(table)

            doc.build(story)
            return pdf_path

        if st.button("Export to PDF"):
            pdf_file = export_to_pdf()
            st.success(f"✅ PDF saved successfully: {pdf_file.name}")
            with open(pdf_file, "rb") as f:
                st.download_button("⬇️ Download PDF", f, file_name=pdf_file.name)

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
        response = "📁 Available reports:\n" + "\n".join(files)
    elif "last" in query.lower() or "recent" in query.lower():
        latest = files[-1]
        response = f"📄 Latest report: {latest}\n"
        with open(REPORTS_DIR / latest, "r", encoding="utf-8", errors="ignore") as f:
            preview = f.read(300)
        response += f"\nPreview:\n{preview}..."
    elif re.search(r"\d{4}-\d{2}", query):
        pattern = re.search(r"(\d{4}-\d{2})", query).group(1)
        matches = [f for f in files if pattern in f]
        if matches:
            fname = matches[-1]
            response = f"Report found: {fname}\n"
            with open(REPORTS_DIR / fname, "r", encoding="utf-8", errors="ignore") as f:
                preview = f.read(300)
            response += f"\nPreview:\n{preview}..."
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


