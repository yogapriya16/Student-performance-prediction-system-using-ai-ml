"""Smart Academic Assistant Chatbot with RBAC-scoped database retrieval and optional LLM."""

from __future__ import annotations

import json
import re
import uuid

import httpx
from sqlalchemy.orm import Session

from backend.academic_calc import analyze_academic_risk, get_attendance_rule
from backend.config import GEMINI_API_KEY, OPENAI_API_KEY
from backend.models import (
    Attendance,
    CertificateApplication,
    ChatHistory,
    Department,
    GPARecord,
    InternalMark,
    SemesterResult,
    Student,
    Subject,
    User,
)
from backend.services import build_student_ml_features
from src.academic_ml import predict_academic_student


def _resolve_target_student(db: Session, current_user: User, query: str) -> tuple[Student | None, str | None]:
    """Enforce strict RBAC: students may only query their own records."""
    reg_match = re.search(r"\b(\d{2}[A-Z]{2}\d{3})\b", query.upper())
    requested_reg = reg_match.group(1) if reg_match else None

    if current_user.role == "student":
        own_student = db.query(Student).filter(Student.user_id == current_user.id).first()
        if not own_student:
            return None, "Your student profile is not initialized yet."
        if requested_reg and requested_reg != own_student.register_no.upper():
            return None, (
                f"Privacy policy restriction: You are only authorized to view your own academic records "
                f"({own_student.register_no}). I cannot access records for {requested_reg}."
            )
        return own_student, None

    # Faculty or Admin
    if requested_reg:
        st = db.query(Student).filter(Student.register_no == requested_reg).first()
        if not st:
            return None, f"No student found with Register Number {requested_reg}."
        return st, None

    # If no register number mentioned, check if student name is mentioned
    students = db.query(Student, User).join(User, Student.user_id == User.id).all()
    q_low = query.lower()
    for st, u in students:
        first_name = u.full_name.split()[0].lower() if u.full_name else ""
        if u.full_name.lower() in q_low or (first_name and first_name in q_low):
            return st, None

    return None, None


def _build_student_context(db: Session, student: Student) -> dict:
    user = db.query(User).filter(User.id == student.user_id).first()
    dept = db.query(Department).filter(Department.id == student.department_id).first()
    gpa_rows = (
        db.query(GPARecord)
        .filter(GPARecord.student_id == student.id)
        .order_by(GPARecord.semester_number)
        .all()
    )
    att_rows = (
        db.query(Attendance, Subject)
        .join(Subject, Attendance.subject_id == Subject.id)
        .filter(Attendance.student_id == student.id)
        .all()
    )
    res_rows = (
        db.query(SemesterResult, Subject)
        .join(Subject, SemesterResult.subject_id == Subject.id)
        .filter(SemesterResult.student_id == student.id)
        .all()
    )
    int_rows = (
        db.query(InternalMark, Subject)
        .join(Subject, InternalMark.subject_id == Subject.id)
        .filter(InternalMark.student_id == student.id)
        .all()
    )
    cert_apps = (
        db.query(CertificateApplication)
        .filter(CertificateApplication.student_id == student.id)
        .order_by(CertificateApplication.applied_at.desc())
        .all()
    )

    min_att = float(get_attendance_rule(db).get("minimum_percentage", 75.0))
    total_w = sum(a.working_days for a, _ in att_rows)
    total_p = sum(a.present_days for a, _ in att_rows)
    overall_att = round((total_p / total_w) * 100.0, 2) if total_w > 0 else 0.0
    low_att_subjects = [
        f"{s.name} ({a.attendance_pct:.1f}%)"
        for a, s in att_rows
        if a.semester_number == student.current_semester and a.attendance_pct < min_att
    ]

    curr_res = [(r, s) for r, s in res_rows if r.semester_number == student.current_semester] or res_rows
    weak_subjects = [
        f"{s.name} ({r.total_marks:.1f}/100, {r.grade})"
        for r, s in sorted(curr_res, key=lambda x: x[0].total_marks)[:3]
        if r.total_marks < 65 or r.pass_status == "Fail"
    ]
    curr_ints = [(i, s) for i, s in int_rows if i.semester_number == student.current_semester] or int_rows
    avg_int = round(sum(i.total_internal for i, _ in curr_ints) / len(curr_ints), 2) if curr_ints else 0.0

    risk = analyze_academic_risk(db, student.id)
    ml_pred = predict_academic_student(build_student_ml_features(db, student))

    return {
        "name": user.full_name if user else student.register_no,
        "register_no": student.register_no,
        "department": dept.name if dept else "",
        "semester": student.current_semester,
        "current_cgpa": gpa_rows[-1].cgpa if gpa_rows else 0.0,
        "latest_gpa": gpa_rows[-1].gpa if gpa_rows else 0.0,
        "gpa_history": [{"sem": g.semester_number, "gpa": g.gpa, "cgpa": g.cgpa} for g in gpa_rows],
        "overall_attendance_pct": overall_att,
        "min_attendance_pct": min_att,
        "low_att_subjects": low_att_subjects,
        "avg_internal_marks": avg_int,
        "curr_internals": [f"{s.code} {s.name}: {i.total_internal}/25 (T1:{i.test1}, T2:{i.test2}, T3:{i.test3})" for i, s in curr_ints],
        "curr_results": [f"{s.code} {s.name}: {r.total_marks}/100 ({r.grade}, {r.pass_status})" for r, s in curr_res],
        "weak_subjects": weak_subjects,
        "backlogs": risk["backlogs"],
        "risk_level": risk["risk_level"],
        "risk_recommendations": risk["recommendations"],
        "ml_predicted_gpa": ml_pred["predicted_gpa"],
        "ml_gpa_range": ml_pred["expected_gpa_range"],
        "ml_category": ml_pred["performance_category"],
        "ml_recommendations": ml_pred["improvement_recommendations"],
        "certificates": [
            {
                "application_no": c.application_no,
                "type": c.certificate_type,
                "status": c.status,
                "remarks": c.remarks,
            }
            for c in cert_apps
        ],
    }


