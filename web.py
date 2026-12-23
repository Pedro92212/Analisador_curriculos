import json
import os
import re
import tempfile
import time
from collections import defaultdict, deque

import pdfplumber
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response

from extracao import extrair_texto
from orientacao import orientar_candidato, reescrever_curriculo
from pdf_curriculo import gerar_pdf
from pdf_plano import gerar_plano_pdf
from docx_texto import extrair_texto_docx
from docx_editar import editar_docx
from pdf_estilo import estilo_do_pdf

# Versão pública: só a página do candidato. Nada é gravado em banco de dados
# e o painel do recrutador NÃO é servido aqui.
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

MAX_PDF = 5 * 1024 * 1024      # 5 MB
MAX_PAGINAS = 8
MAX_VAGA = 6000                # caracteres
MAX_TEXTO = 20000              # caracteres do currículo enviados à IA
POR_HORA = int(os.getenv("LIMITE_POR_HORA", "5"))
POR_HORA_REESCRITA = int(os.getenv("LIMITE_REESCRITA_HORA", "10"))
MAX_PEDIDO = 1000
MAX_JSON = 30000
POR_DIA_TOTAL = int(os.getenv("LIMITE_DIA_TOTAL", "100"))

# controle de uso na memória (zera quando o servidor reinicia)
visitas = defaultdict(deque)
contagem_dia = {"dia": "", "n": 0}


def limpar_texto(texto: str) -> str:
    # Tira links deste próprio site. Eles aparecem no rodapé de PDFs que foram
    # salvos pelo navegador e a IA acabava copiando o link para o contato.
    return re.sub(r"https?://\S*onrender\.com\S*", "", texto, flags=re.I)


def ip_do_visitante(request: Request) -> str:
    encaminhado = request.headers.get("x-forwarded-for")
    if encaminhado:
        return encaminhado.split(",")[0].strip()
    return request.client.host if request.client else "desconhecido"


def checar_limites(ip: str, grupo: str = "analise", limite: int = None):
    if limite is None:
        limite = POR_HORA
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
    fila = visitas[(grupo, ip)]
    while fila and agora - fila[0] > 3600:
        fila.popleft()
    if len(fila) >= limite:
        tipo = "análises" if grupo == "analise" else "pedidos de reescrita"
        raise HTTPException(429, f"Você já fez {limite} {tipo} na última hora. Tente de novo mais tarde.")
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


@app.get("/og.png")
def imagem_previa():
    # imagem que aparece quando o link é compartilhado (LinkedIn, WhatsApp etc.)
    return FileResponse("og.png", media_type="image/png")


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
    nome_arquivo = (arquivo.filename or "").lower()
    eh_pdf = dados.startswith(b"%PDF")
    eh_docx = dados.startswith(b"PK") and nome_arquivo.endswith(".docx")
    if not (eh_pdf or eh_docx):
        if dados.startswith(b"\xd0\xcf\x11\xe0"):
            raise HTTPException(400, "Esse arquivo é de um Word antigo (.doc). Salve como .docx ou PDF e envie de novo.")
        raise HTTPException(400, "Envie um arquivo PDF ou Word (.docx).")

    checar_limites(ip_do_visitante(request))

    caminho = None
    if eh_pdf:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(dados)
            caminho = tmp.name
    try:
        if eh_pdf:
            try:
                with pdfplumber.open(caminho) as pdf:
                    paginas = len(pdf.pages)
            except Exception:
                raise HTTPException(400, "Não consegui abrir esse PDF.")
            if paginas > MAX_PAGINAS:
                raise HTTPException(400, f"O PDF tem mais de {MAX_PAGINAS} páginas. Envie um currículo mais enxuto.")
            texto = limpar_texto(extrair_texto(caminho))
        else:
            try:
                texto = limpar_texto(extrair_texto_docx(dados))
            except Exception:
                raise HTTPException(400, "Não consegui abrir esse arquivo Word.")
        if not texto.strip():
            raise HTTPException(400, "Não consegui ler texto desse arquivo (talvez seja escaneado).")

        resultado = orientar_candidato(texto[:MAX_TEXTO], vaga_texto)
        # o texto volta só para o navegador da própria pessoa; o servidor não guarda nada
        resultado["texto_curriculo"] = texto[:MAX_TEXTO]
        return resultado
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
        if caminho:
            os.remove(caminho)


