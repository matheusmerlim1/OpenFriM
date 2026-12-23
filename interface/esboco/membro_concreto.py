"""Concreto no painel Membro estrutural (pedido de 23/dez: "cliquei em pilar de concreto tem que mostrar a aba na
esquerda igual os outros … tem que ser igual da seleção de perfil, alguns tipos já definidos e um botão para algo
mais específico, aí sim abre essa aba para editar o perfil").

Norma "Concreto armado" › Pilar retangular / Pilar circular / Viga retangular › tamanhos típicos
(nucleo.concreto.biblioteca, com armadura de partida que passa no detalhamento). Material = a classe do concreto
(botão Material… abre o diálogo Material concreto); Editar… abre o diálogo Pilar/Viga de concreto sobre o tamanho
escolhido. Linhas, grupos, rotação e ✓ são os do aço (o painel é o mesmo)."""
from __future__ import annotations

from PySide6.QtWidgets import QDialog

from nucleo.concreto import biblioteca as B, materiais as MA, secoes as SC

ELEMENTOS = {"pilar": "pilar de concreto", "viga": "viga de concreto"}


def secao_do_nome(pm, nome: str) -> dict | None:
    """Seção de concreto do nome escolhido: a do modelo ou a do tamanho da biblioteca (sem pôr no modelo)."""
    m = pm._m
    s = (m.secoes.get(nome) if m is not None else None) or getattr(pm, "_sec_modelo", {}).get(nome)
    if SC.e_concreto(s):
        return s
    if B.e_tamanho(nome):
        mat = material_concreto(pm)
        fck = MA.fck_de(m, mat) if m is not None and MA.e_concreto(m.materiais.get(mat)) else _fck_do_nome(mat)
        return B.montar(nome, mat, fck)
    return None


def _fck_do_nome(mat: str) -> float:
    try:
        return float(str(mat).lstrip("C"))
    except ValueError:
        return B.FCK_PADRAO


def e_concreto(pm, nome: str | None = None) -> bool:
    nome = pm.cb_perfil.currentText().strip() if nome is None else nome
    return B.e_tamanho(nome) or SC.e_concreto((getattr(pm, "_sec_modelo", {}) or {}).get(nome))


def material_concreto(pm) -> str:
    """O concreto do painel: o atual se já é concreto, senão o 1º concreto do modelo, senão C25."""
    m, mat = pm._m, pm.material()
    mats = getattr(m, "materiais", {}) if m is not None else {}
    if MA.e_concreto(mats.get(mat)) or (mat not in mats and _parece_concreto(mat)):
        return mat
    cs = MA.concretos(m) if m is not None else []
    return cs[0] if cs else MA.nome_concreto(B.FCK_PADRAO)


def _parece_concreto(mat) -> bool:
    import re
    return bool(re.fullmatch(r"C\d+(\.\d+)?", str(mat or "")))


def perfil_mudou(pm, nome: str) -> bool:
    """Tamanho/seção de concreto escolhido: material vira concreto, o seletor de inserção ganha a forma e a linha de
    baixo mostra a armadura. False = não é concreto (se o material era concreto, volta ao aço do modelo)."""
    if not e_concreto(pm, nome):
        if pm._m is not None and _e_mat_concreto(pm, pm.material()):      # aço de novo: volta ao aço do modelo
            aco = [k for k, v in pm._m.materiais.items() if not MA.e_concreto(v) and v.get("tipo") != "Rebar"]
            pm.definir_material("A36" if "A36" in aco or not aco else aco[0])
        return False
    sec = secao_do_nome(pm, nome)
    if sec is None:
        return False
    if not B.e_tamanho(nome):
        pm.definir_material(sec["Material"])
    elif pm.material() != sec["Material"]:
        pm.definir_material(material_concreto(pm))
    pm.seletor.definir(secao=sec)
    pm.lb_perfil.setText(SC.resumo(sec) + ("" if not B.e_tamanho(nome) else
                                           f" — cria {nome}-{material_concreto(pm)}; Editar… muda a armadura"))
    pm.perfil_mudou.emit()
    return True


def _e_mat_concreto(pm, mat) -> bool:
    mats = getattr(pm._m, "materiais", {}) or {}
    return MA.e_concreto(mats.get(mat)) or (mat not in mats and _parece_concreto(mat))


def perfil_escolhido(pm, m, nome: str) -> str | None:
    """Seção do ✓: tamanho da biblioteca → P20X20-C25 criada no modelo; seção de concreto do modelo → ela."""
    if B.e_tamanho(nome):
        return B.criar(m, nome, material_concreto(pm))
    if SC.e_concreto(m.secoes.get(nome)):
        return nome
    return None


def definir_material_concreto(pm, nome: str):
    """Rótulo do material quando é concreto (fck no lugar de Fy)."""
    d = (pm._m.materiais.get(nome) if pm._m is not None else None) or {}
    fck = d.get("fck") or (_fck_do_nome(nome) if _parece_concreto(nome) else None)
    pm.lb_material.setText(f"<b>{nome}</b>" + (f"  (fck {fck:g} MPa)" if fck else ""))


def escolher_material(pm, escolher=None) -> str | None:
    """Material… com concreto: diálogo Material concreto (classes C20 a C50…); OK põe o concreto no modelo.
    escolher(diálogo) → bool substitui o exec() nos testes."""
    from interface.concreto_dialogos import DialogoMaterialConcreto
    m = pm._m
    if m is None:
        return None
    atual = pm.material()
    d = DialogoMaterialConcreto(pm, m, atual if MA.e_concreto(m.materiais.get(atual)) else None)
    if not (escolher(d) if escolher is not None else d.exec() == QDialog.Accepted):
        return None
    nome = d.aplicar()
    pm.definir_material(nome)
    pm._sec_modelo = dict(m.secoes)
    perfil_mudou(pm, pm.cb_perfil.currentText().strip())
    return nome


def editar(pm, editar_=None) -> str | None:
    """Editar… com concreto: diálogo Pilar/Viga de concreto sobre a seção escolhida; OK grava a seção no modelo (as
    barras que já a usam acompanham) e o painel passa a usá-la. editar_(diálogo) → bool nos testes."""
    from interface.concreto_ui import DialogoSecaoConcreto
    m, nome = pm._m, pm.cb_perfil.currentText().strip()
    sec = secao_do_nome(pm, nome)
    if m is None or sec is None:
        return None
    B.garantir_material(m, sec["Material"])
    d = DialogoSecaoConcreto(pm, m, sec["Concreto"].get("elemento", "pilar"), sec)
    if not (editar_(d) if editar_ is not None else d.exec() == QDialog.Accepted):
        return None
    novo = d.aplicar()
    pm.carregar_perfis(m, novo)
    return novo
