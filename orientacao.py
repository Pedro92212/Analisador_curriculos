import json
import os
import time
from datetime import date
from analise import client, types

# O nome do modelo pode ser trocado sem mexer no código (variável GEMINI_MODEL)
MODELO = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

PROMPT = """Você é um orientador de carreira simpático e honesto.
Uma pessoa quer saber se está apta a uma vaga e como melhorar o próprio currículo.

Compare o CURRÍCULO com a VAGA e responda APENAS com um JSON válido, neste formato:

{
  "nota": 0,
  "resumo": "2 frases falando direto com a pessoa (use você)",
  "requisitos_atendidos": [],
  "requisitos_faltando": [{"requisito": "", "como_resolver": ""}],
  "palavras_chave_faltando": [],
  "sugestoes_curriculo": [{"trecho": "", "sugestao": ""}],
  "perguntas_entrevista": [{"pergunta": "", "dica": ""}]
}

Regras:
- "nota" é um inteiro de 0 a 100 e mede o quanto o currículo atende à vaga hoje.
- Baseie-se só no que está no currículo e na vaga. Não invente.
- Hoje é {hoje}. Use essa data para entender os períodos do currículo: uma data de conclusão no futuro significa que a pessoa ainda está cursando.
- Formação em andamento (palavras como "cursando", "em andamento", "previsão de conclusão" ou uma data de conclusão futura) conta como formação parcial. Cite em "requisitos_atendidos" como "Formação em andamento: nome do curso". Se a vaga exige formação concluída, liste também em "requisitos_faltando", com "como_resolver" falando de concluir o curso. Nunca diga que a pessoa não tem formação quando o currículo mostra um curso em andamento.
- Considere também cursos técnicos, cursos livres, certificados, estágios e projetos pessoais como experiência e formação válidas, mesmo que não sejam a formação principal que a vaga pede.
- Nunca sugira mentir ou inventar experiência. Sugira apenas escrever com mais clareza o que a pessoa realmente fez, ou como conseguir o que falta (curso, projeto, prática).
- "trecho" deve ser copiado do currículo, palavra por palavra.
- "sugestao" só pode reescrever o que já está no currículo: melhorar a clareza, a ordem das palavras e os verbos, usando apenas fatos, ferramentas, tarefas e números que a pessoa já escreveu. É proibido acrescentar atividades, ferramentas, resultados, números ou responsabilidades que não estejam no currículo, mesmo que a vaga peça.
- Se o trecho for vago e não der para melhorar sem inventar, escreva a "sugestao" com um espaço entre colchetes para a pessoa completar com algo verdadeiro. Exemplo: "Conhecimento em banco de dados: [diga o que você já fez, como criar tabelas ou fazer consultas, e com qual ferramenta]".
- É melhor dar menos sugestões do que sugerir algo que a pessoa não fez.
- "palavras_chave_faltando": termos importantes da vaga que não aparecem no currículo.
- "perguntas_entrevista": de 4 a 5 perguntas que um recrutador provavelmente faria para essa vaga, misturando perguntas sobre os requisitos da vaga e perguntas sobre as lacunas do currículo.
- Em cada pergunta, "dica" explica em 1 ou 2 frases como responder com honestidade, usando experiências reais da pessoa (por exemplo: contar a situação, o que fez e o resultado). Se for uma lacuna, a dica mostra como falar do que ela está fazendo para aprender, sem fingir que já sabe.
- Dê no máximo 5 itens em cada lista.
- Ignore nome, idade, gênero e outros dados pessoais. Avalie só habilidades, experiência e formação.
- Tom encorajador, mas sincero.

VAGA:
{vaga}

CURRÍCULO:
{curriculo}
"""


def orientar_candidato(texto_curriculo, vaga, tentativas=4):
    prompt = (
        PROMPT.replace("{hoje}", date.today().strftime("%d/%m/%Y"))
        .replace("{vaga}", vaga)
        .replace("{curriculo}", texto_curriculo)
    )
    for i in range(tentativas):
        try:
            resposta = client.models.generate_content(
                model=MODELO,
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            return json.loads(resposta.text)
        except Exception as erro:
            if "503" in str(erro) and i < tentativas - 1:
                time.sleep(5 * (i + 1))
            else:
                raise
