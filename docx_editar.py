"""Edita o currículo em Word do próprio usuário mudando só o necessário.

O arquivo original é mantido, então a fonte, o tamanho, o espaçamento, as cores e
os marcadores continuam exatamente como a pessoa deixou. Novos parágrafos são
cópias de um parágrafo vizinho, só com o texto trocado.
"""
import base64
import copy
import io
import re

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.text.run import Run

from orientacao import pedir_edicoes_docx

MAX_EDICOES = 12
MAX_TEXTO_EDICAO = 700


def _paragrafos(doc):
    """Todos os parágrafos do documento, na ordem, inclusive os de dentro de tabelas."""
    achados, vistos = [], []

    def visitar(elemento, pai):
        for el in elemento.iterchildren():
            if el.tag == qn("w:p"):
                achados.append(Paragraph(el, pai))
            elif el.tag == qn("w:tbl"):
                for linha in Table(el, pai).rows:
                    for cel in linha.cells:
                        if any(cel._tc is v for v in vistos):  # célula mesclada aparece repetida
                            continue
                        vistos.append(cel._tc)
                        visitar(cel._tc, cel)

    visitar(doc.element.body, doc)
    return achados


def _definir_texto(p, texto):
    """Troca o texto do parágrafo mantendo a formatação do trecho principal."""
    runs = list(p._p.iter(qn("w:r")))
    principal = max(runs, key=lambda r: len("".join(r.itertext()))) if runs else None
    if principal is not None and principal.getparent() is not p._p:
        p._p.append(principal)  # estava dentro de um link: sobe para o parágrafo
    for filho in list(p._p):
        if filho.tag == qn("w:pPr") or filho is principal:
            continue
        p._p.remove(filho)
    if principal is None:
        p.add_run(texto)
    else:
        Run(principal, p).text = texto


def _numeros(s):
    return set(re.findall(r"\d+", s or ""))


NIVEIS = r"b[áa]sic[oa]|intermedi[áa]ri[oa]|avan[çc]ad[oa]|fluente|cursando|em andamento|previs[ãa]o|incomplet[oa]|trancad[oa]"


def _apaga_nivel(antes, depois, pedido):
    """True se a edição tira um nível ou a situação de um curso sem a pessoa ter pedido."""
    antes, depois = antes.lower(), depois.lower()
    do_pedido = set(re.findall(r"\w{4,}", pedido.lower()))
    for trecho in re.split(r"[·•;,|]", antes):  # cada item de uma lista de habilidades
        for nivel in re.findall(NIVEIS, trecho):
            if depois.count(nivel) >= antes.count(nivel) or trecho.strip() in depois:
                continue
            if not do_pedido & (set(re.findall(r"\w{4,}", trecho)) - {"nível", "curso"}):
                return True
    return False


def editar_docx(dados, vaga, sugestoes, pedido):
    doc = Document(io.BytesIO(dados))
    paras = _paragrafos(doc)
    visiveis = [(i, p.text.strip()) for i, p in enumerate(paras) if p.text.strip()]
    if not visiveis:
        raise ValueError("documento sem texto")
    validos = {i for i, _ in visiveis}
    original = "\n".join(t for _, t in visiveis)
    numerado = "\n".join(f"[{i}] {t}" for i, t in visiveis)

    resposta = pedir_edicoes_docx(numerado, vaga, sugestoes, pedido)

    avisos = [str(a) for a in (resposta.get("avisos") or []) if isinstance(a, str)][:6]
    edicoes = resposta.get("edicoes")
    edicoes = edicoes if isinstance(edicoes, list) else []
    permitidos = _numeros(original) | _numeros(pedido)

    mudancas, ultimo_inserido, recusadas = [], {}, 0
    for e in edicoes[:MAX_EDICOES]:
        try:
            tipo = e.get("tipo")
            indice = int(e.get("indice"))
            texto = str(e.get("texto") or "").strip()
        except (AttributeError, TypeError, ValueError):
            recusadas += 1
            continue
        if indice not in validos or not texto or len(texto) > MAX_TEXTO_EDICAO:
            recusadas += 1
            continue
        if not _numeros(texto) <= permitidos:  # número que a pessoa nunca escreveu
            recusadas += 1
            continue
        alvo = paras[indice]
        if tipo == "substituir":
            antes = alvo.text.strip()
            if antes == texto:
                continue
            if _apaga_nivel(antes, texto, pedido):
                avisos.append(f'Não apliquei uma mudança que tirava o nível ou a situação de: "{antes}".')
                continue
            _definir_texto(alvo, texto)
            mudancas.append({"antes": antes, "depois": texto})
        elif tipo == "inserir_depois":
            try:
                modelo_i = int(e.get("modelo", indice))
            except (TypeError, ValueError):
                modelo_i = indice
            modelo = paras[modelo_i] if modelo_i in validos else alvo
            novo = copy.deepcopy(modelo._p)
            ancora = ultimo_inserido.get(indice, alvo._p)
            ancora.addnext(novo)
            ultimo_inserido[indice] = novo
            _definir_texto(Paragraph(novo, alvo._parent), texto)
            mudancas.append({"antes": "", "depois": texto})
        else:
            recusadas += 1

    if recusadas:
        avisos.append("Deixei de aplicar algumas mudanças porque não tinham como ser feitas com segurança sem inventar informação.")

    saida = io.BytesIO()
    doc.save(saida)
    return {
        "modo": "docx",
        "avisos": avisos,
        "mudancas": mudancas,
        "arquivo_b64": base64.b64encode(saida.getvalue()).decode("ascii"),
    }
