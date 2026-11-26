"""Analytics dashboard — lecture statistics and visualizations.

Renders key metrics, subject distribution, and activity timeline
using Streamlit's built-in charting (no extra plotting libraries).
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime

import streamlit as st

from core.database import LectureRepository


def _get_repo() -> LectureRepository:
    """Return the shared LectureRepository from session state."""
    return st.session_state.repo


def render_dashboard() -> None:
    """Render the full analytics dashboard."""
    st.markdown("# 📊 Analytics Dashboard")
    st.caption("Overview of your recorded lecture history")

    repo = _get_repo()
    stats = repo.get_stats()
    lectures = repo.get_all()

    if stats["total_lectures"] == 0:
        st.info(
            "📭 No lectures recorded yet. Go to the **Recorder** page "
            "and capture your first lecture to see analytics here."
        )
        return

    # ------------------------------------------------------------------
    # Row 1: Key Performance Indicators
    # ------------------------------------------------------------------
    _render_kpi_row(stats)

    st.divider()

    # ------------------------------------------------------------------
    # Row 2: Charts side by side
    # ------------------------------------------------------------------
    col_left, col_right = st.columns(2)

    with col_left:
        _render_subject_distribution(lectures)

    with col_right:
        _render_activity_timeline(lectures)

    st.divider()

    # ------------------------------------------------------------------
    # Row 3: Recent lectures table
    # ------------------------------------------------------------------
    _render_recent_table(lectures[:10])


def _render_kpi_row(stats: dict) -> None:
    """Display key metrics as a row of Streamlit metrics."""
    total_hours = stats["total_seconds"] / 3600
    avg_duration = stats["total_seconds"] / max(stats["total_lectures"], 1)
    avg_minutes = avg_duration / 60

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("📚 Total Lectures", stats["total_lectures"])
    with col2:
        st.metric("⏱️ Total Hours", f"{total_hours:.1f}")
    with col3:
        st.metric("📝 Total Words", f"{stats['total_words']:,}")
    with col4:
        st.metric("⏳ Avg Duration", f"{avg_minutes:.0f} min")


def _render_subject_distribution(lectures: list[dict]) -> None:
    """Bar chart of lectures per subject."""
    st.markdown("#### 📚 Lectures by Subject")

    subjects = [lec.get("subject", "").strip() or "Unlabeled" for lec in lectures]
    counts = Counter(subjects)

    if not counts:
        st.caption("No subject data available.")
        return

    # Sort by count descending
    sorted_items = sorted(counts.items(), key=lambda x: x[1], reverse=True)
    chart_data = {item[0]: item[1] for item in sorted_items[:8]}

    st.bar_chart(chart_data, horizontal=True)


def _render_activity_timeline(lectures: list[dict]) -> None:
    """Line chart of lectures per day."""
    st.markdown("#### 📅 Activity Timeline")

    date_counts: Counter = Counter()
    for lec in lectures:
        created = lec.get("created_at", "")
        try:
            dt = datetime.strptime(created, "%Y-%m-%d %H:%M:%S")
            date_key = dt.strftime("%b %d")
            date_counts[date_key] += 1
        except (ValueError, TypeError):
            continue

    if not date_counts:
        st.caption("No timeline data available.")
        return

    # Chronological order (reverse the Counter since lectures are newest-first)
    sorted_items = list(reversed(date_counts.items()))
    chart_data = {item[0]: item[1] for item in sorted_items[-14:]}

    st.bar_chart(chart_data)


def _render_recent_table(lectures: list[dict]) -> None:
    """Show a compact table of recent lectures."""
    st.markdown("#### 🕐 Recent Lectures")

    rows = []
    for lec in lectures:
        created = lec.get("created_at", "")
        try:
            dt = datetime.strptime(created, "%Y-%m-%d %H:%M:%S")
            date_str = dt.strftime("%b %d, %Y • %I:%M %p")
        except (ValueError, TypeError):
            date_str = created[:16] if created else "—"

        subject = lec.get("subject", "").strip() or "—"
        duration_min = lec.get("duration_seconds", 0) / 60
        words = lec.get("word_count", 0)

        rows.append({
            "Date": date_str,
            "Subject": subject,
            "Duration": f"{duration_min:.0f} min",
            "Words": f"{words:,}",
        })

    st.dataframe(rows, use_container_width=True, hide_index=True)
