# Analisador de Currículos com IA

Site que ajuda quem procura emprego a saber **se o currículo serve para uma vaga** e **como melhorá-lo**, sem inventar nada.

A pessoa envia o currículo (PDF ou Word) e cola a descrição da vaga. O sistema mostra uma nota de compatibilidade, o que já atende, o que falta, sugestões de reescrita, perguntas prováveis de entrevista e gera uma versão melhorada **mantendo o visual do currículo original**.

**Demo:** https://analisador-curriculos-9407.onrender.com
*(roda no plano gratuito do Render: a primeira visita pode levar cerca de um minuto para "acordar")*

<!-- Coloque aqui um print ou GIF do site funcionando, por exemplo:
![Tela principal](docs/tela-principal.png)
-->

> Este é um projeto de estudo e portfólio. A nota é uma estimativa feita por IA e pode errar. Use como guia.

---

## O que ele faz

- **Nota de compatibilidade de 0 a 100**, calculada em código a partir de uma análise requisito por requisito (exigência obrigatória pesa mais que desejável; atendido vale 1, em parte vale 0,5, ausente vale 0). Isso deixa a nota mais estável do que pedir um número direto à IA.
- **Requisitos atendidos e faltando**, cada atendido com a evidência copiada do currículo e cada pendência com um passo real para resolver.
- **Regras de formação**: níveis cumulativos, curso em andamento, técnico como ensino médio, tecnólogo como superior, área do curso comparada com a da vaga.
- **Palavras-chave** da vaga que não aparecem no currículo.
- **Sugestões de reescrita** que só reorganizam o que a pessoa já escreveu, sem acrescentar fatos.
- **Perguntas de entrevista** com dicas de como responder com honestidade.
- **Currículo melhorado que preserva o layout**:
  - **Word (.docx):** o próprio documento é editado. Fonte, tamanho, espaçamento, cores e marcadores continuam iguais, e os itens novos são cópias de itens vizinhos.
  - **PDF:** o estilo do original (família de fonte, tamanhos, entrelinha, margens, títulos) é lido e usado para gerar um PDF parecido.
- **PDF gerado no servidor**, sem data, horário nem endereço da página no topo e no rodapé.
- **Histórico "antes e depois"** guardado só no navegador de quem usa (localStorage).
- **Coruja mascote** que reage à nota e acompanha o mouse.

## Segurança e privacidade

- Nada é gravado em banco de dados na versão pública. O currículo é processado e descartado.
- A pessoa precisa concordar com a política de privacidade antes de enviar.
- Limites de uso por IP (por hora) e total por dia, para controlar o gasto com a IA.
- Validação do arquivo: tipo real (não só a extensão), tamanho máximo de 5 MB, no máximo 8 páginas em PDF, proteção contra arquivo `.docx` que "explode" ao descompactar.
- O conteúdo da vaga e do currículo é tratado como dado, e não como instrução, para reduzir o risco de *prompt injection*.
- A IA é proibida de inventar fatos, e o código recusa qualquer edição que traga um número que não está no currículo nem no pedido da pessoa.
- Links do próprio site que aparecem no rodapé de PDFs salvos pelo navegador são removidos do texto antes da análise.
- Todo texto vindo do currículo é escapado antes de ir para a tela.

## Tecnologias

| Parte | Tecnologia |
|---|---|
| Servidor | Python, FastAPI, Uvicorn |
| IA | Google Gemini (`google-genai`) |
| Leitura de PDF | pdfplumber |
| Leitura e edição de Word | python-docx |
| Geração de PDF | ReportLab |
| Páginas | HTML, CSS e JavaScript puros |
| Banco (só no painel local) | SQLite |
| Hospedagem | Render |

## Como rodar no seu computador

Pré-requisitos: Python 3.10 ou superior e uma chave de API do Google Gemini (gratuita no Google AI Studio).

