"""Textos das dicas animadas de Configurar cascas… e do "Face da casca" (casca-4, 29/dez). Mesmo formato de
interface.dicas_campos_textos: rótulo → (animação, explicação). Os rótulos só desta janela entram no dicionário
geral; "Espessura", "Material" e os botões valem só nela (contexto "casca" de interface.dica_campos).
Animações: interface.dica_campo_casca. Traduções: nucleo/idioma/{en,es}_casca4.json."""
from __future__ import annotations

GERAIS: dict[str, tuple[str, str]] = {
    "Elemento das barras": ("casca_tam_barra",
        "Tamanho do elemento de casca ao longo das barras convertidas (mm). Automático = cerca de 1/4 da maior "
        "dimensão do perfil; menor = mais elementos, mais preciso e mais lento."),
    "Elemento das áreas": ("casca_tam_area",
        "Tamanho do elemento das áreas de casca (chapas, lajes) em mm. Típico: 4 a 10 elementos no menor vão."),
    "Tolerância de união": ("casca_tol",
        "Distância máxima (mm) entre um nó da casca e o eixo de uma barra para os dois ficarem ligados."),
    "Formulação": ("casca_form",
        "Espessa (Mindlin, com deformação por cortante, Shell-Thick do SAP2000) ou Fina (Kirchhoff, sem "
        "cortante, Shell-Thin). Fina para chapas finas (vão/espessura > 20)."),
    "Superfície de referência": ("casca_ref",
        "Onde ficam os nós na espessura: plano médio, face de cima, face de baixo ou numa razão especificada. "
        "Fora do plano médio a casca fica excêntrica em relação aos nós."),
    "Razão (0 fundo – 1 topo)": ("casca_razao",
        "Posição dos nós na espessura quando a superfície é 'Razão especificada': 0 = fundo, 0,5 = meio, 1 = topo."),
    "Forma do elemento": ("casca_forma",
        "Forma dos elementos das áreas de casca: quadriláteros, triângulos (como o SAP2000) ou misto "
        "(quadriláteros com triângulos na transição, como o SOLIDWORKS)."),
    "Chapas só carga / diafragma": ("casca_chapas",
        "Na análise em cascas toda chapa vira casca na superfície média, ligada à face do perfil onde encosta. "
        "As chapas 'só carga' e 'diafragma' viram casca da espessura e do material delas (padrão) ou ficam como "
        "em barras (a carga vai às vigas; o diafragma amarra os cantos)."),
    "Forma do elemento (área)": ("casca_forma",
        "Forma dos elementos só das áreas marcadas; (padrão) = a do Geral."),
    "Malha (barra / área)": ("casca_malha_sel",
        "Tamanho do elemento só das cascas marcadas (mm); vazio = o geral. Afine onde a tensão concentra."),
    "Manter como barra (não vira casca)": ("casca_barra",
        "A barra marcada fica como elemento de barra na análise em cascas (ligada às cascas vizinhas)."),
    "Face da casca": ("casca_face",
        "Face onde se lê a tensão nas cascas: superior (topo), inferior (fundo), meio da espessura (só "
        "membrana) ou a pior das duas faces, como o Topo/Fundo do SOLIDWORKS Simulation."),
}

