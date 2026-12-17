import json
import time
from analise import client, types

PROMPT_VAGA = """Você é um recrutador experiente.
Compare o candidato com a vaga e responda APENAS com um JSON válido, neste formato:

{
  "nota": 0,
  "pontos_fortes": [],
  "lacunas": [],
  "justificativa": "explicação em 3 frases"
}

Regras:
- "nota" é um número inteiro de 0 a 100.
- Baseie-se apenas nas informações fornecidas. Não invente.
- Ignore nome, idade, gênero e qualquer dado pessoal. Avalie só habilidades, experiência e formação.

VAGA:
{vaga}

CANDIDATO (JSON):
{candidato}
"""

def comparar_com_vaga(candidato, vaga, tentativas=4):
    prompt = PROMPT_VAGA.replace("{vaga}", vaga).replace(
        "{candidato}", json.dumps(candidato, ensure_ascii=False)
    )
    for i in range(tentativas):
        try:
            resposta = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            return json.loads(resposta.text)
        except Exception as erro:
            if "503" in str(erro) and i < tentativas - 1:
                time.sleep(5 * (i + 1))
            else:
                raise