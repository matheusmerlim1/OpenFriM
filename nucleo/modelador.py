"""Edição do modelo sem linha de comando: nós, barras, seções (catálogo AISC ou paramétricas), materiais, apoios,
rótulas, padrões de carga, cargas nodais e distribuídas, combinações e norma — e gravação em .$2k (texto do SAP2000),
que é o próprio formato de projeto da interface (o mesmo arquivo abre no SAP2000).

Unidades internas: N, mm (iguais às do leitor). A tela converte kN, kN/m e kN·m.
"""

from __future__ import annotations
from nucleo.conversor_sap import (  # noqa: F401 — reexportados (M.Padrao, M.ModeloSAP…)
    DIRECOES, GDL, LINK_NULO, MODS, CargaBarra, CargaPonto, ModeloSAP, Padrao)
from nucleo.edicao.constantes import (  # noqa: F401
    APOIOS,
    FORMAS,
    GEOMETRIA,
    INSERCAO,
    MATERIAIS_PADRAO,
    NOMES_PROP_LINK,
    NOME_INSERCAO,
    REL_I,
    REL_J,
    TIPOS_COMBO,
    TIPOS_LINK,
    _proximo)
from nucleo.edicao.combinacoes import (  # noqa: F401
    MAX_CASOS,
    PADRAO_CASO,
    combinacoes_das_cargas,
    definir_combinacao,
    formula_combinacao,
    gerar_casos)
from nucleo.edicao.nos_barras import (  # noqa: F401
    _herdar,
    adicionar_barra,
    adicionar_no,
    direcao_nome,
    dividir_barra,
    importar_linhas,
    novo_modelo,
    partir_barra,
    remover_barra,
    remover_no)
from nucleo.edicao.areas import (  # noqa: F401
    adicionar_area,
    carga_area,
    contornos_das_barras,
    definir_secao_area,
    paineis_fechados,
    remover_area)
from nucleo.edicao.links_cargas import (  # noqa: F401
    adicionar_link,
    carga_distribuida,
    carga_nodal,
    definir_apoio,
    definir_atrito,
    definir_prop_link,
    definir_rotulas,
    ligar_nos,
    nos_com_link,
    prop_link_para,
    remover_link,
    tipo_link,
    tipo_padrao)
from nucleo.edicao.secoes import (  # noqa: F401
    _ret_props,
    aplicar_material,
    catalogo,
    catalogo_proprio,
    garantir_material,
    material_padrao,
    perfil_base,
    registrar_secao,
    secao_catalogo,
    secao_de_entrada,
    secao_para,
    secao_parametrica)
from nucleo.edicao.validacao import validar  # noqa: F401
from nucleo.edicao.exportar_sap import (  # noqa: F401
    _componentes,
    _dir_area,
    _linha,
    _sim_txt,
    _v,
    biblioteca_sap,
    escrever_s2k,
    exportar_sap,
    secao_para_sap,
    tabelas_area,
    tabelas_link)
