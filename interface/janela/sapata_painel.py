"""Sapata no painel de fixação (Cargas e fixações, tipo "sapata", 22/dez): clique nos nós de apoio da vista (como a
Fixação), os campos principais no painel (A, B, h, σadm, automáticos, molas), o desenho animado logo abaixo e o botão
"Dados da sapata…" com tudo (interface/sapata_ui: armadura completa, pedestal, solo, cobrimentos). ✓ grava em todos
os nós clicados (nucleo/sapatas.aplicar_clique). Cota do campo em foco na vista 3D (A, B e h no 1º nó escolhido)."""
from __future__ import annotations

import numpy as np

from nucleo import sapatas_dados as D

CAMPOS = (("sp_A", "A", "Largura A (em X)", " mm"), ("sp_B", "B", "Comprimento B (em Y)", " mm"),
          ("sp_h", "h", "Altura h (na face do pilar)", " mm"), ("sp_sigma", "sigma", "Tensão admissível do solo σadm",
                                                                  " kPa"))
MARCAS = (("sp_auto_dim", "auto_dim", "Dimensionar automaticamente (A × B e h pela σadm)"),
          ("sp_auto_arm", "auto_arm", "Dimensionar a armadura (bitola e espaçamento)"),
          ("sp_molas", "molas", "Apoio elástico (molas)"))


def dados(j) -> dict:
    """Dados da sapata guardados no painel (padrão na primeira vez)."""
    d = j._cc_par.get("sapata")
    if not d:
        d = j._cc_par["sapata"] = dict(D.PADRAO)
    return d


def campos(j) -> list:
    d = dados(j)
    out = [(k, rot, "num", d[c], (1.0, 1e5, suf, 0)) for k, c, rot, suf in CAMPOS]
    out += [(k, rot, "marcar", "sim" if d[c] else "", "sim") for k, c, rot in MARCAS]
    return out


def ajuda() -> str:
    return ("Clique nos NÓS de apoio da vista (clicar de novo tira); Ctrl + arrastar = janela. Os dados valem para "
            "todos. ✓ aplica e fecha, Recarregar aplica e continua, ✗ cancela, Ctrl+Z desfaz.")


def habilitar(j) -> None:
    """Campos do painel → dados da sapata; resumo, desenho e cotas 3D."""
    v = j.pcc.valores()
    d = dados(j)
    for k, c, _, _ in CAMPOS:
        if k in v:
            d[c] = float(v[k])
    for k, c, _ in MARCAS:
        if k in v:
            d[c] = v[k] == "sim"
    _extra(j)
    _cotas(j)


def _extra(j) -> None:
    from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget
    from interface.sapata_desenho import DesenhoSapata
    if getattr(j, "w_cc_sapata", None) is None:
        w = j.w_cc_sapata = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        j.bt_cc_sapata = QPushButton("Dados da sapata…")
        j.bt_cc_sapata.setToolTip("Armadura (bitola, espaçamento ou quantidade em cada direção, malha superior, "
                                  "arranques, ganchos), pedestal, chanfro, aterro, solo, fck, cobrimentos e kv")
        j.bt_cc_sapata.clicked.connect(lambda *_: editar_dados(j))
        j.lb_cc_sapata = QLabel("")
        j.lb_cc_sapata.setWordWrap(True)
        j.desenho_cc_sapata = DesenhoSapata()
        j.desenho_cc_sapata.setMinimumSize(240, 300)
        for x in (j.bt_cc_sapata, j.lb_cc_sapata, j.desenho_cc_sapata):
            lay.addWidget(x)
    d = dados(j)
    try:
        s = D.normalizar(d)
        j.lb_cc_sapata.setText(D.texto(s))
    except ValueError as e:
        j.lb_cc_sapata.setText(str(e))
    a0, b0 = _pilar(j, d)
    j.desenho_cc_sapata.definir({**d, "a0_ef": a0, "b0_ef": b0})
    j.pcc.usar_extra(j.w_cc_sapata, apos="sp_molas")


