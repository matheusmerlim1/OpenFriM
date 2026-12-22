"""Ajustes do Guarda-corpo (22/dez, limitações aprovadas pelo usuário): (1) "só como peso" com a linha só em parte
sobre barras — o trecho sem barra vai como carga concentrada nos apoios mais próximos e a carga total é sempre o
peso do guarda-corpo; (2) a viga partida nos pés dos postes volta a ser uma barra só quando os postes saem (só
peso, apagar, refazer), com as cargas dela, e não emenda onde o nó é usado por outra coisa; (3) linha inclinada
(escada): postes na vertical, corrimão paralelo à linha a H na vertical; linha vertical: erro claro."""
import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import guarda_corpo as GC
from nucleo import guarda_corpo_peso as GCP
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo.edicao import emendar_barras as EB
from nucleo.sap.modelo_sap import CargaBarra, CargaPonto


def _sec(m):
    from nucleo import trelica_perfis as TP
    return TP.secao(m, "Pipe100STD")


def _feature(m, P, fechada=False, **par):
    e = S.esboco_do_modelo(m)
    n = len(P)
    ids = [S.nova_linha(e, P[k], P[(k + 1) % n])["id"] for k in range(n if fechada else n - 1)]
    return T3.nova(m, GC.TIPO, ids, **par)


def _vertical(m, p="DEAD") -> float:
    """Carga vertical total (N, para baixo) do padrão: distribuídas + nodais + pontuais."""
    P = m.padroes[p]
    d = sum(-float(c.direcao[2]) * (a + b) / 2 * (s1 - s0) for c in P.barras for s0, s1, a, b in c.trechos)
    return d - sum(float(F[2]) for _, F in P.nos) + sum(-float(c.direcao[2]) * c.P for c in P.pontos)


def _modelo(*vigas):
    m = M.novo_modelo()
    if vigas:
        M.importar_linhas(m, list(vigas), _sec(m))
    return m


# ---- (1) só peso: total = peso do guarda-corpo ----------------------------------------------------------------------
@pytest.mark.parametrize("vigas,linha,fechada", [
    ([((0, 0, 0), (6000, 0, 0))], [(0, 0, 0), (6000, 0, 0)], False),                 # linha toda sobre a viga
    ([((0, 0, 0), (3000, 0, 0))], [(0, 0, 0), (6000, 0, 0)], False),                 # balanço de 3 m
    ([((0, 0, 0), (2000, 0, 0)), ((4000, 0, 0), (6000, 0, 0))], [(0, 0, 0), (6000, 0, 0)], False),   # vão de 2 m
    ([((0, 0, 0), (7000, 0, 0))], [(0, 0, 0), (5000, 0, 0), (5000, 3000, 0)], False),   # canto no meio da viga
    ([((0, 0, 0), (0, 0, -3000)), ((6000, 0, 0), (6000, 0, -3000))], [(0, 0, 0), (6000, 0, 0)], False),  # só nós
    ([((0, 0, 0), (4000, 0, 0)), ((4000, 0, 0), (4000, 2000, 0))],
     [(0, 0, 0), (4000, 0, 0), (4000, 2000, 0), (0, 2000, 0)], True),                 # fechada, 2 lados sem viga
])
def test_so_peso_carga_total_igual_ao_peso(vigas, linha, fechada):
    m = _modelo(*vigas)
    t = _feature(m, linha, fechada, gc_analise="peso", gc_rodape=150.0)
    assert t["gc_peso"] > 0 and _vertical(m) == pytest.approx(t["gc_peso"], rel=1e-9)
    T3.editar(m, t["nome"], gc_h=1300.0)                          # refazer: a velha sai toda
    assert _vertical(m) == pytest.approx(t["gc_peso"], rel=1e-9)
    T3.apagar(m, t["nome"])
    P = m.padroes["DEAD"]
    assert not P.barras and not P.nos and not P.pontos


