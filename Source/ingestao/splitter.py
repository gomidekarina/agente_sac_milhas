"""
Divide o texto bruto do PDF em galhos organizados por companhia,
seguindo a estrutura hierárquica de índices de cada regulamento.
"""
import re

#2. Diagnóstico dos marcadores - Segmentação do texto por trechos
#de cada companhia (3 blocos: Azul, LATAM, Gol)

#2.1 Localiza os marcadores de transição e corta o texto
def dividir_por_companhia(texto_completo):
    """Localiza os marcadores de transição e corta o texto em 3 blocos (Azul, LATAM, Smiles)."""
    match_latam = re.search(r'^Latam', texto_completo, re.MULTILINE)
    posicao_latam = match_latam.start()
    posicao_smiles = texto_completo.find("REGULAMENTO DO PROGRAMA SMILES")

    bloco_azul = texto_completo[0:posicao_latam]
    bloco_latam = texto_completo[posicao_latam:posicao_smiles]
    bloco_smiles = texto_completo[posicao_smiles:]

    return bloco_azul, bloco_latam, bloco_smiles

#2.2 Dividir LATAM e Gol em seções numeradas
def dividir_em_secoes(texto, empresa):
    """Quebra um bloco de texto em seções, a partir dos números de índice detectados."""
    padrao_secao = re.compile(r'\n(\d+(?:\.\d+)?\.?\s+[A-ZÀ-Ú])')
    texto_marcado = padrao_secao.sub(r'\n<<<SECAO>>>\1', texto)
    partes = texto_marcado.split('<<<SECAO>>>')

    secoes = []
    for parte in partes:
        parte = parte.strip()
        if parte:
            secoes.append({"empresa": empresa, "texto": parte})
    return secoes

#2.3 Montagem de galhos
def montar_galhos(secoes):
    """Agrupa seções em galhos, unindo cada índice principal com seus subtópicos."""
    padrao_numero = re.compile(r'^(\d+)(?:\.\d+)?')

    galhos = []
    galho_atual = None
    ultimo_numero_principal = None

    for secao in secoes:
        match = padrao_numero.match(secao["texto"])
        numero_principal = match.group(1) if match else None

        eh_novo_galho = (galho_atual is None) or (numero_principal != ultimo_numero_principal)

        if eh_novo_galho:
            if galho_atual is not None:
                galhos.append(galho_atual)
            galho_atual = {
                "empresa": secao["empresa"],
                "numero_principal": numero_principal or "0",
                "texto_completo": secao["texto"],
            }
            ultimo_numero_principal = numero_principal
        else:
            galho_atual["texto_completo"] += "\n\n" + secao["texto"]

    if galho_atual is not None:
        galhos.append(galho_atual)

    return galhos


def dividir_por_reinicio(secoes):
    """Detecta sub-documentos concatenados dentro de um bloco (caso específico da Azul)."""
    padrao_numero = re.compile(r'^(\d+)(?:\.\d+)?')

    sub_documentos = []
    documento_atual = []
    ultimo_numero = 0

    for secao in secoes:
        match = padrao_numero.match(secao["texto"])
        numero_atual = int(match.group(1)) if match else ultimo_numero

        if numero_atual < ultimo_numero:
            if documento_atual:
                sub_documentos.append(documento_atual)
            documento_atual = []

        documento_atual.append(secao)
        ultimo_numero = numero_atual

    if documento_atual:
        sub_documentos.append(documento_atual)

    return sub_documentos

#2.4 Quebra de galhos Azul: Sub-documentos
def montar_galhos_azul(bloco_azul):
    """Aplica a divisão por sub-documentos e monta os galhos, específico para a Azul."""
    secoes_azul = dividir_em_secoes(bloco_azul, "Azul")
    sub_documentos_azul = dividir_por_reinicio(secoes_azul)

    galhos_azul = []
    for indice_doc, secoes_do_documento in enumerate(sub_documentos_azul):
        galhos_do_documento = montar_galhos(secoes_do_documento)
        for galho in galhos_do_documento:
            galho["sub_documento"] = indice_doc
        galhos_azul.extend(galhos_do_documento)

    return galhos_azul

#2.5 Quebra de galhos Azul: Correções manuais
def aplicar_correcoes_manuais_azul(galhos):
    """
    Correções pontuais (hard-coded) para dois pontos específicos do documento
    da Azul, onde o extrator do PDF não inseriu quebra de linha antes do
    número da seção. Ver decisoes_projeto.md para o raciocínio completo.
    """
    for galho in galhos[:]:
        if galho.get("sub_documento") == 2 and galho["numero_principal"] == "27":
            marcador = "Azul – Termos e Condições Status Match"
            if marcador in galho["texto_completo"]:
                indice = galho["texto_completo"].find(marcador)
                texto_item1 = galho["texto_completo"][indice:].strip()
                galho["texto_completo"] = galho["texto_completo"][:indice].strip()
                galhos.append({
                    "empresa": "Azul", "sub_documento": 3, "numero_principal": "1",
                    "texto_completo": texto_item1, "correcao_manual": True,
                })

        if galho.get("sub_documento") == 3 and galho["numero_principal"] == "5":
            match = re.search(r'\d+\.\s+Desafio Status Match', galho["texto_completo"])
            if match:
                indice = match.start()
                texto_item6 = galho["texto_completo"][indice:].strip()
                galho["texto_completo"] = galho["texto_completo"][:indice].strip()
                galhos.append({
                    "empresa": "Azul", "sub_documento": 3, "numero_principal": "6",
                    "texto_completo": texto_item6, "correcao_manual": True,
                })

    return galhos

#2.6 Consolidação de galhos em lista única
def montar_todos_os_galhos(texto_completo):
    """Função principal: orquestra todo o pipeline de chunking, do texto bruto aos galhos finais."""
    bloco_azul, bloco_latam, bloco_smiles = dividir_por_companhia(texto_completo)

    secoes_latam = dividir_em_secoes(bloco_latam, "LATAM")
    secoes_smiles = dividir_em_secoes(bloco_smiles, "Smiles")

    galhos_latam = montar_galhos(secoes_latam)
    galhos_smiles = montar_galhos(secoes_smiles)
    galhos_azul = montar_galhos_azul(bloco_azul)
    galhos_azul = aplicar_correcoes_manuais_azul(galhos_azul)

    todos_galhos = []
    todos_galhos.extend(galhos_smiles)
    todos_galhos.extend(galhos_latam)
    todos_galhos.extend(galhos_azul)

    for i, galho in enumerate(todos_galhos):
        galho["id"] = i

    return todos_galhos