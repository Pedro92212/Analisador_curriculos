import pdfplumber

def extrair_texto(caminho_pdf):
    texto = []
    with pdfplumber.open(caminho_pdf) as pdf:
        for pagina in pdf.pages:
            texto.append(pagina.extract_text() or "")
    return "\n".join(texto)

if __name__ == "__main__":
    print(extrair_texto("curriculo.pdf"))