def test_trecho_sem_barra_vai_para_os_apoios_mais_proximos():
    m = _modelo(((0, 0, 0), (2000, 0, 0)), ((4000, 0, 0), (6000, 0, 0)))
    t = _feature(m, [(0, 0, 0), (6000, 0, 0)], gc_analise="peso")
    w = t["gc_w"]
    nos = {tuple(np.round(m.juntas[j])): float(-F[2]) for j, F in m.padroes["DEAD"].nos}
    assert nos == pytest.approx({(2000, 0, 0): w * 1000, (4000, 0, 0): w * 1000})     # vão simples: metade
    assert "2,00 m da linha sem barra" in t["_aviso"] and "concentrada" in t["_aviso"]
    m2 = _modelo(((0, 0, 0), (3000, 0, 0)))                     # balanço: tudo na ponta da viga
    t2 = _feature(m2, [(0, 0, 0), (6000, 0, 0)], gc_analise="peso")
    (j, F), = m2.padroes["DEAD"].nos
    assert tuple(m2.juntas[j]) == (3000, 0, 0) and -F[2] == pytest.approx(t2["gc_w"] * 3000)
    m3 = _modelo(((0, 0, 0), (7000, 0, 0)))                     # canto no meio da viga: pontual na barra
    t3 = _feature(m3, [(0, 0, 0), (5000, 0, 0), (5000, 3000, 0)], gc_analise="peso")
    (c,), = [m3.padroes["DEAD"].pontos]
    assert c.dist == pytest.approx(5000.0) and c.P == pytest.approx(t3["gc_w"] * 3000)
    assert any(x.startswith("p:") for x in t3["gc_cargas"].split(";"))


def test_polilinha_sem_apoio_e_erro_e_arquivo_antigo():
    m = _modelo(((0, 0, 0), (6000, 0, 0)))
    e = S.esboco_do_modelo(m)                                    # 2ª polilinha longe de tudo
    ids = [S.nova_linha(e, (0, 0, 0), (6000, 0, 0))["id"], S.nova_linha(e, (0, 5000, 0), (6000, 5000, 0))["id"]]
    with pytest.raises(ValueError, match="só como peso.*polilinha de 6,00 m"):
        T3.nova(m, GC.TIPO, ids, gc_analise="peso")
    assert not m.padroes.get("DEAD") or not m.padroes["DEAD"].barras
    from nucleo.edicao.links_cargas import carga_nodal
    from nucleo.guarda_corpo_peso import padrao_peso, tirar
    p = padrao_peso(m)                                           # gc_cargas de antes: "n:nó" = gc_w por nó
    j = next(iter(m.juntas))
    carga_nodal(m, p, j, (0, 0, -5.0, 0, 0, 0))
    assert tirar(m, {"gc_cargas": f"n:{j}", "gc_padrao": p, "gc_w": 5.0}) == 1 and not m.padroes[p].nos


def test_estrutura_solta_para_so_peso_sem_apoio_e_erro_sem_mexer():
    """Os pés dos postes soltos (sem viga) não contam como apoio: passar para só peso dá erro e nada muda."""
    m = _modelo()
    t = _feature(m, [(0, 0, 0), (6000, 0, 0)], apoio="rotula")
    n, barras = len(m.barras), list(t["barras"])
    with pytest.raises(ValueError, match="só como peso"):
        T3.editar(m, t["nome"], gc_analise="peso")
    assert len(m.barras) == n and t["barras"] == barras and t["gc_analise"] == "barras"


# ---- (2) viga emendada quando os postes saem ------------------------------------------------------------------------
def _viga_com_carga():
    m = _modelo(((0, 0, 0), (6000, 0, 0)))
    f = next(iter(m.barras))
    from nucleo.sap.modelo_sap import Padrao
    m.padroes["LIVE"] = Padrao("LIVE")
    m.padroes["LIVE"].barras.append(CargaBarra(f, np.array([0.0, 0.0, -1.0]), [(0.0, 6000.0, 2.0, 2.0)]))
    return m, f


