"""Bateria OpenFriM × SAP2000 da caça de erros 11 (25/dez): as normas além da AISC 360-16 nos modelos pequenos das
baterias anteriores (pórticos e treliças de W, tubo circular, tubo retangular, U, L e 2L). Valores do SAP2000 26 em
bateria_sap_erros11.json (instância própria oculta, malha automática de 500 mm, combinação C1; códigos AISC 360-22 e
360-16 com a preferência 3 = 2,0 (ASD), AISC-ASD89 e API RP2A-WSD2014, padrões do SAP2000): razões por código e o K
(XKMajor, XKMinor) que o SAP2000 calculou para cada barra na AISC-ASD89."""
from __future__ import annotations

from testes import bateria_sap_box as BX
from testes import bateria_sap_erros8 as E8
from testes import bateria_sap_modelos as M
from testes import bateria_sap_modelos_r25 as R

CASOS = {"portico_plano": M.portico_plano, "portico_espacial": M.portico_espacial, "portico_flt": R.portico_flt,
         "viga_biaxial_w": R.viga_biaxial_w, "portico_tubos": M.portico_tubos, "balanco_pipe": R.balanco_pipe,
         "portico_tubo_ret": R.portico_tubo_ret, "balanco_tubo_ret": R.balanco_tubo_ret,
         "trelica_u_param": M.trelica_u_param, "portico_upe": E8.portico_upe, "trelica_l": M.trelica_l,
         "trelica_2l": E8.trelica_2l, "box_mistos": BX.mistos}

# código do SAP2000 → (norma, método) do programa
NORMAS = {"AISC 360-22": ("AISC 360-22", "ASD"), "AISC 360-16": ("AISC 360-16", "ASD"),
          "AISC-ASD89": ("AISC ASD 1989", None), "API RP2A-WSD2014": ("API RP 2A-WSD", None)}


def razoes(m, pasta, codigo: str) -> dict:
    """{barra: razão} do programa pela norma do código do SAP2000, combinação C1, 1ª ordem."""
    from pathlib import Path

    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    pj = Projeto.abrir(escrever_s2k(m, pasta / "m.$2k"), pasta / "t")
    norma, metodo = NORMAS[codigo]
    res = pj.verificar_aisc("1a", motor="interno", norma=norma, metodo=metodo, combos=["C1"])
    return {pj.sap.nome_barra(f): float(r["razao"]) for f, r in res.items() if r.get("razao") is not None}


def pior(of: dict, sap: dict) -> tuple[float, str]:
    """Maior |OF − SAP| ÷ maior razão do SAP2000 no modelo (como bateria_sap_util.diferencas) e a barra."""
    esc = max(sap.values(), default=1.0) or 1.0
    d = [(abs(of[b] - r) / esc, b) for b, r in sap.items() if b in of]
    return max(d, default=(0.0, ""))
