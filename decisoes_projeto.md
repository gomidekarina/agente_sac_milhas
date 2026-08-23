# Decisões do Projeto — Agente de Milhas e Pontos

> Documento de trabalho, atualizado conforme o projeto evolui. Serve de base para o README final do repositório GitHub.

---

## 1. Objetivo do projeto

Agente de perguntas e respostas que interpreta regulamentos de programas de fidelidade de companhias aéreas (Smiles/GOL, LATAM Pass, TudoAzul/Azul), respondendo com base em documentação oficial real.

**Escopo definido:** base de conhecimento **estática** — um único PDF consolidado com informações atuais das 3 companhias, sem necessidade de atualização automática ou segmentação por companhia em arquivos separados.

---

## 2. Base de conhecimento

| Item | Decisão |
|---|---|
| Formato da fonte | 1 arquivo PDF único, consolidando as 3 companhias |
| Atualização | Estática (snapshot único, sem pipeline de atualização automática) |
| Estrutura interna do documento | Organizado em tópicos numerados hierárquicos (ex: "8. Antecipação de voos nacionais" → "8.1 Disponibilidade e Condições Gerais") |
| Extração de texto | `pypdf` — testado, extração limpa (105 páginas, ~232 mil caracteres) |

---

## 3. Arquitetura e decisões técnicas

| Componente | Escolha | Status | Justificativa |
|---|---|---|---|
| Linguagem | Python 3.12 | ✅ Definido | 3.14 causava incompatibilidade de compilação em dependências (PyYAML) |
| Modelo de chat (LLM) | Cohere Command R+ (via OCI Generative AI) | ✅ Definido | On-demand, disponível na região sa-saopaulo-1, sem custo de cluster dedicado |
| Nuvem | Oracle OCI, região Brazil East (São Paulo) | ✅ Definido | Créditos já disponíveis; Generative AI Service confirmado disponível na região |
| Autenticação | OCI CLI + arquivo `~/.oci/config` | ✅ Configurado e testado | — |
| Estratégia de chunking | Agrupamento hierárquico por "galhos" (parent-child chunking) | ✅ Definido | Documento tem numeração estruturada (8, 8.1, 8.2...); títulos de nível principal (ex: "2. ADESÃO...") sem conteúdo próprio agrupam seus subtópicos num chunk único, evitando chunks "vazios" |
| Detecção de fronteiras entre companhias | Marcadores de texto específicos (`Latam` em início de linha; `"REGULAMENTO DO PROGRAMA SMILES"`) | ✅ Definido | O PDF é uma concatenação de 3 documentos distintos (Azul, LATAM, Smiles) |
| Tratamento da Azul (caso especial) | Detecção de sub-documentos via reinício de numeração (quando o número "cai" em vez de crescer) | ✅ Definido | O bloco da Azul é, por sua vez, uma concatenação de múltiplos documentos próprios, cada um com numeração reiniciada em 1 |
| Método de busca (retrieval) | Embeddings semânticos (`sentence-transformers`), com arquitetura parent-child | ✅ Definido | Testado empiricamente contra busca por palavras-chave; ver seção 4 para evidências e raciocínio completo |
| Modelo de embeddings | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (local, gratuito) | ✅ Definido | Suporta português nativamente; sem custo de API; limite de 128 tokens (~512 caracteres) por entrada motivou a arquitetura parent-child (ver seção 4) |

---

## 4. Componentes do agente (o que diferencia de "só chamar o modelo")

Justificativa geral: o modelo já vem treinado, mas não conhece o conteúdo específico e atual dos 3 regulamentos. Os componentes abaixo são o que transforma uma chamada de API solta em um agente confiável.

1. **Lógica de recuperação (retrieval)** — decide quais trechos do PDF são relevantes para cada pergunta, antes de acionar o modelo.
   *Status: implementada com embeddings semânticos + arquitetura parent-child (detalhes abaixo)*

2. **Regras de fundamentação (grounding)** — system prompt (`preamble_override`, parâmetro específico da API de chat da Cohere/OCI) que instrui o modelo a responder só com base no contexto fornecido, citar a companhia de origem, e admitir quando não sabe.
   *Status: implementado e validado — primeiro teste ponta a ponta (busca + grounding + geração) retornou resposta factualmente correta e bem fundamentada (validade de milhas Smiles por categoria: 36/48/120 meses), incluindo nuances do texto original (ex: exceções para promoções e Clube Smiles) sem sinais de alucinação*

