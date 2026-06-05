from datetime import datetime
from pathlib import Path
from statistics import median

import pandas as pd
import streamlit as st
from fpdf import FPDF

from fraud_detection import detect_fraud, load_transactions, parse_timestamp

SAMPLE_CSV = Path(__file__).parent / "data" / "sample_transactions.csv"

PAGES = {
    "dashboard": "Tableau de bord",
    "alerts": "Alertes",
    "profile": "Profil client",
    "simulator": "Simulateur",
    "methodology": "Methodologie",
}


def inject_custom_css():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=Inter:wght@400;500;600&display=swap');

        html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

        .stApp {
            background: #060d12 !important;
            position: relative;
            overflow-x: hidden;
        }

        /* ── Ambient background ── */
        .ambient-wrap {
            position: fixed; inset: 0; pointer-events: none; z-index: 0; overflow: hidden;
        }
        .orb {
            position: absolute; border-radius: 50%; filter: blur(80px); opacity: 0.35;
            animation: orbFloat 12s ease-in-out infinite alternate;
        }
        .orb-1 { width: 420px; height: 420px; background: #00d4aa; top: -120px; right: -80px; }
        .orb-2 { width: 360px; height: 360px; background: #3d7ab8; bottom: 60px; left: -100px; animation-delay: -4s; }
        .orb-3 { width: 280px; height: 280px; background: #e74c3c; top: 40%; left: 45%; opacity: 0.12; animation-delay: -7s; }

        @keyframes orbFloat {
            0%   { transform: translate(0, 0) scale(1); }
            100% { transform: translate(30px, -20px) scale(1.08); }
        }

        .wave-layer {
            position: absolute; bottom: 0; left: 0; width: 200%; height: 140px;
        }
        .wave-layer svg { width: 100%; height: 100%; }
        .wave-path {
            fill: rgba(0, 212, 170, 0.04);
            animation: waveMove 18s linear infinite;
        }
        .wave-path-2 { fill: rgba(61, 122, 184, 0.05); animation: waveMove 24s linear infinite reverse; }

        @keyframes waveMove {
            0%   { transform: translateX(0); }
            100% { transform: translateX(-50%); }
        }

        [data-testid="stMain"], [data-testid="stSidebar"] { position: relative; z-index: 1; }

        /* ── Sidebar ── */
        [data-testid="stSidebar"] {
            background: rgba(6, 13, 18, 0.85) !important;
            backdrop-filter: blur(20px);
            border-right: 1px solid rgba(0, 212, 170, 0.12) !important;
        }
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] span,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] .stMarkdown { color: #c8d6df !important; }
        [data-testid="stSidebar"] .nav-title {
            font-family: 'Space Grotesk', sans-serif;
            font-size: 0.68rem; font-weight: 700; letter-spacing: 0.14em;
            text-transform: uppercase; color: #00d4aa !important;
            margin: 1rem 0 0.4rem 0;
        }
        [data-testid="stSidebar"] hr { border-color: rgba(255,255,255,0.06) !important; }

        /* ── Typography ── */
        [data-testid="stMain"] h1,h2,h3,h4 { color: #fff !important; font-family: 'Space Grotesk', sans-serif !important; }
        [data-testid="stMain"] .stMarkdown p,
        [data-testid="stMain"] .stMarkdown li { color: #b8c8d4 !important; }

        /* ── Hero ── */
        .hero-banner {
            position: relative; overflow: hidden;
            background: rgba(255,255,255,0.02);
            border: 1px solid rgba(255,255,255,0.07);
            border-radius: 20px; padding: 2rem 2.25rem; margin-bottom: 1.75rem;
            backdrop-filter: blur(12px);
        }
        .hero-banner::before {
            content: ''; position: absolute; top: 0; left: 0; right: 0; height: 2px;
            background: linear-gradient(90deg, transparent, #00d4aa, #3d7ab8, transparent);
        }
        .hero-banner h1 {
            font-family: 'Space Grotesk', sans-serif !important;
            font-size: 2rem !important; font-weight: 700 !important;
            letter-spacing: -0.03em; margin: 0 0 0.35rem 0 !important;
            background: linear-gradient(135deg, #fff 30%, #00d4aa);
            -webkit-background-clip: text; -webkit-text-fill-color: transparent;
        }
        .hero-banner p { color: #7a929e !important; font-size: 0.92rem !important; margin: 0 !important; }
        .hero-badge {
            display: inline-flex; align-items: center; gap: 6px;
            font-family: 'Space Grotesk', sans-serif;
            font-size: 0.7rem; font-weight: 600; letter-spacing: 0.08em;
            text-transform: uppercase; color: #00d4aa !important;
            border: 1px solid rgba(0,212,170,0.3); border-radius: 100px;
            padding: 4px 14px; margin-bottom: 1rem;
            background: rgba(0,212,170,0.06);
        }
        .hero-badge::before {
            content: ''; width: 6px; height: 6px; border-radius: 50%;
            background: #00d4aa; box-shadow: 0 0 8px #00d4aa;
            animation: pulseDot 2s ease-in-out infinite;
        }
        @keyframes pulseDot {
            0%, 100% { opacity: 1; transform: scale(1); }
            50%       { opacity: 0.5; transform: scale(0.8); }
        }

        /* ── KPI grid ── */
        .kpi-grid {
            display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px;
            margin-bottom: 1.5rem;
        }
        @media (max-width: 900px) { .kpi-grid { grid-template-columns: repeat(2, 1fr); } }
        .kpi-card {
            background: rgba(255,255,255,0.03);
            border: 1px solid rgba(255,255,255,0.07);
            border-radius: 16px; padding: 1.25rem 1.4rem;
            transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease;
            position: relative; overflow: hidden;
        }
        .kpi-card:hover {
            transform: translateY(-3px);
            border-color: rgba(0,212,170,0.25);
            box-shadow: 0 12px 40px rgba(0,0,0,0.3);
        }
        .kpi-card.danger { border-color: rgba(231,76,60,0.2); }
        .kpi-card.danger .kpi-value { color: #ff6b6b !important; }
        .kpi-card.danger:hover { border-color: rgba(231,76,60,0.4); box-shadow: 0 12px 40px rgba(231,76,60,0.1); }
        .kpi-label {
            display: block; font-size: 0.72rem; font-weight: 600;
            letter-spacing: 0.08em; text-transform: uppercase;
            color: #6a8494 !important; margin-bottom: 0.5rem;
        }
        .kpi-value {
            display: block; font-family: 'Space Grotesk', sans-serif;
            font-size: 1.85rem; font-weight: 700; color: #00d4aa !important;
            letter-spacing: -0.02em; line-height: 1;
        }

        /* ── Alert cards animated ── */
        .alert-card {
            background: rgba(255,255,255,0.025);
            border: 1px solid rgba(255,255,255,0.08);
            border-radius: 16px; padding: 1.25rem 1.5rem;
            margin-bottom: 12px; position: relative; overflow: hidden;
            animation: slideUp 0.5s ease both;
            transition: transform 0.2s ease, box-shadow 0.2s ease;
        }
        .alert-card:hover { transform: translateX(4px); }
        .alert-card.critical {
            border-color: rgba(255,71,87,0.35);
            animation: slideUp 0.5s ease both, glowPulse 3s ease-in-out infinite;
        }
        .alert-card.elevated { border-color: rgba(255,165,2,0.3); }

        @keyframes slideUp {
            from { opacity: 0; transform: translateY(16px); }
            to   { opacity: 1; transform: translateY(0); }
        }
        @keyframes glowPulse {
            0%, 100% { box-shadow: 0 0 0 0 rgba(255,71,87,0); }
            50%       { box-shadow: 0 0 24px 2px rgba(255,71,87,0.12); }
        }

        .alert-card::before {
            content: ''; position: absolute; left: 0; top: 0; bottom: 0; width: 3px;
            background: linear-gradient(180deg, #ff4757, #ffa502);
            border-radius: 3px 0 0 3px;
        }
        .alert-card.elevated::before { background: linear-gradient(180deg, #ffa502, #ffd32a); }

        .alert-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.6rem; }
        .alert-id {
            font-family: 'Space Grotesk', sans-serif; font-size: 1rem;
            font-weight: 700; color: #ffffff !important; margin: 0;
        }
        .alert-meta { color: #7a929e !important; font-size: 0.85rem; margin: 0 0 0.5rem 0; }
        .alert-reason { color: #ffb8b8 !important; font-size: 0.88rem; margin: 0; line-height: 1.5; }

        .score-badge {
            padding: 5px 14px; border-radius: 100px;
            font-family: 'Space Grotesk', sans-serif;
            font-weight: 700; font-size: 0.78rem; white-space: nowrap;
            animation: badgePop 0.6s cubic-bezier(0.34,1.56,0.64,1) both;
        }
        @keyframes badgePop {
            from { transform: scale(0.7); opacity: 0; }
            to   { transform: scale(1); opacity: 1; }
        }
        .score-high { background: rgba(255,71,87,0.15); color: #ff4757 !important; border: 1px solid rgba(255,71,87,0.4); }
        .score-med  { background: rgba(255,165,2,0.15);  color: #ffa502 !important; border: 1px solid rgba(255,165,2,0.4); }
        .score-low  { background: rgba(46,213,115,0.12); color: #2ed573 !important; border: 1px solid rgba(46,213,115,0.3); }

        /* ── Section headers ── */
        .section-header {
            font-family: 'Space Grotesk', sans-serif;
            font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em;
            text-transform: uppercase; color: #00d4aa !important;
            margin: 1.75rem 0 0.85rem 0;
        }

        /* ── Reason box ── */
        .reason-box {
            background: rgba(255,71,87,0.06); border: 1px solid rgba(255,118,117,0.2);
            border-left: 3px solid #ff7675; border-radius: 12px;
            padding: 1rem 1.25rem; margin: 0.75rem 0;
        }
        .reason-box .reason-label {
            color: #ff7675 !important; font-weight: 700; font-size: 0.72rem;
            text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 0.35rem;
        }
        .reason-box .reason-text { color: #e8e8e8 !important; font-size: 0.92rem; line-height: 1.55; margin: 0; }
        .reason-box.ok { background: rgba(46,213,115,0.06); border-color: rgba(46,213,115,0.2); border-left-color: #2ed573; }
        .reason-box.ok .reason-label { color: #2ed573 !important; }
        .reason-box.ok .reason-text { color: #c8f7dc !important; }

        /* ── Buttons ── */
        .stButton > button { border-radius: 10px !important; font-weight: 600 !important; transition: all 0.2s !important; }
        .stButton > button[kind="primary"],
        .stButton > button[data-testid="baseButton-primary"] {
            background: linear-gradient(135deg, #00d4aa, #00b894) !important;
            color: #041018 !important; border: none !important;
        }
        .stButton > button[kind="primary"]:hover { box-shadow: 0 6px 24px rgba(0,212,170,0.3) !important; transform: translateY(-1px); }
        .stButton > button[kind="secondary"],
        .stButton > button[data-testid="baseButton-secondary"] {
            background: transparent !important; color: #8fa8b8 !important;
            border: 1px solid rgba(255,255,255,0.1) !important;
        }
        .stButton > button[kind="secondary"]:hover {
            background: rgba(0,212,170,0.08) !important; color: #00d4aa !important;
            border-color: rgba(0,212,170,0.3) !important;
        }

        [data-testid="stDownloadButton"] button,
        [data-testid="stDownloadButton"] button p,
        [data-testid="stDownloadButton"] button span {
            background: rgba(61,122,184,0.15) !important; color: #7ec8e3 !important;
            border: 1px solid rgba(61,122,184,0.3) !important; border-radius: 10px !important;
        }

        /* ── Metrics fallback ── */
        [data-testid="stMetric"] {
            background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.07);
            border-radius: 14px; padding: 1rem;
        }
        [data-testid="stMetricValue"] { font-family: 'Space Grotesk', sans-serif !important; color: #00d4aa !important; font-weight: 700 !important; }
        [data-testid="stMetricLabel"] { color: #6a8494 !important; font-size: 0.78rem !important; }

        /* ── Form inputs ── */
        [data-testid="stForm"] {
            background: rgba(255,255,255,0.02); border: 1px solid rgba(255,255,255,0.07);
            border-radius: 16px; padding: 1.5rem;
        }
        [data-testid="stTextInput"] label p, [data-testid="stNumberInput"] label p,
        [data-testid="stSelectbox"] label p { color: #8fa8b8 !important; font-size: 0.8rem !important; font-weight: 600 !important; }
        [data-testid="stTextInput"] input, [data-testid="stNumberInput"] input {
            background: #0d1820 !important; color: #ffffff !important;
            -webkit-text-fill-color: #ffffff !important;
            border: 1px solid rgba(255,255,255,0.1) !important; border-radius: 10px !important;
        }
        [data-testid="stTextInput"] input:focus, [data-testid="stNumberInput"] input:focus {
            border-color: rgba(0,212,170,0.5) !important; box-shadow: 0 0 0 3px rgba(0,212,170,0.08) !important;
        }
        [data-testid="stSelectbox"] [data-baseweb="select"] > div {
            background: #0d1820 !important; border-color: rgba(255,255,255,0.1) !important; color: #fff !important;
        }
        [data-testid="stFormSubmitButton"] button,
        [data-testid="stFormSubmitButton"] button p { background: linear-gradient(135deg, #00d4aa, #00b894) !important; color: #041018 !important; font-weight: 700 !important; border: none !important; border-radius: 10px !important; }

        /* ── Alerts streamlit ── */
        [data-testid="stAlert"][kind="success"] { background: rgba(0,212,170,0.08) !important; border: 1px solid rgba(0,212,170,0.2) !important; }
        [data-testid="stAlert"][kind="success"] p { color: #a8f5e0 !important; }
        [data-testid="stAlert"][kind="warning"] { background: rgba(255,165,2,0.08) !important; border: 1px solid rgba(255,165,2,0.2) !important; }
        [data-testid="stAlert"][kind="warning"] p { color: #ffeaa7 !important; }

        /* ── Tables markdown ── */
        .stMarkdown table { width: 100%; border-collapse: collapse; }
        .stMarkdown table th { background: rgba(0,212,170,0.08) !important; color: #00d4aa !important; padding: 0.6rem 1rem; border: 1px solid rgba(0,212,170,0.15) !important; font-size: 0.82rem; }
        .stMarkdown table td { background: rgba(255,255,255,0.02) !important; color: #b8c8d4 !important; padding: 0.55rem 1rem; border: 1px solid rgba(255,255,255,0.06) !important; font-size: 0.82rem; }
        .stMarkdown code { background: rgba(0,212,170,0.1) !important; color: #00d4aa !important; border-radius: 4px; padding: 2px 6px; }

        /* ── Expanders ── */
        [data-testid="stExpander"] { border: 1px solid rgba(255,255,255,0.07) !important; border-radius: 12px !important; background: rgba(255,255,255,0.02) !important; }
        [data-testid="stExpander"] summary p { color: #8fa8b8 !important; font-size: 0.85rem !important; }
        [data-testid="stExpanderDetails"] p { color: #b8c8d4 !important; }

        hr { border-color: rgba(255,255,255,0.06) !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_ambient_background():
    st.markdown(
        """
        <div class="ambient-wrap">
            <div class="orb orb-1"></div>
            <div class="orb orb-2"></div>
            <div class="orb orb-3"></div>
            <div class="wave-layer">
                <svg viewBox="0 0 1440 120" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
                    <path class="wave-path" d="M0,60 C240,120 480,0 720,60 C960,120 1200,0 1440,60 L1440,120 L0,120 Z"/>
                    <path class="wave-path-2" d="M0,80 C360,20 720,100 1080,50 C1260,30 1380,70 1440,60 L1440,120 L0,120 Z"/>
                </svg>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_grid(total: int, alerts: int, volume: float, risk: float) -> None:
    st.markdown(
        f"""
        <div class="kpi-grid">
            <div class="kpi-card">
                <span class="kpi-label">Transactions</span>
                <span class="kpi-value">{total}</span>
            </div>
            <div class="kpi-card{' danger' if alerts else ''}">
                <span class="kpi-label">Alertes fraude</span>
                <span class="kpi-value">{alerts}</span>
            </div>
            <div class="kpi-card">
                <span class="kpi-label">Volume analyse</span>
                <span class="kpi-value">{volume:,.0f}</span>
            </div>
            <div class="kpi-card{' danger' if risk else ''}">
                <span class="kpi-label">Montant a risque</span>
                <span class="kpi-value">{risk:,.0f}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_alert_card(tid, score, badge, row, delay_ms: int = 0) -> str:
    card_class = "critical" if score >= 0.8 else ("elevated" if score >= 0.6 else "")
    return f"""
    <div class="alert-card {card_class}" style="animation-delay:{delay_ms}ms">
        <div class="alert-header">
            <p class="alert-id">{tid}</p>
            <span class="score-badge {badge}">{score:.2f} · {risk_label(score)}</span>
        </div>
        <p class="alert-meta">
            {row.get('user_id')} &nbsp;·&nbsp;
            {row.get('amount')} {row.get('currency')} &nbsp;·&nbsp;
            {row.get('merchant')} &nbsp;·&nbsp; {row.get('country') or 'N/A'}
        </p>
        <p class="alert-reason">{row.get('reason')}</p>
    </div>
    """


def render_reason_box(reason: str, is_suspicious: bool = True) -> None:
    css_class = "" if is_suspicious else " ok"
    label = "Justification de l'alerte" if is_suspicious else "Analyse"
    st.markdown(
        f"""
        <div class="reason-box{css_class}">
            <div class="reason-label">{label}</div>
            <p class="reason-text">{reason}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_hero():
    st.markdown(
        """
        <div class="hero-banner">
            <div class="hero-badge">INTELO2026 · Hackathon IT</div>
            <h1>Detection de Fraude Financiere</h1>
            <p>Moteur IA · Historique client · Geographie · Devise · Velocite</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_nav() -> str:
    st.markdown('<p class="nav-title">Navigation</p>', unsafe_allow_html=True)
    current = st.session_state.get("page", "dashboard")

    for key, label in PAGES.items():
        btn_type = "primary" if key == current else "secondary"
        if st.button(label, key=f"nav_{key}", use_container_width=True, type=btn_type):
            st.session_state["page"] = key
            st.rerun()

    return st.session_state.get("page", "dashboard")


def merge_data(transactions: list[dict], results: list[dict]) -> pd.DataFrame:
    df_tx = pd.DataFrame(transactions)
    df_res = pd.DataFrame(results)
    if df_tx.empty:
        return pd.DataFrame()
    merged = df_tx.merge(df_res, on="transaction_id", how="left")
    merged["_ts"] = merged["timestamp"].apply(parse_timestamp)
    return merged.sort_values("_ts", na_position="first")


def score_badge_class(score: float) -> str:
    if score >= 0.8:
        return "score-high"
    if score >= 0.6:
        return "score-med"
    return "score-low"


def risk_label(score: float) -> str:
    if score >= 0.8:
        return "Critique"
    if score >= 0.6:
        return "Eleve"
    if score >= 0.4:
        return "Moyen"
    if score >= 0.2:
        return "Faible"
    return "Tres faible"


def client_stats(transactions: list[dict], user_id: str) -> dict:
    user_txs = [t for t in transactions if t.get("user_id") == user_id]
    amounts = [
        t["amount"]
        for t in user_txs
        if t.get("amount") is not None and t["amount"] > 0
    ]
    countries = [t.get("country") for t in user_txs if t.get("country")]
    return {
        "count": len(user_txs),
        "avg_amount": sum(amounts) / len(amounts) if amounts else 0,
        "median_amount": median(amounts) if amounts else 0,
        "countries": sorted(set(countries)),
        "currencies": sorted({t.get("currency") for t in user_txs if t.get("currency")}),
    }


def build_context_explanation(tx: dict, transactions: list[dict], result: dict) -> list[str]:
    lines = []
    user_id = tx.get("user_id", "Inconnu")
    stats = client_stats(transactions, user_id)
    amount = tx.get("amount")

    lines.append(
        f"Client **{user_id}** — {stats['count']} transaction(s), "
        f"mediane habituelle : **{stats['median_amount']:.2f}** "
        f"({', '.join(stats['currencies']) or 'N/A'})."
    )

    if amount is not None and stats["median_amount"] > 0 and amount > 0:
        ratio = amount / stats["median_amount"]
        lines.append(
            f"Montant actuel **{amount} {tx.get('currency', '')}** "
            f"(x{ratio:.1f} la mediane du client)."
        )

    if tx.get("country"):
        lines.append(
            f"Pays : **{tx['country']}** — historique : "
            f"{', '.join(stats['countries']) or 'aucun'}."
        )

    if tx.get("card_present") is False:
        lines.append("Paiement **sans carte physique** (e-commerce / a distance).")

    ts = parse_timestamp(tx.get("timestamp"))
    if ts and 2 <= ts.hour < 5:
        lines.append(f"Heure atypique : **{ts.strftime('%H:%M')}** (creneau 02h-05h).")

    lines.append(
        f"**Verdict :** score {result.get('fraud_score', 0):.2f} — "
        f"{result.get('reason', '')}"
    )
    return lines


def export_csv_bytes(merged: pd.DataFrame) -> bytes:
    cols = [
        c
        for c in [
            "transaction_id", "user_id", "timestamp", "amount", "currency",
            "merchant", "country", "card_present", "fraud_score",
            "is_suspicious", "reason",
        ]
        if c in merged.columns
    ]
    return merged[cols].to_csv(index=False).encode("utf-8-sig")


def export_alerts_csv_bytes(merged: pd.DataFrame) -> bytes:
    alerts = merged[merged["is_suspicious"] == True]  # noqa: E712
    return export_csv_bytes(alerts)


def _pdf_safe(text) -> str:
    if text is None:
        return ""
    text = str(text)
    for src, dst in {
        "é": "e", "è": "e", "ê": "e", "à": "a", "ù": "u", "û": "u",
        "ô": "o", "î": "i", "ï": "i", "ç": "c", "É": "E", "€": " EUR",
        "—": "-", "×": "x", "·": "-",
    }.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", errors="replace").decode("latin-1")


class FraudReportPDF(FPDF):
    """PDF professionnel avec en-tete, pied de page et tableaux."""

    ACCENT = (0, 168, 136)
    DARK = (11, 20, 28)
    HEADER_BG = (15, 36, 52)
    ROW_ALT = (245, 248, 250)
    ROW_WARN = (255, 243, 243)
    TEXT_MUTED = (130, 150, 160)

    def __init__(self, report_date: str, total: int, alerts: int):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.report_date = report_date
        self.total = total
        self.alerts = alerts
        self.set_auto_page_break(auto=True, margin=22)
        self.set_margins(12, 38, 12)
        self.alias_nb_pages()

    def header(self):
        self.set_fill_color(*self.DARK)
        self.rect(0, 0, 210, 34, "F")
        self.set_fill_color(*self.ACCENT)
        self.rect(0, 34, 210, 1.2, "F")

        self.set_xy(12, 8)
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(*self.ACCENT)
        self.cell(0, 5, _pdf_safe("INTELO2026  |  Hackathon IT  |  Detection de Fraude"))

        self.set_xy(12, 14)
        self.set_font("Helvetica", "B", 16)
        self.set_text_color(255, 255, 255)
        self.cell(0, 8, _pdf_safe("Rapport d'Analyse des Transactions"))

        self.set_xy(12, 23)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(180, 200, 210)
        self.cell(
            0, 5,
            _pdf_safe(
                f"Genere le {self.report_date}  ·  "
                f"{self.total} transactions  ·  {self.alerts} alerte(s)"
            ),
        )
        self.set_y(40)

    def footer(self):
        self.set_y(-16)
        self.set_draw_color(*self.ACCENT)
        self.set_line_width(0.4)
        self.line(12, self.get_y(), 198, self.get_y())
        self.set_y(-13)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(*self.TEXT_MUTED)
        self.cell(93, 6, _pdf_safe("Lome Business School  -  Document confidentiel"), align="L")
        self.cell(93, 6, _pdf_safe(f"Page {self.page_no()}/{{nb}}"), align="R")

    def section_title(self, title: str):
        self.ln(3)
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(*self.HEADER_BG)
        self.cell(0, 7, _pdf_safe(title), new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*self.ACCENT)
        self.set_line_width(0.6)
        self.line(12, self.get_y(), 80, self.get_y())
        self.ln(4)

    def summary_cards(self, total: int, alerts: int, volume: float, risk: float):
        cards = [
            ("Transactions", str(total), self.HEADER_BG),
            ("Alertes", str(alerts), (192, 57, 43) if alerts else self.ACCENT),
            ("Volume (EUR)", f"{volume:,.2f}", self.HEADER_BG),
            ("Montant a risque", f"{risk:,.2f}", (192, 57, 43) if risk else self.ACCENT),
        ]
        card_w = (self.epw - 9) / 4
        y = self.get_y()
        for i, (label, value, color) in enumerate(cards):
            x = 12 + i * (card_w + 3)
            self.set_fill_color(*color)
            self.rect(x, y, card_w, 18, "F")
            self.set_xy(x + 3, y + 3)
            self.set_font("Helvetica", "", 7)
            self.set_text_color(200, 220, 230)
            self.cell(card_w - 6, 4, _pdf_safe(label))
            self.set_xy(x + 3, y + 9)
            self.set_font("Helvetica", "B", 11)
            self.set_text_color(255, 255, 255)
            self.cell(card_w - 6, 7, _pdf_safe(value))
        self.set_y(y + 22)

    def _table_header(self, headers: list[str], widths: list[float]):
        self.set_font("Helvetica", "B", 8)
        self.set_fill_color(*self.HEADER_BG)
        self.set_text_color(255, 255, 255)
        self.set_draw_color(200, 210, 220)
        for h, w in zip(headers, widths):
            self.cell(w, 8, _pdf_safe(h), border=1, fill=True, align="C")
        self.ln()

    def _table_row(self, cells: list[str], widths: list[float], highlight: bool = False):
        fill = self.ROW_WARN if highlight else self.ROW_ALT
        self.set_fill_color(*fill)
        self.set_text_color(30, 40, 50)
        self.set_font("Helvetica", "", 7.5)
        self.set_draw_color(210, 218, 226)

        x_start = self.get_x()
        y_start = self.get_y()
        line_h = 5
        wrapped = []
        max_lines = 1
        for text, w in zip(cells, widths):
            lines = self.multi_cell(w, line_h, _pdf_safe(text), border=0, split_only=True)
            wrapped.append(lines)
            max_lines = max(max_lines, len(lines))

        row_h = max(max_lines * line_h, 7)
        if y_start + row_h > 280:
            self.add_page()
            y_start = self.get_y()

        x = x_start
        for col_lines, w in zip(wrapped, widths):
            self.set_xy(x, y_start)
            self.rect(x, y_start, w, row_h, "D")
            self.set_xy(x + 1, y_start + 1)
            for line in col_lines:
                self.cell(w - 2, line_h, line)
                self.set_xy(x + 1, self.get_y())
            x += w
        self.set_xy(x_start, y_start + row_h)


def export_pdf_bytes(transactions: list[dict], results: list[dict]) -> bytes:
    merged = merge_data(transactions, results)
    suspicious = merged[merged["is_suspicious"] == True]  # noqa: E712

    valid = merged["amount"].dropna()
    volume = valid.sum() if not valid.empty else 0
    risk = suspicious["amount"].dropna().sum() if not suspicious.empty else 0

    report_date = datetime.now().strftime("%d/%m/%Y a %H:%M")
    pdf = FraudReportPDF(report_date, len(merged), len(suspicious))
    pdf.add_page()

    pdf.section_title("Synthese")
    pdf.summary_cards(len(merged), len(suspicious), volume, risk)

    # ── Tableau complet ──
    pdf.section_title("Toutes les transactions")
    headers = ["ID", "Client", "Montant", "Pays", "Score", "Alerte", "Motif"]
    widths = [20, 14, 24, 13, 14, 14, 91]

    pdf._table_header(headers, widths)
    for i, (_, row) in enumerate(merged.iterrows()):
        is_alert = bool(row.get("is_suspicious"))
        amount = row.get("amount")
        currency = row.get("currency") or ""
        amount_str = f"{amount:,.2f} {currency}" if amount is not None else "N/A"
        pdf._table_row(
            [
                str(row.get("transaction_id") or ""),
                str(row.get("user_id") or ""),
                amount_str,
                str(row.get("country") or "-"),
                f"{row.get('fraud_score', 0):.2f}",
                "OUI" if is_alert else "Non",
                str(row.get("reason") or ""),
            ],
            widths,
            highlight=is_alert,
        )

    # ── Tableau alertes seules ──
    if not suspicious.empty:
        pdf.add_page()
        pdf.section_title("Detail des alertes")
        alert_headers = ["ID", "Client", "Montant", "Pays", "Score", "Justification"]
        alert_widths = [20, 14, 26, 14, 14, 102]
        pdf._table_header(alert_headers, alert_widths)
        for _, row in suspicious.iterrows():
            amount = row.get("amount")
            currency = row.get("currency") or ""
            amount_str = f"{amount:,.2f} {currency}" if amount is not None else "N/A"
            pdf._table_row(
                [
                    str(row.get("transaction_id") or ""),
                    str(row.get("user_id") or ""),
                    amount_str,
                    str(row.get("country") or "-"),
                    f"{row.get('fraud_score', 0):.2f}",
                    str(row.get("reason") or ""),
                ],
                alert_widths,
                highlight=True,
            )

    return bytes(pdf.output())


def render_sidebar_exports(transactions: list[dict], results: list[dict]) -> None:
    merged = merge_data(transactions, results)
    st.markdown('<p class="nav-title">Exports</p>', unsafe_allow_html=True)

    st.download_button(
        "CSV complet",
        data=export_csv_bytes(merged),
        file_name="rapport_transactions.csv",
        mime="text/csv",
        use_container_width=True,
    )
    st.download_button(
        "CSV alertes",
        data=export_alerts_csv_bytes(merged),
        file_name="alertes_fraude.csv",
        mime="text/csv",
        use_container_width=True,
    )
    st.download_button(
        "PDF rapport",
        data=export_pdf_bytes(transactions, results),
        file_name="rapport_fraude.pdf",
        mime="application/pdf",
        use_container_width=True,
    )


def render_dashboard(transactions: list[dict], results: list[dict]) -> None:
    merged = merge_data(transactions, results)
    suspicious = merged[merged["is_suspicious"] == True]  # noqa: E712

    valid_amounts = merged["amount"].dropna()
    total_amount = valid_amounts.sum() if not valid_amounts.empty else 0
    sus_amount = suspicious["amount"].dropna().sum() if not suspicious.empty else 0

    render_kpi_grid(len(merged), len(suspicious), total_amount, sus_amount)

    st.divider()

    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown('<p class="section-header">Repartition des niveaux de risque</p>',
                    unsafe_allow_html=True)
        if not merged.empty:
            chart_df = merged.copy()
            chart_df["Niveau"] = chart_df["fraud_score"].apply(risk_label)
            st.bar_chart(chart_df["Niveau"].value_counts(), color="#00d4aa")
    with col_b:
        st.markdown('<p class="section-header">Scores max par client</p>',
                    unsafe_allow_html=True)
        if not merged.empty:
            by_user = (
                merged.groupby("user_id")["fraud_score"]
                .max()
                .sort_values(ascending=False)
            )
            st.bar_chart(by_user, color="#3d7ab8")

    st.markdown('<p class="section-header">Apercu complet</p>', unsafe_allow_html=True)
    display_cols = [
        c for c in [
            "transaction_id", "user_id", "amount", "currency", "country",
            "fraud_score", "is_suspicious", "reason",
        ]
        if c in merged.columns
    ]
    st.dataframe(
        merged[display_cols],
        use_container_width=True,
        hide_index=True,
    )


def render_alerts_page(transactions: list[dict], results: list[dict]) -> None:
    merged = merge_data(transactions, results)
    tx_by_id = {t["transaction_id"]: t for t in transactions}
    res_by_id = {r["transaction_id"]: r for r in results}

    st.markdown('<p class="section-header">Filtres</p>', unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    users = ["Tous"] + sorted(merged["user_id"].dropna().unique().tolist())
    countries = ["Tous"] + sorted(merged["country"].dropna().unique().tolist())
    risk_levels = ["Tous", "Critique", "Eleve", "Moyen", "Faible", "Tres faible"]

    with c1:
        f_user = st.selectbox("Client", users, label_visibility="visible")
    with c2:
        f_country = st.selectbox("Pays", countries)
    with c3:
        f_risk = st.selectbox("Niveau de risque", risk_levels)
    with c4:
        f_search = st.text_input("Rechercher un ID", placeholder="Ex : T-004")

    filtered = merged.copy()
    if f_user != "Tous":
        filtered = filtered[filtered["user_id"] == f_user]
    if f_country != "Tous":
        filtered = filtered[filtered["country"] == f_country]
    if f_risk != "Tous":
        filtered = filtered[filtered["fraud_score"].apply(risk_label) == f_risk]
    if f_search.strip():
        filtered = filtered[
            filtered["transaction_id"].str.contains(f_search.strip(), case=False, na=False)
        ]

    alerts = filtered[filtered["is_suspicious"] == True].sort_values(  # noqa: E712
        "fraud_score", ascending=False
    )

    st.markdown(
        f'<p class="section-header">{len(alerts)} alerte(s) affichee(s)</p>',
        unsafe_allow_html=True,
    )

    if alerts.empty:
        st.success("Aucune alerte pour ces filtres.")
        return

    for i, (_, row) in enumerate(alerts.iterrows()):
        tid = row["transaction_id"]
        score = row["fraud_score"]
        badge = score_badge_class(score)
        tx = tx_by_id.get(tid, {})
        result = res_by_id.get(tid, {})

        st.markdown(
            render_alert_card(tid, score, badge, row, delay_ms=i * 80),
            unsafe_allow_html=True,
        )

        with st.expander(f"Analyse detaillee — {tid}"):
            for line in build_context_explanation(tx, transactions, result):
                st.markdown(line)


def render_profile_page(transactions: list[dict], results: list[dict]) -> None:
    users = sorted({t.get("user_id") for t in transactions if t.get("user_id")})
    if not users:
        st.info("Aucun client disponible.")
        return

    selected = st.selectbox("Selectionner un client", users, help="Historique et alertes du client")
    stats = client_stats(transactions, selected)
    merged = merge_data(transactions, results)
    user_df = merged[merged["user_id"] == selected].copy()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Transactions", stats["count"])
    c2.metric("Mediane montants", f"{stats['median_amount']:.2f}")
    c3.metric("Pays visites", len(stats["countries"]))
    c4.metric("Alertes", int(user_df["is_suspicious"].sum()) if not user_df.empty else 0)

    st.markdown('<p class="section-header">Timeline du client</p>', unsafe_allow_html=True)
    display_cols = [
        c for c in [
            "transaction_id", "timestamp", "amount", "currency", "merchant",
            "country", "fraud_score", "is_suspicious", "reason",
        ]
        if c in user_df.columns
    ]
    st.dataframe(user_df[display_cols], use_container_width=True, hide_index=True)

    if not user_df.empty and user_df["amount"].notna().any():
        st.markdown('<p class="section-header">Evolution des montants</p>', unsafe_allow_html=True)
        chart_df = user_df[["timestamp", "amount"]].dropna().copy()
        if not chart_df.empty:
            st.line_chart(chart_df.set_index("timestamp")["amount"], color="#00d4aa")


def render_simulator_page() -> None:
    st.markdown(
        "Saisissez une transaction fictive pour voir comment le moteur "
        "l'analyserait au regard de l'historique deja charge."
    )
    if "transactions" not in st.session_state:
        st.warning("Chargez d'abord un lot de transactions.")
        return

    base_txs = st.session_state["transactions"]

    with st.form("simulator_form"):
        st.markdown("##### Donnees de la transaction")
        c1, c2 = st.columns(2)
        tid = c1.text_input("Identifiant", value="SIM-001", help="Ex : SIM-001")
        user_id = c2.text_input("Client (user_id)", value="U1", help="Ex : U1")

        c3, c4 = st.columns(2)
        amount = c3.number_input("Montant", value=500.0, min_value=0.0, step=1.0)
        currency = c4.text_input("Devise", value="EUR", help="Ex : EUR, USD, JPY")

        c5, c6 = st.columns(2)
        country = c5.text_input("Pays (code ISO)", value="FR", help="Ex : FR, JP, US")
        merchant = c6.text_input("Commercant", value="Boutique en ligne")

        c7, c8 = st.columns(2)
        timestamp = c7.text_input(
            "Date et heure (ISO 8601)",
            value="2025-06-01T12:00:00Z",
            help="Ex : 2025-06-01T12:00:00Z",
        )
        card_present = c8.selectbox(
            "Carte presente",
            options=["true", "false"],
            format_func=lambda x: "Oui — paiement en magasin" if x == "true" else "Non — paiement a distance",
        )

        submitted = st.form_submit_button(
            "Analyser la transaction simulee",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        simulated = {
            "transaction_id": tid,
            "timestamp": timestamp,
            "user_id": user_id,
            "amount": float(amount),
            "currency": currency,
            "merchant": merchant,
            "country": country or None,
            "card_present": card_present == "true",
        }
        combined = base_txs + [simulated]
        result = detect_fraud(combined)[-1]

        st.markdown('<p class="section-header">Resultat de la simulation</p>', unsafe_allow_html=True)
        badge = score_badge_class(result["fraud_score"])
        verdict = "SUSPECT" if result["is_suspicious"] else "NORMAL"
        st.markdown(
            f'<span class="score-badge {badge}">Score {result["fraud_score"]:.2f}</span> '
            f"&nbsp;&nbsp;**{verdict}**",
            unsafe_allow_html=True,
        )
        render_reason_box(result["reason"], result["is_suspicious"])
        for line in build_context_explanation(simulated, base_txs, result):
            st.markdown(line)


def render_methodology_page() -> None:
    st.markdown(
        """
        ### Approche de detection

        Le moteur analyse **chaque transaction a la lumiere de l'historique du client**.
        Les regles se combinent ; le score final retient le signal le plus fort.

        | Regle | Seuil | Score typique |
        |-------|-------|---------------|
        | Montant manquant / invalide | — | 1.0 |
        | Montant nul ou negatif | — | 0.9 |
        | Champs obligatoires manquants | country, user_id… | 0.85 |
        | Incoherence geographique | Changement de pays en < 24 h | 0.88 |
        | Montant tres eleve vs historique | > x10 la mediane (≥ 3 tx) | 0.9 |
        | Montant anormal | > x5 la mediane | 0.6 |
        | Frequence suspecte | 3 tx en 15 min | 0.7 |
        | Changement de devise soudain | Devise differente en < 24 h | 0.65 |
        | Doublon transaction_id | ID deja vu pour le client | 0.75 |
        | Horodatage manquant | Analyse temporelle limitee | 0.4 |

        **Seuil d'alerte :** `is_suspicious = True` si score ≥ **0.6**

        ### Eviter les faux positifs

        - **Voyage legitime** : hotel FR puis USA 3 jours plus tard → non signale (≥ 24 h).
        - **Nouveau profil** : alerte montant apres **3 transactions** d'historique minimum.
        - **Mediane** plutot que moyenne pour resister aux montants extremes.

        ### Flux de decision

        ```
        Transaction entree
            → Anomalies evidentes (montant, champs)
            → Comparaison historique client (montant, geo, devise, velocite)
            → Score final + justification lisible
        ```
        """
    )


def render_page(page: str, transactions: list[dict], results: list[dict]) -> None:
    page_title = PAGES.get(page, "Tableau de bord")
    st.markdown(
        f'<p class="section-header" style="margin-top:0">{page_title}</p>',
        unsafe_allow_html=True,
    )

    if page == "dashboard":
        render_dashboard(transactions, results)
    elif page == "alerts":
        render_alerts_page(transactions, results)
    elif page == "profile":
        render_profile_page(transactions, results)
    elif page == "simulator":
        render_simulator_page()
    elif page == "methodology":
        render_methodology_page()


def main() -> None:
    st.set_page_config(
        page_title="Detection de Fraude - INTELO2026",
        page_icon="🛡️",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    inject_custom_css()
    render_ambient_background()

    if "page" not in st.session_state:
        st.session_state["page"] = "dashboard"

    with st.sidebar:
        st.markdown("### 🛡️ Fraude IA")
        st.caption("INTELO2026 Hackathon")

        st.markdown('<p class="nav-title">Donnees</p>', unsafe_allow_html=True)
        use_sample = st.toggle("Lot de demonstration", value=True)
        transactions: list[dict] = []

        if use_sample:
            transactions = load_transactions(str(SAMPLE_CSV))
            st.success(f"✓ {len(transactions)} transactions chargees")
        else:
            uploaded = st.file_uploader("Importer un CSV", type=["csv"])
            if uploaded:
                tmp = Path(".streamlit_upload.csv")
                tmp.write_bytes(uploaded.getvalue())
                transactions = load_transactions(str(tmp))
                tmp.unlink(missing_ok=True)
                st.success(f"✓ {len(transactions)} transactions importees")

        if transactions:
            st.session_state["transactions"] = transactions

            if st.button("Lancer l'analyse IA", type="primary", use_container_width=True):
                with st.spinner("Analyse en cours..."):
                    try:
                        st.session_state["results"] = detect_fraud(transactions)
                        st.success("Analyse terminee !")
                    except Exception as exc:
                        st.error(f"Erreur : {exc}")

        st.divider()
        render_sidebar_nav()

        if "results" in st.session_state and transactions:
            st.divider()
            render_sidebar_exports(transactions, st.session_state["results"])

    if not transactions:
        render_hero()
        st.info("Chargez des transactions depuis la barre laterale pour commencer.")
        return

    render_hero()

    if "results" not in st.session_state:
        st.warning("Cliquez sur **Lancer l'analyse IA** dans la barre laterale.")
        return

    render_page(st.session_state["page"], transactions, st.session_state["results"])


if __name__ == "__main__":
    main()
