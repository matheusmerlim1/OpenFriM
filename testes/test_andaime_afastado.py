"""Andaime com os tubos afastados como na obra (pedido de 16/dez): os tubos que se cruzam ficam um ao lado do outro
(eixos a (D1 + D2)/2) e cada encontro é uma barra curta de ABRAÇADEIRA; tubos lado a lado (feixe) continuam uma linha
só, calculada com a quantidade de tubos."""
import numpy as np
import pytest

from nucleo import abracadeiras as AB
from nucleo import esboco as S
from nucleo import ligar_tubos as LT
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo.projeto import Projeto
from testes.test_chapas import app, j  # noqa: F401

RET = [(0, 0, 0), (5000, 0, 0), (5000, 1200, 0), (0, 1200, 0)]
E = 48.3                                          # (48,3 + 48,3) / 2


def _andaime(m, ret=RET, **par):
    e = S.esboco_do_modelo(m)
    ids = [S.nova_linha(e, ret[k], ret[(k + 1) % 4])["id"] for k in range(4)]
    return T3.nova(m, "andaime", ids[:1], **{"altura": 4000.0, **par})


def _abr(m, t):
    return [f for f in t["barras"] if LT.eh_ligacao(m, f)]


def _papel(m, t):
    """{barra: papel} pelos tubos reais da feature."""
    from nucleo.andaime_exc import barras_por_tubo
    tub = [(a, b, p) for a, b, p, _ in T3.tubos(m, t)]
    return {f: p for (_, _, p), fs in zip(tub, barras_por_tubo(m, tub, t["barras"])) for f in fs}


def test_tubos_afastados_e_uma_abracadeira_em_cada_encontro():
    m = M.novo_modelo()
    t = _andaime(m)
    assert t["afastados"] is True                                             # padrão do andaime novo
    ab = _abr(m, t)
    # 2 vãos × 1 vão, 3 níveis: 18 montante–longarina + 18 longarina–travessa + 12 diagonais × 2 pontas
    assert len(ab) == 60 and not LT.grupos_soltos(m)
    L = sorted({round(float(np.linalg.norm(m.juntas[m.barras[f]["j"]] - m.juntas[m.barras[f]["i"]])), 1) for f in ab})
    assert L[0] == pytest.approx(E) and max(L) < 1.05 * E                     # ortogonais = (D1+D2)/2; diagonal ~
    pap = _papel(m, t)
    for f, p in pap.items():
        pi, pj = (m.juntas[m.barras[f][q]] for q in ("i", "j"))
        if p == "longarina":                                                  # ao lado do montante, para dentro
            assert pi[1] == pytest.approx(pj[1]) and min(abs(pi[1] - E), abs(pi[1] - (1200 - E))) < 1e-6
        if p == "travessa":                                                   # em cima da longarina
            assert pi[2] == pytest.approx(pj[2]) and pi[2] % 2000 == pytest.approx(E)
        if p == "diagonal":                                                   # por fora da face
            assert min(pi[1], pj[1]) < 0 or max(pi[1], pj[1]) > 1200 or min(pi[0], pj[0]) < 0 or \
                max(pi[0], pj[0]) > 5000
    assert not any(LT.eh_ligacao(m, f) for f in pap)
    lst = AB.abracadeiras(m)
    assert len(lst) == 60 and {x["tipo"] for x in lst} == {"RA", "SW"} and all(x["feature"] == "Andaime-1" for x in lst)


def test_feixe_continua_uma_linha_com_a_quantidade_de_tubos(tmp_path):
    m = M.novo_modelo()
    t = _andaime(m)
    n0, nab = len(t["barras"]), len(_abr(m, t))
    trav = next(f for f, p in _papel(m, t).items() if p == "travessa")
    k = T3.chave_da_barra(m, t, trav)
    assert k is not None                                                      # a barra afastada acha o seu tubo
    T3.ajustar_tubos(m, [trav], 3, 48.3, 3.2)
    assert t["ajustes"][k][0] == 3 and len(t["barras"]) == n0 and len(_abr(m, t)) == nab   # uma linha, não três
    pecas = [f for f in t["barras"] if T3.chave_da_barra(m, t, f) == k]
    assert pecas and {m.barras[f]["secao"] for f in pecas} == {"TUBO 48.3x3.2 x3"}
    M.definir_combinacao(m, "D", [("DEAD", 1.0)])
    p = Projeto(tmp_path / "a.$2k", tmp_path / "t", m)
    res = AB.verificar(p, ["D"])
    assert any(x["tubos"] == 3 for x in res["abracadeiras"])                 # força ÷ 3 (uma abraçadeira por tubo)


