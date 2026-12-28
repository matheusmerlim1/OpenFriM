"""Leitura do .$2k — continuação de nucleo/sap/leitura.modelo_de_tabelas (dividida na rodada 49 de tempo: o
arquivo estava com 392 linhas): casos e combinações; tabelas próprias do programa e dos módulos (verificação,
atrito, chumbadores, sapatas, molas de nó, cabos, lingas, cintas, abraçadeiras, fadiga, cores, títulos, esboço,
concreto…). O mesmo código, na mesma ordem, com as mesmas variáveis."""
from __future__ import annotations

from nucleo.sap.constantes import ACEL
from nucleo.sap.modelo_sap import _sim, combos_analisaveis


def casos_e_combinacoes(m, T: dict, fL: float, aviso) -> None:
    """LOAD CASE DEFINITIONS, cargas dos casos (padrões e aceleração), fonte de massa, avisos dos não lineares e
    COMBINATION DEFINITIONS (com a descrição própria)."""
    tipos = {r["Case"]: r.get("Type", "LinStatic") for r in T.get("LOAD CASE DEFINITIONS", [])}
    for c, t in tipos.items():
        m.casos[c] = {"tipo": t, "cargas": []}
    from nucleo.sap.caso_inicial import ler as _ler_inicial          # erros-39: InitialCond (caso não linear)
    _ler_inicial(m, T, aviso)
    for r in T.get("CASE - STATIC 1 - LOAD ASSIGNMENTS", []):
        if r["Case"] not in m.casos:
            continue
        tipo = r.get("LoadType", "Load pattern")
        if tipo == "Load pattern":
            m.casos[r["Case"]]["cargas"].append((r["LoadName"], float(r.get("LoadSF", 1.0))))
        elif tipo == "Accel" and str(r.get("LoadName", "")).replace("Accel ", "") in ("UX", "UY", "UZ"):
            d = str(r["LoadName"]).replace("Accel ", "")
            m.casos[r["Case"]]["cargas"].append((ACEL + d, float(r.get("TransAccSF", r.get("LoadSF", 0.0))) * fL))
        else:
            aviso(f"carga '{r.get('LoadName')}' ({tipo}) do caso {r['Case']} ignorada")
    ms = T.get("MASS SOURCE", [])
    if ms:
        nome = next((r["MassSource"] for r in ms if _sim(r.get("IsDefault", "No"))), ms[0].get("MassSource"))
        regs = [r for r in ms if r.get("MassSource", nome) == nome]
        m.massa = {"elementos": _sim(regs[0].get("Elements", "Yes")),
                   "cargas": [(r["LoadPat"], float(r.get("Multiplier", 1.0))) for r in regs if r.get("LoadPat")]
                   if _sim(regs[0].get("Loads", "No")) else []}
        if _sim(regs[0].get("Masses", "No")) and T.get("JOINT ADDED MASS ASSIGNMENTS"):
            aviso("massas adicionais de nó ignoradas nas cargas de aceleração")
    if m.massa.get("elementos") and T.get("AREA SECTION ASSIGNMENTS") and any(
            ACEL in str(n) for d in m.casos.values() for n, _ in d["cargas"]):
        aviso("massa própria das áreas (chapas) não entra nas cargas de aceleração — só a das barras")
    nl = [c for c, d in m.casos.items() if d["tipo"] == "NonStatic" and d["cargas"]]
    if nl:
        aviso(f"{len(nl)} caso(s) não linear(es) do SAP2000 ({', '.join(nl[:5])}{'…' if len(nl) > 5 else ''}) "
              "entram como soma dos padrões; a análise (1ª ordem, P-Δ…) é a escolhida no programa")
    combos = {}
    for r in T.get("COMBINATION DEFINITIONS", []):
        c = combos.setdefault(r["ComboName"], {"tipo": None, "aco": None, "casos": []})
        if "ComboType" in r:
            c["tipo"], c["aco"] = r["ComboType"], r.get("SteelDesign")
        c["casos"].append((r["CaseName"], float(r["ScaleFactor"])))
    m.combos = combos
    from nucleo.combos_descricao import TABELA as _T_DESC, ler_s2k as _ler_desc
    _ler_desc(m, T.get(_T_DESC))                       # descrição das combinações (tabela própria; antigo: sem)
    fora = [c for c in combos if c not in combos_analisaveis(m)]
    if fora:
        aviso(f"{len(fora)} combinação(ões) não linear(es) ou com caso não estático ficam só para gravar "
              f"(não analisadas): {', '.join(fora[:8])}{'…' if len(fora) > 8 else ''}")


