"""Shared civic-tech styling and HTML components for Volentra pages."""

from html import escape
from string import Template
from typing import Any, Literal

import streamlit as st


_THEME_CSS = Template("""
<style>
.main .block-container {
    max-width: 1120px;
}
[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stMetric"] {
    border-radius: 12px;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    transition: transform 180ms ease, box-shadow 180ms ease;
}
[data-testid="stVerticalBlockBorderWrapper"]:hover,
[data-testid="stMetric"]:hover {
    box-shadow: 0 5px 14px rgba(15, 23, 42, 0.08);
    transform: translateY(-2px);
}
.volentra-hero,
.volentra-brand,
.volentra-match,
.volentra-status,
.volentra-cause,
.volentra-skill,
.volentra-reason {
    --volentra-hero-start: $hero_start;
    --volentra-hero-end: $hero_end;
    --volentra-hero-eyebrow: $hero_eyebrow;
    --volentra-hero-subtitle: $hero_subtitle;
    --volentra-muted: $muted;
    --volentra-accent: $accent;
    --volentra-match-background: $match_background;
    --volentra-match-text: $match_text;
    --volentra-cause-background: $cause_background;
    --volentra-cause-text: $cause_text;
    --volentra-skill-background: $skill_background;
    --volentra-skill-border: $skill_border;
    --volentra-skill-text: $skill_text;
    --volentra-pending-background: $pending_background;
    --volentra-pending-text: $pending_text;
    --volentra-accepted-background: $accepted_background;
    --volentra-accepted-text: $accepted_text;
    --volentra-rejected-background: $rejected_background;
    --volentra-rejected-text: $rejected_text;
    --volentra-unknown-background: $unknown_background;
    --volentra-unknown-text: $unknown_text;
    --volentra-reason-background: $reason_background;
    --volentra-reason-border: $reason_border;
    --volentra-reason-text: $reason_text;
}
.volentra-hero {
    background:
        radial-gradient(circle at 88% 8%, rgba(255, 255, 255, 0.12), transparent 34%),
        linear-gradient(120deg, var(--volentra-hero-start) 0%, var(--volentra-hero-end) 100%);
    border-radius: 12px;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.1);
    color: #FFFFFF;
    margin: 0 0 1.5rem;
    padding: clamp(1.75rem, 4vw, 3rem);
}
.volentra-hero__eyebrow {
    color: var(--volentra-hero-eyebrow);
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    margin-bottom: 0.65rem;
    text-transform: uppercase;
}
.volentra-hero h1 {
    color: #FFFFFF;
    font-size: clamp(2rem, 4vw, 3.25rem);
    font-weight: 700;
    line-height: 1.08;
    margin: 0;
}
.volentra-hero p {
    color: var(--volentra-hero-subtitle);
    font-size: 1.05rem;
    line-height: 1.6;
    margin: 0.8rem 0 0;
    max-width: 48rem;
}
.volentra-application-table__wrapper {
    border: 1px solid light-dark(#B9C9C4, #30433F);
    border-radius: 12px;
    overflow-x: auto;
}
.volentra-application-table {
    border-collapse: separate;
    border-spacing: 0;
    color: light-dark(#142424, #E7F0EE);
    font-size: 0.9rem;
    table-layout: fixed;
    width: 100%;
}
.volentra-application-table th,
.volentra-application-table td {
    overflow-wrap: anywhere;
    padding: 0.8rem 1rem;
    text-align: left;
    vertical-align: middle;
}
.volentra-application-table thead th {
    background: light-dark(#EAF1EF, #1B302D);
    font-weight: 650;
}
.volentra-application-table tbody td {
    border-top: 1px solid light-dark(#D5E1DD, #30433F);
}
.volentra-application-table tbody tr:hover td {
    background: light-dark(#F7F9F8, #1B2B28);
}
@media (max-width: 640px) {
    .volentra-application-table__wrapper {
        border: 0;
        overflow-x: visible;
    }
    .volentra-application-table,
    .volentra-application-table tbody,
    .volentra-application-table tr,
    .volentra-application-table td {
        display: block;
        width: 100%;
    }
    .volentra-application-table thead {
        clip: rect(0, 0, 0, 0);
        clip-path: inset(50%);
        height: 1px;
        overflow: hidden;
        position: absolute;
        white-space: nowrap;
        width: 1px;
    }
    .volentra-application-table tbody {
        display: grid;
        gap: 0.75rem;
    }
    .volentra-application-table tbody tr {
        background: light-dark(#FFFFFF, #152321);
        border: 1px solid light-dark(#B9C9C4, #30433F);
        border-radius: 12px;
        overflow: hidden;
    }
    .volentra-application-table tbody td {
        border-top: 1px solid light-dark(#D5E1DD, #30433F);
        display: grid;
        gap: 0.75rem;
        grid-template-columns: minmax(7rem, 0.45fr) minmax(0, 1fr);
        padding: 0.75rem;
    }
    .volentra-application-table tbody td:first-child {
        border-top: 0;
    }
    .volentra-application-table tbody td::before {
        color: light-dark(#4B6661, #B0C2BE);
        content: attr(data-label);
        font-weight: 650;
    }
}
.volentra-brand {
    color: var(--volentra-accent);
    display: grid;
    gap: 0.15rem;
    padding: 0.4rem 0 1rem;
}
.volentra-brand strong {
    font-size: 1.25rem;
}
.volentra-brand small {
    color: var(--volentra-muted);
}
.volentra-badges, .volentra-skills {
    align-items: center;
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    margin: 0.3rem 0;
}
.volentra-match, .volentra-status, .volentra-cause, .volentra-skill {
    border-radius: 999px;
    display: inline-flex;
    font-size: 0.78rem;
    font-weight: 650;
    line-height: 1.4;
    padding: 0.28rem 0.68rem;
}
.volentra-match {
    background: var(--volentra-match-background);
    color: var(--volentra-match-text);
}
.volentra-cause {
    background: var(--volentra-cause-background);
    color: var(--volentra-cause-text);
}
.volentra-skill {
    background: var(--volentra-skill-background);
    border: 1px solid var(--volentra-skill-border);
    color: var(--volentra-skill-text);
    font-weight: 550;
}
.volentra-status--pending {
    background: var(--volentra-pending-background);
    color: var(--volentra-pending-text);
}
.volentra-status--accepted {
    background: var(--volentra-accepted-background);
    color: var(--volentra-accepted-text);
}
.volentra-status--rejected {
    background: var(--volentra-rejected-background);
    color: var(--volentra-rejected-text);
}
.volentra-status--unknown {
    background: var(--volentra-unknown-background);
    color: var(--volentra-unknown-text);
}
.volentra-reason {
    background: var(--volentra-reason-background);
    border-left: 3px solid var(--volentra-reason-border);
    border-radius: 0.25rem 0.65rem 0.65rem 0.25rem;
    color: var(--volentra-reason-text);
    margin: 0.7rem 0;
    padding: 0.7rem 0.85rem;
}
</style>
""")