def test_tirar_tubo_afastado_e_refazer():
    m = M.novo_modelo()
    t = _andaime(m)
    nab = len(_abr(m, t))
    d = next(f for f, p in _papel(m, t).items() if p == "diagonal")
    k = T3.chave_da_barra(m, t, d)
    T3.remover_tubos(m, [d])
    assert k in t["removidos"] and len(_abr(m, t)) == nab - 2                 # as 2 abraçadeiras dela saem junto
    T3.editar(m, "Andaime-1", altura=4000.0)
    assert len(_abr(m, t)) == nab - 2 and not LT.grupos_soltos(m)


def test_montante_interno_e_pes_rotulados_roda_sem_mecanismo(tmp_path):
    """3 × 3 m com vãos de 1,5 m: a travessa de um vão só cruza UMA longarina — a rótula dos dois lados da mesma
    abraçadeira deixava a ponta solta girando (deslocamento de 10¹⁰ mm)."""
    m = M.novo_modelo()
    _andaime(m, [(0, 0, 0), (3000, 0, 0), (3000, 3000, 0), (0, 3000, 0)], nivel=2000.0, vao_c=1500.0, vao_l=1500.0,
             planta="extremos")
    M.definir_combinacao(m, "D", [("DEAD", 1.0)])
    r = Projeto(tmp_path / "a.$2k", tmp_path / "t", m).rodar("D", "1a", "interno")
    assert np.isfinite(r.final.desloc).all() and np.abs(r.final.desloc[:, :3]).max() < 10.0


def test_momento_da_abracadeira_sem_o_braco_da_forca(tmp_path):
    """O braço F·e da abraçadeira já está no ensaio de escorregamento (EN 74: força no eixo do tubo 2): o momento
    conferido é o do lado do tubo 2, não o do lado do tubo 1 (que somaria F·e). Vale no caminho de abraçadeira
    RÍGIDA (fora do padrão); a que gira não tem momento (testes/test_abracadeira_giro.py)."""
    from testes.test_ligar_tubos import _portico
    m, p = _portico(tmp_path)
    m.abracadeiras_rigidas = True
    LT.ligar(m)
    ab = [x for x in AB.abracadeiras(m) if "ligacao" in x]
    rod = p.rodar("L", "1a", "interno")
    pontas = AB._pontas(p.esforcos(rod))
    for x in ab:
        f = x["ligacao"]
        _, Mj = AB.no_da_barra(m, f, "j", pontas[f][1])
        F, Mi = AB.no_da_barra(m, f, "i", pontas[f][0])
        e = AB.esforcos(m, x, pontas)
        assert e["MT"] == pytest.approx(max(abs(Mj @ x["u1"]), abs(Mj @ x["u2"])), abs=1e-9)
        assert e["MT"] < max(abs(Mi @ x["u1"]), abs(Mi @ x["u2"]))            # sem o F·e do lado do tubo 1


def test_arquivo_antigo_fica_no_eixo_e_o_novo_guarda_a_opcao(tmp_path):
    m = M.novo_modelo()
    t = _andaime(m)
    M.escrever_s2k(m, tmp_path / "a.$2k")
    t2 = S.esboco_do_modelo(Projeto.abrir(tmp_path / "a.$2k").sap)["trelicas"][0]
    assert t2["afastados"] is True and len(t2["barras"]) == len(t["barras"])
    (velho,) = T3.ler_s2k([{k: v for k, v in T3.linhas_s2k(S.esboco_do_modelo(m))[0].items() if k != "Afastados"}])
    assert velho["afastados"] is False and not T3.afastado(velho)             # antes de 16/dez: no eixo


def test_painel_do_andaime_tem_a_opcao_dos_tubos(j, monkeypatch):
    from testes.test_andaime_ui import _cliques
    e = S.esboco_do_modelo(j.proj.sap)
    for k in range(4):
        S.nova_linha(e, RET[k], RET[(k + 1) % 4])
    j.ac_andaime.trigger()
    assert j.esb.pfs.valores()["afastados"] is True
    _cliques(j, monkeypatch, [len(e["linhas"]) - 1])
    j.esb.clique_trelica(0, 0)
    j.canto._ok()
    (t,) = e["trelicas"]
    assert t["afastados"] and _abr(j.proj.sap, t)
    j.ac_andaime.trigger()                                                    # editar: no mesmo nó
    _cliques(j, monkeypatch, [len(e["linhas"]) - 1])
    j.esb.clique_trelica(0, 0)
    assert j.esb.pfs.valores()["afastados"] is True
    j.esb.pfs.definir("afastados", False)
    j.esb.aplicar_solda()
    assert not t["afastados"] and not _abr(j.proj.sap, t)
