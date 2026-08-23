#1. Extração do PDF base do Regulamento concatenado
"""
Extração de texto bruto do PDF de regulamentos.
"""
from pypdf import PdfReader


def extrair_texto_pdf(caminho_pdf):
    """Lê o PDF e devolve todo o texto extraído como uma única string."""
    leitor = PdfReader(caminho_pdf)

    texto_completo = ""
    for pagina in leitor.pages:
        texto_completo += pagina.extract_text()

    return texto_completo