_THEME_PALETTE = {
    "hero_start": "light-dark(#0F5C5C, #123E3A)",
    "hero_end": "light-dark(#174747, #102B29)",
    "hero_eyebrow": "light-dark(#C4E4DF, #A8DCD4)",
    "hero_subtitle": "light-dark(#E5F2F0, #D7EAE6)",
    "muted": "light-dark(#4B6661, #B0C2BE)",
    "accent": "light-dark(#0F5C5C, #74D0C3)",
    "match_background": "light-dark(#DDF1EC, #1B403B)",
    "match_text": "light-dark(#0B514B, #B8E5DC)",
    "cause_background": "light-dark(#E9F0F6, #263A48)",
    "cause_text": "light-dark(#294E69, #C5DDEC)",
    "skill_background": "light-dark(#F0F5F3, #20332F)",
    "skill_border": "light-dark(#B9C9C4, #3A514B)",
    "skill_text": "light-dark(#34554F, #D1DFDB)",
    "pending_background": "light-dark(#FFF1CC, #493B1C)",
    "pending_text": "light-dark(#704D00, #F3D889)",
    "accepted_background": "light-dark(#DDF1E2, #1D3D2B)",
    "accepted_text": "light-dark(#1D5A30, #B0E4B9)",
    "rejected_background": "light-dark(#FCE4E2, #482927)",
    "rejected_text": "light-dark(#8A2E29, #F4B9B2)",
    "unknown_background": "light-dark(#EDF0F0, #2C3B38)",
    "unknown_text": "light-dark(#435250, #CBD8D5)",
    "reason_background": "light-dark(#EFF7F5, #1C302D)",
    "reason_border": "light-dark(#0F5C5C, #56B9AA)",
    "reason_text": "light-dark(#294642, #D7E7E3)",
}