SO_CASCA: dict[str, tuple[str, str]] = {
    "Espessura": ("casca_espessura",
        "Espessura das cascas marcadas (mm); vazio = a do perfil ou da seção da área."),
    "Material": ("casca_material",
        "Material das cascas marcadas; (padrão) = o do perfil ou da seção da área."),
    "✓ Aplicar": ("casca_aplicar",
        "Grava o Geral e aplica os parâmetros preenchidos às cascas marcadas (Ctrl+Z desfaz)."),
    "Excluir casca": ("casca_excluir",
        "Parede de barra: sai da análise (Regerar automático a traz de volta). Área: sai do modelo."),
    "Criar casca…": ("casca_criar",
        "Abre Chapa / Área (aba 2) para desenhar uma casca nova pelo esboço ou pelas barras do contorno."),
    "Regerar automático": ("casca_regerar",
        "Apaga os ajustes e as exclusões das paredes das barras: volta tudo ao automático."),
    "Selecionar todas": ("casca_todas", "Marca todas as cascas da lista."),
    "Nenhuma": ("casca_nenhuma", "Desmarca todas as cascas da lista."),
    # Controle de malha (interface.casca_controle_ui; animações em interface.dica_campo_casca2)
    "Tamanho no controle": ("ctrl_tam",
        "Tamanho do elemento junto do controle (mm). Não fica menor que 3 × a tolerância de união."),
    "Razão de transição": ("ctrl_razao",
        "Quanto cada elemento pode crescer em relação ao vizinho ao se afastar do controle até o tamanho geral. "
        "Típico: 1,3 a 1,5; perto de 1 = transição longa (mais elementos)."),
    "+ Nós selecionados": ("ctrl_nos",
        "Controle nos nós selecionados na vista (ou nas pontas das barras selecionadas): ligações, apoios, cantos."),
    "+ Barras selecionadas": ("ctrl_barras",
        "Controle ao longo das barras marcadas na lista ou selecionadas na vista."),
    "+ Furos das áreas": ("ctrl_furos",
        "Controle na borda dos furos das áreas marcadas na lista (concentração de tensão)."),
    "Atualizar controle": ("ctrl_atualizar",
        "O controle marcado na lista passa a ter o tamanho e a razão dos campos."),
    "Excluir controle": ("ctrl_excluir", "Tira o controle marcado: a malha volta ao tamanho geral ali."),
    # Análise inteligente (interface.casca_inteligente_ui; animações em interface.dica_campo_casca5/5b)
    "Modo da análise inteligente": ("casca_modo_int",
        "Automático: 1ª passada em barras; as ligações e os trechos com razão acima do limite viram casca. Tudo "
        "casca = Cascas; tudo barra = Barras; Escolher partes = só as barras e ligações escolhidas."),
    "Limite da razão de tensão": ("casca_limite",
        "No automático, os trechos com razão de tensão (1ª passada em barras) a partir deste valor viram casca."),
    "Trecho da ligação em casca": ("casca_trecho",
        "Comprimento de cada barra junto da ligação que vira casca (mm). Automático = o maior entre 1,5 × a altura "
        "do perfil, 2 × a maior altura das barras do nó e 150 mm, até 45 % da barra."),
    "Passadas": ("casca_passadas",
        "Número de passadas do automático: depois da passada mista, os trechos que passarem do limite também "
        "viram casca e a análise se repete; o log diz se convergiu."),
    "Máx. ligações em casca": ("casca_max_lig",
        "No automático, no máximo este número de ligações vira casca: se o modelo tem mais, entram as de maior "
        "razão de tensão na 1ª passada em barras (o log diz quais). Todas = sem teto (treliça densa fica lenta)."),
    "Partes escolhidas": ("casca_partes",
        "Escolher partes: as barras e ligações escolhidas ficam casca (o resto barra) ou ficam barra (o resto casca)."),
    "Regra da ligação": ("casca_regra",
        "Quem passa no nó: o pilar passa e a viga para na face dele (padrão), ou a viga passa e o pilar para."),
    "Geometria da ligação": ("casca_geometria",
        "Real: as paredes são aparadas ou estendidas até a face da outra barra e soldadas por nós comuns; corpo "
        "rígido: cada barra é amarrada ao nó por um corpo rígido."),
    "+ Barras escolhidas": ("casca_esc_barras",
        "As barras marcadas na lista ou selecionadas na vista entram nas partes escolhidas (modo Escolher partes)."),
    "+ Ligações escolhidas": ("casca_esc_lig",
        "Os nós selecionados na vista viram ligações escolhidas: o trecho de cada barra junto deles."),
    "Limpar partes": ("casca_limpar_partes", "Apaga as barras e ligações escolhidas."),
    "Mostrar o que vira casca": ("casca_mostrar",
        "Realça na vista, antes de rodar, as barras e os nós que viram casca no modo escolhido; o resto fica barra."),
}
DICAS_CASCA = {**GERAIS, **SO_CASCA}
