#6. Conexão com o Cohere Command R+ (OCI Generative AI)
"""
Cliente de conexão com o modelo de chat (Cohere Command R+, via OCI
Generative AI Service).
"""
import oci


def criar_cliente_llm(endpoint):
    """Cria e devolve o cliente autenticado para chamadas ao modelo de chat."""
    config = oci.config.from_file("~/.oci/config", "DEFAULT")
    return oci.generative_ai_inference.GenerativeAiInferenceClient(
        config=config,
        service_endpoint=endpoint,
        retry_strategy=oci.retry.NoneRetryStrategy(),
        timeout=(10, 240),
    )


def chamar_modelo(client, compartment_id, nome_modelo, preamble, mensagem, max_tokens=500, temperature=0.3):
    """Envia uma mensagem ao modelo de chat e devolve o texto da resposta."""
    chat_request = oci.generative_ai_inference.models.CohereChatRequest()
    chat_request.message = mensagem
    chat_request.preamble_override = preamble
    chat_request.max_tokens = max_tokens
    chat_request.temperature = temperature

    chat_detail = oci.generative_ai_inference.models.ChatDetails()
    chat_detail.serving_mode = oci.generative_ai_inference.models.OnDemandServingMode(
        model_id=nome_modelo
    )
    chat_detail.compartment_id = compartment_id
    chat_detail.chat_request = chat_request

    chat_response = client.chat(chat_detail)
    return chat_response.data.chat_response.text