"""
App de consumo — Triagem IPV (Passos Mágicos)

Cliente leve (Streamlit) que consome o modelo de TRIAGEM descritiva exportado
do Databricks (.pkl). Recebe os indicadores do ano atual de um aluno e devolve
um flag de IPV alto/baixo + probabilidade, com disclaimer de uso responsável.

NÃO é previsão de futuro. Ver docs/architecture.md.

Como rodar:
    pip install -r app/requirements.txt
    # coloque o modelo exportado em app/model/model.pkl (ver README)
    streamlit run app/app.py
"""
from pathlib import Path
import joblib
import pandas as pd
import streamlit as st

MODEL_PATH = Path(__file__).parent / "model" / "model.pkl"

NUMERIC_FEATURES = ["Idade", "Ano_ingresso", "IAA", "IEG", "IPS", "IPP",
                    "IDA", "IAN", "Defasagem"]
CATEGORICAL_FEATURES = ["Fase", "Gênero"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

FASES = ["Alfa", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9",
         "10", "11", "12", "13"]
GENEROS = ["Menino", "Menina"]

st.set_page_config(page_title="Triagem IPV — Passos Mágicos", page_icon="🎓")


@st.cache_resource
def load_model():
    if not MODEL_PATH.exists():
        return None
    return joblib.load(MODEL_PATH)


def validate(data: dict) -> tuple[pd.DataFrame | None, str | None]:
    """Valida e coage uma requisição. Retorna (df, erro)."""
    missing = [c for c in FEATURES if c not in data or data[c] in (None, "")]
    if missing:
        return None, f"Campos obrigatórios ausentes: {missing}"
    df = pd.DataFrame([data])
    for col in NUMERIC_FEATURES:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        if df[col].isna().any():
            return None, f"Valor inválido para '{col}': deve ser numérico."
    return df[FEATURES], None


st.title("🎓 Triagem IPV — Passos Mágicos")
st.caption(
    "Ferramenta de **triagem descritiva** do estado atual do aluno. "
    "Consolida os indicadores do ano corrente num flag de IPV alto/baixo "
    "(ponto de virada ≥ 7) para apoiar a priorização de acompanhamento."
)

model = load_model()
if model is None:
    st.error(
        "Modelo não encontrado em `app/model/model.pkl`. "
        "Exporte o modelo do Databricks (ver README) e coloque o arquivo nessa pasta."
    )
    st.stop()

with st.form("triagem"):
    st.subheader("Indicadores do ano atual")
    c1, c2, c3 = st.columns(3)
    with c1:
        iaa = st.number_input("IAA — autoavaliação", 0.0, 10.0, 7.0, 0.1)
        ieg = st.number_input("IEG — engajamento", 0.0, 10.0, 7.0, 0.1)
        ips = st.number_input("IPS — psicossocial", 0.0, 10.0, 7.0, 0.1)
    with c2:
        ipp = st.number_input("IPP — psicopedagógico", 0.0, 10.0, 7.0, 0.1)
        ida = st.number_input("IDA — desempenho acadêmico", 0.0, 10.0, 7.0, 0.1)
        ian = st.number_input("IAN — adequação de nível", 0.0, 10.0, 10.0, 0.1)
    with c3:
        idade = st.number_input("Idade", 5, 35, 14, 1)
        ano_ing = st.number_input("Ano de ingresso", 2010, 2026, 2020, 1)
        defasagem = st.number_input("Defasagem", -5, 5, 0, 1)

    c4, c5 = st.columns(2)
    with c4:
        fase = st.selectbox("Fase", FASES, index=FASES.index("5"))
    with c5:
        genero = st.selectbox("Gênero", GENEROS)

    enviar = st.form_submit_button("Avaliar triagem")

if enviar:
    entrada = {
        "Idade": idade, "Ano_ingresso": ano_ing, "IAA": iaa, "IEG": ieg,
        "IPS": ips, "IPP": ipp, "IDA": ida, "IAN": ian, "Defasagem": defasagem,
        "Fase": fase, "Gênero": genero,
    }
    df, erro = validate(entrada)
    if erro:
        st.error(erro)
    else:
        pred = int(model.predict(df)[0])
        proba = float(model.predict_proba(df)[0][1])
        if pred == 1:
            st.success("**IPV alto no estado atual** — trajetória de ponto de virada.")
        else:
            st.warning("**IPV baixo no estado atual** — acompanhamento recomendado.")
        st.metric("Probabilidade de IPV alto", f"{proba:.1%}")
        st.progress(proba)
        st.info(
            "⚠️ Flag **descritivo** do estado atual (triagem), não previsão de futuro. "
            "Sinal de apoio pedagógico — não substitui a avaliação da equipe da associação."
        )
        with st.expander("Entrada enviada ao modelo"):
            st.dataframe(df)
