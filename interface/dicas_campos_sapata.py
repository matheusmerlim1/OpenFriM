"""Balões animados dos campos da sapata (22/dez): rótulo do campo → (animação, explicação). Usados pelo painel Sapata
(interface/janela/sapata_painel) e pela janela "Dados da sapata…" (interface/sapata_ui). Itens da NBR 6118 citados
só pelo número; o texto é nosso."""
from __future__ import annotations

DICAS_SAPATA: dict[str, tuple[str, str]] = {
    "Largura A (em X)": ("largura",
        "Lado da base da sapata na direção X global (mm). Com \"Dimensionar automaticamente\" é o ponto de partida: "
        "o programa procura o menor A × B com balanços iguais que atende à σadm e à base comprimida."),
    "Comprimento B (em Y)": ("comprimento",
        "Lado da base na direção Y global (mm). A tensão no solo usa A × B e as excentricidades da reação em cada "
        "combinação (núcleo central, triangular ou base parcialmente levantada)."),
    "Altura h (na face do pilar)": ("altura",
        "Altura total no encontro com o pilar (mm). Define d para flexão e punção e a classificação rígida/flexível "
        "(NBR 6118, 22.6.1: rígida quando h ≥ (A − a0)/3)."),
    "Altura na borda h0": ("altura",
        "Altura na borda externa (mm). Menor que h = sapata chanfrada (tronco de pirâmide até o pilar + 50 mm de "
        "cada lado); 0 ou igual a h = sapata reta."),
    "Pilar a0 (em X)": ("largura",
        "Dimensão do pilar em X (mm). 0 = do modelo: seção de concreto da barra que chega no nó, ou perfil de aço + "
        "200 mm (placa de base estimada), ou 400 mm sem barra."),
    "Pilar b0 (em Y)": ("comprimento",
        "Dimensão do pilar em Y (mm). 0 = do modelo (como a0). A seção de flexão fica 0,15·a0 para dentro da face "
        "do pilar (método CEB-70)."),
    "Aterro sobre a sapata hs": ("altura",
        "Altura de solo sobre o topo da sapata (mm). Entra no peso estabilizante (tombamento, deslizamento e tensão "
        "no solo); com pedestal, o pedestal atravessa o aterro."),
    "Pedestal (pescoço) entre o nó e a sapata": ("opcao",
        "Coluna curta de concreto entre o nó de apoio e o topo da sapata. Aumenta o braço das forças horizontais: "
        "o momento na base cresce com H·(h + hp)."),
    "Pedestal ap (em X)": ("largura", "Dimensão do pedestal em X (mm); vira o a0 das verificações da sapata."),
    "Pedestal bp (em Y)": ("comprimento", "Dimensão do pedestal em Y (mm); vira o b0 das verificações da sapata."),
    "Altura do pedestal hp": ("altura", "Altura do pedestal, do topo da sapata até o nó (mm)."),
    "Tensão admissível do solo σadm": ("numero",
        "Tensão admissível do solo (kPa), em serviço. A tensão máxima na base (reação + peso da sapata e do aterro) "
        "não passa de σadm; a base comprimida fica em pelo menos 2/3 da área."),
    "Peso específico do solo γs": ("numero", "Peso específico do aterro (kN/m³), típico 18."),
    "Atrito solo–concreto μ": ("numero",
        "Coeficiente de atrito na base contra o deslizamento: resistência = μ·N; fator de segurança mínimo 1,5."),
    "Concreto fck": ("numero",
        "Resistência característica do concreto (MPa). Vem do material de concreto do pilar quando houver; usado "
        "em flexão (γc = 1,4), punção (19.5.3) e ancoragem (9.4)."),
    "Cobrimento inferior": ("altura", "Cobrimento das barras de baixo (mm); d = h − cobrimento − Ø."),
    "Cobrimento lateral": ("largura", "Cobrimento nas faces laterais (mm): define o comprimento das barras e quantas "
                                      "cabem pelo espaçamento."),
    "Coeficiente de reação kv": ("numero",
        "Módulo de reação vertical do solo (kN/m³). Com \"Apoio elástico (molas)\" o nó vira mola: U3 = kv·A·B e, "
        "nas rotações presas, kv·A·B³/12 e kv·B·A³/12 (como as Joint Springs do SAP2000)."),
    "Apoio elástico (molas)": ("fixacao",
        "Troca o apoio rígido por molas calculadas do kv e de A × B (exportadas como JOINT SPRINGS no .$2k). "
        "Desmarcado: o nó continua com o apoio que tem e a sapata só é verificada."),
    "Dimensionar automaticamente (A × B e h pela σadm)": ("opcao",
        "Depois da análise, acha o menor A × B (passo de 50 mm) e h ≥ balanço/3 (sapata rígida) que atendem ao solo "
        "em todas as combinações (os valores digitados são trocados pelos achados)."),
    "Dimensionar a armadura (bitola e espaçamento)": ("opcao",
        "Escolhe a bitola e o espaçamento de menor área por metro que atende à flexão, à armadura mínima e à "
        "ancoragem em cada direção."),
    "Malha superior": ("opcao",
        "Malha no topo para momento negativo quando parte da base levanta (aterro e peso da sapata em balanço)."),
    "Ganchos nas pontas das barras": ("opcao",
        "Ganchos nas pontas: reduzem o comprimento de ancoragem necessário (α = 0,7, NBR 6118 9.4.2.5)."),
    "Barras em A — bitola": ("numero", "Bitola das barras paralelas a A (mm)."),
    "Barras em A — espaçamento": ("vao", "Espaçamento das barras paralelas a A (mm). Usado quando a quantidade é 0."),
    "Barras em A — quantidade": ("numero",
        "Quantidade de barras paralelas a A. Maior que 0 manda sobre o espaçamento (ex.: 4 barras = 4 Ø)."),
    "Barras em B — bitola": ("numero", "Bitola das barras paralelas a B (mm)."),
    "Barras em B — espaçamento": ("vao", "Espaçamento das barras paralelas a B (mm). Usado quando a quantidade é 0."),
    "Barras em B — quantidade": ("numero",
        "Quantidade de barras paralelas a B. Maior que 0 manda sobre o espaçamento."),
    "Malha superior — bitola": ("numero", "Bitola da malha superior (mm)."),
    "Malha superior — espaçamento": ("vao", "Espaçamento da malha superior (mm), nas duas direções."),
    "Arranques — bitola": ("numero", "Bitola das barras de arranque do pilar (mm); \"sem arranques\" = não há."),
    "Arranques — quantidade": ("numero",
        "Quantidade de arranques. A altura útil da sapata tem de ancorar o arranque (comprimento lb da 9.4)."),
}
