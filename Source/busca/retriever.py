#5. Realização da busca por contexto completo, com deduplicação por galho
"""
Busca semântica nos sub-chunks, com arquitetura parent-child: compara a
pergunta contra os sub-chunks (mais precisos), mas devolve o texto do
galho pai completo, deduplicado.
"""
from sentence_transformers import util


def buscar_com_contexto_completo(pergunta, sub_chunks, embeddings_sub_chunks, modelo, top_n=3):
    embedding_pergunta = modelo.encode([pergunta])
    similaridades = util.cos_sim(embedding_pergunta, embeddings_sub_chunks)[0]

    resultados = []
    for i, sub_chunk in enumerate(sub_chunks):
        resultados.append((similaridades[i].item(), sub_chunk))

    resultados_ordenados = sorted(resultados, key=lambda item: item[0], reverse=True)

    # Deduplicação: só aceita um sub-chunk se o galho pai dele ainda não
    # tiver entrado na lista, evitando repetir o mesmo texto de contexto
    pais_ja_incluidos = set()
    galhos_pais_selecionados = []

    for similaridade, sub_chunk in resultados_ordenados:
        id_pai = sub_chunk["id_galho_pai"]
        if id_pai not in pais_ja_incluidos:
            pais_ja_incluidos.add(id_pai)
            galhos_pais_selecionados.append({
                "similaridade": similaridade,
                "empresa": sub_chunk["empresa"],
                "indice": sub_chunk["indice"],
                "texto": sub_chunk["galho_pai_completo"],
            })
        if len(galhos_pais_selecionados) >= top_n:
            break

    return galhos_pais_selecionados