def _try_llm_response(query: str, role: str, context_data: dict) -> str | None:
    """Use OpenAI or Gemini API only if configured; return None on missing key or error."""
    system_prompt = (
        "You are Smart Academic Assistant, an institutional AI advisor. "
        "Answer strictly using ONLY the provided database context JSON for the authorized user. "
        "Never invent numbers, never claim predictions are guaranteed, and keep responses clear and concise."
    )
    user_msg = f"User Role: {role}\nDatabase Context:\n{json.dumps(context_data, indent=2)}\n\nQuestion: {query}"

    if OPENAI_API_KEY:
        try:
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_msg},
                    ],
                    "temperature": 0.2,
                },
                timeout=12.0,
            )
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"]
        except Exception:
            return None

    if GEMINI_API_KEY:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}"
            resp = httpx.post(
                url,
                json={"contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_msg}"}]}]},
                timeout=12.0,
            )
            if resp.status_code == 200:
                return resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        except Exception:
            return None

    return None


def _rule_based_assistant(query: str, current_user: User, db: Session, ctx: dict | None) -> tuple[str, str]:
    """Database-integrated academic assistant covering all institutional & student queries."""
    q = query.lower().strip()

    if ctx is None:
        # Faculty / Admin institution-wide summary when no specific student was named
        total_students = db.query(Student).count()
        pending_certs = db.query(CertificateApplication).filter(CertificateApplication.status.in_(["Pending", "Under Review"])).count()
        if any(k in q for k in ("certificate", "pending", "approval")):
            return (
                f"There are currently {pending_certs} certificate application(s) in Pending or Under Review status across {total_students} enrolled students. "
                "Open Certificate Management to review uploaded supporting documents and approve/reject applications.",
                "institution_certificates",
            )
        if any(k in q for k in ("risk", "alert", "student", "summary", "cgpa", "attendance", "performance")):
            return (
                f"Institutional Overview: {total_students} active student profiles are tracked in the database with {pending_certs} pending certificate requests. "
                "Tip: Mention a Register Number (e.g., `22CS101` or `22EC105`) to inspect a specific student's CGPA, attendance, marks, or ML prediction.",
                "institution_summary",
            )
        return (
            f"Hello {current_user.full_name}! I am your Smart Academic Assistant. "
            "As a staff member, you can ask me about institutional summaries or include a student's Register Number (like `22CS101` or `22EC105`) "
            "to inspect their CGPA, attendance, internal marks, risk status, or certificates.",
            "greeting",
        )

    # Specific student context available
    if any(k in q for k in ("cgpa", "gpa", "grade point")):
        hist = ", ".join(f"Sem {h['sem']}: {h['gpa']:.2f}" for h in ctx["gpa_history"]) or "No semester GPA records yet"
        return (
            f"**{ctx['name']} ({ctx['register_no']})** currently has an overall **CGPA of {ctx['current_cgpa']:.2f} / 10.00** "
            f"and latest Semester GPA of **{ctx['latest_gpa']:.2f}**.\n\n"
            f"Semester-wise GPA progression: {hist}.",
            "gpa_query",
        )

    if any(k in q for k in ("attendance", "absent", "present", "working days", "75%")):
        low_note = (
            f"\n\nAlert — Subjects below {ctx['min_attendance_pct']:.0f}%: {', '.join(ctx['low_att_subjects'])}."
            if ctx["low_att_subjects"]
            else f"\n\nAll current semester subjects meet the {ctx['min_attendance_pct']:.0f}% attendance policy."
        )
        return (
            f"Your overall attendance across recorded classes is **{ctx['overall_attendance_pct']:.1f}%** "
            f"(minimum institutional requirement: {ctx['min_attendance_pct']:.0f}%).{low_note}",
            "attendance_query",
        )

    if any(k in q for k in ("internal", "test 1", "test 2", "test 3", "assignment")):
        details = "\n".join(f"- {line}" for line in ctx["curr_internals"][:6]) or "No internal marks recorded yet."
        return (
            f"Your current Semester {ctx['semester']} average internal mark is **{ctx['avg_internal_marks']:.2f} / 25**.\n\n"
            f"Subject breakdown:\n{details}",
            "internal_marks_query",
        )

    if any(k in q for k in ("result", "semester marks", "subject", "which subjects", "weak", "backlog", "fail")):
        weak = (
            f"Subjects needing attention: {', '.join(ctx['weak_subjects'])}."
            if ctx["weak_subjects"]
            else "No failing or sub-65 subjects found in the latest semester!"
        )
        res_lines = "\n".join(f"- {line}" for line in ctx["curr_results"][:6]) or "No semester results recorded yet."
        return (
            f"**Semester {ctx['semester']} Results** (Total Backlogs: {ctx['backlogs']}):\n{res_lines}\n\n{weak}",
            "results_query",
        )

    if any(k in q for k in ("certificate", "bonafide", "internship", "approved", "application")):
        if not ctx["certificates"]:
            return (
                "You have not submitted any certificate applications yet. You can apply from the **Certificates** page.",
                "certificate_query",
            )
        lines = "\n".join(
            f"- **{c['application_no']}** ({c['type']}): **{c['status']}**" + (f" — {c['remarks']}" if c["remarks"] else "")
            for c in ctx["certificates"][:5]
        )
        return f"Here is the status of your certificate applications:\n{lines}", "certificate_query"

    if any(k in q for k in ("improve", "suggestion", "recommend", "how can i", "advice", "study")):
        all_tips = list(dict.fromkeys(ctx["ml_recommendations"] + ctx["risk_recommendations"]))
        tips_md = "\n".join(f"- {t}" for t in all_tips[:5])
        return (
            f"Personalized academic improvement suggestions for **{ctx['name']}** "
            f"(Current CGPA: {ctx['current_cgpa']:.2f}, Risk: {ctx['risk_level']}):\n{tips_md}\n\n"
            "*Note: Recommendations are advisory guidance based on your academic history.*",
            "improvement_query",
        )

    if any(k in q for k in ("predict", "performance", "risk", "how is my", "ml", "forecast")):
        return (
            f"**ML Academic Performance Summary for {ctx['name']} ({ctx['register_no']})**:\n"
            f"- **Performance Category**: {ctx['ml_category']}\n"
            f"- **Predicted Next GPA**: {ctx['ml_predicted_gpa']:.2f} (Expected range: {ctx['ml_gpa_range'][0]:.2f} – {ctx['ml_gpa_range'][1]:.2f})\n"
            f"- **Academic Risk Level**: {ctx['risk_level']} (CGPA: {ctx['current_cgpa']:.2f}, Attendance: {ctx['overall_attendance_pct']:.1f}%, Backlogs: {ctx['backlogs']})\n\n"
            f"Top Recommendation: {ctx['ml_recommendations'][0]}",
            "prediction_query",
        )

    return (
        f"Hi **{ctx['name']}**! Here is your quick snapshot: **CGPA {ctx['current_cgpa']:.2f}**, "
        f"**Attendance {ctx['overall_attendance_pct']:.1f}%**, **ML Category: {ctx['ml_category']}**, "
        f"**Risk: {ctx['risk_level']}**.\n\n"
        "You can ask me about your CGPA, internal marks, semester results, attendance, certificate status, or how to improve your GPA!",
        "general_overview",
    )


