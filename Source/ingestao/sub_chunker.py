#3. Criação de uma lista de sub-divisão de galhos em chunks menores
"""
Subdivide os galhos em sub-chunks menores, para caberem no limite de
tokens do modelo de embeddings, preservando referência ao galho pai
(arquitetura parent-child).
"""


def dividir_em_sub_chunks(galhos, tamanho_sub_chunk):
    """Divide cada galho em pedaços menores, prefixando com o título para manter contexto."""
    sub_chunks = []

    for id_pai, galho in enumerate(galhos):
        texto = galho["texto_completo"]
        titulo = texto.split("\n")[0][:100]
        indice = galho.get("numero_principal", "?")

        if len(texto) <= tamanho_sub_chunk:
            sub_chunks.append({
                "empresa": galho["empresa"],
                "indice": indice,
                "id_galho_pai": id_pai,
                "galho_pai_completo": texto,
                "texto_sub_chunk": texto,
            })
            continue

        inicio = 0
        while inicio < len(texto):
            fim = inicio + tamanho_sub_chunk
            pedaco = texto[inicio:fim]
            pedaco_com_contexto = f"{titulo}\n{pedaco}" if inicio > 0 else pedaco
            sub_chunks.append({
                "empresa": galho["empresa"],
                "indice": indice,
                "id_galho_pai": id_pai,
                "galho_pai_completo": texto,
                "texto_sub_chunk": pedaco_com_contexto,
            })
            inicio = fim

    return sub_chunks