#4. Geração de embeddings a partir dos sub-chunks
"""
Geração de embeddings a partir dos sub-chunks, usando um modelo local
(sentence-transformers).
"""
from sentence_transformers import SentenceTransformer


def carregar_modelo_embeddings(nome_modelo):
    """Carrega o modelo de embeddings (baixa na primeira vez, depois usa cache local)."""
    return SentenceTransformer(nome_modelo)


def gerar_embeddings(sub_chunks, modelo):
    """Gera um embedding para cada sub-chunk, a partir do texto_sub_chunk."""
    textos = [sc["texto_sub_chunk"] for sc in sub_chunks]
    return modelo.encode(textos, show_progress_bar=True)