import os

# A suíte não abre o SAP2000 por conta própria (leitura de vento automático etc.); os testes que o usam ligam
# TESTE_SAP2000=1 e apagam esta variável.
if os.environ.get("TESTE_SAP2000") != "1":
    os.environ["OPENSEES_SEM_SAP"] = "1"
