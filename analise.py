import os
import json
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types
from extracao import extrair_texto

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

PROMPT = """Você é um assistente que analisa currículos.
Leia o currículo abaixo e responda APENAS com um JSON válido, neste formato:

{
  "nome": "",
  "email": "",
  "telefones": [],
  "resumo": "resumo do perfil em 2 frases",
  "habilidades": [],
  "experiencias": [{"empresa": "", "cargo": "", "periodo": ""}],
  "formacao": [{"curso": "", "instituicao": "", "conclusao": ""}],
  "idiomas": []
}

Se uma informação não existir no currículo, use "" ou []. Não invente nada.

CURRÍCULO:
"""

def analisar_curriculo(texto, tentativas=4):
    for i in range(tentativas):
        try:
            resposta = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=PROMPT + texto,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            return json.loads(resposta.text)
        except Exception as erro:
            if "503" in str(erro) and i < tentativas - 1:
                espera = 5 * (i + 1)
                print(f"Servidor ocupado, tentando de novo em {espera}s...")
                time.sleep(espera)
            else:
                raise

if __name__ == "__main__":
    texto = extrair_texto("curriculo.pdf")
    dados = analisar_curriculo(texto)
    print(json.dumps(dados, indent=2, ensure_ascii=False))