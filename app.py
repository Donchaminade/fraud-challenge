import streamlit as st
import pandas as pd
from pathlib import Path

from fraud_detection import detect_fraud, load_transactions

SAMPLE_CSV = Path(__file__).parent / "data" / "sample_transactions.csv"

def inject_custom_css():
    st.markdown("""
    <style>
    /* Global Styling */
    .stApp {
        background: linear-gradient(135deg, #0f2027, #203a43, #2c5364);
        color: white;
    }
    
    /* Metrics Top Cards */
    [data-testid="stMetricValue"] {
        font-size: 2.2rem !important;
        font-weight: 800;
        color: #00ffcc !important;
    }
    [data-testid="stMetricLabel"] {
        font-size: 1.1rem !important;
        color: #b2bec3 !important;
    }
    
    /* Glassmorphism Card */
    .glass-card {
        background: rgba(255, 255, 255, 0.05);
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 15px;
        padding: 20px;
        margin-bottom: 20px;
        transition: all 0.3s ease;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
    }
    .glass-card:hover {
        transform: translateY(-5px);
        box-shadow: 0 12px 40px 0 rgba(0, 0, 0, 0.5);
        border: 1px solid rgba(0, 255, 204, 0.3);
    }
    
    /* Fraud Score Indicator */
    .score-badge {
        padding: 5px 12px;
        border-radius: 20px;
        font-weight: bold;
        font-size: 0.9rem;
    }
    .score-high { background-color: rgba(255, 71, 87, 0.2); color: #ff4757; border: 1px solid #ff4757; }
    .score-med { background-color: rgba(255, 165, 2, 0.2); color: #ffa502; border: 1px solid #ffa502; }
    .score-low { background-color: rgba(46, 213, 115, 0.2); color: #2ed573; border: 1px solid #2ed573; }
    
    /* Headers */
    h1, h2, h3 {
        color: #ffffff;
        font-weight: 700;
    }
    
    /* SVG Icon Styling */
    .svg-icon {
        width: 18px;
        height: 18px;
        vertical-align: text-bottom;
        margin-right: 6px;
        fill: currentColor;
    }
    </style>
    """, unsafe_allow_html=True)

