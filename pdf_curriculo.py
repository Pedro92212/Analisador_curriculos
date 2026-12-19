"""Gera o PDF do currículo melhorado direto no servidor.

Como o arquivo é criado aqui, e não pela impressão do navegador, não existe
cabeçalho nem rodapé: nada de data, horário, título ou endereço da página.
O texto fica selecionável, o que ajuda nos sistemas de triagem (ATS).

Se receber o "estilo" do PDF original (fonte, tamanhos, espaçamento e margens),
usa esse visual, para o novo currículo ficar parecido com o que a pessoa já usava.
"""
import io
import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    HRFlowable, KeepTogether, ListFlowable, ListItem, Paragraph,
    SimpleDocTemplate, Spacer, Table, TableStyle,
)

FAMILIAS = {
    "Helvetica": ("Helvetica", "Helvetica-Bold"),
    "Times": ("Times-Roman", "Times-Bold"),
    "Courier": ("Courier", "Courier-Bold"),
}
PADRAO = {
    "familia": "Helvetica", "base": 10.0, "entrelinha": 13.5,
    "margem_esq": 51.0, "margem_dir": 51.0, "margem_topo": 45.0, "margem_baixo": 45.0,
    "nome": 20.0, "titulo": 9.5, "titulo_maiusculo": True, "regua": True, "cor_titulo": None,
}
INK = colors.HexColor("#111111")
MUTE = colors.HexColor("#444444")
LINHA = colors.HexColor("#999999")


def _estilo_seguro(estilo):
    """Aceita só valores razoáveis, para um PDF estranho não gerar um currículo estranho."""
    e = dict(PADRAO)
    if not isinstance(estilo, dict):
        return e

    def numero(chave, minimo, maximo):
        try:
            e[chave] = max(minimo, min(maximo, float(estilo[chave])))
        except (KeyError, TypeError, ValueError):
            pass

    if estilo.get("familia") in FAMILIAS:
        e["familia"] = estilo["familia"]
    numero("base", 8, 13)
    numero("entrelinha", 9.5, 22)
    numero("margem_esq", 28, 90)
    numero("margem_dir", 28, 90)
    numero("margem_topo", 28, 90)
    numero("margem_baixo", 28, 90)
    numero("nome", 14, 32)
    numero("titulo", 8, 16)
    e["entrelinha"] = max(e["entrelinha"], e["base"] * 1.1)
    for chave in ("titulo_maiusculo", "regua"):
        if isinstance(estilo.get(chave), bool):
            e[chave] = estilo[chave]
    if isinstance(estilo.get("cor_titulo"), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", estilo["cor_titulo"]):
        e["cor_titulo"] = estilo["cor_titulo"]
    return e


def _plain(valor):
    """Texto limpo: só caracteres que a fonte padrão do PDF consegue desenhar."""
    return str(valor or "").encode("cp1252", "ignore").decode("cp1252").strip()


def _t(valor):
    return escape(_plain(valor))


def _lista(valor):
    return [x for x in valor if x] if isinstance(valor, list) else []


def gerar_pdf(cv, estilo=None):
    """Recebe o currículo (dict) e devolve os bytes do PDF."""
    e = _estilo_seguro(estilo if estilo is not None else cv.get("estilo"))
    normal, negrito = FAMILIAS[e["familia"]]
    cor_titulo = colors.HexColor(e["cor_titulo"]) if e["cor_titulo"] else INK
    largura = A4[0] - e["margem_esq"] - e["margem_dir"] - 12  # 6 pt de folga de cada lado do quadro
    col_periodo = min(largura * 0.3, 150)

    base = ParagraphStyle("base", fontName=normal, fontSize=e["base"], leading=e["entrelinha"], textColor=INK)
    st_nome = ParagraphStyle("nome", parent=base, fontName=negrito, fontSize=e["nome"], leading=e["nome"] * 1.2)
    st_contato = ParagraphStyle("contato", parent=base, textColor=MUTE, spaceAfter=2)
    st_secao = ParagraphStyle("secao", parent=base, fontName=negrito, fontSize=e["titulo"],
                              leading=e["titulo"] * 1.3, spaceBefore=e["base"] * 1.2, textColor=cor_titulo)
    st_periodo = ParagraphStyle("periodo", parent=base, textColor=MUTE, alignment=TA_RIGHT)

    def secao(titulo):
        texto = _t(titulo)
        itens = [Paragraph(texto.upper() if e["titulo_maiusculo"] else texto, st_secao)]
        if e["regua"]:
            itens.append(HRFlowable(width="100%", thickness=0.7, color=cor_titulo if e["cor_titulo"] else LINHA,
                                    spaceBefore=1, spaceAfter=5))
        else:
            itens.append(Spacer(1, 3))
        return itens

    def topicos(itens):
        return ListFlowable(
            [ListItem(Paragraph(_t(i), base), leftIndent=12) for i in itens],
            bulletType="bullet", start="\u2022", leftIndent=12, bulletFontSize=e["base"],
        )

    def cabecalho(esquerda, periodo):
        tabela = Table([[Paragraph(esquerda, base), Paragraph(_t(periodo), st_periodo)]],
                       colWidths=[largura - col_periodo, col_periodo], hAlign="LEFT")
        tabela.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ]))
        return tabela

    negrito_tag = lambda texto: f'<font name="{negrito}">{texto}</font>'

    historia = [Paragraph(_t(cv.get("nome")) or "Currículo", st_nome)]
    contato = " \u00b7 ".join(_t(x) for x in _lista(cv.get("contato")))
    if contato:
        historia.append(Paragraph(contato, st_contato))

    if cv.get("resumo"):
        historia += secao("Resumo") + [Paragraph(_t(cv["resumo"]), base)]

    experiencias = [x for x in _lista(cv.get("experiencias")) if isinstance(x, dict)]
    if experiencias:
        historia += secao("Experiência profissional")
        for x in experiencias:
            titulo = negrito_tag(_t(x.get("cargo")))
            if x.get("empresa"):
                titulo += f" \u2014 {_t(x['empresa'])}"
            bloco = [cabecalho(titulo, x.get("periodo"))]
            if _lista(x.get("atividades")):
                bloco.append(topicos(_lista(x["atividades"])))
            bloco.append(Spacer(1, 5))
            historia.append(KeepTogether(bloco))

    formacao = [x for x in _lista(cv.get("formacao")) if isinstance(x, dict)]
    if formacao:
        historia += secao("Formação")
        for x in formacao:
            titulo = negrito_tag(_t(x.get("curso")))
            if x.get("instituicao"):
                titulo += f" \u2014 {_t(x['instituicao'])}"
            historia += [cabecalho(titulo, x.get("periodo")), Spacer(1, 4)]

    if _lista(cv.get("cursos")):
        historia += secao("Cursos") + [topicos(_lista(cv["cursos"]))]
    if _lista(cv.get("habilidades")):
        historia += secao("Habilidades") + [Paragraph(" \u00b7 ".join(_t(x) for x in _lista(cv["habilidades"])), base)]
    if _lista(cv.get("idiomas")):
        historia += secao("Idiomas") + [Paragraph(" \u00b7 ".join(_t(x) for x in _lista(cv["idiomas"])), base)]

    saida = io.BytesIO()
    SimpleDocTemplate(
        saida, pagesize=A4,
        leftMargin=e["margem_esq"], rightMargin=e["margem_dir"],
        topMargin=e["margem_topo"], bottomMargin=e["margem_baixo"],
        title=_plain(cv.get("nome")) or "Currículo", author="", creator="", invariant=1,
    ).build(historia)
    return saida.getvalue()
