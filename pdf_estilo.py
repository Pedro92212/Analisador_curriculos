"""Lê o jeito do PDF do usuário (fonte, tamanhos, espaçamento, margens, títulos)
para o currículo novo ser gerado com um visual parecido."""
import os
import tempfile
from collections import Counter
from statistics import median

import pdfplumber


def _familia(nome):
    n = (nome or "").lower()
    if any(k in n for k in ("courier", "mono", "consolas")):
        return "Courier"
    if "sans" not in n and any(k in n for k in ("times", "serif", "georgia", "garamond", "cambria", "palatino", "minion")):
        return "Times"
    return "Helvetica"


def _hex(cor):
    try:
        if cor is None:
            return None
        if isinstance(cor, (int, float)):
            cor = (cor,)
        cor = tuple(cor)
        if len(cor) == 1:
            r = g = b = cor[0]
        elif len(cor) == 3:
            r, g, b = cor
        elif len(cor) == 4:
            c, m, y, k = cor
            r, g, b = [1 - min(1, v + k) for v in (c, m, y)]
        else:
            return None
        return "#%02x%02x%02x" % tuple(int(round(max(0, min(1, v)) * 255)) for v in (r, g, b))
    except Exception:
        return None


def detectar_estilo(caminho):
    with pdfplumber.open(caminho) as pdf:
        pg = pdf.pages[0]
        chars = [c for c in pg.chars if c["text"].strip()]
        if len(chars) < 30:
            return None

        base = Counter(round(c["size"] * 2) / 2 for c in chars).most_common(1)[0][0]
        familia = Counter(_familia(c["fontname"]) for c in chars if abs(c["size"] - base) < 0.6).most_common(1)[0][0]
        nome = max(c["size"] for c in chars)

        linhas = pg.extract_text_lines(return_chars=True)
        negrito = lambda c: any(k in c["fontname"].lower() for k in ("bold", "black", "heavy", "semibold"))

        # linhas de título: curtas e todas em negrito
        titulos = [l for l in linhas if l["chars"] and len(l["text"]) < 45 and all(negrito(c) for c in l["chars"] if c["text"].strip())]
        titulos = [l for l in titulos if max(c["size"] for c in l["chars"]) < nome - 0.4] or titulos
        tam_titulo = base
        maiusculo = True
        cor_titulo = None
        if titulos:
            tam_titulo = Counter(round(max(c["size"] for c in l["chars"]) * 2) / 2 for l in titulos).most_common(1)[0][0]
            maiusculo = sum(1 for l in titulos if l["text"].isupper()) / len(titulos) > 0.5
            cores = Counter(_hex(c.get("non_stroking_color")) for l in titulos for c in l["chars"] if c["text"].strip())
            cor = cores.most_common(1)[0][0] if cores else None
            if cor and cor.lower() not in ("#000000", "#111111", "#222222"):
                cor_titulo = cor

        # entrelinha: distância mediana entre linhas seguidas do texto normal
        topos = sorted(l["top"] for l in linhas if l["chars"] and abs(l["chars"][0]["size"] - base) < 0.6)
        difs = [b - a for a, b in zip(topos, topos[1:]) if 0 < b - a < base * 2.2]
        entrelinha = median(difs) if difs else base * 1.3

        return {
            "familia": familia,
            "base": base,
            "entrelinha": round(entrelinha, 1),
            "margem_esq": round(min(c["x0"] for c in chars), 1),
            "margem_dir": round(min(c["x0"] for c in chars), 1),  # simétrica: o texto nem sempre chega à borda direita
            "margem_topo": round(min(c["top"] for c in chars), 1),
            "margem_baixo": round(min(c["top"] for c in chars), 1),  # igual à do topo: o texto nem sempre vai até o fim da página
            "nome": round(nome, 1),
            "titulo": tam_titulo,
            "titulo_maiusculo": maiusculo,
            "regua": bool(pg.lines or any(r["height"] < 2 for r in pg.rects)),
            "cor_titulo": cor_titulo,
        }


def estilo_do_pdf(dados):
    """Recebe os bytes do PDF e devolve o estilo, ou None se não der para ler."""
    caminho = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(dados)
            caminho = tmp.name
        return detectar_estilo(caminho)
    except Exception as erro:
        print("Estilo do PDF não detectado:", type(erro).__name__)
        return None
    finally:
        if caminho:
            os.remove(caminho)
