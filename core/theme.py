"""Unified Light / Dark theme tokens and Streamlit CSS injection."""
import streamlit as st

THEMES = {
    "dark": {
        "name": "dark",
        "label": "Dark (SCADA Control Room)",
        "bg": "#0b1120",
        "bg_secondary": "#111827",
        "surface": "#162032",
        "surface_alt": "#1e293b",
        "border": "#2a3a52",
        "text": "#f1f5f9",
        "text_muted": "#94a3b8",
        "accent": "#38bdf8",
        "accent_2": "#34d399",
        "warning": "#fbbf24",
        "danger": "#f87171",
        "success": "#22c55e",
        "pipe": "#334155",
        "pipe_active": "#38bdf8",
        "tank_stroke": "#64748b",
        "water_cool": "#0284c7",
        "water_mid": "#0ea5e9",
        "water_warm": "#f59e0b",
        "water_hot": "#ef4444",
        "plotly_template": "plotly_dark",
        "plot_bg": "rgba(17, 24, 39, 0.75)",
        "grid": "#1e293b",
    },
    "light": {
        "name": "light",
        "label": "Light (Engineering Report)",
        "bg": "#f8fafc",
        "bg_secondary": "#f1f5f9",
        "surface": "#ffffff",
        "surface_alt": "#e2e8f0",
        "border": "#cbd5e1",
        "text": "#0f172a",
        "text_muted": "#475569",
        "accent": "#0284c7",
        "accent_2": "#059669",
        "warning": "#d97706",
        "danger": "#dc2626",
        "success": "#16a34a",
        "pipe": "#94a3b8",
        "pipe_active": "#0284c7",
        "tank_stroke": "#334155",
        "water_cool": "#38bdf8",
        "water_mid": "#0284c7",
        "water_warm": "#f59e0b",
        "water_hot": "#dc2626",
        "plotly_template": "plotly_white",
        "plot_bg": "rgba(255, 255, 255, 0.92)",
        "grid": "#e2e8f0",
    },
}


def get_theme_name() -> str:
    if "ui_theme" not in st.session_state:
        st.session_state["ui_theme"] = "dark"
    return st.session_state["ui_theme"]


def get_theme() -> dict:
    return THEMES[get_theme_name()]


def render_theme_toggle() -> dict:
    """Render a Light/Dark theme switch in the sidebar and apply CSS."""
    current = get_theme_name()
    with st.sidebar:
        choice = st.radio(
            "Interface Theme",
            options=["dark", "light"],
            index=0 if current == "dark" else 1,
            format_func=lambda k: "🌙 Dark (SCADA)" if k == "dark" else "☀️ Light (Report)",
            horizontal=True,
            key="theme_radio_selector",
        )
    if choice != current:
        st.session_state["ui_theme"] = choice
    theme = THEMES[st.session_state["ui_theme"]]
    apply_theme_css(theme)
    return theme


def apply_theme_css(t: dict) -> None:
    """Inject consistent Light/Dark styling across Streamlit containers and KPI cards."""
    st.markdown(
        f"""
        <style>
        .stApp, [data-testid="stAppViewContainer"] {{
            background-color: {t['bg']} !important;
            color: {t['text']} !important;
        }}
        [data-testid="stSidebar"] {{
            background-color: {t['bg_secondary']} !important;
            border-right: 1px solid {t['border']};
        }}
        [data-testid="stSidebar"] * {{
            color: {t['text']};
        }}
        [data-testid="stHeader"] {{
            background-color: transparent !important;
        }}
        h1, h2, h3, h4, p, span, label, .stMarkdown {{
            color: {t['text']};
        }}
        .scada-banner {{
            background: {t['surface']};
            border: 1px solid {t['border']};
            border-left: 4px solid {t['accent']};
            border-radius: 10px;
            padding: 12px 16px;
            margin-bottom: 12px;
        }}
        .scada-kpi {{
            background: {t['surface']};
            border: 1px solid {t['border']};
            border-radius: 10px;
            padding: 10px 14px;
            text-align: left;
        }}
        .scada-kpi .label {{
            font-size: 0.76rem;
            color: {t['text_muted']};
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }}
        .scada-kpi .val {{
            font-size: 1.35rem;
            font-weight: 700;
            color: {t['text']};
            font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
        }}
        .scada-badge {{
            display: inline-block;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            margin-right: 6px;
            margin-bottom: 4px;
            border: 1px solid {t['border']};
            background: {t['surface_alt']};
            color: {t['text']};
        }}
        .badge-ok {{ border-color: {t['success']}; color: {t['success']}; }}
        .badge-warn {{ border-color: {t['warning']}; color: {t['warning']}; }}
        .badge-err {{ border-color: {t['danger']}; color: {t['danger']}; }}
        </style>
        """,
        unsafe_allow_html=True,
    )
