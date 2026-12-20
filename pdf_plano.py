"""Gera, no servidor, o PDF do "plano de melhoria" (nota, o que falta, sugestões e perguntas).

Como o arquivo é criado aqui e não pela impressão do navegador, não existe
cabeçalho nem rodapé: nada de data, horário, título ou endereço da página.
"""
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable, KeepTogether, ListFlowable, ListItem, Paragraph,
    SimpleDocTemplate, Spacer, Table, TableStyle,
)

ROXO = colors.HexColor("#4C1D95")
ROXO_CLARO = colors.HexColor("#7C3AED")
INK = colors.HexColor("#111111")
MUTE = colors.HexColor("#555555")
BORDA = colors.HexColor("#DDDDDD")

BASE = ParagraphStyle("base", fontName="Helvetica", fontSize=10, leading=14, textColor=INK)
TITULO = ParagraphStyle("titulo", parent=BASE, fontName="Helvetica-Bold", fontSize=22, leading=26, textColor=ROXO)
SECAO = ParagraphStyle("secao", parent=BASE, fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=ROXO, spaceBefore=16)
PEQUENO = ParagraphStyle("pequeno", parent=BASE, fontSize=8, leading=10, textColor=MUTE)
NOTA = ParagraphStyle("nota", parent=BASE, fontSize=11, leading=34, textColor=MUTE)

LARGURA = A4[0] - 36 * mm - 12  # largura útil (margens de 18 mm e 6 pt de folga de cada lado)


def _t(valor):
    """Texto seguro: só caracteres que a fonte padrão do PDF consegue desenhar."""
    return escape(str(valor or "").encode("cp1252", "ignore").decode("cp1252").strip())


def _lista(valor):
    return valor if isinstance(valor, list) else []


def _secao(texto):
    return [
        Paragraph(_t(texto), SECAO),
        HRFlowable(width="100%", thickness=1.2, color=ROXO_CLARO, spaceBefore=2, spaceAfter=6),
    ]


def _topicos(linhas):
    return ListFlowable(
        [ListItem(Paragraph(linha, BASE), leftIndent=12) for linha in linhas],
        bulletType="bullet", start="\u2022", leftIndent=12, bulletFontSize=10,
    )


def _caixa(paragrafos):
    tabela = Table([[paragrafos]], colWidths=[LARGURA])
    tabela.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.7, BORDA),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return KeepTogether([tabela, Spacer(1, 6)])


def gerar_plano_pdf(d):
    """Recebe os dados do plano (dict) e devolve os bytes do PDF."""
    try:
        nota = max(0, min(100, int(round(float(d.get("nota", 0))))))
    except (TypeError, ValueError):
        nota = 0
    cor_nota = "#059669" if nota >= 70 else "#b87408" if nota >= 50 else "#c4493b"

    historia = [Paragraph("Plano de melhoria do currículo", TITULO), Spacer(1, 8)]

    vaga = str(d.get("vaga") or "").strip()
    if vaga:
        historia.append(Paragraph("VAGA", PEQUENO))
        historia.append(Paragraph(_t(vaga[:200]) + ("\u2026" if len(vaga) > 200 else ""), BASE))
        historia.append(Spacer(1, 6))

    historia.append(Paragraph(
        f'<font name="Helvetica-Bold" size="30" color="{cor_nota}">{nota}</font>  / 100 de compatibilidade', NOTA))
    if d.get("resumo"):
        historia.append(Paragraph(_t(d["resumo"]), BASE))

    notas = [n for n in _lista(d.get("historico")) if isinstance(n, (int, float))]
    if len(notas) > 1:
        historia += [Spacer(1, 6), Paragraph("Suas notas para esta vaga: " + " > ".join(str(int(n)) for n in notas), BASE)]

    historia += _secao("O que você já tem")
    atendidos = [_t(x) for x in _lista(d.get("atendidos")) if x]
    historia.append(_topicos(atendidos) if atendidos else Paragraph("Nada por aqui.", BASE))

    historia += _secao("O que falta")
    faltando = []
    for x in _lista(d.get("faltando")):
        if isinstance(x, dict) and x.get("requisito"):
            linha = f"<b>{_t(x['requisito'])}</b>"
            if x.get("como_resolver"):
                linha += f"<br/>{_t(x['como_resolver'])}"
            faltando.append(linha)
    historia.append(_topicos(faltando) if faltando else Paragraph("Nada por aqui.", BASE))

    historia += _secao("Palavras-chave da vaga que faltam")
    palavras = [_t(x) for x in _lista(d.get("palavras")) if x]
    historia.append(Paragraph(" \u00b7 ".join(palavras) if palavras else "Nenhuma.", BASE))

    historia += _secao("Sugestões para reescrever")
    sugestoes = [x for x in _lista(d.get("sugestoes")) if isinstance(x, dict)]
    if sugestoes:
        for x in sugestoes:
            historia.append(_caixa([
                Paragraph("ANTES", PEQUENO), Paragraph(_t(x.get("trecho")), BASE), Spacer(1, 4),
                Paragraph("DEPOIS", PEQUENO), Paragraph(_t(x.get("sugestao")), BASE),
            ]))
    else:
        historia.append(Paragraph("Sem sugestões desta vez.", BASE))

    historia += _secao("Perguntas que podem aparecer na entrevista")
    perguntas = [x for x in _lista(d.get("perguntas")) if isinstance(x, dict)]
    if perguntas:
        for x in perguntas:
            historia.append(_caixa([
                Paragraph(f"<b>{_t(x.get('pergunta'))}</b>", BASE),
                Paragraph(f"Como responder: {_t(x.get('dica'))}", BASE),
            ]))
    else:
        historia.append(Paragraph("Sem perguntas desta vez.", BASE))

    historia += [Spacer(1, 12), Paragraph(
        "Estimativa feita por IA, que pode errar. Aplique só o que for verdadeiro sobre você.", PEQUENO)]

    saida = io.BytesIO()
    SimpleDocTemplate(
        saida, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
        title="Plano de melhoria do currículo", author="", creator="", invariant=1,
    ).build(historia)
    return saida.getvalue()
