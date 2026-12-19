"""O que o Recarregar faz em cada painel (APLICAR), como o ✓ fecha depois de recarregar (FECHAR) e o que o ✗ desfaz
(CANCELAR). Funções que recebem o ControleEsboco (esb); o estado fica em interface/esboco/recarregar.py."""
from __future__ import annotations

from interface.esboco.acoes_soldagem import MODOS_TRELICA
from interface.esboco.acoes_tubos import MODOS_TUBOS
from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo import trelica3d as T3


def _titulo_editar(esb, nome: str):
    base = esb.pfs.lb_titulo.text().split(" — ")[0]
    esb.pfs.lb_titulo.setText(f"{base} — editar {nome}")


# ---- APLICAR --------------------------------------------------------------------------------------------------------
def _solda(esb) -> bool:
    """Ferramentas do PropertyManager de soldagem/andaime: aplica e continua editando o que foi criado."""
    modo, m = esb.ferr_solda, esb.m
    if modo not in MODOS_TRELICA:
        if not esb.aplicar_solda(fechar=False):
            return False
        if esb._fs.get("editando"):
            _titulo_editar(esb, esb._fs["editando"])
        return True
    antes, barras = {t["nome"] for t in T3.lista(S.esboco_do_modelo(m))}, set(m.barras)
    ref = list(esb._fs.get("linhas_ref", []))
    if not esb.aplicar_trelica():
        return False
    st = esb._rb_est("solda")
    st["linhas_ref"] = list(dict.fromkeys(st.get("linhas_ref", []) + ref))   # o ✗ tira as linhas-base copiadas
    if modo == "cabo":                                     # as mesmas barras: o próximo só troca o diâmetro/E
        cabos = [f for f in esb._fs.get("barras", []) if f in m.barras] + [f for f in m.barras if f not in barras]
        esb._fs = {"barras": list(dict.fromkeys(cabos))}
        esb._fs_pts = esb._pts_trelica()
        esb.pfs.definir_sel(f"{len(esb._fs['barras'])} cabo(s) — Recarregar troca o diâmetro e o E deles")
    elif modo in MODOS_TUBOS:                              # ajuste/inclusão/remoção feita: escolha os próximos tubos
        esb._fs, esb._fs_pts = {}, []
        esb._escrever_pontos()                             # Incluir tubo: campos X; Y; Z limpos para o próximo
        esb.pfs.definir_sel("— aplicado; clique nos próximos tubos (✓ fecha)")
    else:
        nome = esb._fs.get("editar")
        lista = T3.lista(S.esboco_do_modelo(m))
        t = next((x for x in lista if x["nome"] == nome), None) if nome else \
            next((x for x in lista if x["nome"] not in antes), None)
        if t is not None:
            esb._editar_feature(t)                         # o painel passa a editar a feature criada
            _titulo_editar(esb, t["nome"])
    esb.j.editor.recarregar()
    esb.j._modelo_mudou()
    return True


def _chapa(esb) -> bool:
    nome = esb.aplicar_chapa(fechar=False)
    if nome:
        esb._rb_est("chapa")["chapa"] = nome
    return bool(nome)


def _membro(esb) -> bool:
    return esb.aplicar_membro(fechar=False) is not None


def _plano(esb) -> bool:
    """Grava o(s) plano(s) da prévia no lugar dos que o Recarregar anterior criou (mesmo nome, sem repetir)."""
    st, j = esb._rb_est("plano"), esb.j
    feitos = set(st.get("planos", []))
    esb.atualizar_plano_pm(desenhar=False)
    novos = list(esb.previa_planos)
    if not novos:
        j.log("Plano: " + esb.pmp.lb_msg.text())
        return False
    esb.marco()
    ps = S.esboco_do_modelo(esb.m)["planos"]
    k = next((i for i, q in enumerate(ps) if q.nome in feitos), len(ps))
    ps[:] = [q for q in ps[:k] if q.nome not in feitos] + novos + [q for q in ps[k:] if q.nome not in feitos]
    st["planos"] = [q.nome for q in novos]
    j.modificado = True
    j._titulo()
    if esb.ativo:
        esb._recarregar_planos(esb.plano.nome if esb.plano else None)
    j.arvore.carregar(esb.m)
    j.log("Plano: " + ", ".join(q.nome for q in novos))
    return True


