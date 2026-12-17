import os
import tempfile
from dataclasses import asdict
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from extracao import extrair_texto
from analise import analisar_curriculo
from modelos import Candidato
from vaga import comparar_com_vaga
from orientacao import orientar_candidato
from banco import salvar, salvar_avaliacao, listar_avaliacoes

app = FastAPI()


@app.get("/")
def inicio():
    return FileResponse("index.html")


@app.get("/candidato")
def pagina_candidato():
    return FileResponse("candidato.html")


@app.get("/api/candidatos")
def candidatos():
    return listar_avaliacoes()


@app.post("/api/analisar")
def analisar(
    vaga_titulo: str = Form(...),
    vaga_texto: str = Form(...),
    arquivo: UploadFile = File(...),
):
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(arquivo.file.read())
        caminho = tmp.name
    try:
        texto = extrair_texto(caminho)
        if not texto.strip():
            raise HTTPException(400, "Não consegui ler texto desse PDF (talvez seja escaneado).")
        candidato = Candidato(**analisar_curriculo(texto))
        salvar(candidato)

        dados = asdict(candidato)
        for campo in ("nome", "email", "telefones"):
            dados.pop(campo, None)
        r = comparar_com_vaga(dados, vaga_texto)

        novo_id = salvar_avaliacao(vaga_titulo, vaga_texto, candidato, r)
        return {"id": novo_id, "nome": candidato.nome, "nota": int(r["nota"])}
    except HTTPException:
        raise
    except Exception as erro:
        raise HTTPException(500, f"Erro ao analisar: {erro}")
    finally:
        os.remove(caminho)


@app.post("/api/orientar")
def orientar(vaga_texto: str = Form(...), arquivo: UploadFile = File(...)):
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(arquivo.file.read())
        caminho = tmp.name
    try:
        texto = extrair_texto(caminho)
        if not texto.strip():
            raise HTTPException(400, "Não consegui ler texto desse PDF (talvez seja escaneado).")
        return orientar_candidato(texto, vaga_texto)
    except HTTPException:
        raise
    except Exception as erro:
        raise HTTPException(500, f"Erro ao analisar: {erro}")
    finally:
        os.remove(caminho)