import os
import tempfile
import time
from collections import defaultdict, deque

import pdfplumber
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse

from extracao import extrair_texto
from orientacao import orientar_candidato

# Versão pública: só a página do candidato. Nada é gravado em banco de dados
# e o painel do recrutador NÃO é servido aqui.
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

MAX_PDF = 5 * 1024 * 1024      # 5 MB
MAX_PAGINAS = 8
MAX_VAGA = 6000                # caracteres
MAX_TEXTO = 20000              # caracteres do currículo enviados à IA
POR_HORA = int(os.getenv("LIMITE_POR_HORA", "5"))
POR_DIA_TOTAL = int(os.getenv("LIMITE_DIA_TOTAL", "100"))

# controle de uso na memória (zera quando o servidor reinicia)
visitas = defaultdict(deque)
contagem_dia = {"dia": "", "n": 0}


def ip_do_visitante(request: Request) -> str:
    encaminhado = request.headers.get("x-forwarded-for")
    if encaminhado:
        return encaminhado.split(",")[0].strip()
    return request.client.host if request.client else "desconhecido"


def checar_limites(ip: str):
    agora = time.time()
    hoje = time.strftime("%Y-%m-%d")
    if contagem_dia["dia"] != hoje:
        contagem_dia["dia"] = hoje
        contagem_dia["n"] = 0
    if contagem_dia["n"] >= POR_DIA_TOTAL:
        raise HTTPException(503, "O limite de análises de hoje foi atingido. Tente de novo amanhã.")
    if len(visitas) > 5000:
        for chave in [k for k, v in visitas.items() if not v]:
            del visitas[chave]
    fila = visitas[ip]
    while fila and agora - fila[0] > 3600:
        fila.popleft()
    if len(fila) >= POR_HORA:
        raise HTTPException(429, f"Você já fez {POR_HORA} análises na última hora. Tente de novo mais tarde.")
    fila.append(agora)
    contagem_dia["n"] += 1


@app.get("/")
def inicio():
    return FileResponse("candidato.html")


@app.get("/candidato")
def candidato():
    return FileResponse("candidato.html")


@app.get("/privacidade")
def privacidade():
    return FileResponse("privacidade.html")


@app.get("/saude")
def saude():
    return {"status": "ok"}


@app.post("/api/orientar")
def orientar(
    request: Request,
    vaga_texto: str = Form(...),
    aceite: str = Form(""),
    arquivo: UploadFile = File(...),
):
    if not aceite:
        raise HTTPException(400, "Marque a caixa de concordância com a política de privacidade.")
    vaga_texto = vaga_texto.strip()
    if len(vaga_texto) < 20:
        raise HTTPException(400, "A descrição da vaga está curta demais. Cole o anúncio completo.")
    if len(vaga_texto) > MAX_VAGA:
        raise HTTPException(400, f"A descrição da vaga é longa demais (máximo de {MAX_VAGA} caracteres).")

    dados = arquivo.file.read(MAX_PDF + 1)
    if len(dados) > MAX_PDF:
        raise HTTPException(413, "O PDF é grande demais (máximo de 5 MB).")
    if not dados.startswith(b"%PDF"):
        raise HTTPException(400, "O arquivo enviado não parece ser um PDF.")

    checar_limites(ip_do_visitante(request))

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(dados)
        caminho = tmp.name
    try:
        try:
            with pdfplumber.open(caminho) as pdf:
                paginas = len(pdf.pages)
        except Exception:
            raise HTTPException(400, "Não consegui abrir esse PDF.")
        if paginas > MAX_PAGINAS:
            raise HTTPException(400, f"O PDF tem mais de {MAX_PAGINAS} páginas. Envie um currículo mais enxuto.")

        texto = extrair_texto(caminho)
        if not texto.strip():
            raise HTTPException(400, "Não consegui ler texto desse PDF (talvez seja escaneado).")

        return orientar_candidato(texto[:MAX_TEXTO], vaga_texto)
    except HTTPException:
        raise
    except Exception as erro:
        # registra só o tipo do erro, nunca o conteúdo do currículo
        print("Erro na análise:", type(erro).__name__)
        mensagem = str(erro)
        if "429" in mensagem or "RESOURCE_EXHAUSTED" in mensagem:
            raise HTTPException(503, "O limite de uso da IA acabou por agora. Tente de novo mais tarde.")
        if "503" in mensagem or "UNAVAILABLE" in mensagem:
            raise HTTPException(503, "A IA está sobrecarregada. Tente de novo em alguns minutos.")
        raise HTTPException(500, "Não consegui analisar agora. Tente de novo em instantes.")
    finally:
        os.remove(caminho)
