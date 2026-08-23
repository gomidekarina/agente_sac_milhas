"""
Configuração central do projeto: caminhos, nomes de modelo e parâmetros
que podem precisar ser ajustados sem mexer na lógica do código.
"""

# --- Caminhos de arquivos ---
CAMINHO_PDF = "Dados/Regulamento Programas Fidelidade.pdf"

# --- Parâmetros de chunking ---
TAMANHO_SUB_CHUNK = 400  # margem de segurança abaixo dos ~512 caracteres do limite do modelo de embeddings

# --- Modelo de embeddings ---
NOME_MODELO_EMBEDDINGS = "paraphrase-multilingual-MiniLM-L12-v2"

# --- Modelo de chat (Cohere via OCI) ---
NOME_MODELO_CHAT = "cohere.command-r-plus-08-2024"
ENDPOINT_OCI = "https://inference.generativeai.sa-saopaulo-1.oci.oraclecloud.com"

# --- Busca e fallback ---
LIMIAR_MINIMO_RELEVANCIA = 0.55
TOP_N_PADRAO = 3

# --- Regras de fundamentação (grounding) ---
PREAMBLE = """Você é um assistente especializado em programas de milhas e pontos \
de companhias aéreas brasileiras (Smiles, LATAM Pass, TudoAzul).

Responda SOMENTE com base nos trechos de regulamento fornecidos no contexto \
abaixo. Se a resposta não estiver no contexto, diga claramente que não \
encontrou essa informação nos documentos disponíveis — não invente regras.

Sempre que possível, cite de qual programa/companhia (Smiles/Gol, LATAM Pass/LATAM ou TudoAzul/Azul) \
veio a informação, já que as regras variam entre companhias."""

MENSAGEM_FALLBACK = (
    "Não encontrei essa informação nos documentos disponíveis sobre os "
    "programas de milhas (Smiles, LATAM Pass e TudoAzul). Recomendo "
    "consultar diretamente o site oficial do programa para mais detalhes."
)