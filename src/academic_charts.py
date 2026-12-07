"""Interactive, responsive Plotly visualizations for the Student Academic Performance Dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

CHART_FONT = dict(family="Inter, Segoe UI, system-ui, sans-serif", size=12, color="#334155")


def _apply_chart_theme(
    fig: go.Figure,
    title: str,
    height: int = 400,
    legend_bottom: bool = True,
) -> go.Figure:
    """Apply consistent typography, centered title, clean gridlines, and responsive margins."""
    legend_cfg = (
        dict(
            orientation="h",
            yanchor="top",
            y=-0.20,
            xanchor="center",
            x=0.5,
            font=dict(size=11, color="#334155"),
        )
        if legend_bottom
        else dict(font=dict(size=11, color="#334155"))
    )

    fig.update_layout(
        title=dict(
            text=title,
            x=0.5,
            xanchor="center",
            y=0.95,
            yanchor="top",
            font=dict(size=15, color="#0f172a"),
        ),
        height=height,
        font=CHART_FONT,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#ffffff",
        legend=legend_cfg,
        margin=dict(t=64, b=84 if legend_bottom else 44, l=48, r=24),
        hoverlabel=dict(bgcolor="#0f172a", font_color="#ffffff", font_size=12),
    )
    fig.update_xaxes(
        showgrid=False,
        linecolor="#cbd5e1",
        automargin=True,
        tickfont=dict(size=11, color="#475569"),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="#f1f5f9",
        zerolinecolor="#cbd5e1",
        automargin=True,
        tickfont=dict(size=11, color="#475569"),
    )
    return fig


def make_internal_marks_bar_chart(sem_df: pd.DataFrame) -> go.Figure:
    """Grouped bar chart showing Internal Test 1, Test 2, Test 3, and Average Internal per subject."""
    melted = sem_df.melt(
        id_vars=["subject_name"],
        value_vars=["test1", "test2", "test3", "internal_avg"],
        var_name="Assessment",
        value_name="Marks (out of 25)",
    )
    label_map = {
        "test1": "Internal Test 1",
        "test2": "Internal Test 2",
        "test3": "Internal Test 3",
        "internal_avg": "Average Internal",
    }
    melted["Assessment"] = melted["Assessment"].map(label_map)
    fig = px.bar(
        melted,
        x="subject_name",
        y="Marks (out of 25)",
        color="Assessment",
        barmode="group",
        color_discrete_sequence=["#3b82f6", "#6366f1", "#0ea5e9", "#10b981"],
    )
    fig.update_traces(marker_line_width=0)
    fig.update_xaxes(title_text="Subject", tickangle=-15)
    fig.update_yaxes(title_text="Marks (/25)", range=[0, 27])
    return _apply_chart_theme(fig, "Subject-wise Internal Assessment Marks (Out of 25)", height=420)


def make_semester_marks_bar_chart(sem_df: pd.DataFrame) -> go.Figure:
    """Bar chart of subject-wise total semester marks (out of 100) colored by Pass/Fail."""
    fig = px.bar(
        sem_df,
        x="subject_name",
        y="total_marks",
        color="pass_status",
        text="total_marks",
        color_discrete_map={"Pass": "#10b981", "Fail": "#ef4444"},
    )
    fig.add_hline(
        y=40,
        line_dash="dash",
        line_color="#ef4444",
        annotation_text="Pass Mark (40)",
        annotation_position="top right",
    )
    fig.update_traces(texttemplate="%{text:.1f}", textposition="outside", cliponaxis=False)
    fig.update_xaxes(title_text="Subject", tickangle=-15)
    fig.update_yaxes(title_text="Total Marks (/100)", range=[0, 114])
    return _apply_chart_theme(fig, "Subject-wise Semester Total Marks (Out of 100)", height=410)


def make_cgpa_progress_chart(gpa_df: pd.DataFrame) -> go.Figure:
    """Combined bar (Semester GPA) and line (CGPA Progress) interactive chart."""
    fig = go.Figure()
    sem_labels = gpa_df["semester"].apply(lambda s: f"Sem {s}")
    fig.add_trace(
        go.Bar(
            x=sem_labels,
            y=gpa_df["gpa"],
            name="Semester GPA",
            marker_color="#93c5fd",
            text=gpa_df["gpa"].apply(lambda v: f"{v:.2f}"),
            textposition="outside",
            hovertemplate="%{x}<br>Semester GPA: %{y:.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=sem_labels,
            y=gpa_df["cgpa"],
            name="Cumulative CGPA",
            mode="lines+markers+text",
            text=gpa_df["cgpa"].apply(lambda v: f"{v:.2f}"),
            textposition="top center",
            line=dict(color="#1d4ed8", width=3),
            marker=dict(size=9, color="#1d4ed8", line=dict(color="#ffffff", width=2)),
            hovertemplate="%{x}<br>Cumulative CGPA: %{y:.2f}<extra></extra>",
        )
    )
    fig.update_xaxes(title_text="Semester")
    fig.update_yaxes(title_text="GPA / CGPA (10-Point)", range=[0, 11.2])
    return _apply_chart_theme(fig, "Semester-wise GPA & Cumulative CGPA Progress", height=400)


def make_attendance_pie_chart(total_attended: int, total_working: int) -> go.Figure:
    """Centered, responsive donut/pie chart showing Present vs Absent percentages and days."""
    absent = max(total_working - total_attended, 0)
    present_pct = round((total_attended / total_working) * 100.0, 1) if total_working > 0 else 0.0

    fig = go.Figure(
        data=[
            go.Pie(
                labels=["Present", "Absent"],
                values=[total_attended, absent],
                hole=0.46,
                sort=False,
                direction="clockwise",
                marker=dict(
                    colors=["#10b981", "#ef4444"],
                    line=dict(color="#ffffff", width=3),
                ),
                textinfo="label+percent",
                textposition="inside",
                insidetextorientation="horizontal",
                textfont=dict(size=13, color="#ffffff"),
                hovertemplate="<b>%{label}</b><br>Days: %{value}<br>Percentage: %{percent}<extra></extra>",
                domain=dict(x=[0.06, 0.94], y=[0.06, 0.94]),
            )
        ]
    )
    fig.add_annotation(
        text=f"<b>{present_pct:.1f}%</b><br><span style='font-size:11px;color:#64748b;'>Present</span>",
        x=0.5,
        y=0.5,
        font=dict(size=20, color="#0f172a"),
        showarrow=False,
    )
    _apply_chart_theme(fig, "Overall Student Attendance Percentage", height=410, legend_bottom=True)
    fig.update_layout(margin=dict(t=64, b=68, l=20, r=20))
    return fig


def make_attendance_subject_chart(sem_df: pd.DataFrame) -> go.Figure:
    """Bar chart of subject-wise attendance percentage highlighting <75% subjects."""
    df_plot = sem_df.copy()
    df_plot["Status"] = df_plot["below_75"].map({True: "Below 75% (Alert)", False: "Eligible (>=75%)"})
    fig = px.bar(
        df_plot,
        x="subject_name",
        y="attendance_pct",
        color="Status",
        text="attendance_pct",
        color_discrete_map={"Below 75% (Alert)": "#ef4444", "Eligible (>=75%)": "#10b981"},
    )
    fig.add_hline(
        y=75,
        line_dash="dash",
        line_color="#f59e0b",
        annotation_text="75% Minimum",
        annotation_position="top right",
    )
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside", cliponaxis=False)
    fig.update_xaxes(title_text="Subject", tickangle=-15)
    fig.update_yaxes(title_text="Attendance (%)", range=[0, 114])
    return _apply_chart_theme(fig, "Subject-wise Attendance Percentage", height=410)


def make_grade_probability_chart(tier_probs: dict[str, float], labels: list[str]) -> go.Figure:
    """Bar chart of predicted Grade Category (A-F) probabilities."""
    df_prob = pd.DataFrame(
        {
            "Grade": [f"Grade {g}" for g in labels],
            "Probability (%)": [float(tier_probs.get(g, 0.0)) for g in labels],
        }
    )
    color_map = {
        "Grade A": "#10b981",
        "Grade B": "#3b82f6",
        "Grade C": "#eab308",
        "Grade D": "#f59e0b",
        "Grade F": "#ef4444",
    }
    fig = px.bar(
        df_prob,
        x="Grade",
        y="Probability (%)",
        color="Grade",
        text="Probability (%)",
        color_discrete_map=color_map,
    )
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside", cliponaxis=False, showlegend=False)
    fig.update_xaxes(title_text="Grade Category")
    fig.update_yaxes(title_text="Probability (%)", range=[0, 115])
    return _apply_chart_theme(fig, "Predicted Grade Category Probability", height=320, legend_bottom=False)
