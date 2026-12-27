# tempo-50
- Alvo 1 FEITO (d5bbd60): causa = MSAA 8 (NVIDIA T600) não determinístico por desenho; suíte com OPENFRIM_MSAA_AMOSTRAS=0.
- d110e14: atores 3D dos perfis 1× por lote. d30beea: aisc360_16 dividido (lote → aisc360_lote).
- f77b9d1 merge memoria-tabelas-figuras (casca 1–7, erros-30). aisc360_lote recebeu cap_fixo (erros-30) e edicao em
  H1.constantes; test_tempo_aisc_lote_divisao compara com 8781121. Testes de norma AISC: 482 passed.
- Próximo: bateria casca/relatório/figuras; medir gargalos (cronometro.py); dividir arquivos perto de 400 linhas.
- Perfil (usuário simulado andaime/andaime): comando Relatório 12,5 s = Render 8,3 s (691 × 12 ms, GPU/MSAA, necessário)
  + desenhar 3,5–4,8 s (add_mesh/remove_actor/apply_cmap do pyvista) + leitura de pixels/cache. Análise 0,44 s, verificação
  ~0,06 s no andaime — não são gargalo. test_memoria_mc[AISC 360-16] falha já em memoria-tabelas-figuras (G_AISC sem ν,
  erros-29/30: o teste ainda procura ν) — não é do tempo-50.
- limpar_plotter.limpar no zerar do lote (sem remove_actor por ator): 1,30 → 0,82 ms por limpeza de 43 atores;
  ~8 500 atores no relatório do andaime (~0,1 s). Figuras iguais byte a byte. Bateria figuras/relatório/organização 321 ok.
- nucleo/normas/asd89.py (380) dividido: lote → asd89_lote (322 + 75). Teste test_tempo_asd89_lote_divisao (igual ao de 8bb1765).
  Normas/lote: 1242 passed (só o test_memoria_mc antigo).
- nucleo/opensees.py (384) dividido: eixos_z/eixos_lote/cortante_pdelta → opensees_eixos (329 + 67). Teste
  test_tempo_opensees_divisao (igual ao de 0914bb5). opensees/equilíbrio/idioma/organização/web: 763 passed.
- Pendências: test_memoria_mc[AISC 360-16] (ν na memória, de erros-29/30); Render das figuras (8 s) só cai com MSAA
  menor (decisão do usuário); projeto.py (380) e sap/mastan.py (370) perto de 400, não divididos (casca-2/erros-31).
