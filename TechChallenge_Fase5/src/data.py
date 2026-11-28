"""
Data loading and validation utilities for Passos Mágicos ML pipeline.
"""
import pandas as pd
import numpy as np
from pyspark.sql import SparkSession


REQUIRED_FEATURES = ["Fase", "Idade", "Gênero", "Ano ingresso",
                     "IAA", "IEG", "IPS", "IDA", "IAN", "Defasagem"]
TARGET_COL = "target_ipv_alto"
NUMERIC_FEATURES = ["Idade", "Ano ingresso", "IAA", "IEG", "IPS", "IPP",
                    "IDA", "IAN", "Defasagem"]
CATEGORICAL_FEATURES = ["Fase", "Gênero"]


def load_table(table_name: str, spark: SparkSession) -> pd.DataFrame:
    return spark.read.table(table_name).toPandas()


def validate_schema(df: pd.DataFrame) -> dict:
    """Check required columns, nulls and value ranges. Returns a report dict."""
    report = {"missing_cols": [], "null_pct": {}, "range_issues": []}

    for col in REQUIRED_FEATURES + [TARGET_COL]:
        if col not in df.columns:
            report["missing_cols"].append(col)

    for col in NUMERIC_FEATURES:
        if col in df.columns:
            pct = df[col].isnull().mean() * 100
            report["null_pct"][col] = round(pct, 1)

    # Plausible ranges
    ranges = {"IAA": (0, 10), "IEG": (0, 10), "IPS": (0, 10),
              "IDA": (0, 10), "IAN": (0, 10), "IPP": (0, 10),
              "Idade": (5, 35), "Defasagem": (-5, 5)}
    for col, (lo, hi) in ranges.items():
        if col in df.columns:
            out = df[(df[col] < lo) | (df[col] > hi)][col].count()
            if out > 0:
                report["range_issues"].append(f"{col}: {out} values outside [{lo},{hi}]")

    return report


def check_duplicates(df: pd.DataFrame) -> int:
    return df.duplicated(subset=["RA", "ANO"]).sum()
