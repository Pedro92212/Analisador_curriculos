"""Lê o texto de um currículo em Word (.docx), na ordem em que aparece no documento."""
import io
import zipfile

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

# proteção: um .docx é um zip, então recusamos arquivos que descompactam em algo gigante
LIMITE_DESCOMPACTADO = 25 * 1024 * 1024


def extrair_texto_docx(dados: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        if "word/document.xml" not in z.namelist():
            raise ValueError("não é um .docx")
        if sum(i.file_size for i in z.infolist()) > LIMITE_DESCOMPACTADO:
            raise ValueError("arquivo grande demais")

    doc = Document(io.BytesIO(dados))
    linhas = []
    for el in doc.element.body.iterchildren():
        if el.tag.endswith("}p"):
            linhas.append(Paragraph(el, doc).text)
        elif el.tag.endswith("}tbl"):
            for linha in Table(el, doc).rows:
                celulas = []
                for c in linha.cells:
                    t = c.text.strip()
                    if t and (not celulas or celulas[-1] != t):  # células mescladas repetem o texto
                        celulas.append(t)
                if celulas:
                    linhas.append(" | ".join(celulas))
    return "\n".join(linhas)