# SVG Icons Definitions
ICON_USER = '<svg class="svg-icon" viewBox="0 0 24 24"><path d="M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z"/></svg>'
ICON_MONEY = '<svg class="svg-icon" viewBox="0 0 24 24"><path d="M11.8 10.9c-2.27-.59-3-1.2-3-2.15 0-1.09 1.01-1.85 2.7-1.85 1.78 0 2.44.85 2.5 2.1h2.21c-.07-1.72-1.12-3.3-3.21-3.81V3h-3v2.16c-1.94.42-3.5 1.68-3.5 3.61 0 2.31 1.91 3.46 4.7 4.13 2.5.6 3 1.48 3 2.41 0 .69-.49 1.79-2.7 1.79-2.06 0-2.87-.92-2.98-2.1h-2.2c.12 2.19 1.76 3.42 3.68 3.83V21h3v-2.15c1.95-.37 3.5-1.5 3.5-3.55 0-2.84-2.43-3.81-4.7-4.4z"/></svg>'
ICON_GLOBE = '<svg class="svg-icon" viewBox="0 0 24 24"><path d="M11.99 2C6.47 2 2 6.48 2 12s4.47 10 9.99 10C17.52 22 22 17.52 22 12S17.52 2 11.99 2zm6.93 6h-2.95c-.32-1.25-.78-2.45-1.38-3.56 1.84.63 3.37 1.91 4.33 3.56zM12 4.04c.83 1.2 1.48 2.53 1.91 3.96h-3.82c.43-1.43 1.08-2.76 1.91-3.96zM4.26 14C4.09 13.36 4 12.69 4 12s.09-1.36.26-2h3.38c-.08.66-.14 1.32-.14 2 0 .68.06 1.34.14 2H4.26zm.82 2h2.95c.32 1.25.78 2.45 1.38 3.56-1.84-.63-3.37-1.9-4.33-3.56zm2.95-8H5.08c.96-1.66 2.49-2.93 4.33-3.56C8.81 5.55 8.35 6.75 8.03 8zM12 19.96c-.83-1.2-1.48-2.53-1.91-3.96h3.82c-.43 1.43-1.08 2.76-1.91 3.96zM14.34 14H9.66c-.09-.66-.16-1.32-.16-2 0-.68.07-1.35.16-2h4.68c.09.65.16 1.32.16 2 0 .68-.07 1.34-.16 2zm1.25 5.56c.6-1.11 1.06-2.31 1.38-3.56h2.95c-.96 1.65-2.49 2.93-4.33 3.56zM16.36 14c.08-.66.14-1.32.14-2 0-.68-.06-1.34-.14-2h3.38c.17.64.26 1.31.26 2s-.09 1.36-.26 2h-3.38z"/></svg>'
ICON_AI = '<svg class="svg-icon" viewBox="0 0 24 24"><path d="M21 11.5v-1c0-.83-.67-1.5-1.5-1.5H18v-2c0-1.1-.9-2-2-2h-3V3.5c0-.83-.67-1.5-1.5-1.5S10 2.67 10 3.5V5H7c-1.1 0-2 .9-2 2v2H3.5C2.67 9 2 9.67 2 10.5v1c0 .83.67 1.5 1.5 1.5H5v2c0 1.1.9 2 2 2h9c1.1 0 2-.9 2-2v-2h1.5c.83 0 1.5-.67 1.5-1.5zM11 9.5c0-.83.67-1.5 1.5-1.5s1.5.67 1.5 1.5S13.33 11 12.5 11 11 10.33 11 9.5zm-4 0C7 8.67 7.67 8 8.5 8S10 8.67 10 9.5 9.33 11 8.5 11 7 10.33 7 9.5zM16 16H8v-2h8v2z"/></svg>'

def render_interface(transactions: list[dict], results: list[dict]) -> None:
    inject_custom_css()
    
    # KPIs Top
    total_tx = len(results)
    suspicious = [r for r in results if r.get("is_suspicious")]
    sus_count = len(suspicious)
    
    # Calculate amounts
    valid_tx = [t for t in transactions if t.get("amount") is not None and isinstance(t.get("amount"), (int, float))]
    total_amount = sum(t["amount"] for t in valid_tx)
    
    sus_ids = {s["transaction_id"] for s in suspicious}
    sus_amount = sum(t["amount"] for t in valid_tx if t["transaction_id"] in sus_ids)

    st.markdown("### :material/dashboard: Tableau de Bord Sécurité")
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Transactions", f"{total_tx}")
    with col2:
        st.metric("Alertes Fraude", f"{sus_count}", delta_color="inverse", delta=f"{sus_count} suspectes" if sus_count>0 else None)
    with col3:
        st.metric("Volume Analysé", f"{total_amount:,.2f} €")
    with col4:
        st.metric("Montant à Risque", f"{sus_amount:,.2f} €")

    st.divider()

    st.markdown("### :material/warning: Transactions Suspectes Détectées")
    
    if not suspicious:
        st.success("Aucune fraude détectée dans ce lot de transactions.", icon="✔️")
    else:
        # Sort suspicious by fraud score descending
        suspicious.sort(key=lambda x: x.get("fraud_score", 0), reverse=True)
        
        # Display as cards
        for alert in suspicious:
            score = alert.get("fraud_score", 0)
            tid = alert.get("transaction_id", "N/A")
            reason = alert.get("reason", "Aucune raison fournie")
            
            # Find matching transaction for details
            tx_detail = next((t for t in transactions if t.get("transaction_id") == tid), {})
            amount = tx_detail.get("amount", "Inconnu")
            currency = tx_detail.get("currency", "EUR")
            user = tx_detail.get("user_id", "Inconnu")
            country = tx_detail.get("country", "Inconnu")
            
            if score >= 0.8:
                badge_class = "score-high"
            elif score >= 0.6:
                badge_class = "score-med"
            else:
                badge_class = "score-low"
                
            card_html = f"""
            <div class="glass-card">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
                    <h4 style="margin: 0; color: #fff;">Transaction {tid}</h4>
                    <span class="score-badge {badge_class}">Score de Risque: {score:.2f}</span>
                </div>
                <div style="display: flex; gap: 20px; margin-bottom: 15px; color: #dfe6e9;">
                    <div>{ICON_USER} <strong>Client:</strong> {user}</div>
                    <div>{ICON_MONEY} <strong>Montant:</strong> {amount} {currency}</div>
                    <div>{ICON_GLOBE} <strong>Pays:</strong> {country}</div>
                </div>
                <div style="background: rgba(255, 71, 87, 0.1); padding: 10px; border-left: 4px solid #ff4757; border-radius: 4px; display: flex; align-items: center;">
                    {ICON_AI} <strong style="margin-right: 5px;">Justification de l'IA :</strong> {reason}
                </div>
            </div>
            """
            st.markdown(card_html, unsafe_allow_html=True)

    st.divider()
    
    st.markdown("### :material/insights: Analyse Graphique")
    colA, colB = st.columns(2)
    
    # Dataframe for charts
    df_results = pd.DataFrame(results)
    
    with colA:
        st.markdown("**Répartition des scores de fraude**")
        if not df_results.empty and "fraud_score" in df_results.columns:
            # Create bins for scores
            bins = [-0.01, 0.2, 0.4, 0.6, 0.8, 1.0]
            labels = ["Très Faible", "Faible", "Moyen", "Élevé", "Critique"]
            try:
                df_results['Niveau de Risque'] = pd.cut(df_results['fraud_score'], bins=bins, labels=labels)
                chart_data = df_results['Niveau de Risque'].value_counts().sort_index()
                st.bar_chart(chart_data)
            except Exception:
                st.info("Graphique non disponible.")

    with colB:
        st.markdown("**Aperçu des données brutes**")
        st.dataframe(df_results[['transaction_id', 'fraud_score', 'is_suspicious', 'reason']], use_container_width=True)


