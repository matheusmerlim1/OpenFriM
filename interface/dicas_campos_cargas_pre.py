"""Textos das dicas animadas dos campos da janela Cargas pré-estabelecidas (interface/cargas_pre_ui.py, 22/dez).
Mesmo formato de interface.dicas_campos_textos (rótulo → (animação, explicação)); registrar() junta em DICAS ao
abrir a janela, sem mexer no dicionário geral. Traduções: nucleo/idioma/{en,es}_interface_15.json."""
from __future__ import annotations

DICAS_CARGAS_PRE: dict[str, tuple[str, str]] = {
    "Buscar": ("cp_buscar",
        "Digite parte do nome, do material ou da norma (ex.: concreto, escada, N-0279, telha). A árvore mostra só "
        "os itens que têm todas as palavras; acento não importa."),
    "Valor": ("cp_valor",
        "Valor da carga na unidade do item (kN/m³, kN/m², kN/m ou kN). Vem da norma ou do valor típico e pode ser "
        "editado para o seu caso; o original fica no cartão acima."),
    "Espessura da camada": ("cp_camada",
        "Espessura (m) da camada do material: peso específico × espessura = carga por área (kN/m²). Ex.: "
        "contrapiso de 4 cm = 0,04 m."),
    "Velocidade básica V0": ("cp_v0",
        "Velocidade básica do vento (m/s) do local, pelas isopletas da NBR 6123 (Figura 1). Típico no Brasil: 30 a "
        "50 m/s."),
    "Fator topográfico S1": ("cp_s1",
        "Fator do relevo (NBR 6123, 5.2): 1,0 em terreno plano ou pouco acidentado; morros e taludes aumentam; vales "
        "protegidos podem usar 0,9."),
    "Fator estatístico S3": ("cp_s3",
        "Grupo da edificação (NBR 6123, Tabela 3): segurança e vida útil — 1,10 para hospitais e bombeiros, 1,00 "
        "para residências e indústria, 0,95 a 0,83 para usos de menor risco."),
    "Categoria de rugosidade": ("cp_rug",
        "Rugosidade do terreno em volta (NBR 6123, 5.3.1): I = mar/lagos, II = campo aberto, III = obstáculos "
        "baixos, IV = subúrbio/zona industrial, V = centro de cidade."),
    "Classe da edificação": ("cp_classe",
        "Pela maior dimensão da superfície atingida (NBR 6123, 5.3.2): A até 20 m, B de 20 a 50 m, C acima de 50 m."),
    "Altura z acima do terreno": ("cp_z",
        "Altura (m) do ponto ou do topo da parte carregada acima do terreno: S2 cresce com a altura (Tabela 2)."),
    "Coeficiente Cp / Ca": ("cp_cp",
        "Coeficiente de pressão ou de arrasto digitado por você (NBR 6123, Anexos e Tabelas): pressão = coeficiente "
        "× q. Use o sinal no sentido da direção escolhida."),
    "Aplicar em": ("cp_aplicar",
        "Onde a carga vai: barras (distribuída kN/m ou concentrada no meio), nós (força kN) ou áreas/chapas "
        "(carga de área kN/m², que a área leva às barras ou à casca)."),
    "Escolher": ("cp_escolher",
        "Clicando na vista: abre o painel Cargas já preenchido para clicar nos nós/barras (com prévia e Ctrl+Z). "
        "Pelos números: aplica direto nos números digitados abaixo."),
    "Números": ("cp_numeros",
        "Números das barras, nós ou áreas separados por vírgula ou espaço; faixa com hífen (ex.: 1, 4, 7-10). "
        "Áreas: vazio = todas as áreas do modelo."),
    "Largura de influência": ("cp_larg",
        "Faixa de piso (m) que cada barra recebe: carga por área × largura = kN/m. Viga interna com vigas a cada "
        "2 m: largura 2 m; viga de borda: 1 m."),
    "Área de influência": ("cp_area",
        "Área (m²) que cada nó recebe: carga por área × área = força no nó (kN). Ex.: pilar no meio de vãos 4 × 5 m: "
        "20 m²."),
    "Comprimento de influência": ("cp_comp",
        "Trecho (m) de carga linear que cada nó recebe: kN/m × comprimento = força no nó (kN)."),
    "Padrão de carga": ("cp_padrao",
        "Padrão onde a carga entra. Sugestão: DEAD para permanentes, LIVE para sobrecarga de uso, WIND para vento; "
        "um padrão novo já nasce com o tipo (Dead/Live/Wind) usado nas combinações."),
    "Direção": ("cp_direcao",
        "Direção global da carga. Gravidade (−Z) para pesos e sobrecargas; X ou Y para vento e cargas horizontais "
        "de guarda-corpo (sinal − inverte o sentido)."),
}


def registrar() -> int:
    """Junta os textos ao dicionário geral das dicas (idempotente). Devolve quantos rótulos há."""
    from interface.dicas_campos_textos import DICAS
    for k, v in DICAS_CARGAS_PRE.items():
        DICAS.setdefault(k, v)
    return len(DICAS_CARGAS_PRE)
