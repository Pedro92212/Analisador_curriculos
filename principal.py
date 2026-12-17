from extracao import extrair_texto
from analise import analisar_curriculo
from modelos import Candidato

texto = extrair_texto("curriculo.pdf")
dados = analisar_curriculo(texto)
candidato = Candidato(**dados)

print("Nome:", candidato.nome)
print("Habilidades:", ", ".join(candidato.habilidades))
print("Experiências:", len(candidato.experiencias))