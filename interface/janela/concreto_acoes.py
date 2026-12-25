"""Ações da aba 4 Concreto na janela principal: Material concreto, Pilar/Viga de concreto (painel Membro estrutural
em concreto; ou o diálogo da seção, que cria a seção e atribui às barras selecionadas), editar seção de concreto
(árvore), Laje, Norma de concreto e Verificar lajes.

Cada função recebe a janela j; preencher(diálogo) → bool substitui o exec() nos testes (como abrir_vento)."""
from __future__ import annotations

import math

from PySide6.QtWidgets import QDialog, QMessageBox

from interface.numero_tela import num
from nucleo.concreto import materiais as MA


def _ok(d, preencher) -> bool:
    return preencher(d) if preencher is not None else d.exec() == QDialog.Accepted


def _mudou(j, texto: str):
    j.modificado = True
    j.log(texto)
    j.editor.recarregar()
    j._modelo_mudou(desenhar=False)
    j.desenhar()


def _modelo(j):
    if not j.proj:
        j.novo()
    return j.proj.sap


def material(j, preencher=None, nome: str | None = None) -> str | None:
    from interface.concreto_dialogos import DialogoMaterialConcreto
    m = _modelo(j)
    d = DialogoMaterialConcreto(j, m, nome)
    if not _ok(d, preencher):
        return None
    j.marco()
    try:
        nome = d.aplicar()
    except ValueError as e:                       # nome de um material de aço que já existe: nada mudou
        hist = getattr(getattr(j, "esb", None), "historico", None)
        if hist:
            hist.pop()
            j._atualizar_desfazer()
        QMessageBox.warning(j, "Material concreto", str(e))
        return None
    mt = m.materiais[nome]
    _mudou(j, f"Material {nome}: fck = {mt['fck']:g} MPa, Ecs = {mt['E']:.0f} MPa, γ = 25 kN/m³ (+ aços CA-50/CA-60)")
    return nome


def _garantir_concreto(j, m) -> bool:
    """Como o SAP2000 (4000Psi): sem concreto no modelo, parte de um C30 (True = criou; o log sai só se o diálogo
    for confirmado)."""
    if MA.concretos(m):
        return False
    MA.garantir_concreto(m, 30.0)
    return True


def _abrir(j):
    """Marco antes do diálogo; devolve o que _desistir precisa para voltar atrás (o C30 criado só para o diálogo)."""
    esb = getattr(j, "esb", None)
    refazer = list(esb.refazer) if esb is not None else []
    n = len(esb.historico) if esb is not None else 0
    j.marco()
    return esb, n, refazer


def _desistir(j, estado) -> None:
    """Cancelou ou deu erro: modelo como antes (sem o C30 automático), sem marco vazio no Ctrl+Z e com o Ctrl+Y."""
    esb, n, refazer = estado
    if esb is None or len(esb.historico) <= n:
        return
    vars(esb.m).update(esb.historico.pop())
    del esb.historico[n:]
    esb.refazer[:] = refazer
    j._atualizar_desfazer()


def _criou(j, criou: bool) -> None:
    if criou:
        j.log("Material C30 criado (nenhum concreto no modelo ainda)")


def membro(j, elemento: str = "pilar", preencher=None) -> str | None:
    """Botões Pilar / Viga de concreto (23/dez: "tem que mostrar a aba na esquerda igual os outros"): abrem o painel
    Membro estrutural em Norma "Concreto armado" (linhas do esboço, grupos, rotação, ✓). Caminho antigo mantido:
    barras já selecionadas e nenhuma linha de esboço → o diálogo da seção atribui direto a elas."""
    from nucleo import esboco as S
    m = _modelo(j)
    sel = [f for f in j.barras_realcadas() if f in m.barras]
    if sel and not S.esboco_do_modelo(m).get("linhas"):
        return secao(j, elemento, preencher)
    j.esb.abrir_membro(elemento=elemento)
    return None


def secao(j, elemento: str = "pilar", preencher=None, nome: str | None = None) -> str | None:
    """Pilar/Viga de concreto: nova seção (ou edita a 'nome') e atribui às barras selecionadas."""
    from interface.concreto_ui import DialogoSecaoConcreto
    m = _modelo(j)
    estado = _abrir(j)
    criou = _garantir_concreto(j, m)
    d = DialogoSecaoConcreto(j, m, elemento, m.secoes.get(nome) if nome else None)
    if not _ok(d, preencher):
        _desistir(j, estado)
        return None
    sel = [f for f in j.barras_realcadas() if f in m.barras] if nome is None else []
    if nome:
        sel = [f for f, b in m.barras.items() if b["secao"] == nome]
    try:
        novo = d.aplicar(sel)
    except ValueError as e:                       # ex.: nome de uma seção de aço que já existe
        _desistir(j, estado)
        QMessageBox.warning(j, "Seção de concreto", str(e))
        return None
    _criou(j, criou)
    from nucleo.concreto.secoes import resumo
    _mudou(j, f"Seção {novo}: {resumo(m.secoes[novo])}" + (f" — atribuída a {len(sel)} barra(s)" if sel else
                                                            " — selecione barras e use de novo para atribuir"))
    return novo


def laje(j, preencher=None, chapa: str | None = None) -> dict | None:
    from interface.concreto_laje_ui import DialogoLaje, descricao
    from nucleo import chapas as CH
    m = _modelo(j)
    estado = _abrir(j)
    criou = _garantir_concreto(j, m)
    c0 = next((c for c in CH.lista(m.esboco or {}) if c["nome"] == chapa), None) if chapa else None
    d = DialogoLaje(j, m, [f for f in j.barras_realcadas() if f in m.barras], c0)
    if not _ok(d, preencher):
        _desistir(j, estado)
        return None
    try:
        c = d.aplicar()
    except ValueError as e:
        _desistir(j, estado)
        QMessageBox.warning(j, "Laje de concreto", str(e))
        return None
    _criou(j, criou)
    _mudou(j, descricao(c))
    return c


def norma(j, preencher=None) -> str | None:
    from interface.concreto_dialogos import DialogoNormaConcreto
    from nucleo.concreto.normas import definir
    m = _modelo(j)
    d = DialogoNormaConcreto(j, m)
    if not _ok(d, preencher):
        return None
    j.marco()
    definir(m, d.norma())
    j.modificado = True
    j.log(f"Norma de concreto: {d.norma()} (pilares, vigas e lajes)")
    return d.norma()


def verificar_lajes(j, mostrar: bool = True) -> dict:
    """Wood–Armer em cada laje com as rodadas já feitas (rode a análise antes)."""
    from nucleo.concreto import lajes as LJ
    if not j.proj or not LJ.lista(j.proj.sap):
        QMessageBox.information(j, "Verificar lajes", "Nenhuma laje no modelo (aba 4 Concreto › Laje).")
        return {}
    res = LJ.verificar(j.proj)
    if not any(r["combo"] for r in res.values()):
        j.log("Verificar lajes: rode a análise (F5) antes — sem momentos de casca ainda; só avisos de detalhamento")
    for nome, r in res.items():
        rz = num(r["razao"]) if math.isfinite(r["razao"]) else "∞"
        j.log(f"Laje {nome}: razão {rz} ({r['camada'] or '—'}, {r['combo'] or '—'}) — {r['norma']}")
    j.lajes_res = res
    if mostrar:
        from interface.concreto_laje_ui import DialogoResultadoLajes
        j._dlg_lajes = DialogoResultadoLajes(j, res)
        j._dlg_lajes.show()
    return res
