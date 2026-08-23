import sys
import os
sys.path.append(".")

from dotenv import load_dotenv
from Source.config import CAMINHO_PDF, TAMANHO_SUB_CHUNK, NOME_MODELO_EMBEDDINGS, TOP_N_PADRAO
from Source.ingestao.extractor import extrair_texto_pdf
from Source.ingestao.splitter import montar_todos_os_galhos
from Source.ingestao.sub_chunker import dividir_em_sub_chunks
from Source.busca.embeddings import carregar_modelo_embeddings, gerar_embeddings
from Source.busca.retriever import buscar_com_contexto_completo


CASOS_DE_TESTE = [
    {
        "pergunta": "Como funciona a expiração de milhas na Smiles?",
        "trecho_esperado": "VALIDADE DAS MILHAS SMILES",
    },
    {
        "pergunta": "Qual o prazo para receber minhas milhas depois de um voo?",
        "trecho_esperado": "dias de prazo",
    },
    {
        "pergunta": "Posso transferir meus pontos para outra pessoa na Azul?",
        "trecho_esperado": "Elegibilidade",
    },
    {
        "pergunta": "O que acontece se eu cancelar minha conta no programa Smiles?",
        "trecho_esperado": "CANCELAMENTO, SUSPENSÃO E EXCLUSÃO",
    },
    {
        "pergunta": "Existe taxa para transferir pontos entre contas na LATAM?",
        "trecho_esperado": "Cobrança de taxa de transferência",
    },
]


def preparar_base_de_busca():
    """Monta a base de sub-chunks e embeddings, reaproveitada por todos os casos de teste."""
    load_dotenv()

    #1. Extração do PDF base do Regulamento concatenado
    texto = extrair_texto_pdf(CAMINHO_PDF)

    #2. Diagnóstico dos marcadores - Segmentação do texto por trechos
    #de cada companhia (3 blocos: Azul, LATAM, Gol). Executada dentro de
    #Source/ingestao/splitter.py, cobrindo internamente as sub-etapas:
    #   2.1 Localiza os marcadores de transição e corta o texto
    #   2.2 Divide LATAM e Gol em seções numeradas
    #   2.3 Monta os galhos (agrupamento hierárquico por índice)
    #   2.4 Quebra de galhos Azul: detecção de sub-documentos
    #   2.5 Quebra de galhos Azul: correções manuais pontuais
    #   2.6 Consolidação de todos os galhos em uma lista única
    todos_galhos = montar_todos_os_galhos(texto)
    print(f"Total de galhos consolidados: {len(todos_galhos)}")

    #3. Criação de uma lista de sub-divisão de galhos em chunks menores
    sub_chunks = dividir_em_sub_chunks(todos_galhos, TAMANHO_SUB_CHUNK)
    print(f"Total de sub-chunks gerados: {len(sub_chunks)}")

    #4. Geração de embeddings a partir dos sub-chunks
    modelo_embeddings = carregar_modelo_embeddings(NOME_MODELO_EMBEDDINGS)
    embeddings_sub_chunks = gerar_embeddings(sub_chunks, modelo_embeddings)
    print(f"Embeddings gerados: {len(embeddings_sub_chunks)}\n")

    return sub_chunks, embeddings_sub_chunks, modelo_embeddings


def rodar_testes(casos, sub_chunks, embeddings_sub_chunks, modelo, top_n=TOP_N_PADRAO):
    """
    #5. Realização da busca por contexto completo, com deduplicação por galho pai.
    Valida, para um conjunto de perguntas conhecidas, se o trecho esperado
    aparece entre os resultados retornados pela busca.
    """
    acertos = 0

    for caso in casos:
        resultados = buscar_com_contexto_completo(
            caso["pergunta"], sub_chunks, embeddings_sub_chunks, modelo, top_n=top_n
        )
        textos_encontrados = [r["texto"] for r in resultados]

        acertou = any(caso["trecho_esperado"].lower() in texto.lower() for texto in textos_encontrados)

        status = "PASSOU" if acertou else "FALHOU"
        if acertou:
            acertos += 1

        print(f"[{status}] {caso['pergunta']}")
        if not acertou:
            print(f"   Esperava encontrar: '{caso['trecho_esperado']}'")
            for r in resultados:
                print(f"   -> similaridade {r['similaridade']:.3f}: {r['texto'][:80].strip()}")

    print(f"\nResultado final: {acertos}/{len(casos)} testes passaram")
    return acertos, len(casos)


if __name__ == "__main__":
    sub_chunks, embeddings_sub_chunks, modelo_embeddings = preparar_base_de_busca()
    rodar_testes(CASOS_DE_TESTE, sub_chunks, embeddings_sub_chunks, modelo_embeddings)