_STATUS_CLASSES = {
    "pending": "pending",
    "accepted": "accepted",
    "rejected": "rejected",
}


def inject_theme() -> None:
    """Inject shared visual styles for Volentra-owned content."""
    st.markdown(_THEME_CSS.substitute(_THEME_PALETTE), unsafe_allow_html=True)


def render_hero(title: str, subtitle: str, eyebrow: str = "Volentra · Civic action") -> None:
    """Render the branded page hero."""
    st.markdown(
        (
            '<section class="volentra-hero" aria-label="Volentra introduction">'
            f'<div class="volentra-hero__eyebrow">{escape(eyebrow)}</div>'
            f"<h1>{escape(title)}</h1>"
            f"<p>{escape(subtitle)}</p>"
            "</section>"
        ),
        unsafe_allow_html=True,
    )


def render_sidebar_brand() -> None:
    """Render a compact Volentra wordmark in the Streamlit sidebar."""
    st.sidebar.markdown(
        (
            '<div class="volentra-brand" aria-label="Volentra civic platform">'
            "<strong>Volentra</strong>"
            "<small>People-powered local impact</small>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def render_kpi(label: str, value: Any) -> None:
    """Render a theme-aware KPI card that aligns with sibling metrics."""
    st.metric(label, value, border=True, height="stretch")


def match_badge_html(score: int | float) -> str:
    """Return a styled AI match score badge."""
    return (
        '<span class="volentra-match">'
        f"AI match · {escape(f'{score:g}')}%"
        "</span>"
    )


def status_badge_html(status: str) -> str:
    """Return a styled application status pill."""
    status_text = str(status)
    status_class = _STATUS_CLASSES.get(status_text.casefold(), "unknown")
    return (
        f'<span class="volentra-status volentra-status--{status_class}">'
        f"{escape(status_text)}"
        "</span>"
    )


def cause_badge_html(cause: str) -> str:
    """Return a styled cause tag."""
    return f'<span class="volentra-cause">{escape(str(cause))}</span>'


def skills_html(skills: list[str] | tuple[str, ...]) -> str:
    """Return accessible, escaped skill chips."""
    chips = "".join(
        f'<span class="volentra-skill">{escape(str(skill))}</span>'
        for skill in skills
        if str(skill).strip()
    )
    if not chips:
        return ""
    return f'<div class="volentra-skills" aria-label="Skills">{chips}</div>'


def explanation_callout_html(explanation: str) -> str:
    """Return the matching engine's explanation in a callout."""
    return (
        '<div class="volentra-reason">'
        f"<strong>Why this match</strong><br>{escape(explanation)}"
        "</div>"
    )


def render_feedback(
    kind: Literal["success", "error", "warning", "info"],
    message: str,
) -> None:
    """Render a consistent native Streamlit feedback message."""
    if kind == "success":
        st.success(message)
    elif kind == "error":
        st.error(message)
    elif kind == "warning":
        st.warning(message)
    elif kind == "info":
        st.info(message)
    else:
        raise ValueError(f"Unsupported feedback type: {kind}")
