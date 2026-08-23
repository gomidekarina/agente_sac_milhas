# Agente SAC para Milhas e Pontos ✈️

*SAC aqui se refere a Serviço de Atendimento do Consumidor — o agente funciona como um canal automatizado de esclarecimento de dúvidas sobre os regulamentos dos programas de fidelidade.*

Agente de perguntas e respostas que interpreta regulamentos de programas de fidelidade de 3 companhias aéreas brasileiras — **Smiles (GOL)**, **LATAM Pass (LATAM)** e **TudoAzul (Azul)** — respondendo com base em documentação oficial real única, usando busca semântica e o modelo Cohere Command R+ rodando na Oracle Cloud Infrastructure (OCI).

## Objetivo

Regulamentos de programas de milhas são longos, cheios de cláusulas numeradas e variam bastante entre companhias. Este projeto tem três objetivos:

1. **Organizar** a documentação oficial das 3 companhias — consolidada manualmente em um único PDF — em uma base de conhecimento estruturada e pesquisável.
2. **Responder perguntas em linguagem natural** sobre regras de acúmulo, expiração, categorias, resgate e transferência de pontos, com respostas fundamentadas nos documentos reais e não em suposições do modelo.
3. **Servir como material de estudo e portfólio** sobre construção de agentes RAG (Retrieval-Augmented Generation) do zero, incluindo as decisões de engenharia, erros e correções que surgiram ao longo do desenvolvimento.

## Como funciona (arquitetura)

O projeto usa uma abordagem de **RAG (Retrieval-Augmented Generation)** com uma arquitetura de recuperação em duas camadas (**parent-child retrieval**):

**Input:** PDF único (Azul + LATAM + Smiles concatenados)

1. Extração de texto (`Source/ingestao/extractor.py`)
2. Segmentação por companhia + galhos hierárquicos, agrupados por índice numerado do regulamento (`Source/ingestao/splitter.py`)
3. Subdivisão em sub-chunks (~400 caracteres), cada um referenciando seu "galho pai" (`Source/ingestao/sub_chunker.py`)
4. Embeddings dos sub-chunks, via `sentence-transformers` local (`Source/busca/embeddings.py`)

**Input:** Pergunta do usuário

5. Busca semântica nos sub-chunks, devolvendo o texto do galho pai completo, deduplicado (`Source/busca/retriever.py`)
6. Preparação de acionamento do Cohere Command R+ por API conectada à OCI
7. Fallback (se baixa similaridade) — não aciona o Cohere Command R+ e gera resposta programada — ou geração de resposta com o Cohere Command R+, com grounding via preamble (`Source/agente/qa_agent.py` e `Source/agente/llm_client.py`)

**Output (fallback):** Resposta programada de "informação não encontrada"

**Output (dentro do escopo):** Resposta + fontes citadas (empresa + índice do regulamento)

**Por que RAG?** Porque o agente só responde com base no que está realmente escrito nos regulamentos carregados. Isso reduz alucinações e permite apontar exatamente de qual companhia e índice regulatório veio cada informação.

**Por que parent-child retrieval?** O modelo de embeddings usado tem um limite de contexto pequeno (128 tokens, ~512 caracteres). Buscar diretamente nos galhos completos (que chegam a 15 mil caracteres) causava truncamento severo e perda de precisão. A solução: buscar em pedaços pequenos (sub-chunks), mas devolver ao modelo de linguagem o texto completo do "galho pai" de onde o pedaço veio, preservando tanto a precisão da busca quanto a continuidade da informação.

## Principais decisões técnicas e desafios

O desenvolvimento deste projeto priorizou decisões **baseadas em evidência de teste**, não em suposição teórica. Alguns pontos de destaque:

- **Chunking hierárquico por índice regulatório**: em vez de dividir o texto por contagem fixa de caracteres, o documento é dividido respeitando a numeração de tópicos que os próprios regulamentos usam (ex: "8. Antecipação de voos nacionais" → "8.1 Disponibilidade (...)"). Títulos sem conteúdo próprio são agrupados com seus subtópicos, evitando chunks vazios.
- **Caso especial da Azul**: diferente da LATAM e da Smiles (documentos únicos), o bloco da Azul é uma concatenação de múltiplos documentos internos, cada um reiniciando sua numeração em 1. O projeto detecta esses reinícios automaticamente para não misturar seções de assuntos diferentes sob o mesmo índice.
- **Duas correções manuais pontuais**: em 2 pontos específicos do texto da Azul, o extrator de PDF não preservou uma quebra de linha esperada, fazendo a lógica automática de chunking "grudar" um índice no anterior. Uma correção automática via regex genérico foi testada e revertida por causar mais problemas do que resolvia; a solução final foi uma correção pontual e documentada no código (justificável porque a base de conhecimento é estática).
- **Evolução da estratégia de busca**: o projeto testou 3 abordagens em sequência, cada uma superada por evidência de teste real: (1) busca por palavras-chave (descartada após favorecer um chunk genérico grande em vez do chunk específico correto); (2) embeddings simples por galho inteiro (resolveu o problema anterior mas revelou truncamento severo em textos longos); (3) a arquitetura parent-child final, que elevou a taxa de acerto da busca para 4/5 (80%) em uma bateria de teste com perguntas reais cobrindo as 3 companhias.
- **Limitação conhecida e aceita**: um caso específico de teste (relacionado a prazo de crédito de milhas) ainda falha, por sobreposição lexical entre trechos de assuntos diferentes. A correção (busca híbrida, combinando embeddings com pontuação de palavras-chave) foi deliberadamente adiada em favor de completar o pipeline do agente (fica registrada como potencial melhoria futura).

