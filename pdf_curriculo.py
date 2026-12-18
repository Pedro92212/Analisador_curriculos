"""Gera o PDF do currículo melhorado direto no servidor.

Como o arquivo é criado aqui, e não pela impressão do navegador, não existe
cabeçalho nem rodapé: nada de data, horário, título ou endereço da página.
O texto fica selecionável, o que ajuda nos sistemas de triagem (ATS).
"""
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable, KeepTogether, ListFlowable, ListItem, Paragraph,
    SimpleDocTemplate, Spacer, Table, TableStyle,
)

INK = colors.HexColor("#111111")
MUTE = colors.HexColor("#444444")
LINHA = colors.HexColor("#999999")

BASE = ParagraphStyle("base", fontName="Helvetica", fontSize=10, leading=13.5, textColor=INK)
NOME = ParagraphStyle("nome", parent=BASE, fontName="Helvetica-Bold", fontSize=20, leading=24)
CONTATO = ParagraphStyle("contato", parent=BASE, textColor=MUTE, spaceAfter=2)
SECAO = ParagraphStyle("secao", parent=BASE, fontName="Helvetica-Bold", fontSize=9.5, leading=12, spaceBefore=12)
PERIODO = ParagraphStyle("periodo", parent=BASE, textColor=MUTE, alignment=TA_RIGHT)

LARGURA = A4[0] - 36 * mm - 12  # largura útil: margens de 18 mm e 6 pt de folga de cada lado do quadro


def _plain(valor):
    """Texto limpo: só caracteres que a fonte padrão do PDF consegue desenhar."""
    return str(valor or "").encode("cp1252", "ignore").decode("cp1252").strip()


def _t(valor):
    return escape(_plain(valor))


def _lista(valor):
    return [x for x in valor if x] if isinstance(valor, list) else []


def _secao(titulo):
    return [
        Paragraph(_t(titulo).upper(), SECAO),
        HRFlowable(width="100%", thickness=0.7, color=LINHA, spaceBefore=1, spaceAfter=5),
    ]


def _topicos(itens):
    return ListFlowable(
        [ListItem(Paragraph(_t(i), BASE), leftIndent=12) for i in itens],
        bulletType="bullet", start="\u2022", leftIndent=12, bulletFontSize=10,
    )


def _cabecalho_item(esquerda, periodo):
    tabela = Table(
        [[Paragraph(esquerda, BASE), Paragraph(_t(periodo), PERIODO)]],
        colWidths=[LARGURA - 38 * mm, 38 * mm], hAlign="LEFT",
    )
    tabela.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))
    return tabela


def gerar_pdf(cv):
    """Recebe o currículo (dict) e devolve os bytes do PDF."""
    historia = [Paragraph(_t(cv.get("nome")) or "Currículo", NOME)]
    contato = " \u00b7 ".join(_t(x) for x in _lista(cv.get("contato")))
    if contato:
        historia.append(Paragraph(contato, CONTATO))

    if cv.get("resumo"):
        historia += _secao("Resumo") + [Paragraph(_t(cv["resumo"]), BASE)]

    experiencias = [x for x in _lista(cv.get("experiencias")) if isinstance(x, dict)]
    if experiencias:
        historia += _secao("Experiência profissional")
        for x in experiencias:
            titulo = f"<b>{_t(x.get('cargo'))}</b>"
            if x.get("empresa"):
                titulo += f" \u2014 {_t(x['empresa'])}"
            bloco = [_cabecalho_item(titulo, x.get("periodo"))]
            if _lista(x.get("atividades")):
                bloco.append(_topicos(_lista(x["atividades"])))
            bloco.append(Spacer(1, 5))
            historia.append(KeepTogether(bloco))

    formacao = [x for x in _lista(cv.get("formacao")) if isinstance(x, dict)]
    if formacao:
        historia += _secao("Formação")
        for x in formacao:
            titulo = f"<b>{_t(x.get('curso'))}</b>"
            if x.get("instituicao"):
                titulo += f" \u2014 {_t(x['instituicao'])}"
            historia += [_cabecalho_item(titulo, x.get("periodo")), Spacer(1, 4)]

    if _lista(cv.get("cursos")):
        historia += _secao("Cursos") + [_topicos(_lista(cv["cursos"]))]
    if _lista(cv.get("habilidades")):
        historia += _secao("Habilidades") + [Paragraph(" \u00b7 ".join(_t(x) for x in _lista(cv["habilidades"])), BASE)]
    if _lista(cv.get("idiomas")):
        historia += _secao("Idiomas") + [Paragraph(" \u00b7 ".join(_t(x) for x in _lista(cv["idiomas"])), BASE)]

    saida = io.BytesIO()
    SimpleDocTemplate(
        saida, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
        title=_plain(cv.get("nome")) or "Currículo", author="", creator="", invariant=1,
    ).build(historia)
    return saida.getvalue()
