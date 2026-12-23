"""Esboço no estilo do SOLIDWORKS: planos (XY/XZ/YZ com cota, deslocado, por 3 pontos), linhas desenhadas no plano
(linha, retângulo) e "membro estrutural" (linhas escolhidas → barras com o perfil escolhido).

As linhas ficam no modelo (m.esboco) e são gravadas no .$2k em tabelas próprias (o SAP2000 ignora):
  OPENSEES INTERFACE - ESBOCO PLANOS   Nome Ox Oy Oz Ux Uy Uz Vx Vy Vz
  OPENSEES INTERFACE - ESBOCO LINHAS   Linha Plano X1 Y1 Z1 X2 Y2 Z2 Perfil
Unidades: mm."""

from __future__ import annotations
import numpy as np
from nucleo.esboco_modelo.planos import (  # noqa: F401
    BASES_3D,
    ESBOCO_3D,
    Plano,
    T_ARCOS,
    T_COTAS,
    T_ESBOCOS,
    T_CHAPAS,
    T_CANTOS,
    T_ACESSORIOS,
    T_LINHAS,
    T_PLANOS,
    T_PONTOS,
    T_RELACOES,
    _X,
    _Y,
    _Z,
    intersecao_2d,
    plano_3_pontos,
    plano_3d,
    plano_base,
    plano_deslocado,
    ponto_digitado,
    proxima_base_3d,
    retangulo,
    travar_hv)
from nucleo.esboco_modelo.linhas import (  # noqa: F401
    _alvo_entre,
    _ligadas,
    adicionar_linha,
    angulo_entre,
    angulo_linha,
    cotar_linha,
    direcao_ref,
    esboco_do_modelo,
    esboco_vazio,
    nova_linha,
    plano_sugerido,
    planos_do_modelo,
    ponta_fixa,
    pontos_do_esboco)
from nucleo.esboco_modelo.linhas_barras import linhas_das_barras  # noqa: F401
from nucleo.esboco_modelo.membros import (  # noqa: F401
    _no_segmento,
    _vec,
    alinhar_barras,
    aplicar_perfil_trechos,
    barras_no_trecho,
    barras_da_linha,
    barras_das_linhas,
    ligar_ponto,
    membro_estrutural,
    mover_ponto,
    registrar_importadas,
    remover_linhas,
    tabelas_s2k as _tabelas_s2k)


def tabelas_s2k(m) -> list[tuple[str, list[dict]]]:
    """Tabelas do esboço no .$2k (esboco_modelo.membros) + Aparar/Estender de perfil (nucleo.aparar_perfil)."""
    from nucleo.aparar_perfil import TABELA, linhas_s2k
    from nucleo.esboco_modelo import membro_grupos as MG
    e = esboco_do_modelo(m)
    tabs = _tabelas_s2k(m)
    for nome, rows in tabs:                        # grupos do Membro estrutural (22/dez): colunas novas, "-" = sem
        if nome == T_LINHAS:
            for r, ln in zip(rows, e["linhas"]):
                r.update(MG.colunas_linha(ln))
        elif nome == T_CANTOS:
            for r, c in zip(rows, e.get("cantos", [])):
                r["Auto"] = "Sim" if c.get("auto") else "Nao"
    return tabs + [MG.tabela_s2k(e), (TABELA, linhas_s2k(e))]


def _pts(txt) -> list:
    """"x,y,z,d;..." → [[x, y, z, d], ...]."""
    return [[float(v) for v in q.split(",")] for q in str(txt or "-").split(";") if q and q != "-"]