def test_so_peso_e_apagar_emendam_a_viga():
    m, f = _viga_com_carga()
    t = _feature(m, [(0, 0, 0), (6000, 0, 0)])
    vig = [g for g in m.barras if g not in t["barras"]]
    assert len(vig) == 3 and t["gc_partidos"].count(";") == 1         # 2 nós no meio da viga
    assert _vertical(m, "LIVE") == pytest.approx(12000.0)
    T3.editar(m, t["nome"], gc_analise="peso")
    assert list(m.barras) == [f] and m.barras[f]["secao"] == _sec(m) and t["gc_partidos"] == ""
    assert np.linalg.norm(m.juntas[m.barras[f]["j"]] - m.juntas[m.barras[f]["i"]]) == pytest.approx(6000.0)
    (c,), = [m.padroes["LIVE"].barras]
    assert c.barra == f and c.trechos == [(0.0, 6000.0, 2.0, 2.0)] and len(m.juntas) == 2
    T3.editar(m, t["nome"], gc_analise="barras", gc_vao=3000.0)        # de novo estrutura: 2 vãos
    assert len([g for g in m.barras if g not in t["barras"]]) == 2
    T3.editar(m, t["nome"], gc_vao=1000.0)                             # refazer com outros postes: sem resto
    assert len([g for g in m.barras if g not in t["barras"]]) == 6
    T3.apagar(m, t["nome"])
    assert list(m.barras) == [f] and len(m.padroes["LIVE"].barras) == 1 and _vertical(m, "LIVE") == \
        pytest.approx(12000.0)


def test_no_usado_por_outra_coisa_nao_emenda():
    m, f = _viga_com_carga()
    t = _feature(m, [(0, 0, 0), (6000, 0, 0)])
    pe = next(j for j, c in m.juntas.items() if tuple(np.round(c)) == (2000, 0, 0))
    M.importar_linhas(m, [(m.juntas[pe], m.juntas[pe] - np.array([0, 0, 2000.0]))], _sec(m))   # coluna no pé
    T3.editar(m, t["nome"], gc_analise="peso")
    vig = sorted(round(float(np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]))) for b in m.barras.values()
                 if m.juntas[b["i"]][2] == 0 and m.juntas[b["j"]][2] == 0)
    assert vig == [2000, 4000] and pe in m.juntas                       # emendou 2000–6000, não no nó da coluna
    assert "não voltaram" in t["_aviso"] and "3 barra(s) no nó" in t["_aviso"]
    assert _vertical(m, "LIVE") == pytest.approx(12000.0)


def test_emendar_barras_cargas_e_recusas():
    m = _modelo(((0, 0, 0), (3000, 0, 0)), ((3000, 0, 0), (5000, 0, 0)))
    f1, f2 = sorted(m.barras)
    n = m.barras[f1]["j"]
    P = m.padroes[GCP.padrao_peso(m)]
    d = np.array([0.0, 0.0, -1.0])
    P.barras += [CargaBarra(f1, d, [(0.0, 3000.0, 1.0, 4.0)]), CargaBarra(f2, d, [(0.0, 2000.0, 4.0, 6.0)])]
    P.pontos.append(CargaPonto(f2, d, 500.0, 100.0))
    assert EB.emendar(m, n) is None and list(m.barras) == [f1]
    tr = sorted(x for c in P.barras for x in c.trechos)
    assert tr == [(0.0, 5000.0, 1.0, 6.0)] and P.pontos[0].barra == f1 and P.pontos[0].dist == 3500.0
    m = _modelo(((0, 0, 0), (3000, 0, 0)), ((3000, 0, 0), (5000, 0, 0)))
    f1, f2 = sorted(m.barras)
    n = m.barras[f1]["j"]
    P = m.padroes[GCP.padrao_peso(m)]
    P.barras.append(CargaBarra(f1, d, [(0.0, 3000.0, 1.0, 1.0)]))                     # carga só num pedaço
    assert "carga distribuída diferente" in EB.emendar(m, n) and len(m.barras) == 2
    P.barras.append(CargaBarra(f2, d, [(0.0, 2000.0, 1.0, 3.0)]))                     # continua, outra inclinação
    assert EB.emendar(m, n) is None and len(m.barras) == 1
    assert sorted(x for c in P.barras for x in c.trechos) == \
        [(0.0, 3000.0, 1.0, 1.0), (3000.0, 5000.0, 1.0, 3.0)]
    m = _modelo(((0, 0, 0), (3000, 0, 0)), ((3000, 0, 0), (5000, 0, 0)))
    f1, f2 = sorted(m.barras)
    from nucleo import trelica_perfis as TP
    m.barras[f2]["secao"] = TP.secao(m, "Pipe50STD")
    assert "propriedades diferentes" in EB.emendar(m, m.barras[f1]["j"])