def _furo(esb) -> bool:
    """Furo (Hole Wizard) aberto no esboço: grava o furo na chapa (o próximo troca o mesmo, pelo nome)."""
    from nucleo import furos_esboco as FE
    est, e = esb.furo_ativo, S.esboco_do_modelo(esb.m)
    c = next((x for x in CH.lista(e) if x["nome"] == est["chapa"]), None)
    if c is None or not esb.esboco_nome or not FE.pontos(e, {"esboco": esb.esboco_nome}):
        return False
    v = esb.pfu.valores()
    try:
        fe = FE.definir(c, CH.lista(e), esb.esboco_nome, v["d"], v["tipo"], v["prof"], nome=est["nome"])
    except ValueError as ex:
        esb.j.log(f"Furo: {ex}.")
        return False
    est["nome"] = fe["nome"]
    CH.reconstruir(esb.m, c["nome"])
    return True


def _esboco(esb) -> bool:
    """Esboço: resolve sem sair — relações e arestas de perfil, chapas feitas deste esboço e o Furo aberto."""
    from nucleo.arestas_perfil import atualizar_e_resolver
    j, m = esb.j, esb.m
    esb._marcar_esboco()
    atualizar_e_resolver(m)
    e = S.esboco_do_modelo(m)
    chapas = [c["nome"] for c in CH.lista(e) if esb.esboco_nome and c.get("esboco") == esb.esboco_nome]
    for nome in chapas:
        CH.reconstruir(m, nome)
    mudou = bool(chapas)
    if esb.furo_ativo:
        mudou = _furo(esb) or mudou
    if mudou:
        esb._barras_mudaram = True                          # o ✗ do esboço volta também o modelo
        j.editor.recarregar()
        j._modelo_mudou()
    j.modificado = True
    j._titulo()
    j.arvore.carregar(m)
    esb._lista()
    return True


APLICAR = {"solda": _solda, "chapa": _chapa, "membro": _membro, "plano": _plano, "esboco": _esboco}


# ---- FECHAR (✓ depois de recarregar, sem alteração nova) --------------------------------------------------------------
def _fechar_solda(esb):
    esb._fechar_pm_solda()
    esb.j.desenhar()


def _fechar_plano(esb):
    esb.fechar_plano_pm(redesenhar=False)
    if esb.ativo:
        esb._recarregar_planos(esb.plano.nome if esb.plano else None)
    esb.j.arvore.carregar(esb.m)
    esb.j.desenhar()


FECHAR = {"solda": _fechar_solda, "chapa": lambda esb: esb.fechar_chapa(), "membro": lambda esb: esb.fechar_membro(),
          "plano": _fechar_plano, "esboco": lambda esb: esb.sair(True)}


# ---- CANCELAR (✗ / Esc) ---------------------------------------------------------------------------------------------
def _cancelar_solda(esb):
    st = esb._rb_est("solda")
    ref, recarregou = list(st.get("linhas_ref", [])), st["n"] > 0
    esb._rb_reverter("solda")
    if recarregou:
        esb._fs = {"linhas_ref": ref}                       # a feature saiu; as linhas-base copiadas saem também
    esb.fechar_solda()


def _cancelar(p: str, fechar):
    def f(esb):
        esb._rb_reverter(p)
        fechar(esb)
    return f


def _cancelar_esboco(esb):
    esb._rb_zerar("esboco")
    esb.sair(False)                                         # o ✗ do esboço já volta ao que era ao entrar


def _cancelar_plano(esb):
    voltou = esb._rb_reverter("plano")
    esb.fechar_plano_pm()
    if voltou:
        if esb.ativo:
            esb._recarregar_planos(esb.plano.nome if esb.plano else None)
        esb.j.arvore.carregar(esb.m)


CANCELAR = {"solda": _cancelar_solda, "chapa": _cancelar("chapa", lambda esb: esb.fechar_chapa()),
            "membro": _cancelar("membro", lambda esb: esb.fechar_membro()), "plano": _cancelar_plano,
            "esboco": _cancelar_esboco}