def handle_chat_query(
    db: Session,
    current_user: User,
    message: str,
    session_id: str | None = None,
) -> dict:
    """Process a user query, persist both turns in chat_history, and return the assistant reply."""
    sid = session_id or f"session-{current_user.id}"

    user_msg = ChatHistory(
        user_id=current_user.id,
        session_id=sid,
        sender="user",
        message=message.strip(),
        intent="user_prompt",
    )
    db.add(user_msg)
    db.commit()

    student, error_msg = _resolve_target_student(db, current_user, message)
    if error_msg:
        reply_text = error_msg
        intent = "access_denied_or_not_found"
    else:
        ctx = _build_student_context(db, student) if student else None
        llm_reply = _try_llm_response(message, current_user.role, ctx or {"role": current_user.role})
        if llm_reply:
            reply_text = llm_reply
            intent = "llm_assisted"
        else:
            reply_text, intent = _rule_based_assistant(message, current_user, db, ctx)

    bot_msg = ChatHistory(
        user_id=current_user.id,
        session_id=sid,
        sender="assistant",
        message=reply_text,
        intent=intent,
        metadata_json=json.dumps({"student_reg": student.register_no if student else None}),
    )
    db.add(bot_msg)
    db.commit()
    db.refresh(bot_msg)

    return {
        "id": bot_msg.id,
        "session_id": sid,
        "sender": "assistant",
        "message": reply_text,
        "intent": intent,
        "created_at": bot_msg.created_at.isoformat(),
    }
