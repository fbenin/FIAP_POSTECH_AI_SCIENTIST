"""
Data loading and validation utilities for the Passos Mágicos ML pipeline.
"""
import pandas as pd
import numpy as np
from pyspark.sql import SparkSession

from features import (FEATURES, NUMERIC_FEATURES, CATEGORICAL_FEATURES,
                      INDICATORS)


# Raw CSV columns that must be renamed (Delta Lake rejects spaces in names).
COLUMN_RENAME = {"Ano ingresso": "Ano_ingresso"}

# Columns required in the RAW table, before building longitudinal pairs.
RAW_REQUIRED = ["RA", "ANO", "Fase", "Idade", "Gênero", "Ano_ingresso",
                "IAA", "IEG", "IPS", "IPP", "IDA", "IAN", "IPV", "Defasagem"]


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Rename raw columns to the canonical (Delta-safe) names."""
    rename = {c: c.replace(" ", "_") for c in df.columns if " " in c}
    return df.rename(columns=rename)


def load_table(table_name: str, spark: SparkSession) -> pd.DataFrame:
    return normalize_columns(spark.read.table(table_name).toPandas())


def validate_schema(df: pd.DataFrame) -> dict:
    """Check required columns, nulls and value ranges. Returns a report dict."""
    report = {"missing_cols": [], "null_pct": {}, "range_issues": []}

    for col in RAW_REQUIRED:
        if col not in df.columns:
            report["missing_cols"].append(col)

    for col in NUMERIC_FEATURES:
        if col in df.columns:
            pct = df[col].isnull().mean() * 100
            report["null_pct"][col] = round(pct, 1)

    ranges = {"IAA": (0, 10), "IEG": (0, 10), "IPS": (0, 10),
              "IDA": (0, 10), "IAN": (0, 10), "IPP": (0, 10), "IPV": (0, 10),
              "Idade": (5, 35), "Defasagem": (-5, 5)}
    for col, (lo, hi) in ranges.items():
        if col in df.columns:
            out = df[(df[col] < lo) | (df[col] > hi)][col].count()
            if out > 0:
                report["range_issues"].append(
                    f"{col}: {out} values outside [{lo},{hi}]")

    return report


def check_duplicates(df: pd.DataFrame) -> int:
    return df.duplicated(subset=["RA", "ANO"]).sum()
