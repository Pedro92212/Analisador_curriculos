import re
from extracao import extrair_texto
from modelos import Candidato

texto = extrair_texto("curriculo.pdf")

emails = re.findall(r"[\w\.-]+@[\w\.-]+\.\w+", texto)
telefones = re.findall(r"\(?\d{2}\)?\s?9?\d{4}-?\d{4}", texto)

candidato = Candidato(
    email=emails[0] if emails else "",
    telefones=telefones,
)

print(candidato)