def test_salvar_reabrir_e_emendar(tmp_path):
    from nucleo.projeto import Projeto
    m = _modelo(((0, 0, 0), (6000, 0, 0)))
    _feature(m, [(0, 0, 0), (6000, 0, 0)])
    M.escrever_s2k(m, tmp_path / "g.$2k")
    m2 = Projeto.abrir(tmp_path / "g.$2k").sap
    t2 = S.esboco_do_modelo(m2)["trelicas"][0]
    assert t2["gc_partidos"].count(";") == 1
    T3.editar(m2, t2["nome"], gc_analise="peso")
    assert len(m2.barras) == 1


# ---- (3) linha inclinada (escada) e vertical ------------------------------------------------------------------------
def test_escada_45_postes_verticais_corrimao_paralelo():
    t = {**T3.PADRAO, **GC.PADRAO, "tipo": GC.TIPO, "gc_afast": 300.0}
    segs = GC.segmentos_linhas(t, GC.cadeias([((0, 0, 0), (3000, 0, 3000))]))
    postes = [(a, b) for a, b, p in segs if p == "poste"]
    assert len(postes) == 4                                     # 4243 mm ao longo da linha / 2000 → 3 vãos
    for a, b in postes:
        assert b - a == pytest.approx([0, 0, 1100.0]) and a[1] == pytest.approx(300.0)   # vertical; à esquerda
        assert a[2] == pytest.approx(a[0])                                              # pé sobre a linha
    corr = [(a, b) for a, b, p in segs if p == "corrimao"]
    for a, b in corr:
        u = (b - a) / np.linalg.norm(b - a)
        assert u == pytest.approx([2 ** -0.5, 0, 2 ** -0.5])                            # paralelo à linha
        assert a[2] - a[0] == pytest.approx(1100.0)                                     # H na vertical
        assert np.linalg.norm(b - a) == pytest.approx(3000 * 2 ** 0.5 / 3)              # vão ao longo da linha
    assert GC.inclinacao_max(GC.cadeias([((0, 0, 0), (3000, 0, 3000))])) == pytest.approx(45.0)
    m = _modelo(((0, 0, 0), (3000, 0, 3000)))                    # na viga inclinada: pés partem a longarina
    tt = _feature(m, [(0, 0, 0), (3000, 0, 3000)])
    assert len([f for f in m.barras if f not in tt["barras"]]) == 3


def test_escada_com_patamar_e_linha_vertical():
    lin = GC.cadeias([((0, 0, 0), (2800, 0, 2000)), ((2800, 0, 2000), (4000, 0, 2000))])
    segs = GC.segmentos_linhas({**T3.PADRAO, **GC.PADRAO, "tipo": GC.TIPO}, lin)
    assert all(abs(b[0] - a[0]) < 1e-6 and abs(b[1] - a[1]) < 1e-6 for a, b, p in segs if p == "poste")
    for afast in (0.0, 200.0):
        t = {**T3.PADRAO, **GC.PADRAO, "tipo": GC.TIPO, "gc_afast": afast}
        with pytest.raises(ValueError, match="vertical.*escada"):
            GC.segmentos_linhas(t, GC.cadeias([((0, 0, 0), (0, 0, 3000))]))
        with pytest.raises(ValueError, match="vertical"):
            GC.segmentos_linhas(t, GC.cadeias([((0, 0, 0), (50, 0, 3000))]))      # 89°: vertical na prática
    GC.segmentos_linhas({**T3.PADRAO, **GC.PADRAO, "tipo": GC.TIPO}, GC.cadeias([((0, 0, 0), (1000, 0, 3000))]))
    m = _modelo()
    with pytest.raises(ValueError, match="vertical"):
        _feature(m, [(0, 0, 0), (0, 0, 3000)])
    assert not S.esboco_do_modelo(m)["trelicas"] and not m.barras
