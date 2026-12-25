# Progresso tempo-35
- [x] 3. pastas usim_*: testes/usuarios/temporarias.py (nova/limpar/antigas); executar/sap_comparar/test_usuario_roteiros
  limpam; com --pasta o projeto (relatório) fica em <pasta>/<roteiro>_<perfil>/projeto_*. 280 pastas antigas (1,6 GB) apagadas;
  82 com < 1 h ficaram (outro processo pode estar usando).
- [x] 1. figuras do relatório do andaime (usuário simulado andaime/andaime, offscreen)
  - 15f1bf9: captura RGBA (interface/janela/captura.py), aparar e cópia na thread do PNG, .pkl do cache no 2º plano.
    Comando Relatório 15,1–15,5 s → 14,1 s. 853 arquivos iguais a menos do ruído do renderizador (±1 em poucos pixels,
    o mesmo entre duas rodadas de antes).
  - 6dc3662: cache_figuras.chaves — estado da tela 1× por figura (não 1× por ângulo).
  - Perfil (imagens_pptx 11 s, 160 figuras × 4 ângulos): Render 5,2 s (8 ms × 640, necessário), desenhar 4,6 s
    (abraçadeiras 2,5 s: add_mesh/add_point_labels do pyvista a cada figura), leitura de pixels 1,6 s.
  - Janela entre figuras: processEvents (sem eventos do usuário) a cada figura; maior intervalo medido 0,41 s.
- [x] 2. Analisar abraçadeiras na plataforma nativa
  - Não reproduzi 1,6–2,2 s; medido 290–325 ms (espera) — 23 Render de ~9 ms no desenhar (cada add_actor do pyvistaqt
    desenha a janela). desenhar() na vista suspende o Render e desenha 1× no fim: espera 289 → 16 ms (iniciante).
    Vale para todo desenho da vista na plataforma nativa.
- Pendência: 1 travamento em 14 rodadas nativas (andaime/iniciante): docx e .sm gravados, .pptx não, CPU parada.
  Não reproduziu em 13 rodadas seguintes; causa não achada.
