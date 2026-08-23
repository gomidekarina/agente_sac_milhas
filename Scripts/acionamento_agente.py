import sys
import os
sys.path.append(".")

from dotenv import load_dotenv
from Source.config import (
    CAMINHO_PDF, TAMANHO_SUB_CHUNK, NOME_MODELO_EMBEDDINGS, TOP_N_PADRAO,
    NOME_MODELO_CHAT, ENDPOINT_OCI, PREAMBLE, MENSAGEM_FALLBACK, LIMIAR_MINIMO_RELEVANCIA,
)
from Source.ingestao.extractor import extrair_texto_pdf
from Source.ingestao.splitter import montar_todos_os_galhos
from Source.ingestao.sub_chunker import dividir_em_sub_chunks
from Source.busca.embeddings import carregar_modelo_embeddings, gerar_embeddings
from Source.agente.llm_client import criar_cliente_llm
from Source.agente.qa_agent import gerar_resposta


def montar_pipeline():
    """Executa todo o processamento inicial (ingestão + embeddings + conexão) uma única vez."""
    print("Preparando o agente, aguarde...")

    load_dotenv()

    #1. Extração do PDF base do Regulamento concatenado
    texto = extrair_texto_pdf(CAMINHO_PDF)

    #2. Diagnóstico dos marcadores - Segmentação do texto por trechos
    #de cada companhia (3 blocos: Azul, LATAM, Gol). Sub-etapas 2.1 a 2.6
    #executadas dentro de Source/ingestao/splitter.py.
    todos_galhos = montar_todos_os_galhos(texto)

    #3. Criação de uma lista de sub-divisão de galhos em chunks menores
    sub_chunks = dividir_em_sub_chunks(todos_galhos, TAMANHO_SUB_CHUNK)

    #4. Geração de embeddings a partir dos sub-chunks
    modelo_embeddings = carregar_modelo_embeddings(NOME_MODELO_EMBEDDINGS)
    embeddings_sub_chunks = gerar_embeddings(sub_chunks, modelo_embeddings)

    #6. Conexão com o Cohere Command R+ (OCI Generative AI)
    client_llm = criar_cliente_llm(ENDPOINT_OCI)
    compartment_id = os.environ["OCI_COMPARTMENT_ID"]

    print(f"Agente pronto! {len(todos_galhos)} galhos e {len(sub_chunks)} sub-chunks carregados.\n")

    return sub_chunks, embeddings_sub_chunks, modelo_embeddings, client_llm, compartment_id


def loop_de_perguntas(sub_chunks, embeddings_sub_chunks, modelo_embeddings, client_llm, compartment_id):
    """
    Fica pedindo perguntas ao usuário até ele digitar 'sair'.

    A cada pergunta, gerar_resposta() (Source/agente/qa_agent.py) executa:
    #5. Realização da busca por contexto completo, com deduplicação por galho
    #7. Regras de fundamentação (fallback & grounding)
    """
    while True:
        pergunta = input("Digite sua pergunta (ou 'sair' para encerrar): ")

        if pergunta.strip().lower() == "sair":
            print("Encerrando o agente. Até mais!")
            break

        resultado = gerar_resposta(
            pergunta, sub_chunks, embeddings_sub_chunks, modelo_embeddings,
            client_llm, compartment_id, NOME_MODELO_CHAT, PREAMBLE,
            MENSAGEM_FALLBACK, LIMIAR_MINIMO_RELEVANCIA
        )

        print(f"\nResposta:\n{resultado['resposta']}\n")
        if resultado["fontes"]:
            print("Fontes consultadas:")
            for fonte in resultado["fontes"]:
                print(f"  - {fonte['empresa']}, índice {fonte['indice']}")
        print()


if __name__ == "__main__":
    sub_chunks, embeddings_sub_chunks, modelo_embeddings, client_llm, compartment_id = montar_pipeline()
    loop_de_perguntas(sub_chunks, embeddings_sub_chunks, modelo_embeddings, client_llm, compartment_id)