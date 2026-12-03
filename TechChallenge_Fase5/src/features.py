"""
Feature engineering for the Passos Mágicos ML pipeline.

Two framings coexist on purpose (see docs/architecture.md):

1) ANÁLISE — alvo LONGITUDINAL (ano t -> t+1): usado apenas para DEMONSTRAR,
   com honestidade, que prever o IPV do ano seguinte NÃO é aprendível com estes
   dados (AUC ~0.5 no teste). É o achado científico central.

2) DEPLOY — alvo do MESMO ANO (target_ipv_alto = IPV>=7): o modelo efetivamente
   registrado/servido. Assumido como ferramenta DESCRITIVA de TRIAGEM do estado
   atual do aluno (consolida os indicadores num flag único), NÃO como previsão.
   A circularidade (o IPV se correlaciona com seus próprios indicadores) é
   reconhecida: o valor é operacional (flag de triagem + ciclo MLOps), não
   descoberta preditiva nova.
"""
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler, OrdinalEncoder
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer


# Canonical column names (underscore, no spaces — Delta Lake safe).
# The raw CSV ships "Ano ingresso"; data.normalize_columns() renames it.
NUMERIC_FEATURES = ["Idade", "Ano_ingresso", "IAA", "IEG", "IPS", "IPP",
                    "IDA", "IAN", "Defasagem"]
CATEGORICAL_FEATURES = ["Fase", "Gênero"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

INDICATORS = ["IAA", "IEG", "IPS", "IPP", "IDA", "IAN", "IPV"]
IPV_HIGH_THRESHOLD = 7.0

# Deployed (same-year) target — already present in the source CSV.
TARGET_CURRENT = "target_ipv_alto"       # IPV(t) >= 7
# Analysis (longitudinal) targets, built here.
TARGET_NEXT = "target_next"              # IPV(t+1) >= 7
CURRENT_LABEL_COL = "target_atual"       # IPV(t) >= 7 (persistence baseline)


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


# --------------------------------------------------------------------------
# DEPLOY framing — same-year triage dataset
# --------------------------------------------------------------------------
def split_by_year_current(df: pd.DataFrame,
                          test_year: int = 2025) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Temporal split for the same-year triage model (train < test_year)."""
    train = df[df["ANO"] < test_year].copy()
    test = df[df["ANO"] == test_year].copy()
    return train, test


def prepare_Xy_current(df: pd.DataFrame) -> tuple:
    return df[FEATURES], df[TARGET_CURRENT]


# --------------------------------------------------------------------------
# ANÁLISE framing — longitudinal pairs (to show forecasting is NOT learnable)
# --------------------------------------------------------------------------
def build_longitudinal_pairs(df: pd.DataFrame) -> pd.DataFrame:
    """Build (ano t -> ano t+1) pairs: features from t, IPV target from t+1."""
    current = df[["RA", "ANO", "IPV"] + FEATURES].copy()
    current = current.rename(columns={"ANO": "ANO_t", "IPV": "IPV_t"})
    current["ANO_next"] = current["ANO_t"] + 1

    nxt = df[["RA", "ANO", "IPV"]].rename(
        columns={"ANO": "ANO_next", "IPV": "IPV_next"})

    pairs = current.merge(nxt, on=["RA", "ANO_next"], how="inner")
    pairs[CURRENT_LABEL_COL] = (pairs["IPV_t"] >= IPV_HIGH_THRESHOLD).astype(int)
    pairs[TARGET_NEXT] = (pairs["IPV_next"] >= IPV_HIGH_THRESHOLD).astype(int)

    cols = (["RA", "ANO_t", "ANO_next"] + FEATURES
            + ["IPV_t", "IPV_next", CURRENT_LABEL_COL, TARGET_NEXT])
    return pairs[cols].reset_index(drop=True)


def split_pairs(pairs: pd.DataFrame,
                test_year: int = 2025) -> tuple[pd.DataFrame, pd.DataFrame]:
    train = pairs[pairs["ANO_next"] < test_year].copy()
    test = pairs[pairs["ANO_next"] == test_year].copy()
    return train, test
