"""Downloadable PDF generator for approved certificates and academic reports."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fpdf import FPDF

from backend.config import GENERATED_CERTS_DIR


def _safe(text: object) -> str:
    return str(text or "").encode("latin-1", errors="replace").decode("latin-1")


def generate_certificate_pdf(
    application_no: str,
    student_name: str,
    register_no: str,
    department_name: str,
    current_year: int,
    current_semester: int,
    certificate_type: str,
    purpose: str,
    verifier_name: str,
    cgpa: float,
) -> Path:
    """Create an official downloadable PDF for an approved certificate application."""
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.add_page()

    # Outer border
    pdf.set_draw_color(15, 39, 74)
    pdf.set_line_width(1.6)
    pdf.rect(10, 10, 277, 190)
    pdf.set_line_width(0.4)
    pdf.rect(14, 14, 269, 182)

    # Header
    pdf.set_y(26)
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(15, 39, 74)
    pdf.cell(0, 10, "SMART CAMPUS INSTITUTIONAL PORTAL", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(0, 7, "Office of Academic Affairs & Student Records", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(8)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(13, 148, 136)
    pdf.cell(0, 10, _safe(certificate_type.upper()), align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(8)
    pdf.set_font("Helvetica", "", 13)
    pdf.set_text_color(30, 41, 59)
    body = (
        f"This is to certify that {_safe(student_name)} (Register No: {_safe(register_no)}), "
        f"currently enrolled in Year {current_year}, Semester {current_semester} of the "
        f"Department of {_safe(department_name)}, is a bonafide student of this institution "
        f"with a cumulative CGPA of {cgpa:.2f} / 10.00."
    )
    pdf.set_x(28)
    pdf.multi_cell(241, 8, body, align="C")

    pdf.ln(6)
    pdf.set_font("Helvetica", "I", 11)
    pdf.set_text_color(71, 85, 105)
    pdf.set_x(28)
    pdf.multi_cell(241, 7, _safe(f"Issued for: {purpose}"), align="C")

    pdf.ln(18)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(15, 39, 74)
    issue_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    pdf.set_x(28)
    pdf.cell(120, 7, _safe(f"Application No: {application_no}"), align="L")
    pdf.cell(121, 7, _safe(f"Verified & Approved By: {verifier_name}"), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(28)
    pdf.cell(120, 7, _safe(f"Issue Date: {issue_date}"), align="L")
    pdf.cell(121, 7, "Status: Digitally Verified", align="R", new_x="LMARGIN", new_y="NEXT")

    out_path = GENERATED_CERTS_DIR / f"{application_no}.pdf"
    pdf.output(str(out_path))
    return out_path


def generate_student_report_pdf(
    student: dict,
    gpa_rows: list[dict],
    results_rows: list[dict],
    attendance_rows: list[dict],
    risk_info: dict,
    ml_info: dict | None,
) -> bytes:
    """Build a multi-section Student Academic Analytics Report PDF in memory."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(15, 39, 74)
    pdf.cell(0, 10, "STUDENT ACADEMIC PERFORMANCE & ANALYTICS REPORT", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(0, 6, _safe(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Profile summary
    pdf.set_fill_color(241, 245, 249)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 39, 74)
    pdf.cell(0, 8, "Student Profile", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(95, 7, _safe(f"Name: {student.get('full_name')}"))
    pdf.cell(95, 7, _safe(f"Register No: {student.get('register_no')}"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(95, 7, _safe(f"Department: {student.get('department_name')}"))
    pdf.cell(95, 7, _safe(f"Year / Sem: {student.get('current_year')} / Sem {student.get('current_semester')}"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(95, 7, _safe(f"Current CGPA: {risk_info.get('current_cgpa', 0):.2f}"))
    pdf.cell(95, 7, _safe(f"Overall Attendance: {risk_info.get('overall_attendance_pct', 0):.1f}%"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # GPA Progression
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 39, 74)
    pdf.cell(0, 8, "Semester-Wise GPA & CGPA", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 9)
    for col, w in [("Sem", 25), ("Credits", 30), ("GPA", 30), ("CGPA", 30), ("Percentage", 40), ("Backlogs", 35)]:
        pdf.cell(w, 7, col, border=1)
    pdf.ln()
    pdf.set_font("Helvetica", "", 9)
    for g in gpa_rows:
        pdf.cell(25, 7, str(g["semester_number"]), border=1)
        pdf.cell(30, 7, str(g["total_credits"]), border=1)
        pdf.cell(30, 7, f"{g['gpa']:.2f}", border=1)
        pdf.cell(30, 7, f"{g['cgpa']:.2f}", border=1)
        pdf.cell(40, 7, f"{g['percentage']:.1f}%", border=1)
        pdf.cell(35, 7, str(g["backlogs_in_sem"]), border=1)
        pdf.ln()
    pdf.ln(4)

    # Academic Risk & ML Prediction
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 39, 74)
    pdf.cell(0, 8, "AI Performance Prediction & Risk Assessment", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(0, 7, _safe(f"Academic Risk Level: {risk_info.get('risk_level')} (Backlogs: {risk_info.get('backlogs', 0)})"), new_x="LMARGIN", new_y="NEXT")
    if ml_info:
        pdf.cell(0, 7, _safe(f"ML Predicted GPA: {ml_info.get('predicted_gpa', 0):.2f} | Category: {ml_info.get('performance_category')}"), new_x="LMARGIN", new_y="NEXT")
    pdf.multi_cell(0, 6, _safe(f"Advisory Summary: {risk_info.get('summary_message', '')}"))
    pdf.ln(4)

    # Subject Results table (latest up to 18 rows)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 39, 74)
    pdf.cell(0, 8, "Semester Results Summary", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 8)
    for col, w in [("Sem", 14), ("Code", 22), ("Subject", 74), ("Int", 18), ("Ext", 18), ("Total", 18), ("Grade", 14), ("Status", 12)]:
        pdf.cell(w, 6, col, border=1)
    pdf.ln()
    pdf.set_font("Helvetica", "", 8)
    for r in results_rows[:20]:
        pdf.cell(14, 6, str(r["semester_number"]), border=1)
        pdf.cell(22, 6, _safe(r["subject_code"]), border=1)
        pdf.cell(74, 6, _safe(r["subject_name"][:38]), border=1)
        pdf.cell(18, 6, f"{r['internal_marks']:.1f}", border=1)
        pdf.cell(18, 6, f"{r['external_marks']:.1f}", border=1)
        pdf.cell(18, 6, f"{r['total_marks']:.1f}", border=1)
        pdf.cell(14, 6, _safe(r["grade"]), border=1)
        pdf.cell(12, 6, _safe(r["pass_status"]), border=1)
        pdf.ln()

    return bytes(pdf.output())


def generate_admin_report_pdf(overview: dict, dept_stats: list[dict], risk_dist: dict) -> bytes:
    """Build an Institutional Executive Analytics Report PDF for Administrators."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(15, 39, 74)
    pdf.cell(0, 10, "INSTITUTIONAL ACADEMIC ANALYTICS SUMMARY", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(0, 6, _safe(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    pdf.set_fill_color(241, 245, 249)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 39, 74)
    pdf.cell(0, 8, "Key Institutional Metrics", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(30, 41, 59)
    lines = [
        f"Total Students: {overview.get('total_students', 0)} | Total Faculty: {overview.get('total_faculty', 0)} | Departments: {overview.get('total_departments', 0)}",
        f"Average Student CGPA: {overview.get('average_cgpa', 0):.2f} | Average Attendance: {overview.get('average_attendance', 0):.1f}%",
        f"High-Risk Students: {overview.get('high_risk_students', 0)} | Suspicious Login Alerts: {overview.get('suspicious_logins', 0)}",
        f"Total Certificates: {overview.get('total_certificates', 0)} | Pending Certificates: {overview.get('pending_certificates', 0)}",
    ]
    for line in lines:
        pdf.cell(0, 7, _safe(line), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 39, 74)
    pdf.cell(0, 8, "Department-Wise Performance", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 9)
    for col, w in [("Code", 25), ("Department", 85), ("Students", 25), ("Avg CGPA", 28), ("Avg Att %", 27)]:
        pdf.cell(w, 7, col, border=1)
    pdf.ln()
    pdf.set_font("Helvetica", "", 9)
    for d in dept_stats:
        pdf.cell(25, 7, _safe(d["code"]), border=1)
        pdf.cell(85, 7, _safe(d["name"][:42]), border=1)
        pdf.cell(25, 7, str(d["student_count"]), border=1)
        pdf.cell(28, 7, f"{d['avg_cgpa']:.2f}", border=1)
        pdf.cell(27, 7, f"{d['avg_attendance']:.1f}%", border=1)
        pdf.ln()

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 39, 74)
    pdf.cell(0, 8, "Student Risk Distribution", fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(
        0,
        7,
        _safe(f"Low Risk: {risk_dist.get('Low Risk', 0)} | Medium Risk: {risk_dist.get('Medium Risk', 0)} | High Risk: {risk_dist.get('High Risk', 0)}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    return bytes(pdf.output())