3. **Lógica de fallback** — o que o agente faz quando a busca não encontra nada relevante (evita alucinação e chamada de API desnecessária). Também cobre a recusa de perguntas fora do escopo (não relacionadas a milhas/pontos), já que ambos os casos são detectados pelo mesmo mecanismo: baixa similaridade entre a pergunta e a base de conhecimento.
   *Status: implementado e validado. Limiar calibrado empiricamente com 3 perguntas dentro do escopo (similaridade 0.612–0.810) e 3 fora do escopo (0.201–0.524) — `LIMIAR_MINIMO_RELEVANCIA = 0.55` fica no meio da margem de separação observada. Nota: a pergunta de calibração "melhor time de futebol" teve similaridade mais alta que o esperado (0.524), provavelmente por sobreposição com seções de parcerias/cortesias do corpus (dominado pela Azul); o limiar de 0.55 ainda mantém margem de segurança acima desse caso. Teste confirmou: pergunta fora do escopo retorna mensagem de fallback sem chamar a API; pergunta dentro do escopo continua funcionando normalmente.*

4. **Formatação e pós-processamento** — indicar de qual trecho/seção do documento veio cada resposta (rastreabilidade).
   *Status: implementado e validado. O índice do tópico regulatório (ex: "8" de "8. VALIDADE DAS MILHAS SMILES") é propagado desde o galho original, passando pelos sub-chunks, até o resultado final da busca. `gerar_resposta` retorna um dicionário `{"resposta": str, "fontes": [{"empresa": str, "indice": str}, ...]}`, separando o texto gerado das fontes consultadas. Teste confirmou rastreabilidade correta: para a pergunta sobre expiração de milhas na Smiles, o agente indicou os índices 7, 10 e 8 como fontes — coerente com os galhos recuperados pela busca.*

5. **Memória de conversa** (opcional/futuro) — lembrar contexto de perguntas de acompanhamento.
   *Status: fora do escopo inicial*

### Resultado da divisão em galhos

| Companhia | Sub-documentos detectados | Total de galhos | Faixa de tamanho |
|---|---|---|---|
| Smiles | 1 | 15 | 613 a 7.401 caracteres |
| LATAM | 1 | 8 | 507 a 15.132 caracteres (2 galhos densos, aceitos sem subdivisão por ora) |
| Azul | 7 | 80 (78 automáticos + 2 corrigidos manualmente) | Variável; ver correção manual abaixo |
| **Total consolidado** | — | **103** | Lista única (`todos_galhos`), com `id` sequencial atribuído a cada chunk |

### Limitações conhecidas do chunking (aceitas conscientemente)

- **Galhos densos na LATAM**: os tópicos "Inscrição ao Programa" (15.132 caracteres) e "Resgate de Milhas" (13.884 caracteres) são bem maiores que a média — decisão: não subdividir preventivamente; reavaliar somente se os testes de busca revelarem problema real.
- **Rotulagem imprecisa em 2 pontos da Azul (RESOLVIDO via correção manual)**: dentro do sub-documento "Status Match", os itens "1." e "6." não foram reconhecidos pela lógica automática de chunking como início de novo galho, porque o extrator do PDF não inseriu quebra de linha antes desses dois números especificamente — nenhum outro ponto do documento apresentou esse problema. Uma tentativa de correção via regex genérico foi testada e **revertida**, pois causou muito mais problemas de rotulagem do que resolvia (7 sub-documentos viraram 40, numeração ficou inconsistente em vários outros pontos do texto). 

  **Solução final adotada**: como a base de conhecimento é estática (não haverá reprocessamento do PDF), esses dois pontos foram corrigidos com uma função de ajuste manual (hard-coded), que localiza os dois trechos por um texto de referência único e os separa em galhos próprios. Essa função está isolada e documentada no código (`aplicar_correcoes_manuais_azul`), aplicada apenas após o chunking automático da Azul. Caso o PDF de origem mude no futuro, essa função precisará ser revisada ou removida.

### Evolução da estratégia de busca: de palavras-chave a embeddings com arquitetura parent-child

O projeto passou por três iterações na lógica de busca, cada uma motivada por evidência concreta de teste (não por preferência teórica). Vale documentar o raciocínio completo, pois ele explica decisões que não são óbvias só olhando o código final.

**Iteração 1 — Busca por palavras-chave (descartada)**

Implementação simples em Python puro: extrai palavras-chave da pergunta (removendo stopwords) e pontua cada galho pela contagem de ocorrências dessas palavras.

*Teste decisivo*: para a pergunta "Como funciona a expiração de milhas na Smiles?", o galho vencedor foi "7. MILHAS SMILES" (texto genérico sobre definição da unidade), não "8. VALIDADE DAS MILHAS SMILES" (o conteúdo realmente relevante). Causa identificada: o galho 7 é maior e repete a palavra "milhas" muitas vezes, vencendo por volume de repetição, não por relevância real ao assunto perguntado.

**Iteração 2 — Embeddings semânticos, um vetor por galho (parcialmente resolvido, novo problema descoberto)**

