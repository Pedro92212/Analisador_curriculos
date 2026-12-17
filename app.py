import tempfile
from dataclasses import asdict
import streamlit as st
from extracao import extrair_texto
from analise import analisar_curriculo
from modelos import Candidato
from banco import salvar, listar
from vaga import comparar_com_vaga

st.title("Analisador de Currículos")

arquivo = st.file_uploader("Envie um currículo em PDF", type="pdf")

if arquivo is not None:
    if st.session_state.get("arquivo_atual") != arquivo.name:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(arquivo.read())
            caminho = tmp.name

        with st.spinner("Analisando..."):
            texto = extrair_texto(caminho)
            st.session_state["candidato"] = Candidato(**analisar_curriculo(texto))
            salvar(st.session_state["candidato"])
            st.session_state["arquivo_atual"] = arquivo.name

    candidato = st.session_state["candidato"]

    st.header(candidato.nome)
    st.write(candidato.resumo)

    st.subheader("Habilidades")
    st.write(", ".join(candidato.habilidades))

    st.subheader("Experiências")
    for exp in candidato.experiencias:
        st.write(f"**{exp['cargo']}** - {exp['empresa']} ({exp['periodo']})")

    st.subheader("Formação")
    for f in candidato.formacao:
        st.write(f"{f['curso']} - {f['instituicao']} ({f['conclusao']})")

    st.divider()
    st.subheader("Comparar com uma vaga")
    vaga = st.text_area("Cole a descrição da vaga")
    if st.button("Avaliar") and vaga:
        with st.spinner("Avaliando..."):
            dados = asdict(candidato)
            for campo in ("nome", "email", "telefones"):
                dados.pop(campo, None)
            r = comparar_com_vaga(dados, vaga)
        st.metric("Nota", f"{r['nota']}/100")
        st.write("**Pontos fortes:** " + ", ".join(r["pontos_fortes"]))
        st.write("**Lacunas:** " + ", ".join(r["lacunas"]))
        st.write(r["justificativa"])

st.divider()
st.subheader("Já analisados")
for id_, nome, email in listar():
    st.write(f"{id_} - {nome} ({email})")