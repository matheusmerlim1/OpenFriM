"""Modelo do SAP2000 (.$2k / .s2k / .sdb) → modelo do MASTAN2 (um por combinação).

Leitura (ler_sap / modelo_de_tabelas): unidades do arquivo (N, kN, kgf, tonf, lb, kip × mm, cm, m, in, ft) → N, mm;
nós e barras com nome de texto ("N1", "CP-1") viram números internos e o nome original volta na gravação; ângulo de
eixos locais; cargas nodais, distribuídas (globais, projetadas e locais) e pontuais nas barras; casos de carga com
vários padrões e combinações de combinações (expandir); cargas de área para barras One way e Two way (conferidas no
SAP2000 26 em 08/dez: One way vai inteira às bordas perpendiculares ao eixo local 1 da área; Two way = linhas a 45°).
O que o programa não representa (molas, links, constraints, trechos rígidos…) entra na lista m.avisos.

O MASTAN2 tem UM carregamento por modelo, só carga uniforme por barra (eixos locais) e não tem ponto de inserção.
Por isso, para cada combinação do SAP2000:
- cada barra é subdividida (trechos ≤ `trecho_max` e nos pontos de mudança de carga); cada trecho recebe a carga
  média do trecho (resultante exata) nos eixos locais; carga pontual vira força no nó do corte;
- ponto de inserção (cardinal point ≠ centroide) → barra rígida do nó até o centroide da seção;
- rótulas (M2/M3) → ligação rotulada na ponta do trecho;
- peso próprio (SelfWtMult) = γ·A ao longo de −Z;
- modificadores de propriedade (da seção e da barra) multiplicam A, I, J;
- Direct Analysis (AISC 360) opcional: E' = 0,8 E e ν' tal que G não muda (SAP reduz só EA e EI; τb = 1).
Coordenadas: MASTAN2 usa Y vertical → (Xm, Ym, Zm) = (Xs, Zs, −Ys).
"""

from __future__ import annotations
from nucleo import areas as AR  # noqa: F401 — reexportados
from nucleo.leitor_s2k import ler_tabelas  # noqa: F401
from nucleo.modelo import Barra, Ligacao, Material, Modelo, No, Secao  # noqa: F401
from nucleo.sap.constantes import (  # noqa: F401
    ACEL,
    COMPRIMENTO,
    DIRECOES,
    FORCA,
    FORMAS_VERIFICADAS,
    GRAVIDADE,
    G_SAP,
    MODS,
    SAP_PARA_MASTAN,
    SINAL_ABAS_U,
    _GDL_NULO_MASTAN)
from nucleo.sap.modelo_sap import (  # noqa: F401
    CargaBarra,
    CargaPonto,
    GDL,
    LINK_FATOR,
    LINK_NULO,
    ModeloSAP,
    Padrao,
    _Rotulos,
    _expandir1,
    _geometria,
    _sim,
    _somar,
    _unidades,
    combos_analisaveis,
    expandir,
    padrao)
from nucleo.sap.leitura import _tem_automaticas, ler_sap, modelo_de_tabelas  # noqa: F401
from nucleo.sap.conferencia import _cargas_geradas, _conferir_modelo, _direcao, _distancias, _ler_links  # noqa: F401
from nucleo.sap.areas_sap import (  # noqa: F401
    _aplicar_borda,
    _areas_na_malha,
    _areas_nativas,
    _barras_na_borda,
    _cargas_area_analise,
    _cargas_de_area,
    _dois_sentidos_retangulo,
    _geometria_barras,
    _retangulo,
    _tipo_area,
    _um_sentido,
    eixos_area)
from nucleo.sap.mastan import _links_para_analise, montar_mastan  # noqa: F401
from nucleo.sap.geometria import (  # noqa: F401
    _ligacao,
    _media_trapezios,
    _offset_cardinal,
    angulo_principal,
    deslocamentos_no,
    nos_no_meio)
