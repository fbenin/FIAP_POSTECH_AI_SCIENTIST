"""
Feature engineering for the Passos Mágicos ML pipeline.

Design decision — LONGITUDINAL target (ano t -> ano t+1):
    We predict whether a student will reach a HIGH IPV (ponto de virada >= 7)
    in the FOLLOWING school year, using only the indicators available at the
    end of the CURRENT year. This gives a legitimate "momento da previsão"
    and avoids the leakage of the same-year formulation (IPV and the other
    indicators are all produced in the SAME annual PEDE assessment).
    See docs/architecture.md for the full rationale.
"""
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler, OrdinalEncoder
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer


# Canonical column names (underscore, no spaces — Delta Lake safe).
# The raw CSV ships "Ano ingresso" with a space; data.normalize_columns()
# renames it to "Ano_ingresso" at load time so the whole pipeline is consistent.
NUMERIC_FEATURES = ["Idade", "Ano_ingresso", "IAA", "IEG", "IPS", "IPP",
                    "IDA", "IAN", "Defasagem"]
CATEGORICAL_FEATURES = ["Fase", "Gênero"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

# Indicators measured each year (used to derive the target).
INDICATORS = ["IAA", "IEG", "IPS", "IPP", "IDA", "IAN", "IPV"]

IPV_HIGH_THRESHOLD = 7.0
TARGET_COL = "target_next"          # IPV(t+1) >= 7
CURRENT_LABEL_COL = "target_atual"  # IPV(t)   >= 7  (persistence baseline)


def build_preprocessor() -> ColumnTransformer:
    numeric_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])
    categorical_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OrdinalEncoder(handle_unknown="use_encoded_value",
                                   unknown_value=-1)),
    ])
    return ColumnTransformer([
        ("num", numeric_pipe, NUMERIC_FEATURES),
        ("cat", categorical_pipe, CATEGORICAL_FEATURES),
    ])


def get_feature_names(preprocessor: ColumnTransformer) -> list[str]:
    return FEATURES


def build_longitudinal_pairs(df: pd.DataFrame) -> pd.DataFrame:
    """Build (ano t -> ano t+1) training pairs, one row per student-year.

    Features come from year t; the target is the student's IPV in year t+1.
    A student only yields a pair for years where the next year also exists.

    Returns a DataFrame with: RA, ANO_t, ANO_next, <FEATURES>,
    target_atual (IPV_t >= 7) and target_next (IPV_{t+1} >= 7).
    """
    current = df[["RA", "ANO", "IPV"] + FEATURES].copy()
    current = current.rename(columns={"ANO": "ANO_t", "IPV": "IPV_t"})
    current["ANO_next"] = current["ANO_t"] + 1

    nxt = df[["RA", "ANO", "IPV"]].rename(
        columns={"ANO": "ANO_next", "IPV": "IPV_next"})

    pairs = current.merge(nxt, on=["RA", "ANO_next"], how="inner")

    pairs[CURRENT_LABEL_COL] = (pairs["IPV_t"] >= IPV_HIGH_THRESHOLD).astype(int)
    pairs[TARGET_COL] = (pairs["IPV_next"] >= IPV_HIGH_THRESHOLD).astype(int)

    cols = (["RA", "ANO_t", "ANO_next"] + FEATURES
            + ["IPV_t", "IPV_next", CURRENT_LABEL_COL, TARGET_COL])
    return pairs[cols].reset_index(drop=True)


def split_pairs(pairs: pd.DataFrame,
                test_year: int = 2025) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Temporal split on the TARGET year (ANO_next).

    Test is fully held out in the future (pairs predicting `test_year`), which
    is what makes the no-leakage claim credible. Everything earlier is train.
    """
    train = pairs[pairs["ANO_next"] < test_year].copy()
    test = pairs[pairs["ANO_next"] == test_year].copy()
    return train, test


def prepare_Xy(df: pd.DataFrame) -> tuple:
    X = df[FEATURES]
    y = df[TARGET_COL]
    return X, y