```bash
# 1. clonar
git clone https://github.com/Pedro92212/Analisador_curriculos.git
cd Analisador_curriculos

# 2. criar e ativar o ambiente virtual (Windows)
python -m venv venv
venv\Scripts\activate

# 3. instalar as dependências
pip install -r requirements.txt

# 4. criar o arquivo .env com a sua chave (nunca suba esse arquivo para o GitHub)
#    GEMINI_API_KEY=sua_chave_aqui

# 5. ligar o servidor
uvicorn web:app --reload
```

Abra `http://localhost:8000`.

### Variáveis de ambiente

| Variável | Para que serve | Padrão |
|---|---|---|
| `GEMINI_API_KEY` | Chave da API do Gemini | (obrigatória) |
| `GEMINI_MODEL` | Modelo usado nas análises | `gemini-3.5-flash-lite` |
| `LIMITE_POR_HORA` | Análises por IP por hora | `5` |
| `LIMITE_REESCRITA_HORA` | Currículos melhorados por IP por hora | `10` |
| `LIMITE_DIA_TOTAL` | Total de usos por dia, somando todos | `100` |

## Estrutura do projeto

```
web.py              Servidor público (rotas, validações e limites de uso)
orientacao.py       Prompts da IA e cálculo da nota
analise.py          Cliente do Gemini
extracao.py         Leitura do texto de PDFs
docx_texto.py       Leitura do texto de arquivos Word
docx_editar.py      Edição do Word original, preservando o visual
pdf_estilo.py       Detecção do estilo de um PDF (fonte, tamanhos, margens)
pdf_curriculo.py    Geração do PDF do currículo melhorado
candidato.html      Página do candidato
privacidade.html    Política de privacidade
```

**Painel do recrutador (uso local):** além do site público, o repositório tem um painel que guarda candidatos analisados em SQLite e mostra um ranking por vaga (`api.py`, `avaliacoes.py`, `banco.py` e `index.html`). Ele não é servido na versão pública. Para testar, rode `uvicorn api:app --reload`.

## Limitações

- O Word é editado com fidelidade total. O PDF não pode ser editado por dentro, então o novo é **parecido**, usando a família de fonte mais próxima (Times, Helvetica ou Courier). Colunas, ícones e fotos não são reproduzidos.
- Não aceita Word antigo (`.doc`) nem PDF escaneado (só imagem, sem texto).
- A nota depende da qualidade da descrição da vaga: uma descrição vaga gera uma nota pouco confiável.
- A IA pode variar alguns pontos de uma análise para outra.
- Caixas de texto dentro de arquivos Word não são lidas.

## O que aprendi

- **Nem tudo deve ser decidido pela IA.** No começo a IA devolvia a nota direto, e ela variava de uma análise para outra. Mudei para a IA listar cada requisito da vaga e marcar se está atendido, em parte ou ausente, e a nota passou a ser uma conta feita no código. Ficou mais estável e mais fácil de explicar.
- **Prompt bom tem regras claras e é testado com casos reais.** Os erros mais difíceis foram na formação: curso em andamento, técnico contando como ensino médio, área do curso diferente da vaga. Resolvi escrevendo cada situação como regra no prompt.
- **Não confiar só na instrução para a IA não inventar.** Além de proibir no prompt, o código recusa qualquer edição que traga um número que não está no currículo nem no pedido da pessoa. O conteúdo da vaga e do currículo é tratado como dado, para reduzir o risco de prompt injection.
- **Editar Word é diferente de editar PDF.** No .docx dá para copiar um parágrafo vizinho e trocar só o texto, e o visual do usuário fica intacto. O PDF não pode ser editado por dentro, então o sistema lê a fonte, os tamanhos e as margens do original e gera um PDF parecido.
- **Receber arquivos de desconhecidos exige cuidado.** Validei o tipo real do arquivo, o tamanho e o número de páginas, protegi contra .docx que "explode" ao descompactar e escapei todo texto vindo do currículo antes de mostrar na tela. Também criei limites de uso por IP e por dia, para controlar o gasto com a API.
- **Privacidade faz parte do projeto.** A versão pública não grava nada em banco, pede concordância com a política.
## Autor

**Pedro Henrique** — [GitHub](https://github.com/Pedro92212) · [LinkedIn](https://www.linkedin.com/in/pedrohenriqnunes1)