## Estrutura do repositório

```
SAC_Milhas/
├── Dados/
│   └── Regulamento Programas Fidelidade.pdf   # base de conhecimento (não versionado)
├── Source/
│   ├── config.py                    # parâmetros centrais (caminhos, modelos, limiar, preamble)
│   ├── ingestao/
│   │   ├── extractor.py             # extração de texto do PDF
│   │   ├── splitter.py              # segmentação por companhia, seções, montagem de galhos
│   │   └── sub_chunker.py           # subdivisão em sub-chunks (parent-child)
│   ├── busca/
│   │   ├── embeddings.py            # carregamento do modelo e geração de embeddings
│   │   └── retriever.py             # busca semântica com deduplicação por galho pai
│   └── agente/
│       ├── llm_client.py            # conexão e chamada ao Cohere Command R+ via OCI
│       └── qa_agent.py              # orquestração: busca → fallback → grounding → resposta
├── Scripts/
│   └── acionamento_agente.py        # ponto de entrada: loop interativo de perguntas
├── Testes/
│   └── teste_agente.py              # bateria de validação automatizada (5 casos, PASSOU/FALHOU)
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Como rodar localmente

### 1. Pré-requisitos

- Python 3.12 (versões mais recentes podem ter incompatibilidade de compilação com algumas dependências — foi testado Python 3.14 e incompatibilidades foram identificadas)
- Uma conta Oracle Cloud (OCI) com o serviço **Generative AI** habilitado na região desejada, e o OCI CLI configurado localmente (`oci setup config`) — os créditos iniciais de uma conta de teste atenderam às necessidades do projeto
- O PDF consolidado dos regulamentos, salvo em `Dados/`

### 2. Instalação

```bash
git clone <url-deste-repositorio>
cd SAC_Milhas
python -m venv venv
source venv/bin/activate    # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configuração

```bash
cp .env.example .env
```

Edite o `.env` e preencha o OCID do seu compartment:
```
OCI_COMPARTMENT_ID=ocid1.compartment.oc1..xxxxxxxx
```

A autenticação com a OCI usa o arquivo `~/.oci/config` (gerado pelo `oci setup config`), não uma chave de API solta no projeto.

### 4. Rodar o agente

```bash
python Scripts/acionamento_agente.py
```

O script carrega o pipeline completo (extração, chunking, embeddings) e então permite digitar perguntas livremente no terminal, uma após a outra, até digitar `sair`. O carregamento dos embeddings pode levar alguns segundos.

### 5. Rodar os testes de validação

```bash
python Testes/teste_agente.py
```

Roda uma bateria de 5 perguntas com respostas esperadas conhecidas, reportando quantas passaram.

## Regras de funcionamento e limitações

- **O agente responde apenas com base nos documentos indexados.** Se a informação não estiver no PDF carregado, ou se a pergunta estiver fora do escopo de milhas/pontos, o agente informa que não encontrou a resposta (configurado para não inventar regras).
- **A base de conhecimento é estática.** O PDF representa um retrato dos regulamentos em um momento específico. As companhias podem alterar suas regras a qualquer momento (sempre confirme decisões importantes — resgates, compras de milhas — diretamente no site oficial do programa).
- **Este projeto não é afiliado a Gol, LATAM ou Azul.** É um projeto independente de organização e consulta de documentos públicos, feito para fins de estudo.
- **Taxa de acerto da busca: 80%** (4 de 5 casos testados). Uma limitação conhecida está documentada na seção de decisões técnicas acima.
- **Custo de uso**: cada pergunta respondida (fora do fallback) consome créditos da conta Oracle Cloud associada ao compartment configurado.
- **Não é aconselhamento financeiro.** As respostas ajudam a entender regras de programas de fidelidade, mas decisões sobre compra/uso de milhas devem considerar a situação particular de cada pessoa.

## Licença

Os regulamentos referenciados permanecem sob os direitos autorais de suas respectivas companhias aéreas — o PDF de origem não é distribuído neste repositório.
