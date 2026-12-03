"""
Prediction utilities for model consumption and input validation.

The DEPLOYED model is a same-year TRIAGE classifier: given a student's current
indicators, it returns a consolidated flag of the current state (IPV alto/baixo).
It is DESCRIPTIVE, not a forecast — see docs/architecture.md. The flag is used
to help prioritise who may need pedagogical accompaniment, never as a decision.
"""
import pandas as pd
import numpy as np
from features import NUMERIC_FEATURES, CATEGORICAL_FEATURES, FEATURES

REQUIRED_INPUT_COLS = FEATURES

LABEL_MAP = {
    1: "IPV alto no estado atual (trajetória de ponto de virada)",
    0: "IPV baixo no estado atual (acompanhamento recomendado)",
}

DISCLAIMER = (
    "⚠️  Flag DESCRITIVO do estado atual (triagem), não uma previsão de futuro. "
    "Sinal de apoio pedagógico — não substitui a avaliação profissional da equipe."
)


def validate_input(data: dict) -> pd.DataFrame:
    """Validate and coerce a single prediction request."""
    missing = [c for c in REQUIRED_INPUT_COLS if c not in data]
    if missing:
        raise ValueError(f"Campos obrigatórios ausentes: {missing}")

    df = pd.DataFrame([data])

    for col in NUMERIC_FEATURES:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            if df[col].isna().any():
                raise ValueError(f"Valor inválido para '{col}': deve ser numérico.")

    return df[REQUIRED_INPUT_COLS]


def predict(model, data: dict) -> dict:
    """Run inference and return a human-readable result."""
    df = validate_input(data)
    pred  = int(model.predict(df)[0])
    proba = float(model.predict_proba(df)[0][1])
    return {
        "prediction": pred,
        "label":       LABEL_MAP[pred],
        "probability_ipv_alto": round(proba, 3),
        "disclaimer":  DISCLAIMER,
    }
