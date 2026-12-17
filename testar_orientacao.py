import json
from extracao import extrair_texto
from orientacao import orientar_candidato

vaga = """Supervisor de logística.
Requisitos: 3 anos de experiência, domínio de WMS e ERP, inglês intermediário,
formação superior, liderança de equipe."""

texto = extrair_texto("curriculo.pdf")
resultado = orientar_candidato(texto, vaga)
print(json.dumps(resultado, indent=2, ensure_ascii=False))