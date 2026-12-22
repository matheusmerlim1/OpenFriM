"""Estruturas de concreto armado (pedido de 22/dez: "com base no SAP adicione um ícone de concreto… pilar em concreto
escolhendo o vergalhão, espaçamento, tamanho do pilar"), seguindo o SAP2000 (Define › Materials › Concrete/Rebar e
Define › Section Properties › Frame Sections › Concrete Rectangular/Circular + Concrete Reinforcement):

- materiais: concreto pela NBR 6118 (fck, Eci/Ecs de 8.2.8, γ = 25 kN/m³, ν = 0,2) e aço CA-50/CA-60;
- armadura: arranjo real das barras (faces, camadas, bitolas misturadas, barras a mais/a menos), estribos;
- secoes: a seção do SAP2000 (Rectangular/Circle) com as propriedades brutas e a armadura em "Concreto";
- detalhamento: avisos de detalhamento da NBR 6118 (taxas, espaçamentos, bitolas) com o item;
- interacao / nbr6118: N-M por compatibilidade de deformações e a verificação das barras (pilar, viga, cortante);
- s2k: tabelas do SAP2000 (MATERIAL PROPERTIES 03B/03E, REBAR SIZES, FRAME SECTION PROPERTIES 02/03)."""