Migração para `sentence-transformers`, comparando a pergunta e cada galho inteiro por similaridade de cosseno.

*Teste decisivo*: a mesma pergunta sobre expiração passou a acertar (galho 8 em 1º lugar, similaridade 0.632). Porém, uma segunda pergunta ("Qual o prazo para receber minhas milhas depois de um voo?") trouxe resultados irrelevantes da Azul em 1º lugar, e o galho correto da Smiles teve similaridade **negativa** (-0.063) — ou seja, o modelo considerou esse conteúdo quase não relacionado à pergunta, mesmo a resposta estando lá dentro.

*Investigação*: medição direta revelou que `modelo_embeddings.max_seq_length` é de apenas **128 tokens (~512 caracteres)**. Como muitos galhos têm milhares de caracteres, o modelo estava **truncando silenciosamente** o texto antes de gerar o embedding — em casos extremos (galho de 15.132 caracteres), mais de 95% do conteúdo era ignorado. Diagnóstico: **68 dos 103 galhos (66%)** ultrapassavam esse limite.

**Iteração 3 — Arquitetura parent-child (solução final adotada)**

Para resolver o truncamento sem perder a continuidade de informações que podem estar espalhadas entre subtópicos do mesmo galho (ex: uma resposta que combina os itens 7.3 e 7.5), foi adotada a técnica de **parent-child retrieval** ("recuperar pequeno, devolver grande"):

- Cada um dos 103 galhos (`todos_galhos`) é subdividido em **sub-chunks** de ~400 caracteres (margem de segurança abaixo do limite de 512)
- Os embeddings são gerados a partir dos **sub-chunks**, não dos galhos inteiros — preservando precisão semântica e evitando truncamento
- Cada sub-chunk mantém uma referência ao seu **galho pai completo** (`id_galho_pai`, `galho_pai_completo`)
- Na busca, comparamos a pergunta contra os embeddings dos sub-chunks (mais precisos), mas **devolvemos o texto do galho pai inteiro** para o modelo — garantindo que toda a informação do tópico (incluindo subtópicos vizinhos) chegue ao Cohere Command R+, mesmo que a busca tenha "acertado" por um pedaço específico
- Um passo de deduplicação por galho pai evita enviar o mesmo texto repetido, caso múltiplos sub-chunks do mesmo galho apareçam entre os top resultados

**Ordem de execução do pipeline final:**
1. Definição dos 103 galhos, com base na estrutura de índices numerados dos documentos (chunking hierárquico, seção anterior), incluindo 2 correções manuais pontuais na Azul
2. Subdivisão de cada galho em sub-chunks (~400 caracteres), com referência ao pai
3. Geração de embeddings — a partir dos sub-chunks, não dos galhos originais
4. Busca semântica nos embeddings dos sub-chunks, com devolução do galho pai completo (deduplicado)
5. **Testes de validação** com 5 perguntas reais, cobrindo as 3 companhias e assuntos variados (expiração de milhas, transferência de pontos, cancelamento de conta, taxas). **Resultado: 4/5 (80%)**.

**Refinamento aplicado durante os testes**: o primeiro teste revelou que sub-chunks do meio de um galho grande (sem o título por perto) perdiam contexto temático, enquanto o primeiro sub-chunk de qualquer galho (que contém o título numerado) tinha vantagem artificial na pontuação — títulos regulatórios genéricos ("X. [Tema]. O/A [conceito] é...") tendem a soar parecidos entre si para esse modelo compacto, inflando similaridade mesmo sem relação temática real. Correção: cada sub-chunk (exceto o primeiro) passou a ser prefixado com o título do seu galho pai, restaurando o contexto perdido. Isso elevou o resultado de 3/5 para 4/5.

**Limitação conhecida, aceita conscientemente**: a pergunta "Qual o prazo para receber minhas milhas depois de um voo?" continua falhando mesmo após o ajuste — o sub-chunk correto (menção a "60 dias de prazo" dentro do galho "7. MILHAS SMILES") obtém similaridade 0.497, enquanto trechos de assunto não relacionado da Azul (ex: "Antecipação de voos nacionais/internacionais") pontuam mais alto (0.715), aparentemente por sobreposição lexical superficial ("dias", "voo") sem relação semântica real. Testou-se aumentar `top_n` de 3 para 5 sem sucesso — o galho correto não aparece nem entre os 5 primeiros, com diferença de pontuação substancial (não é uma questão de margem estreita). Uma correção via busca híbrida (combinar similaridade semântica com pontuação de palavras-chave literais) foi cogitada, mas **adiada deliberadamente**: com uma taxa de acerto de 80% e várias etapas do agente ainda pendentes (grounding, fallback, rastreabilidade de fontes), a decisão foi priorizar avançar no pipeline completo, revisitando esse refinamento específico depois, caso testes futuros com o agente completo revelem mais casos do mesmo tipo.

