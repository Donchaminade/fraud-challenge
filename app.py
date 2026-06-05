from datetime import datetime
from pathlib import Path
from statistics import median

import pandas as pd
import streamlit as st
from fpdf import FPDF

from fraud_detection import detect_fraud, load_transactions, parse_timestamp

SAMPLE_CSV = Path(__file__).parent / "data" / "sample_transactions.csv"


def inject_custom_css():
    st.markdown(
        """
    <style>
    .stApp {
        background: linear-gradient(135deg, #0f2027, #203a43, #2c5364);
        color: white;
    }
    [data-testid="stMetricValue"] {
        font-size: 2.2rem !important;
        font-weight: 800;
        color: #00ffcc !important;
    }
    [data-testid="stMetricLabel"] {
        font-size: 1.1rem !important;
        color: #b2bec3 !important;
    }
    .glass-card {
        background: rgba(255, 255, 255, 0.05);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 15px;
        padding: 20px;
        margin-bottom: 16px;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
    }
    .score-badge {
        padding: 5px 12px;
        border-radius: 20px;
        font-weight: bold;
        font-size: 0.9rem;
    }
    .score-high { background-color: rgba(255, 71, 87, 0.2); color: #ff4757; border: 1px solid #ff4757; }
    .score-med { background-color: rgba(255, 165, 2, 0.2); color: #ffa502; border: 1px solid #ffa502; }
    .score-low { background-color: rgba(46, 213, 115, 0.2); color: #2ed573; border: 1px solid #2ed573; }
    h1, h2, h3 { color: #ffffff; font-weight: 700; }
    </style>
    """,
        unsafe_allow_html=True,
    )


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
        return "Élevé"
    if score >= 0.4:
        return "Moyen"
    if score >= 0.2:
        return "Faible"
    return "Très faible"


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
        f"médiane habituelle : **{stats['median_amount']:.2f}** "
        f"({', '.join(stats['currencies']) or 'N/A'})."
    )

    if amount is not None and stats["median_amount"] > 0 and amount > 0:
        ratio = amount / stats["median_amount"]
        lines.append(
            f"Montant actuel **{amount} {tx.get('currency', '')}** "
            f"(×{ratio:.1f} la médiane du client)."
        )

    if tx.get("country"):
        lines.append(f"Pays : **{tx['country']}** — historique : {', '.join(stats['countries']) or 'aucun'}.")

    if tx.get("card_present") is False:
        lines.append("Paiement **sans carte physique** (e-commerce / à distance).")

    ts = parse_timestamp(tx.get("timestamp"))
    if ts and 2 <= ts.hour < 5:
        lines.append(f"Heure atypique : **{ts.strftime('%H:%M')}** (créneau 02h–05h).")

    lines.append(f"**Verdict :** score {result.get('fraud_score', 0):.2f} — {result.get('reason', '')}")
    return lines


def export_csv_bytes(merged: pd.DataFrame) -> bytes:
    cols = [
        c
        for c in [
            "transaction_id",
            "user_id",
            "timestamp",
            "amount",
            "currency",
            "merchant",
            "country",
            "card_present",
            "fraud_score",
            "is_suspicious",
            "reason",
        ]
        if c in merged.columns
    ]
    return merged[cols].to_csv(index=False).encode("utf-8-sig")


def export_alerts_csv_bytes(merged: pd.DataFrame) -> bytes:
    alerts = merged[merged["is_suspicious"] == True]  # noqa: E712
    return export_csv_bytes(alerts)