def _pilar(j, d) -> tuple[float, float]:
    from nucleo import sapatas as SP
    sel = [x for x in getattr(j, "cc_sel", []) if x in j.proj.sap.juntas]
    if not sel:
        return d["a0"] or SP.PILAR_PADRAO, d["b0"] or SP.PILAR_PADRAO
    try:
        a0, b0, _ = SP.pilar(j.proj.sap, sel[0], D.normalizar(d))
    except ValueError:
        return SP.PILAR_PADRAO, SP.PILAR_PADRAO
    return a0, b0


def editar_dados(j, executar: bool = True):
    """Janela com todos os dados; OK volta para o painel. executar=False devolve a janela sem abrir (testes)."""
    from interface.sapata_ui import DialogoSapata
    d = dados(j)
    res = None
    sel = [x for x in getattr(j, "cc_sel", []) if x in j.proj.sap.juntas]
    if sel:
        from nucleo import sapatas as SP
        try:
            res = next((r for r in SP.resultados(j.proj) if r["junta"] == sel[0]), None)
        except Exception:  # noqa: BLE001 — sem resultado: a janela abre sem as razões
            res = None
    dlg = DialogoSapata(j, d, res, _pilar(j, d))
    if not executar:
        return dlg
    if dlg.exec():
        definir_dados(j, dlg.valores())
    return dlg


def definir_dados(j, novos: dict) -> None:
    j._cc_par["sapata"] = {**dados(j), **novos}
    for k, c, _, _ in CAMPOS:
        j.pcc.definir(k, j._cc_par["sapata"][c])
    j._cc_mudou()


# ---- cota do campo em foco na vista 3D ---------------------------------------------------------------------------
def cota(j, chave: str, digitado=None) -> dict | None:
    from interface.esboco.cotas_trelica import _cota, _txt
    sel = [x for x in getattr(j, "cc_sel", []) if x in j.proj.sap.juntas]
    if not sel or getattr(j, "cc_tipo", None) != "sapata":
        return None
    d = dict(dados(j))
    c = next((c for k, c, _, _ in CAMPOS if k == chave), None)
    if c is None:
        return None
    if digitado is not None:
        d[c] = float(digitado)
    p = np.asarray(j.proj.sap.juntas[sel[0]], float)
    topo = p[2] - (d["hp"] if d["ped"] else 0.0)
    base = topo - d["h"]
    A, B = d["A"], d["B"]
    off = 0.25 * max(A, B)
    if c == "A":
        return _cota(p + [-A / 2, -B / 2, base - p[2]], p + [A / 2, -B / 2, base - p[2]], [0, -1, 0], _txt(A), off)
    if c == "B":
        return _cota(p + [A / 2, -B / 2, base - p[2]], p + [A / 2, B / 2, base - p[2]], [1, 0, 0], _txt(B), off)
    if c == "h":
        return _cota(p + [A / 2, -B / 2, base - p[2]], p + [A / 2, -B / 2, topo - p[2]], [1, 0, 0], _txt(d["h"]),
                     off)
    return None


def _cotas(j) -> None:
    from interface import cota_campo as CC
    for k, w in j.pcc.campos.items():
        if k in ("sp_A", "sp_B", "sp_h"):
            CC.registrar(w, lambda dig=None, k=k: cota(j, k, dig), lambda: getattr(j, "vista", None))


def abrir(j, junta=None):
    """Abre o painel no tipo "sapata" (árvore → Editar: já com o nó e os dados dele; ✓ regrava)."""
    pcc = j.abrir_carga_clique("sapata")
    if junta is None or pcc is None:
        return pcc
    s = getattr(j.proj.sap, "sapatas", {}).get(junta)
    if s:
        j._cc_par["sapata"] = dict(s)
    j.cc_sel = [junta]
    j._cc_carregar()
    j.desenhar()
    return pcc
