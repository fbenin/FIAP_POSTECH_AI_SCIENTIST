"""
Feature engineering for Passos Mágicos ML pipeline.
All transformations are reproducible and free of data leakage.
"""
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler, OrdinalEncoder
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer


NUMERIC_FEATURES = ["Idade", "Ano ingresso", "IAA", "IEG", "IPS", "IPP",
                    "IDA", "IAN", "Defasagem"]
CATEGORICAL_FEATURES = ["Fase", "Gênero"]
TARGET_COL = "target_ipv_alto"

FASE_ORDER = ["Alfa", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9",
              "10", "11", "12", "13"]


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
    return NUMERIC_FEATURES + CATEGORICAL_FEATURES


def split_by_year(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Temporal split: train 2022-2023, val 2024, test 2025."""
    train = df[df["ANO"] <= 2023].copy()
    val   = df[df["ANO"] == 2024].copy()
    test  = df[df["ANO"] == 2025].copy()
    return train, val, test


def prepare_Xy(df: pd.DataFrame) -> tuple:
    X = df[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
    y = df[TARGET_COL]
    return X, y
