"""
Tests for input validation in the predict module.
Run with: python -m pytest tests/ -v
"""
import sys
import os
import pytest
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from predict import validate_input, REQUIRED_INPUT_COLS


VALID_INPUT = {
    "Idade": 14, "Ano ingresso": 2020, "IAA": 7.5, "IEG": 8.0,
    "IPS": 6.5, "IPP": 7.0, "IDA": 7.2, "IAN": 10.0, "Defasagem": 0,
    "Fase": "5", "Gênero": "Menino",
}


def test_valid_input_returns_dataframe():
    df = validate_input(VALID_INPUT)
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 1


def test_missing_required_field_raises():
    bad = {k: v for k, v in VALID_INPUT.items() if k != "IAA"}
    with pytest.raises(ValueError, match="ausentes"):
        validate_input(bad)


def test_non_numeric_value_raises():
    bad = {**VALID_INPUT, "IAA": "abc"}
    with pytest.raises(ValueError, match="numérico"):
        validate_input(bad)


def test_all_required_columns_present():
    df = validate_input(VALID_INPUT)
    for col in REQUIRED_INPUT_COLS:
        assert col in df.columns


def test_extra_fields_are_ignored():
    extra = {**VALID_INPUT, "coluna_estranha": 999}
    df = validate_input(extra)
    assert "coluna_estranha" not in df.columns