def ler_s2k(T: dict) -> dict:
    from .esboco_rel import garantir
    e = esboco_vazio()
    from .esboco_modelo.regenerar import ler_refs
    for r in T.get(T_PLANOS, []):
        e["planos"].append(Plano(str(r["Nome"]), np.array([r["Ox"], r["Oy"], r["Oz"]], float),
                                 np.array([r["Ux"], r["Uy"], r["Uz"]], float),
                                 np.array([r["Vx"], r["Vy"], r["Vz"]], float)))
        ler_refs(e["planos"][-1], r.get("Refs", "-"))      # plano paramétrico (arquivo antigo: sem, fica parado)
    for r in T.get(T_LINHAS, []):
        ln = {"a": np.array([r["X1"], r["Y1"], r["Z1"]], float), "b": np.array([r["X2"], r["Y2"], r["Z2"]], float),
              "plano": "" if str(r.get("Plano", "-")) == "-" else str(r["Plano"]),
              "perfil": "" if str(r.get("Perfil", "-")) == "-" else str(r["Perfil"]),
              "construcao": str(r.get("Construcao", "Nao")) in ("Sim", "Centro"),
              "centro": str(r.get("Construcao", "Nao")) == "Centro"}
        if "Id" in r:
            ln["id"] = int(r["Id"])
        if str(r.get("Membro", "-")) not in ("-", ""):          # grupo do Membro estrutural (arquivo antigo: sem)
            ln["membro"], ln["grupo"] = str(r["Membro"]), str(r.get("Grupo", "Grupo1"))
        if str(r.get("RefPerfil", "-")) not in ("-", ""):
            from nucleo.arestas_perfil import ler
            ln["ref_perfil"] = ler(r["RefPerfil"])
        if str(r.get("RefLinha", "-")) not in ("-", "", "nan"):   # Converter entidades: presa à origem
            ln["ref_linha"] = {"id": int(float(r["RefLinha"]))}
        e["linhas"].append(ln)
    for r in T.get(T_ARCOS, []):
        e["arcos"].append({"id": int(r["Id"]), "plano": "" if str(r.get("Plano", "-")) == "-" else str(r["Plano"]),
                           "c": np.array([r["Cx"], r["Cy"], r["Cz"]], float),
                           "a": np.array([r["Ax"], r["Ay"], r["Az"]], float),
                           "b": np.array([r["Bx"], r["By"], r["Bz"]], float),
                           "n": np.array([r["Nx"], r["Ny"], r["Nz"]], float),
                           "circulo": str(r.get("Circulo")) == "Sim", "construcao": str(r.get("Construcao")) == "Sim",
                           "perfil": "" if str(r.get("Perfil", "-")) == "-" else str(r["Perfil"])})
    for r in T.get(T_PONTOS, []):
        e["pontos"].append({"id": int(r["Id"]), "plano": "" if str(r.get("Plano", "-")) == "-" else str(r["Plano"]),
                            "p": np.array([r["X"], r["Y"], r["Z"]], float)})

    def base(txt):
        v = _vec(txt)
        return [np.array(v[0:3]), np.array(v[3:6]), np.array(v[6:9])] if len(v) == 9 else None
    for r in T.get(T_RELACOES, []):
        x = {"tipo": str(r["Tipo"]), "refs": str(r["Refs"]).split(";"), "base": base(r.get("Base", "-"))}
        if str(r.get("Modo", "-")) != "-":
            x["modo"] = str(r["Modo"])
        e["relacoes"].append(x)
    for r in T.get(T_COTAS, []):
        x = {"tipo": str(r["Tipo"]), "refs": str(r["Refs"]).split(";"), "valor": float(r["Valor"]),
             "base": base(r.get("Base", "-"))}
        if x["tipo"] in ("angulo", "angulo_eixo"):
            x["alvo"] = float(r.get("Alvo", x["valor"]))
        pv_ = _vec(r.get("Pos", "-"))
        if len(pv_) == 3:
            x["pos"] = np.array(pv_, float)
        e["cotas"].append(x)
    def esb(r, o):
        if str(r.get("Esboco", "-")) not in ("-", ""):
            o["esboco"] = str(r["Esboco"])
    for t, tab in (("linhas", T_LINHAS), ("arcos", T_ARCOS), ("pontos", T_PONTOS)):
        for r, o in zip(T.get(tab, []), e[t]):
            esb(r, o)
    from nucleo.furos_esboco import ler as _ler_furos
    from nucleo.chapa_barras import ler_barras_carga as _barras_carga
    for r in T.get(T_CHAPAS, []):
        rg = str(r.get("Regioes", "-"))
        e.setdefault("chapas", []).append({
            "nome": str(r["Nome"]), "esboco": None if str(r["Esboco"]) == "-" else str(r["Esboco"]),
            "espessura": float(r["Espessura"]), **_barras_carga(r),
            "direcao": str(r.get("Direcao", "cego")), "inverter": str(r.get("Inverter")) == "Sim",
            "material": str(r["Material"]), "tipo": str(r.get("Tipo", "casca")), "malha": float(r.get("Malha", 0) or 0),
            "ligacao": str(r.get("Ligacao", "soldada")),
            "cortes": [x for x in str(r.get("Cortes", "-")).split(";") if x and x != "-"],
            "furos_assist": _pts(r.get("Furos")), "chanfros": _pts(r.get("Chanfros")),
            "furos_esboco": _ler_furos(r.get("FurosEsboco")),
            "regioes": None if rg == "-" else [] if rg == "nenhuma" else [int(float(x)) for x in rg.split(";")]})
    for r in T.get(T_CANTOS, []):
        e.setdefault("cantos", []).append({"no": int(float(r["No"])), "tratamento": str(r["Tratamento"]),
                                           "folga": float(r.get("Folga", 0) or 0), "ligacao": str(r["Ligacao"]),
                                           "ordem": [int(float(x)) for x in str(r["Ordem"]).split(";") if x],
                                           "juntar": str(r.get("Juntar", "Nao")) == "Sim",
                                           **({"auto": True} if str(r.get("Auto")) == "Sim" else {})})
    from nucleo.esboco_modelo import membro_grupos as _MG
    if T.get(_MG.T_MEMBROS):
        e["membros"] = _MG.ler_s2k(T[_MG.T_MEMBROS])
    if T.get(T_ACESSORIOS):
        from nucleo.acessorios import ler_s2k as _ler_acessorios
        e["acessorios"] = _ler_acessorios(T[T_ACESSORIOS])
    from nucleo.trelica3d import TABELA as _T_TRELICAS, ler_s2k as _ler_trelicas
    if T.get(_T_TRELICAS):
        e["trelicas"] = _ler_trelicas(T[_T_TRELICAS])
    from nucleo.aparar_perfil import TABELA as _T_APAROS, ler_s2k as _ler_aparos
    if T.get(_T_APAROS):
        e["aparos"] = _ler_aparos(T[_T_APAROS])
    if T.get(T_ESBOCOS):
        e["esbocos"] = [{"nome": str(r["Nome"]), "plano": str(r["Plano"])} for r in T[T_ESBOCOS]]
    else:
        e["_migrar"] = True                     # arquivo de antes de 15/dez: esboco_do_modelo cria um por plano
    return garantir(e)
