# tempo-50
- Alvo 1 FEITO (d5bbd60): causa = MSAA 8 (NVIDIA T600) não determinístico por desenho; suíte com OPENFRIM_MSAA_AMOSTRAS=0.
- d110e14: atores 3D dos perfis 1× por lote. d30beea: aisc360_16 dividido (lote → aisc360_lote).
- f77b9d1 merge memoria-tabelas-figuras (casca 1–7, erros-30). aisc360_lote recebeu cap_fixo (erros-30) e edicao em
  H1.constantes; test_tempo_aisc_lote_divisao compara com 8781121. Testes de norma AISC: 482 passed.
- Próximo: bateria casca/relatório/figuras; medir gargalos (cronometro.py); dividir arquivos perto de 400 linhas.
