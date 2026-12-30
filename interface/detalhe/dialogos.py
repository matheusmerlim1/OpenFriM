"""Janelas de propriedades do detalhamento (como o PropertyManager do desenho do SOLIDWORKS): da folha (nome,
tamanho A0–A4, retrato/paisagem, escala), da vista (título, escala, alinhamento, barras ocultas) e da cota inteligente
(prefixo, texto, tolerância, sufixo, horizontal/vertical/alinhada).

formulario(ed, título, campos) → {chave: valor} ou None (cancelado). ed.pedir_form (testes) responde no lugar da
janela: pedir_form(título, {chave: valor atual}) → dict | None."""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLineEdit)

from nucleo import idioma as I
from nucleo.detalhe import formatos as F

MODOS = {"h": "Horizontal", "v": "Vertical", "a": "Alinhada"}


def formulario(ed, titulo: str, campos: list) -> dict | None:
    """campos = [(chave, rótulo, valor, opções)] — opções: None = texto; bool = caixa; lista [(valor, rótulo)] =
    lista de escolha."""
    atuais = {c[0]: c[2] for c in campos}
    if getattr(ed, "pedir_form", None) is not None:
        r = ed.pedir_form(titulo, dict(atuais))
        return None if r is None else {**atuais, **r}
    dlg = QDialog(ed)
    dlg.setWindowTitle(titulo)
    fl = QFormLayout(dlg)
    ws = {}
    for chave, rot, val, op in campos:
        if isinstance(op, bool):
            w = QCheckBox()
            w.setChecked(bool(val))
        elif isinstance(op, (list, tuple)):
            w = QComboBox()
            for v, t in op:
                w.addItem(t, v)
            w.setCurrentIndex(max(0, [v for v, _ in op].index(val) if val in [v for v, _ in op] else 0))
        else:
            w = QLineEdit(str(val or ""))
            w.setMinimumWidth(220)
        ws[chave] = w
        fl.addRow(I.t(rot), w)
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    fl.addRow(bb)
    if dlg.exec() != QDialog.Accepted:
        return None
    out = {}
    for k, w in ws.items():
        out[k] = (w.isChecked() if isinstance(w, QCheckBox) else w.currentData() if isinstance(w, QComboBox)
                  else w.text())
    return out


def _escalas(atual) -> list:
    op = [("", I.t("Automática"))] + [(F.escala_texto(n), F.escala_texto(n)) for n in F.ESCALAS]
    if atual and atual not in [v for v, _ in op]:
        op.append((atual, atual))
    return op


def propriedades_folha(ed, k: int | None = None):
    from interface.detalhe import acoes_folhas as AF
    from nucleo.detalhe import folhas as FL
    k = ed.k if k is None else k
    fo = ed.des.folhas[k]
    fid = fo.id.split(".L")[0]
    r = next((r for r in FL.registros(ed.estado, ed.des.padrao) if str(r["id"]) == fid), {})
    esc = F.escala_texto(fo.escala) if fo.escala else ""
    res = formulario(ed, I.t("Propriedades da folha"), [
        ("nome", "Nome", r.get("nome", ""), None),
        ("tamanho", "Tamanho", fo.formato.rstrip("R"), [(b, f"{b} ({w:.0f} × {h:.0f} mm)")
                                                        for b, (w, h) in F.BASE.items()]),
        ("retrato", "Retrato", F.retrato(fo.formato), False),
        ("escala", "Escala da folha", esc, _escalas(esc))])
    if res is None:
        return
    AF.propriedades_folha(ed, fid, F.nome(res["tamanho"], bool(res["retrato"])),
                          F.ler_escala(res["escala"]) if str(res["escala"]).strip() else None, res["nome"])


def propriedades_vista(ed, d: dict):
    from interface.detalhe import acoes, acoes_folhas as AF
    vid = d["id"]
    e = ed.estado["vistas"].get(vid) or {}
    esc = F.escala_texto(e["escala"]) if e.get("escala") else ""
    campos = [("titulo", "Título", e.get("titulo") or d.get("titulo", ""), None),
              ("escala", "Escala da vista (vazio = a da folha)", esc, _escalas(esc))]
    if d.get("pai"):
        campos.append(("alinhada", "Alinhada com a vista-mãe", e.get("alinhada", True) is not False, False))
    if e.get("ocultas"):
        campos.append(("mostrar", "Mostrar as barras ocultas", False, False))
    res = formulario(ed, I.t("Propriedades da vista"), campos)
    if res is None:
        return
    ed.pilha.beginMacro(I.t("Propriedades da vista"))
    if str(res["titulo"]).strip() != str(e.get("titulo") or d.get("titulo", "")).strip():
        AF.titulo_vista(ed, vid, res["titulo"])
    if res["escala"] != esc:
        acoes.escala_vista(ed, vid, F.ler_escala(res["escala"]) if str(res["escala"]).strip() else None)
    if "alinhada" in res and bool(res["alinhada"]) != (e.get("alinhada", True) is not False):
        AF.alinhar_vista(ed, vid, bool(res["alinhada"]))
    if res.get("mostrar"):
        AF.mostrar_barras(ed, vid)
    ed.pilha.endMacro()