---

## 5. Estrutura de arquivos do projeto

O projeto começou como um único script (`Ler_regulamento.py`), usado para desenvolvimento incremental e aprendizado — cada etapa do pipeline foi construída e testada em sequência dentro desse arquivo. Após a validação completa do agente ponta a ponta, o código foi reorganizado em módulos por responsabilidade, para facilitar leitura, manutenção e o eventual deploy.

```
SAC_Milhas (Arquivos finais)/
├── Dados/
│   └── Regulamento Programas Fidelidade.pdf   (base de conhecimento estática)
├── Source/
│   ├── config.py                    # parâmetros centrais (caminhos, modelos, limiar, preamble)
│   ├── ingestao/
│   │   ├── extractor.py             # extração de texto do PDF
│   │   ├── splitter.py              # divisão por companhia, seções, montagem de galhos, correções manuais
│   │   └── sub_chunker.py           # subdivisão dos galhos em sub-chunks (arquitetura parent-child)
│   ├── busca/
│   │   ├── embeddings.py            # carregamento do modelo e geração de embeddings
│   │   └── retriever.py             # busca semântica com deduplicação por galho pai
│   └── agente/
│       ├── llm_client.py            # conexão e chamada ao Cohere Command R+ via OCI
│       └── qa_agent.py              # orquestração: busca -> fallback -> grounding -> resposta
├── Scripts/
│   └── acionamento_agente.py        # script de uso real: loop interativo de perguntas via terminal
└── Testes/
    └── teste_agente.py              # valida o pipeline completo, com 5 casos de teste (PASSOU/FALHOU)
```

**Nomenclatura em português**: por preferência do desenvolvedor, os nomes de pastas seguem o idioma do restante do projeto (`Source`, `ingestao`, `busca`, `agente`, `Dados`, `Scripts`, `Testes`), em vez da convenção usual em inglês (`src`, `ingestion`, `search`, `agent`, `data`, `scripts`, `tests`). A lógica de organização é a mesma; só o idioma dos nomes muda.

**Validação da migração**: cada módulo foi testado isoladamente e depois em conjunto (via `Scripts/teste_agente.py`), confirmando que os resultados numéricos permanecem idênticos aos obtidos no script original monolítico (232.252 caracteres extraídos, 103 galhos, 629 sub-chunks, mesma resposta e mesmas fontes para a pergunta de teste padrão) — a reorganização não alterou nenhum comportamento do pipeline.

**Script de uso interativo**: `Scripts/teste_agente_otimizado.py` transforma o pipeline num loop de perguntas e respostas — monta toda a base (ingestão, chunking, embeddings, cliente OCI) uma única vez, depois permite fazer múltiplas perguntas seguidas via terminal (`input()`), até o usuário digitar "sair". Testado com sucesso em uma pergunta fora dos casos de validação originais ("como eu consigo milhas pela Latam?"), retornando resposta bem estruturada e fontes coerentes (LATAM, índices 3, 4 e 7).

---

## 6. Regras de funcionamento e limitações (rascunho)

- O agente responde apenas com base no conteúdo do PDF indexado.
- A base de conhecimento é estática — não reflete mudanças nos regulamentos após a data de coleta do documento.
- Não é afiliado a nenhuma das companhias aéreas mencionadas.
- Não é aconselhamento financeiro.

---

## 7. Status geral / roadmap

- [x] Ambiente Python configurado (3.12)
- [x] Autenticação OCI configurada e testada
- [x] Compartment e modelo de chat definidos
- [x] Primeira chamada ao modelo validada
- [x] Extração de texto do PDF real validada
- [x] Chunking por seções numeradas (agrupamento hierárquico em galhos, para as 3 companhias)
- [x] Busca semântica com embeddings (arquitetura parent-child: sub-chunks para busca, galho pai para contexto)
- [x] Teste de validação da busca com conjunto de perguntas (4/5 — 1 limitação conhecida, aceita e documentada)
- [x] Grounding (system prompt via `preamble_override`) — primeiro teste ponta a ponta bem-sucedido
- [x] Lógica de fallback (limiar de similaridade calibrado empiricamente: 0.55, cobre também perguntas fora do escopo)
- [x] Formatação e rastreabilidade de fontes (índice do documento propagado até a resposta final)
- [x] Modularização do código (script único → pacotes por responsabilidade), validada ponta a ponta
- [x] Limpeza e organização final de scripts/testes (`Scripts/acionamento_agente.py`, `Testes/teste_agente.py`, `requirements.txt`)
- [ ] Testes com perguntas reais (bateria mais ampla, agente completo)
- [ ] README final
- [ ] Repositório GitHub
- [ ] Deploy na OCI
