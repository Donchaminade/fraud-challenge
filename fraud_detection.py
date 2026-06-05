"""
Défi — Détection de fraude financière.

Vous devez implémenter la fonction `detect_fraud`.
La fonction `load_transactions` vous est FOURNIE (ne la modifiez pas).
"""

import csv


def load_transactions(path):
    """Lit un fichier CSV de transactions et renvoie une liste de dicts."""
    transactions = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            transactions.append(_clean_row(row))
    return transactions


def _clean_row(row):
    def get(key):
        v = row.get(key)
        return v.strip() if isinstance(v, str) and v.strip() != "" else None

    amount_raw = get("amount")
    try:
        amount = float(amount_raw) if amount_raw is not None else None
    except ValueError:
        amount = None

    card_raw = get("card_present")
    if card_raw is None:
        card_present = None
    else:
        card_present = card_raw.lower() in ("true", "1", "yes", "oui")

    return {
        "transaction_id": get("transaction_id"),
        "timestamp": get("timestamp"),
        "user_id": get("user_id"),
        "amount": amount,
        "currency": get("currency"),
        "merchant": get("merchant"),
        "country": get("country"),
        "card_present": card_present,
    }


from datetime import datetime

def parse_timestamp(ts_str):
    if not ts_str:
        return None
    try:
        ts_str = ts_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(ts_str)
        # Rendre le datetime naïf pour éviter les erreurs de comparaison timezone
        return dt.replace(tzinfo=None)
    except Exception:
        return None

def detect_fraud(transactions):
    """Analyse une liste de transactions et renvoie un verdict pour chacune.

    Retour : list[dict] avec transaction_id, fraud_score (0-1),
    is_suspicious (bool), reason (str) — un résultat par transaction, même ordre.
    """
    # Grouper par user_id
    user_txs = {}
    for tx in transactions:
        uid = tx.get("user_id")
        # Si user_id est absent, on regroupe dans 'UNKNOWN'
        uid_key = uid if uid else 'UNKNOWN'
        if uid_key not in user_txs:
            user_txs[uid_key] = []
        user_txs[uid_key].append(tx)
        
    results = {}
    
    for uid_key, txs in user_txs.items():
        # Trier les transactions du client chronologiquement (les dates invalides au début)
        txs_sorted = sorted(txs, key=lambda x: parse_timestamp(x.get("timestamp")) or datetime.min)
        
        history = []
        for tx in txs_sorted:
            tid = tx.get("transaction_id")
            score = 0.0
            reasons = []
            
            amount = tx.get("amount")
            country = tx.get("country")
            card_present = tx.get("card_present")
            ts = parse_timestamp(tx.get("timestamp"))
            
            # 1. Anomalies évidentes
            if amount is None:
                score += 1.0
                reasons.append("Montant manquant ou invalide.")
            elif amount <= 0:
                score += 1.0
                reasons.append("Montant négatif ou nul.")
            
            # 2. Logique métier avec l'historique
            if history and ts is not None:
                # Vélocité: transactions dans les 15 dernières minutes (900 secondes)
                recent_txs = [h for h in history if h["ts"] is not None and (ts - h["ts"]).total_seconds() <= 900]
                if len(recent_txs) >= 3:
                    score += 0.4
                    reasons.append("Fréquence de transactions suspecte.")
                
                # Montant anormal
                valid_amounts = [h["amount"] for h in history if h["amount"] is not None and h["amount"] > 0]
                if valid_amounts and amount is not None and amount > 0:
                    # On utilise la médiane estimée ou la moyenne pour plus de robustesse, ici moyenne
                    avg_amount = sum(valid_amounts) / len(valid_amounts)
                    if avg_amount > 0:
                        ratio = amount / avg_amount
                        if ratio > 5 and amount > 50:
                            score += 0.6
                            reasons.append("Montant anormalement élevé par rapport à l'historique.")
                        elif ratio > 3 and amount > 20:
                            score += 0.2
                            reasons.append("Montant supérieur aux habitudes.")
                
                # Incohérence géographique (seulement si physique)
                if card_present is True and country:
                    # Trouver la dernière transaction physique avec un pays
                    last_physical = None
                    for h in reversed(history):
                        if h["card_present"] is True and h["country"]:
                            last_physical = h
                            break
                    
                    if last_physical and last_physical["country"] != country and last_physical["ts"] is not None:
                        hours_diff = (ts - last_physical["ts"]).total_seconds() / 3600
                        if hours_diff >= 0 and hours_diff < 12:
                            score += 0.8
                            reasons.append("Déplacement géographique irréaliste (trop rapide).")

            # Limiter le score entre 0.0 et 1.0
            score = min(max(score, 0.0), 1.0)
            is_suspicious = score >= 0.6
            
            if not reasons:
                reasons.append("Transaction d'apparence normale.")
                
            results[tid] = {
                "transaction_id": tid,
                "fraud_score": round(score, 3),
                "is_suspicious": is_suspicious,
                "reason": " ".join(reasons)
            }
            
            # Ajouter à l'historique
            history.append({
                "amount": amount,
                "country": country,
                "card_present": card_present,
                "ts": ts
            })

    # Restaurer l'ordre original
    final_output = []
    for tx in transactions:
        tid = tx.get("transaction_id")
        if tid in results:
            final_output.append(results[tid])
        else:
            final_output.append({
                "transaction_id": tid,
                "fraud_score": 0.0,
                "is_suspicious": False,
                "reason": "Erreur d'analyse."
            })
            
    return final_output
