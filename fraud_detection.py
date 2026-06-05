"""
Défi — Détection de fraude financière.

Vous devez implémenter la fonction `detect_fraud`.
La fonction `load_transactions` vous est FOURNIE (ne la modifiez pas).
"""

import csv
from datetime import datetime
from statistics import median

SUSPICIOUS_THRESHOLD = 0.6
GEO_MAX_HOURS = 24
VELOCITY_WINDOW_SECONDS = 900
VELOCITY_MIN_COUNT = 3
VELOCITY_HOUR_WINDOW = 3600
VELOCITY_HOUR_MIN_COUNT = 5
MIN_HISTORY_FOR_AMOUNT = 3
ATYPICAL_HOUR_START = 2
ATYPICAL_HOUR_END = 5
MISSING_TIMESTAMP_SCORE = 0.4
DUPLICATE_ID_SCORE = 0.75
CURRENCY_CHANGE_SCORE = 0.65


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


def parse_timestamp(ts_str):
    if not ts_str:
        return None
    try:
        ts_str = ts_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(ts_str)
        return dt.replace(tzinfo=None)
    except Exception:
        return None


def _clamp_score(score):
    return round(min(max(score, 0.0), 1.0), 3)


def _make_result(tid, score, reason):
    score = _clamp_score(score)
    return {
        "transaction_id": tid,
        "fraud_score": score,
        "is_suspicious": score >= SUSPICIOUS_THRESHOLD,
        "reason": reason,
    }


def _append_reason(reasons, message):
    if message not in reasons:
        reasons.append(message)


def _check_missing_fields(tx, country):
    missing_fields = []
    if tx.get("transaction_id") is None:
        missing_fields.append("transaction_id")
    if tx.get("user_id") is None:
        missing_fields.append("user_id")
    if country is None:
        missing_fields.append("country")
    return missing_fields


def _check_amount_anomaly(amount, valid_amounts, reasons):
    score = 0.0
    if len(valid_amounts) < MIN_HISTORY_FOR_AMOUNT:
        return score

    ref_amount = median(valid_amounts)
    if ref_amount <= 0:
        return score

    ratio = amount / ref_amount
    if ratio > 10 and amount > 50:
        score = max(score, 0.9)
        _append_reason(reasons, "Montant très supérieur à l'habitude du client.")
    elif ratio > 5 and amount > 50:
        score = max(score, 0.6)
        _append_reason(
            reasons, "Montant anormalement élevé par rapport à l'historique."
        )
    elif ratio > 3 and amount > 20:
        score = max(score, 0.35)
        _append_reason(reasons, "Montant supérieur aux habitudes.")
    return score


def _check_velocity(ts, history, reasons):
    score = 0.0
    recent_short = [
        h
        for h in history
        if h["ts"] is not None
        and 0 <= (ts - h["ts"]).total_seconds() <= VELOCITY_WINDOW_SECONDS
    ]
    recent_hour = [
        h
        for h in history
        if h["ts"] is not None
        and 0 <= (ts - h["ts"]).total_seconds() <= VELOCITY_HOUR_WINDOW
    ]

    if len(recent_short) >= VELOCITY_MIN_COUNT:
        score = max(score, 0.7)
        _append_reason(reasons, "Fréquence de transactions suspecte.")
    elif len(recent_hour) >= VELOCITY_HOUR_MIN_COUNT:
        score = max(score, 0.55)
        _append_reason(reasons, "Nombre élevé de transactions sur une heure.")
    return score


def _flag_geo_pair(results, prev_idx, current_score):
    geo_score = max(current_score, 0.88)
    reason = "Deux pays différents en trop peu de temps."
    if prev_idx is not None and results[prev_idx] is not None:
        prev = results[prev_idx]
        prev_tid = prev["transaction_id"]
        prev_score = max(prev["fraud_score"], geo_score)
        results[prev_idx] = _make_result(prev_tid, prev_score, reason)
    return geo_score, reason


def _check_geo(country, ts, history, results, reasons):
    score = 0.0
    if not country:
        return score

    last_geo = None
    for h in reversed(history):
        if h["country"]:
            last_geo = h
            break

    if (
        last_geo
        and last_geo["country"] != country
        and last_geo["ts"] is not None
    ):
        hours_diff = (ts - last_geo["ts"]).total_seconds() / 3600
        if 0 <= hours_diff < GEO_MAX_HOURS:
            score, geo_reason = _flag_geo_pair(results, last_geo["idx"], score)
            _append_reason(reasons, geo_reason)
    return score