def _pdf_safe(text: str) -> str:
    replacements = {
        "é": "e",
        "è": "e",
        "ê": "e",
        "à": "a",
        "ù": "u",
        "û": "u",
        "ô": "o",
        "î": "i",
        "ï": "i",
        "ç": "c",
        "É": "E",
        "€": "EUR",
        "—": "-",
        "×": "x",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def export_pdf_bytes(transactions: list[dict], results: list[dict]) -> bytes:
    merged = merge_data(transactions, results)
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    width = pdf.epw

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(width, 10, _pdf_safe("Rapport de Detection de Fraude - INTELO2026"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        width,
        8,
        _pdf_safe(f"Genere le {datetime.now().strftime('%d/%m/%Y %H:%M')}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )

    suspicious = merged[merged["is_suspicious"] == True]  # noqa: E712
    pdf.cell(
        width,
        8,
        _pdf_safe(
            f"Total: {len(merged)} transactions | Alertes: {len(suspicious)}"
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(width, 8, _pdf_safe("Transactions suspectes"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)

    if suspicious.empty:
        pdf.cell(width, 8, _pdf_safe("Aucune alerte detectee."), new_x="LMARGIN", new_y="NEXT")
    else:
        for _, row in suspicious.iterrows():
            line = (
                f"{row.get('transaction_id')} | Client {row.get('user_id')} | "
                f"{row.get('amount')} {row.get('currency')} | "
                f"Score {row.get('fraud_score')} | {row.get('reason') or ''}"
            )
            pdf.multi_cell(width, 5, _pdf_safe(str(line)))
            pdf.ln(1)

    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(width, 8, _pdf_safe("Synthese complete"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8)

    for _, row in merged.iterrows():
        flag = "ALERTE" if row.get("is_suspicious") else "OK"
        line = (
            f"[{flag}] {row.get('transaction_id')} | {row.get('user_id')} | "
            f"{row.get('amount')} {row.get('currency')} | Score {row.get('fraud_score')}"
        )
        pdf.multi_cell(width, 4, _pdf_safe(str(line)))

    return bytes(pdf.output())


def render_export_buttons(transactions: list[dict], results: list[dict]) -> None:
    merged = merge_data(transactions, results)
    st.markdown("#### Exports")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.download_button(
            "Export CSV complet",
            data=export_csv_bytes(merged),
            file_name="rapport_transactions.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with c2:
        st.download_button(
            "Export CSV alertes",
            data=export_alerts_csv_bytes(merged),
            file_name="alertes_fraude.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with c3:
        st.download_button(
            "Export PDF rapport",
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
    sus_amount = (
        suspicious["amount"].dropna().sum() if not suspicious.empty else 0
    )

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total transactions", len(merged))
    col2.metric("Alertes fraude", len(suspicious))
    col3.metric("Volume analyse", f"{total_amount:,.2f}")
    col4.metric("Montant a risque", f"{sus_amount:,.2f}")

    st.divider()
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("**Repartition des niveaux de risque**")
        if not merged.empty:
            merged["Niveau"] = merged["fraud_score"].apply(risk_label)
            st.bar_chart(merged["Niveau"].value_counts())
    with col_b:
        st.markdown("**Scores par client**")
        if not merged.empty:
            by_user = merged.groupby("user_id")["fraud_score"].max().sort_values(ascending=False)
            st.bar_chart(by_user)


def render_alerts_tab(transactions: list[dict], results: list[dict]) -> None:
    merged = merge_data(transactions, results)
    tx_by_id = {t["transaction_id"]: t for t in transactions}
    res_by_id = {r["transaction_id"]: r for r in results}

    st.markdown("#### Filtres")
    c1, c2, c3, c4 = st.columns(4)
    users = ["Tous"] + sorted(merged["user_id"].dropna().unique().tolist())
    countries = ["Tous"] + sorted(merged["country"].dropna().unique().tolist())
    risk_levels = ["Tous", "Critique", "Élevé", "Moyen", "Faible", "Très faible"]

    with c1:
        f_user = st.selectbox("Client", users)
    with c2:
        f_country = st.selectbox("Pays", countries)
    with c3:
        f_risk = st.selectbox("Niveau de risque", risk_levels)
    with c4:
        f_search = st.text_input("Rechercher un ID", placeholder="T-004")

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

    st.markdown(f"#### {len(alerts)} alerte(s) affichee(s)")
    if alerts.empty:
        st.success("Aucune alerte pour ces filtres.")
        return

    for _, row in alerts.iterrows():
        tid = row["transaction_id"]
        score = row["fraud_score"]
        badge = score_badge_class(score)
        tx = tx_by_id.get(tid, {})
        result = res_by_id.get(tid, {})

        st.markdown(
            f"""
            <div class="glass-card">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                    <h4 style="margin:0;color:#fff;">Transaction {tid}</h4>
                    <span class="score-badge {badge}">Score {score:.2f} — {risk_label(score)}</span>
                </div>
                <p style="color:#dfe6e9;margin:8px 0;">
                    Client {row.get('user_id')} | {row.get('amount')} {row.get('currency')}
                    | {row.get('merchant')} | {row.get('country') or 'N/A'}
                </p>
                <p style="margin:0;color:#ff6b6b;"><strong>Raison :</strong> {row.get('reason')}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.expander(f"Pourquoi {tid} est signalee ?"):
            for line in build_context_explanation(tx, transactions, result):
                st.markdown(line)


def render_profile_tab(transactions: list[dict], results: list[dict]) -> None:
    users = sorted({t.get("user_id") for t in transactions if t.get("user_id")})
    if not users:
        st.info("Aucun client disponible.")
        return

    selected = st.selectbox("Selectionner un client", users)
    stats = client_stats(transactions, selected)
    merged = merge_data(transactions, results)
    user_df = merged[merged["user_id"] == selected].copy()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Transactions", stats["count"])
    c2.metric("Médiane montants", f"{stats['median_amount']:.2f}")
    c3.metric("Pays visites", len(stats["countries"]))
    c4.metric(
        "Alertes",
        int(user_df["is_suspicious"].sum()) if not user_df.empty else 0,
    )

    st.markdown("**Timeline du client**")
    display_cols = [
        c
        for c in [
            "transaction_id",
            "timestamp",
            "amount",
            "currency",
            "merchant",
            "country",
            "fraud_score",
            "is_suspicious",
            "reason",
        ]
        if c in user_df.columns
    ]
    st.dataframe(user_df[display_cols], use_container_width=True, hide_index=True)

    if not user_df.empty and user_df["amount"].notna().any():
        chart_df = user_df[["timestamp", "amount", "fraud_score"]].copy()
        chart_df = chart_df.set_index("timestamp")
        st.line_chart(chart_df["amount"], height=220)


def render_simulator_tab() -> None:
    st.markdown(
        "Testez une transaction hypothetique. Elle sera analysee avec l'historique "
        "deja charge dans la session."
    )
    if "transactions" not in st.session_state:
        st.warning("Chargez d'abord un lot de transactions.")
        return

    base_txs = st.session_state["transactions"]
    with st.form("simulator_form"):
        c1, c2 = st.columns(2)
        tid = c1.text_input("transaction_id", value="SIM-001")
        user_id = c2.text_input("user_id", value="U1")
        c3, c4 = st.columns(2)
        amount = c3.number_input("amount", value=500.0)
        currency = c4.text_input("currency", value="EUR")
        c5, c6 = st.columns(2)
        country = c5.text_input("country", value="FR")
        merchant = c6.text_input("merchant", value="Boutique en ligne")
        c7, c8 = st.columns(2)
        timestamp = c7.text_input("timestamp (ISO 8601)", value="2025-06-01T12:00:00Z")
        card_present = c8.selectbox("card_present", ["true", "false"])

        submitted = st.form_submit_button("Analyser la transaction simulee", type="primary")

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
        sim_results = detect_fraud(combined)
        result = sim_results[-1]
        tx_by_id = {t["transaction_id"]: t for t in base_txs}

        st.markdown("#### Resultat de la simulation")
        badge = score_badge_class(result["fraud_score"])
        st.markdown(
            f'<span class="score-badge {badge}">Score {result["fraud_score"]:.2f}</span> '
            f'**{"SUSPECT" if result["is_suspicious"] else "NORMAL"}**',
            unsafe_allow_html=True,
        )
        st.info(result["reason"])
        for line in build_context_explanation(simulated, base_txs, result):
            st.markdown(line)


def render_methodology_tab() -> None:
    st.markdown(
        """
        ### Approche de detection

        Le moteur analyse **chaque transaction a la lumiere de l'historique du client**.
        Les regles ci-dessous se combinent ; le score final retient le signal le plus fort.

        | Regle | Seuil | Score typique |
        |-------|-------|---------------|
        | Montant manquant / invalide | — | 1.0 |
        | Montant nul ou negatif | — | 0.9 |
        | Champs obligatoires manquants | country, user_id… | 0.85 |
        | Incoherence geographique | Changement de pays en < 24 h | 0.88 |
        | Montant tres eleve vs historique | > ×10 la mediane (≥ 3 tx) | 0.9 |
        | Montant anormal | > ×5 la mediane | 0.6 |
        | Frequence suspecte | 3 tx en 15 min | 0.7 |
        | Changement de devise soudain | Devise differente en < 24 h | 0.65 |
        | Doublon transaction_id | ID deja vu pour le client | 0.75 |
        | Horodatage manquant | Analyse temporelle limitee | 0.4 |

        **Seuil d'alerte :** `is_suspicious = True` si score ≥ **0.6**

        ### Eviter les faux positifs

        - **Voyage legitime** : un hotel en France puis aux USA 3 jours plus tard n'est pas signale (≥ 24 h).
        - **Nouveau profil** : l'alerte montant ne se declenche qu'apres **3 transactions** d'historique.
        - **Mediane** utilisee plutot que la moyenne pour resistez aux montants extremes passes.

        ### Flux de decision

        ```
        Transaction entree
            → Anomalies evidentes (montant, champs)
            → Comparaison historique client (montant, geo, devise, velocite)
            → Score final + justification lisible
        ```
        """
    )


def render_interface(transactions: list[dict], results: list[dict]) -> None:
    inject_custom_css()

    tab_dash, tab_alerts, tab_profile, tab_sim, tab_method = st.tabs(
        [
            "Tableau de bord",
            "Alertes",
            "Profil client",
            "Simulateur",
            "Methodologie",
        ]
    )

    with tab_dash:
        render_dashboard(transactions, results)
        st.divider()
        render_export_buttons(transactions, results)
        st.markdown("**Apercu complet**")
        merged = merge_data(transactions, results)
        st.dataframe(
            merged[
                [
                    c
                    for c in [
                        "transaction_id",
                        "user_id",
                        "amount",
                        "currency",
                        "country",
                        "fraud_score",
                        "is_suspicious",
                        "reason",
                    ]
                    if c in merged.columns
                ]
            ],
            use_container_width=True,
            hide_index=True,
        )

    with tab_alerts:
        render_alerts_tab(transactions, results)

    with tab_profile:
        render_profile_tab(transactions, results)

    with tab_sim:
        render_simulator_tab()

    with tab_method:
        render_methodology_tab()


def main() -> None:
    st.set_page_config(
        page_title="Detection de Fraude - INTELO2026",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.title("Detection de Fraude Financiere IA")
    st.caption("Hackathon INTELO2026 — Analyse par historique client, geo, devise et velocite")

    with st.sidebar:
        st.header("Chargement des donnees")
        use_sample = st.toggle("Utiliser le lot de demonstration", value=True)
        transactions: list[dict] = []

        if use_sample:
            transactions = load_transactions(str(SAMPLE_CSV))
            st.success(f"{len(transactions)} transactions chargees.")
        else:
            uploaded = st.file_uploader("Importer un CSV", type=["csv"])
            if uploaded:
                tmp = Path(".streamlit_upload.csv")
                tmp.write_bytes(uploaded.getvalue())
                transactions = load_transactions(str(tmp))
                tmp.unlink(missing_ok=True)
                st.success(f"{len(transactions)} transactions importees.")

        st.divider()
        st.markdown(
            "**Lancer l'analyse** pour activer les onglets, filtres et exports CSV/PDF."
        )

    if not transactions:
        st.info("Chargez des transactions depuis la barre laterale.")
        return

    st.session_state["transactions"] = transactions

    if st.button("Lancer l'analyse IA", type="primary", icon=":material/rocket_launch:"):
        with st.spinner("Analyse en cours..."):
            try:
                st.session_state["results"] = detect_fraud(transactions)
            except Exception as exc:
                st.error(f"Erreur lors de l'analyse : {exc}")
                return

    if "results" in st.session_state:
        render_interface(transactions, st.session_state["results"])


if __name__ == "__main__":
    main()