def tabelas_proprias(m, T: dict, rj, rf, fF: float, fL: float, tensao: float, aviso) -> None:
    """Depois da conferência do modelo: as tabelas próprias do programa e dos módulos, na ordem de antes."""
    m.verificacao = dict((T.get("OPENSEES INTERFACE - VERIFICACAO") or [{}])[0])
    from nucleo.atrito import TABELA as _T_ATRITO, ler_s2k as _ler_atrito
    m.atrito = {j: mu for j, mu in _ler_atrito(T.get(_T_ATRITO), rj).items() if j in m.juntas}
    from nucleo.chumbadores import TABELA as _T_CHUMB, ler_s2k as _ler_chumb
    m.chumbadores = {j: c for j, c in _ler_chumb(T.get(_T_CHUMB), rj).items() if j in m.restricoes}
    from nucleo.sapatas_s2k import aplicar_leitura as _ler_sapatas    # sapatas (+ apoio original sob as molas)
    _ler_sapatas(m, T, rj)
    from nucleo.molas_no import ler as _ler_molas_no                  # molas de nó do SAP2000 (erros-15)
    _ler_molas_no(m, T, rj, fF, fL, aviso)
    from nucleo.cabos import TABELA as _T_CABOS, ler_s2k as _ler_cabos
    for f in _ler_cabos(T.get(_T_CABOS), rf):
        if f in m.barras:
            m.barras[f]["cabo"] = True
    from nucleo import lingas as _LG                       # linga (elemento próprio); antigo: IcLingas → linga
    _LG.ler_s2k(m, T.get(_LG.TABELA), rf)
    _LG.migrar(m)
    from nucleo.cintas import TABELA as _T_CINTAS, ler_s2k as _ler_cintas
    _ler_cintas(m, T.get(_T_CINTAS))
    from nucleo.abracadeiras import TABELA_EXC as _T_EXC, ler_s2k as _ler_exc
    for f, r in _ler_exc(T.get(_T_EXC), rf).items():
        if f in m.barras:
            m.barras[f]["exc_j"] = r
    from nucleo.fadiga import TABELA as _T_FADIGA, ler_s2k as _ler_fadiga
    m.fadiga = _ler_fadiga(T.get(_T_FADIGA), rf)
    if T.get("OPENSEES INTERFACE - CORES"):
        from nucleo.cores_modelo import ler_s2k as _ler_cores
        m.cores = _ler_cores(T["OPENSEES INTERFACE - CORES"])
    from nucleo.titulos_vista import TABELA as _T_TIT, ler_s2k as _ler_tit
    m.titulos_vista = _ler_tit(T.get(_T_TIT))
    from nucleo.visibilidade import TABELA as _T_VIS, ler_s2k as _ler_vis
    m.ocultos_vista = _ler_vis(T.get(_T_VIS))
    from nucleo.origem import TABELA as _T_ORIGEM, ler_s2k as _ler_origem
    m.origem = _ler_origem(T.get(_T_ORIGEM))
    from nucleo.esboco import ler_s2k as _ler_esboco
    m.esboco = _ler_esboco(T)
    from nucleo.linha_tempo import TABELA as _T_TEMPO, ler_s2k as _ler_tempo
    _ler_tempo(m, T.get(_T_TEMPO), rf, rj)
    from nucleo.giro_barra import TABELA as _T_GIRO, ler_s2k as _ler_giro
    _ler_giro(m, T.get(_T_GIRO), rf)                   # giro barra a barra (19/dez)
    from nucleo import carga_grupos_s2k as _GC         # grupos de carga/fixação e cor dos padrões (23/dez)
    _GC.ler_s2k(m, T.get(_GC.TABELA), rj, rf)
    from nucleo.migrar_2l import migrar as _migrar_2l  # 2L de antes de 25/dez: abas horizontais em cima (SAP2000)
    _migrar_2l(m)
    from nucleo.abracadeira_sap import lido_com_giro   # .$2k para o SAP2000 com o giro já escrito (erros-10)
    lido_com_giro(m)
    if m.esboco.get("chapas"):                         # furos e malha das chapas saem do esboço
        from nucleo.chapas import reconstruir
        reconstruir(m)
    if m.esboco.get("acessorios"):                     # reforços: áreas de casca refeitas das barras
        from nucleo.acessorios import reconstruir as _reforcos
        _reforcos(m)
    from nucleo.concreto.s2k import ler as _ler_concreto      # concreto, armadura, lajes (22/dez)
    _ler_concreto(m, T, tensao)
