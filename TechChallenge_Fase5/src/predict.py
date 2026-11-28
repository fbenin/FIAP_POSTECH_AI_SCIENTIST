"""
Prediction utilities for model consumption and input validation.
"""
import pandas as pd
import numpy as np
import mlflow.sklearn
from features import NUMERIC_FEATURES, CATEGORICAL_FEATURES

REQUIRED_INPUT_COLS = NUMERIC_FEATURES + CATEGORICAL_FEATURES

LABEL_MAP = {1: "IPV alto (ponto de virada provável)",
             0: "IPV baixo (atenção recomendada)"}

DISCLAIMER = (
    "⚠️  Esta previsão é um sinal de apoio pedagógico. "
    "Não substitui a avaliação profissional da equipe da associação."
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