def main() -> None:
    st.set_page_config(
        page_title="Détection de Fraude - INTELO2026",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    st.title(":material/security: Détection de Fraude Financière IA")
    st.caption("Solution optimisée pour le Hackathon INTELO2026")

    with st.sidebar:
        st.header(":material/folder_open: Chargement des Données")
        use_sample = st.toggle("Utiliser le lot de démonstration", value=True)
        transactions: list[dict] = []

        if use_sample:
            transactions = load_transactions(str(SAMPLE_CSV))
            st.success(f"{len(transactions)} transactions chargées.", icon="✔️")
        else:
            uploaded = st.file_uploader("Importer un fichier CSV", type=["csv"])
            if uploaded:
                tmp = Path(".streamlit_upload.csv")
                tmp.write_bytes(uploaded.getvalue())
                transactions = load_transactions(str(tmp))
                tmp.unlink(missing_ok=True)
                st.success(f"{len(transactions)} transactions importées.", icon="✔️")

        st.divider()
        st.markdown(
            "**:material/lightbulb: Astuce :** Cliquez sur Analyser pour voir l'algorithme "
            "de détection en action. Les résultats sont pondérés par historique et géographie."
        )

    if not transactions:
        st.info("Veuillez charger des transactions depuis la barre latérale pour commencer.", icon="ℹ️")
        return

    # Button to run analysis
    col_btn, _ = st.columns([1, 4])
    with col_btn:
        if st.button("Lancer l'Analyse IA", type="primary", use_container_width=True, icon=":material/rocket_launch:"):
            with st.spinner("Analyse approfondie en cours..."):
                try:
                    results = detect_fraud(transactions)
                    st.session_state['results'] = results
                except Exception as exc:
                    st.error(f"Erreur critique lors de l'analyse : {exc}")
                    return

    if 'results' in st.session_state:
        render_interface(transactions, st.session_state['results'])

if __name__ == "__main__":
    main()