def propriedades_cota(ed, d: dict):
    from interface.detalhe import acoes_folhas as AF
    r = next((c for c in ed.estado["cotas_usuario"] if str(c.get("id")) == str(d["rid"])), None)
    if r is None:
        return
    campos = [("prefixo", "Prefixo", r.get("prefixo", ""), None),
              ("texto", "Texto (vazio = a medida)", r.get("texto", ""), None),
              ("tol", "Tolerância", r.get("tol", ""), None), ("sufixo", "Sufixo", r.get("sufixo", ""), None)]
    if r.get("tipo") == "lin":
        campos.append(("modo", "Direção", r.get("modo", "a"), [(k, I.t(v)) for k, v in MODOS.items()]))
    res = formulario(ed, I.t("Propriedades da cota"), campos)
    if res is not None:
        AF.props_cota(ed, r["id"], **{k: res[k] for k in ("prefixo", "texto", "tol", "sufixo", "modo") if k in res})


def escolha_automatico(ed, atual: dict) -> dict | None:
    """Diálogo do Gerar automático (nucleo/detalhe/automatico): grupos Folhas, Vistas de plano, Detalhes e notas,
    Formato e escala → ✓ Gerar. ed.pedir_form (testes) responde no lugar da janela."""
    from PySide6.QtWidgets import QGroupBox, QVBoxLayout
    from nucleo.detalhe import automatico as AU, projecao as P
    if getattr(ed, "pedir_form", None) is not None:
        r = ed.pedir_form(I.t("Gerar automático"), dict(atual))
        return None if r is None else AU.normalizar({**atual, **r})
    dlg = QDialog(ed)
    dlg.setWindowTitle(I.t("Gerar automático"))
    lay = QVBoxLayout(dlg)
    ws: dict = {}

    def grupo(titulo, chaves):
        g = QGroupBox(I.t(titulo))
        fl = QFormLayout(g)
        for k, rot, w in chaves:
            ws[k] = w
            fl.addRow(w) if isinstance(w, QCheckBox) and not rot else fl.addRow(I.t(rot), w)
        lay.addWidget(g)

    def caixa(rot, val):
        w = QCheckBox(I.t(rot))
        w.setChecked(bool(val))
        return w
    grupo("Folhas", [(k, "", caixa(AU.ROTULOS[k], atual[k])) for k in ("conjunto", "geral", "unica")])
    grupo("Vistas de plano", [("v:" + p, "", caixa(P.NOMES[p], p in atual["vistas"])) for p in AU.PLANOS])
    grupo("Detalhes e notas", [(k, "", caixa(AU.ROTULOS[k], atual[k])) for k in ("ligacoes", "notas")])
    fm, es = QComboBox(), QComboBox()
    for v, t in [("", I.t("Automático"))] + [(f, f) for f in F.BASE]:
        fm.addItem(t, v)
    for v, t in _escalas(atual["escala"]):
        es.addItem(t, v)
    fm.setCurrentIndex(max(0, fm.findData(atual["formato"])))
    es.setCurrentIndex(max(0, es.findData(atual["escala"])))
    grupo("Formato e escala", [("formato", AU.ROTULOS["formato"], fm), ("escala", AU.ROTULOS["escala"], es)])
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.button(QDialogButtonBox.Ok).setText("✓ " + I.t("Gerar"))
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    lay.addWidget(bb)
    if dlg.exec() != QDialog.Accepted:
        return None
    out = {k: w.isChecked() for k, w in ws.items() if isinstance(w, QCheckBox) and not k.startswith("v:")}
    out["vistas"] = [p for p in AU.PLANOS if ws["v:" + p].isChecked()]
    out["formato"], out["escala"] = fm.currentData(), es.currentData()
    return AU.normalizar(out)