@app.post("/api/reescrever")
def reescrever(
    request: Request,
    vaga_texto: str = Form(...),
    curriculo_texto: str = Form(...),
    sugestoes: str = Form(""),
    atual: str = Form(""),
    pedido: str = Form(""),
    pedidos: str = Form(""),
    arquivo: UploadFile = File(None),
):
    if not curriculo_texto.strip() or len(curriculo_texto) > MAX_TEXTO + 1000:
        raise HTTPException(400, "Não encontrei o texto do currículo. Faça a análise de novo.")
    if len(vaga_texto) > MAX_VAGA:
        raise HTTPException(400, "A descrição da vaga é longa demais.")
    if len(pedido) > MAX_PEDIDO or len(pedidos) > MAX_PEDIDO * 5:
        raise HTTPException(400, f"O pedido é longo demais (máximo de {MAX_PEDIDO} caracteres).")
    if len(sugestoes) > MAX_JSON or len(atual) > MAX_JSON:
        raise HTTPException(400, "Os dados enviados são grandes demais.")

    # O arquivo original volta junto só para podermos manter o visual dele
    # (fonte, tamanho, espaçamento). O servidor não guarda nada.
    dados, tipo = None, None
    if arquivo is not None and arquivo.filename:
        lido = arquivo.file.read(MAX_PDF + 1)
        if len(lido) > MAX_PDF:
            raise HTTPException(413, "O arquivo é grande demais (máximo de 5 MB).")
        if lido.startswith(b"%PDF"):
            dados, tipo = lido, "pdf"
        elif lido.startswith(b"PK") and arquivo.filename.lower().endswith(".docx"):
            dados, tipo = lido, "docx"

    checar_limites(ip_do_visitante(request), "reescrita", POR_HORA_REESCRITA)

    try:
        if tipo == "docx":
            # edita o próprio Word da pessoa: o visual fica exatamente igual
            return editar_docx(dados, vaga_texto.strip(), sugestoes, (pedidos or pedido).strip())
        resultado = reescrever_curriculo(
            curriculo_texto, vaga_texto.strip(), sugestoes, atual, pedido.strip()
        )
        if tipo == "pdf":
            resultado["estilo"] = estilo_do_pdf(dados)  # fonte, tamanhos e margens do PDF original
        return resultado
    except Exception as erro:
        print("Erro na reescrita:", type(erro).__name__)
        mensagem = str(erro)
        if "429" in mensagem or "RESOURCE_EXHAUSTED" in mensagem:
            raise HTTPException(503, "O limite de uso da IA acabou por agora. Tente de novo mais tarde.")
        if "503" in mensagem or "UNAVAILABLE" in mensagem:
            raise HTTPException(503, "A IA está sobrecarregada. Tente de novo em alguns minutos.")
        raise HTTPException(500, "Não consegui montar o currículo agora. Tente de novo em instantes.")


@app.post("/api/curriculo-pdf")
def curriculo_pdf(cv: str = Form(...)):
    # Gera o PDF aqui no servidor: sem cabeçalho nem rodapé (data, horário, título).
    # Não usa a IA e não guarda nada; o currículo vem do navegador e volta como PDF.
    if len(cv) > MAX_JSON:
        raise HTTPException(400, "Os dados enviados são grandes demais.")
    try:
        dados = json.loads(cv)
        if not isinstance(dados, dict):
            raise ValueError
        pdf = gerar_pdf(dados, dados.get("estilo"))
    except Exception:
        raise HTTPException(400, "Não consegui montar o PDF.")
    return Response(pdf, media_type="application/pdf")


@app.post("/api/plano-pdf")
def plano_pdf(dados: str = Form(...)):
    # PDF do plano de melhoria, gerado aqui: sem cabeçalho nem rodapé (data, horário, título).
    # Não usa a IA e não guarda nada; os dados vêm do navegador e voltam como PDF.
    if len(dados) > MAX_JSON * 2:
        raise HTTPException(400, "Os dados enviados são grandes demais.")
    try:
        conteudo = json.loads(dados)
        if not isinstance(conteudo, dict):
            raise ValueError
        pdf = gerar_plano_pdf(conteudo)
    except Exception:
        raise HTTPException(400, "Não consegui montar o PDF.")
    return Response(pdf, media_type="application/pdf")
