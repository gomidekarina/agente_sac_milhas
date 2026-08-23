#7. Regras de fundamentação (fallback & grounding)
"""
Orquestra o fluxo completo do agente: busca -> fallback -> grounding -> resposta.
"""
from Source.busca.retriever import buscar_com_contexto_completo
from Source.agente.llm_client import chamar_modelo


def montar_contexto(resultados_busca):
    partes = [r["texto"] for r in resultados_busca]
    return "\n\n---\n\n".join(partes)


def gerar_resposta(pergunta, sub_chunks, embeddings_sub_chunks, modelo_embeddings,
                    client_llm, compartment_id, nome_modelo_chat, preamble,
                    mensagem_fallback, limiar):
    resultados = buscar_com_contexto_completo(pergunta, sub_chunks, embeddings_sub_chunks, modelo_embeddings)

    melhor_similaridade = resultados[0]["similaridade"]
    if melhor_similaridade < limiar:
        return {"resposta": mensagem_fallback, "fontes": []}

    contexto = montar_contexto(resultados)
    mensagem_usuario = f"Contexto (trechos dos regulamentos):\n\n{contexto}\n\nPergunta do usuário: {pergunta}"

    texto_resposta = chamar_modelo(client_llm, compartment_id, nome_modelo_chat, preamble, mensagem_usuario)

    fontes = [{"empresa": r["empresa"], "indice": r["indice"]} for r in resultados]
    return {"resposta": texto_resposta, "fontes": fontes}