def _check_currency_change(currency, ts, history, reasons):
    score = 0.0
    if not currency:
        return score

    last_currency_tx = None
    for h in reversed(history):
        if h["currency"]:
            last_currency_tx = h
            break

    if (
        last_currency_tx
        and last_currency_tx["currency"] != currency
        and last_currency_tx["ts"] is not None
        and ts is not None
    ):
        hours_diff = (ts - last_currency_tx["ts"]).total_seconds() / 3600
        if 0 <= hours_diff < GEO_MAX_HOURS:
            score = max(score, CURRENCY_CHANGE_SCORE)
            _append_reason(reasons, "Changement de devise inhabituel en peu de temps.")
    return score


def _check_atypical_hour(ts, history, reasons):
    score = 0.0
    if ts is None:
        return score

    if ATYPICAL_HOUR_START <= ts.hour < ATYPICAL_HOUR_END:
        daytime_history = [
            h["ts"].hour
            for h in history
            if h["ts"] is not None and 8 <= h["ts"].hour <= 22
        ]
        if len(daytime_history) >= MIN_HISTORY_FOR_AMOUNT:
            score = max(score, 0.35)
            _append_reason(reasons, "Transaction à une heure atypique pour ce client.")
    return score


def _check_card_not_present(amount, card_present, valid_amounts, reasons):
    score = 0.0
    if card_present is not False or amount is None or amount <= 0:
        return score
    if len(valid_amounts) < MIN_HISTORY_FOR_AMOUNT:
        return score

    ref_amount = median(valid_amounts)
    if ref_amount > 0 and amount / ref_amount > 5 and amount > 50:
        score = max(score, 0.45)
        _append_reason(
            reasons, "Paiement sans carte physique pour un montant élevé."
        )
    return score


def detect_fraud(transactions):
    """Analyse une liste de transactions et renvoie un verdict pour chacune.

    Retour : list[dict] avec transaction_id, fraud_score (0-1),
    is_suspicious (bool), reason (str) — un résultat par transaction, même ordre.
    """
    if not transactions:
        return []

    results = [None] * len(transactions)
    user_groups = {}

    for idx, tx in enumerate(transactions):
        uid_key = tx.get("user_id") or "UNKNOWN"
        user_groups.setdefault(uid_key, []).append((idx, tx))

    for items in user_groups.values():
        items_sorted = sorted(
            items,
            key=lambda pair: parse_timestamp(pair[1].get("timestamp")) or datetime.min,
        )

        history = []
        seen_ids = set()

        for idx, tx in items_sorted:
            tid = tx.get("transaction_id")
            score = 0.0
            reasons = []

            amount = tx.get("amount")
            country = tx.get("country")
            currency = tx.get("currency")
            card_present = tx.get("card_present")
            ts = parse_timestamp(tx.get("timestamp"))
            raw_ts = tx.get("timestamp")

            missing_fields = _check_missing_fields(tx, country)
            if missing_fields:
                score = max(score, 0.85)
                _append_reason(
                    reasons,
                    "Champs obligatoires manquants: " + ", ".join(missing_fields),
                )

            if amount is None:
                score = max(score, 1.0)
                _append_reason(reasons, "Montant manquant ou invalide.")
            elif amount <= 0:
                score = max(score, 0.9)
                _append_reason(reasons, "Montant nul ou négatif.")

            if tid and tid in seen_ids:
                score = max(score, DUPLICATE_ID_SCORE)
                _append_reason(reasons, "Doublon potentiel de transaction_id.")
            if tid:
                seen_ids.add(tid)

            if raw_ts is None or (raw_ts and ts is None):
                score = max(score, MISSING_TIMESTAMP_SCORE)
                _append_reason(
                    reasons,
                    "Horodatage manquant ou invalide — analyse temporelle limitée.",
                )

            valid_amounts = [
                h["amount"]
                for h in history
                if h["amount"] is not None and h["amount"] > 0
            ]

            if ts is not None and history:
                score = max(score, _check_velocity(ts, history, reasons))
                score = max(
                    score, _check_atypical_hour(ts, history, reasons)
                )

            if amount is not None and amount > 0:
                score = max(
                    score, _check_amount_anomaly(amount, valid_amounts, reasons)
                )
                score = max(
                    score,
                    _check_card_not_present(
                        amount, card_present, valid_amounts, reasons
                    ),
                )

            if ts is not None and history:
                score = max(
                    score, _check_geo(country, ts, history, results, reasons)
                )
                score = max(
                    score, _check_currency_change(currency, ts, history, reasons)
                )

            if not reasons:
                _append_reason(reasons, "Transaction conforme au profil du client.")

            results[idx] = _make_result(tid, score, " ".join(reasons))

            history.append(
                {
                    "idx": idx,
                    "tid": tid,
                    "amount": amount,
                    "country": country,
                    "currency": currency,
                    "card_present": card_present,
                    "ts": ts,
                }
            )

    return [
        r if r is not None else _make_result(transactions[i].get("transaction_id"), 0.0, "Erreur d'analyse.")
        for i, r in enumerate(results)
    ]
