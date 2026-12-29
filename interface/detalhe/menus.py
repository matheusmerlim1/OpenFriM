"""Menus do clique direito do detalhamento (como no desenho do SOLIDWORKS): na aba da folha / nó da folha na árvore
(nova, duplicar, renomear, apagar, propriedades) e na folha, conforme o que está selecionado (vista: propriedades,
vista projetada, cota, ocultar barras, alinhar, apagar; cota: propriedades/texto, apagar; balão, nota; nada: inserir
vista, nova folha, propriedades da folha).

ed.ultimo_menu guarda o menu montado; com ed.menu_sem_exec = True (testes) ele não abre — os testes disparam as
ações pelo texto."""
from __future__ import annotations

from PySide6.QtWidgets import QMenu

from nucleo import idioma as I
from nucleo.detalhe import projecao as P


def _abrir(ed, m: QMenu, glob):
    ed.ultimo_menu = m
    if not getattr(ed, "menu_sem_exec", False) and glob is not None:
        m.exec(glob)


def _add(m: QMenu, texto: str, func, ativo: bool = True):
    a = m.addAction(I.t(texto))
    a.triggered.connect(lambda _=False: func())
    a.setEnabled(ativo)
    return a


def menu_folha(ed, k: int, glob=None) -> QMenu:
    from interface.detalhe import acoes_folhas as AF, dialogos as DG
    fo = ed.des.folhas[k]
    fid = fo.id.split(".L")[0]
    m = QMenu(ed)
    _add(m, "Nova folha", lambda: AF.nova_folha(ed, "branca", fo.formato))
    _add(m, "Duplicar folha", lambda: AF.duplicar_folha(ed, fid))

    def renomear():
        t = ed.texto(I.t("Renomear folha"), I.t("Nome da folha (vazio = Folha n)"), fo.nome)
        if t is not None:
            AF.renomear_folha(ed, fid, t.strip())
    _add(m, "Renomear folha", renomear)
    _add(m, "Apagar folha", lambda: AF.apagar_folha(ed, fid), len(ed.des.folhas) > 1)
    m.addSeparator()
    _add(m, "Propriedades da folha", lambda: DG.propriedades_folha(ed, k))
    _abrir(ed, m, glob)
    return m


def _inserir(ed, m: QMenu, p):
    from interface.detalhe import acoes_folhas as AF
    sub = m.addMenu(I.t("Inserir vista"))
    for t in P.TIPOS:
        if p is not None:
            pos = (p.x(), F_tam(ed) - p.y())
            _add(sub, P.NOMES[t].capitalize(),
                 lambda t=t, pos=pos: AF.inserir_vista(ed, ed.des.folhas[ed.k].id, t, pos))
        else:
            _add(sub, P.NOMES[t].capitalize(), lambda t=t: ed.ferramentas.ativar("vista:" + t))


def F_tam(ed) -> float:
    from nucleo.detalhe import formatos as F
    return F.tamanho(ed.des.folhas[ed.k].formato)[1]


def menu_cena(ed, glob=None, p=None) -> QMenu:
    from interface.detalhe import acoes, acoes_folhas as AF, dialogos as DG
    sel = ed.selecionados()
    m = QMenu(ed)
    tipos = {it.tipo for it in sel}
    if len(sel) == 1 and sel[0].tipo == "vista":
        d = sel[0].dados
        _add(m, "Propriedades da vista", lambda: DG.propriedades_vista(ed, d))
        if d.get("nome") != "iso":
            _add(m, "Vista projetada", lambda: ed.ferramentas.ativar("projetada", d["id"]))
        _add(m, "Cota inteligente", lambda: ed.ferramentas.ativar("cota"))
        _add(m, "Ocultar barras", lambda: ed.ferramentas.ativar("ocultar_barras", d["id"]))
        _add(m, "Autobalão", lambda: AF.autobalao(ed, d["id"]))
        e = ed.estado["vistas"].get(d["id"]) or {}
        _add(m, "Mostrar barras ocultas", lambda: AF.mostrar_barras(ed, d["id"]), bool(e.get("ocultas")))
        if d.get("pai"):
            solta = e.get("alinhada") is False
            _add(m, "Alinhar com a vista-mãe" if solta else "Soltar alinhamento",
                 lambda: AF.alinhar_vista(ed, d["id"], solta))
        m.addSeparator()
        _add(m, "Apagar vista", lambda: AF.apagar_vista(ed, d["id"]))
    elif len(sel) == 1 and sel[0].tipo in ("cota", "nota", "balao", "campo", "chamada"):
        it = sel[0]
        rot = {"cota": "Propriedades da cota" if it.dados.get("usuario") else "Texto da cota", "nota": "Editar nota",
               "balao": None, "campo": "Editar campo", "chamada": "Editar chamada"}[it.tipo]
        if rot:
            _add(m, rot, lambda: acoes.duplo(ed, it))
        if it.tipo == "chamada" and it.dados.get("vista"):
            _add(m, "Raio do detalhe", lambda: _raio(ed, it))
        if it.tipo == "chamada" and it.dados.get("tipo") == "solda":
            _add(m, "Solda em todo o contorno", lambda: acoes.contorno_solda(ed, it.g.id))
        if it.tipo != "campo":
            _add(m, "Apagar", lambda: acoes.ocultar(ed, [it]))
    elif sel and tipos <= {"cota", "balao", "nota", "vista", "chamada"}:
        _add(m, "Apagar", lambda: acoes.ocultar(ed, sel))
    else:
        _inserir(ed, m, p)
        _add(m, "Cota inteligente", lambda: ed.ferramentas.ativar("cota"))
        _add(m, "Nota", lambda: ed.ferramentas.ativar("nota"))
        m.addSeparator()
        _add(m, "Nova folha", lambda: AF.nova_folha(ed, "branca", ed.des.folhas[ed.k].formato))
        _add(m, "Propriedades da folha", lambda: DG.propriedades_folha(ed, ed.k))
        _add(m, "Mostrar ocultos", lambda: acoes.mostrar_ocultos(ed))
    _abrir(ed, m, glob)
    return m


def _raio(ed, it):
    """Raio da região do detalhe em mm do modelo (vazio/inválido = mantém)."""
    from interface.detalhe import acoes
    from nucleo.detalhe import formatos as F
    t = ed.texto(I.t("Raio do detalhe"), I.t("Raio da região (mm do modelo)"), f"{it.dados.get('raio_mod', 0):.0f}")
    v = F.ler_escala(t) if t else None
    if v:
        acoes.raio_detalhe(ed, it.g.id, v)
