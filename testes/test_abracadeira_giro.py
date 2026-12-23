"""Abraçadeiras que escorregam e giram (decisão do usuário de 16/dez): "se estamos considerando que as abraçadeiras
giram, não deve ser transmitido o momento ... a única verificação feita é por deslizamento". O modelo não passa
momento pela abraçadeira (nucleo.abracadeira_giro) e a verificação é só ao escorregamento; o caminho rígido continua
existindo (m.abracadeiras_rigidas), fora do padrão."""
import numpy as np
import pytest

from nucleo import abracadeira_giro as AG
from nucleo import abracadeiras as AB
from nucleo import ligar_tubos as LT
from nucleo import modelador as M
from nucleo import opensees as O
from nucleo.projeto import Projeto
from testes.test_andaime_afastado import _andaime
from testes.test_ligar_excentricidade import H, _feixe_e_transversal


def _andaime_vento(tmp_path, rigidas=False, nome="a"):
    """Andaime padrão (tubos afastados) com peso próprio e uma força inclinada no topo."""
    m = M.novo_modelo()
    _andaime(m)
    top = max(m.juntas, key=lambda n: (m.juntas[n][2], m.juntas[n][0]))
    m.padroes["W"] = M.Padrao("W", 0.0)
    M.carga_nodal(m, "W", top, (2000, 1000, -3000, 0, 0, 0))
    M.definir_combinacao(m, "D", [("DEAD", 1.0), ("W", 1.0)])
    m.abracadeiras_rigidas = rigidas
    return m, Projeto(tmp_path / f"{nome}.$2k", tmp_path / f"t_{nome}", m)


def _momentos_nos_tubos(p, rod):
    """Maior momento que as barras de abraçadeira passam aos tubos, nas componentes MB (em torno da normal comum) e
    MT (torção de cada tubo: em torno do tubo 1 na ponta i, do tubo 2 na ponta j) — só ortogonais."""
    m = p.sap
    pontas = AB._pontas(p.esforcos(rod))
    mb = mt = 0.0
    for x in AB.abracadeiras(m):
        f = x.get("ligacao")
        if f is None or x["tipo"] != "RA":
            continue
        _, Mi = AB.no_da_barra(m, f, "i", pontas[f][0])
        _, Mj = AB.no_da_barra(m, f, "j", pontas[f][1])
        n = np.cross(x["u1"], x["u2"])
        n /= np.linalg.norm(n)
        mb = max(mb, abs(Mi @ n), abs(Mj @ n))
        mt = max(mt, abs(Mi @ x["u1"]), abs(Mj @ x["u2"]))
    return mb, mt


def test_regressao_mt_nao_governa_e_so_escorregamento(tmp_path):
    """Andaime real (16/dez): o MT residual da abraçadeira dava FU 1,7 contra 0,40 sem ele. Rígida (antigo): o MT
    governa acima de 1; girando (padrão): MB e MT ≈ 0 no modelo e a razão é só de escorregamento."""
    _, pr = _andaime_vento(tmp_path, rigidas=True, nome="r")
    rr = AB.verificar(pr, ["D"])
    assert not rr["giro"] and max(x["razao"] for x in rr["abracadeiras"]) > 1.0
    assert max(rr["abracadeiras"], key=lambda x: x["razao"])["governa"] == "MT"
    mb_r, mt_r = _momentos_nos_tubos(pr, pr.rodadas[("D", "1a")])
    assert mb_r > 0.05 and mt_r > 0.05                                       # kN·m: a rígida passava momento
    _, pg = _andaime_vento(tmp_path, nome="g")
    rg = AB.verificar(pg, ["D"])
    assert rg["giro"] and max(x["razao"] for x in rg["abracadeiras"]) < 0.5
    for x in rg["abracadeiras"]:
        assert x["giro"] and x["governa"] in ("Fs1", "Fs2", "Fs") and "MT" not in x["Ed"] and "MB" not in x["Ed"]
        assert "(10)" not in x["razoes"] and not x["aviso"]
    mb, mt = _momentos_nos_tubos(pg, pg.rodadas[("D", "1a")])
    assert mb < 1e-5 and mt < 1e-5                                           # kN·m: não passa momento


def test_feixe_excentrico_sem_mt_na_verificacao(tmp_path):
    """Tubo 2 num feixe (exc_j): antes, o braço até o eixo real virava MT (H × 49 mm). Agora a transversal tem os
    dois pés apoiados (não depende só da abraçadeira), a abraçadeira gira e a verificação não tem MT."""
    m, p = _feixe_e_transversal(tmp_path, comp_trav=4000.0)
    f = LT.ligar(m)["barras_novas"][0]
    assert m.barras[f]["exc_j"] == pytest.approx([0, 0, 50.0])
    for y in (-2000.0, 2000.0):
        n = next(j for j, c in m.juntas.items() if np.allclose(c, (2000, y, 149)))
        M.definir_apoio(m, n, M.APOIOS["Rótula (fixo)"])
    assert f not in AG.rigidas(m)
    m.abracadeiras_rigidas = True
    pontas = AB._pontas(p.esforcos(p.rodar("L", "1a", "interno")))
    ab = next(x for x in AB.abracadeiras(m) if x.get("ligacao") == f)
    assert AB.esforcos(m, ab, pontas)["MT"] > 1e-3                           # rígida: o braço do feixe vira MT
    m.abracadeiras_rigidas = False
    p2 = Projeto(tmp_path / "g.$2k", tmp_path / "tg", m)
    res = AB.verificar(p2, ["L"])
    x = next(a for a in res["abracadeiras"] if a["no"] == ab["no"])
    assert x["giro"] and set(x["Ed"]) == {"Fs1", "Fs2", "Fp"} and x["governa"] in ("Fs1", "Fs2")
    assert x["razao"] == pytest.approx(max(x["Ed"]["Fs1"], x["Ed"]["Fs2"]) / (15 / 1.1))
    assert sum(x["Ed"][k] ** 2 for k in ("Fs1", "Fs2", "Fp")) ** 0.5 == pytest.approx(1.5 * H / 1e3 / 3, rel=0.05)
    pontas = AB._pontas(p2.esforcos(p2.rodadas[("L", "1a")]))
    _, Mi = AB.no_da_barra(m, f, "i", pontas[f][0])
    _, Mj = AB.no_da_barra(m, f, "j", pontas[f][1])
    assert abs(Mi @ ab["u1"]) < 1e-6 and abs(Mj @ ab["u2"]) < 1e-6           # não torce nenhum dos tubos
    n = np.cross(ab["u1"], ab["u2"])
    assert abs(Mi @ n) < 1e-6 and abs(Mj @ n) < 1e-6                         # nem momento cruciforme


def test_tubo_preso_so_pela_abracadeira_fica_rigido_com_aviso(tmp_path):
    """Transversal em balanço presa só pela abraçadeira: girando, cairia — fica rígida, com aviso, verificada também
    a momento."""
    m, p = _feixe_e_transversal(tmp_path)
    f = LT.ligar(m)["barras_novas"][0]
    assert AG.rigidas(m) == {f}
    giro = AG.preparar(m)
    assert giro["giram"] == [] and giro["rigidas"] == [f]
    res = AB.verificar(p, ["L"])
    x = res["abracadeiras"][0]
    assert not x["giro"] and AG.AVISO_RIGIDA in x["aviso"] and "MT" in x["razoes"] and "(10)" in x["razoes"]
    assert any("mantida(s) rígida(s)" in a for a in p.malha("L")[1]["avisos"])


def test_malha_rotulas_estabilizador_e_eixos(tmp_path):
    """Cada abraçadeira que gira: dois elementos (giro em y' na ponta i e na ponta j), um estabilizador fora do mapa,
    sem as rótulas de ponta de tubo nos nós dela; o caminho rígido deixa a malha como antes."""
    m, p = _andaime_vento(tmp_path)
    mod, mapa = p.malha("D")
    g = mapa["abracadeiras_giro"]
    assert len(g["giram"]) == 60 and not g["rigidas"] and len(g["estabilizadores"]) == 60
    nos_abr = {mapa["juntas"][m.barras[f][q]] for f in g["giram"] for q in ("i", "j")}
    com_rotula = [f for f, b in m.barras.items() if not LT.eh_ligacao(m, f) and (b["rel_i"] or b["rel_j"])]
    assert com_rotula                                                       # o modelo guarda as rótulas…
    for f in com_rotula:
        for e in mapa["barras"][f]["elementos"]:
            b = mod.barras[e - 1]
            for no, lig in ((b.ni, b.lig_i), (b.nj, b.lig_j)):
                if no in nos_abr:
                    assert np.isinf(lig.ky) and np.isinf(lig.kz)            # …mas na malha não valem ali
    for f in g["giram"]:
        info = mapa["barras"][f]
        e1, e2 = (mod.barras[e - 1] for e in info["elementos"])
        assert e1.lig_i.ky == 0 and np.isinf(e1.lig_i.kz) and e2.lig_j.ky == 0 and np.isinf(e2.lig_j.kz)
        assert len(info["theta"]) == 2 and info["estacoes"][1] == pytest.approx(info["estacoes"][2] / 2)
        assert mod.secoes[e1.secao - 1].nome.endswith("(gira)")
    usados = {e for i in mapa["barras"].values() for e in i["elementos"]}
    assert not usados & set(g["estabilizadores"])
    m.abracadeiras_rigidas = True
    mod_r, mapa_r = Projeto(tmp_path / "r.$2k", tmp_path / "tr", m).malha("D")
    assert "abracadeiras_giro" not in mapa_r and len(mod_r.barras) == len(mod.barras) - 2 * 60


def test_sem_mecanismo_segunda_ordem_e_flambagem(tmp_path):
    """Rótula completa numa ponta só fazia mecanismo (deslocamento de metros); com o giro em torno de cada tubo o
    andaime fica estável, a 2ª ordem converge e não aparece flambagem espúria."""
    _, p = _andaime_vento(tmp_path)
    for an in ("1a", "2a"):
        d = p.rodar("D", an, "interno").final.desloc
        assert np.isfinite(d).all() and np.abs(d[:, :3]).max() < 20.0 and np.abs(d[:, 3:]).max() < 0.05
    assert p.rodar("D", "flamb", "interno").final.fator_carga > 5.0


def test_equilibrio_dos_nos_com_os_eixos_girados(tmp_path):
    """Os elementos da abraçadeira têm eixos próprios (theta por elemento): as forças e os momentos das barras em
    cada nó livre fecham com a carga."""
    m, p = _andaime_vento(tmp_path)
    m.padroes["DEAD"].peso_proprio = 0.0
    top = max(m.juntas, key=lambda n: (m.juntas[n][2], m.juntas[n][0]))
    pontas = AB._pontas(p.esforcos(p.rodar("D", "1a", "interno")))
    soma = {n: np.zeros(6) for n in m.juntas}
    for f, b in m.barras.items():
        for q in ("i", "j"):
            F, Mm = AB.no_da_barra(m, f, q, pontas[f][0 if q == "i" else 1])
            soma[b[q]] += np.r_[F, Mm]
    for n, s in soma.items():
        if n not in m.restricoes:
            esperado = np.r_[-2.0, -1.0, 3.0, 0, 0, 0] if n == top else np.zeros(6)
            assert np.allclose(s, esperado, atol=1e-3), (n, s)          # estabilizador: ~0,1 N fora da tabela
    from nucleo import tabelas_sap as TS
    assert len(TS.forcas_nas_pontas(p, p.rodadas[("D", "1a")])) == 2 * len(m.barras)


def test_theta_por_elemento():
    from nucleo.saida_sap import theta_elementos
    assert theta_elementos({"elementos": [1, 2], "theta": 0.5}) == [0.5, 0.5]
    assert theta_elementos({"elementos": [1, 2], "theta": [0.1, 0.2]}) == [0.1, 0.2]
    assert theta_elementos({"elementos": [3]}) == [0.0]


def _como_solidworks(m):
    """Modelo como vem do SOLIDWORKS com a rótula aplicada sem regra: os dois pedaços de tubo em cada nó de
    abraçadeira com M2/M3 liberados (rótula dupla no mesmo nó) e a barra curta da abraçadeira com M2J/M3J."""
    acopl = [f for f in m.barras if LT.eh_ligacao(m, f)]
    nos = {m.barras[f][q] for f in acopl for q in ("i", "j")}
    for f, b in m.barras.items():
        if f in acopl:
            b["rel_j"] = ("M2J", "M3J")
            continue
        b["rel_i"] = ("M2I", "M3I") if b["i"] in nos else ()
        b["rel_j"] = ("M2J", "M3J") if b["j"] in nos else ()
    return acopl


def _forca_max_abracadeiras(p, rod, acopl):
    fs = set(acopl)
    return max(abs(float(r[k])) for r in p.esforcos(rod) if r["Frame"] in fs for k in ("P", "V2", "V3", "T", "M2", "M3"))


def test_rotula_dupla_do_solidworks_nao_trava_nem_explode(tmp_path):
    """Andaime importado (16/dez): rótula M2/M3 nas duas pontas de tubo no mesmo nó de abraçadeira e M2J/M3J na barra
    de 48 mm davam matriz singular e esforços absurdos (V ~ 8e6 kN). Com as abraçadeiras que giram, as rótulas de
    tubo nesses nós e as da própria barra curta não entram na malha: estável em 1ª e 2ª ordem e forças da ordem da
    carga aplicada (~4 kN no topo + peso próprio)."""
    m, p = _andaime_vento(tmp_path)
    acopl = _como_solidworks(m)
    mod, mapa = p.malha("D")
    for f in mapa["abracadeiras_giro"]["giram"]:
        e1, e2 = (mod.barras[e - 1] for e in mapa["barras"][f]["elementos"])
        assert np.isinf(e1.lig_i.kz) and np.isinf(e2.lig_j.kz) and np.isinf(e1.lig_j.ky)
    for an in ("1a", "2a"):
        rod = p.rodar("D", an, "interno")
        d = rod.final.desloc
        assert np.isfinite(d).all() and np.abs(d[:, :3]).max() < 20.0
        assert _forca_max_abracadeiras(p, rod, acopl) < 20.0                # kN (·m): nada de 1e6
    assert max(x["razao"] for x in AB.verificar(p, ["D"])["abracadeiras"]) < 0.5


def test_opensees_segunda_ordem_pdelta_nas_barras_liberadas(tmp_path):
    """Corotational com elasticBeamColumn -release não atualiza o modelo: o laço da 2ª ordem parava no 1º passo (10 %
    da carga) sem aviso. Barra com liberação usa PDelta na 2ª ordem; desde 23/dez todas (P-Delta do SAP2000); com
    transf="Corotational" pedido, as liberadas seguem PDelta."""
    _, p = _andaime_vento(tmp_path)
    mod, _ = p.malha("D")
    txt = O.tcl(mod, "2a", tmp_path / "x.out", None, (0.1, 10, 1.0))
    assert "geomTransf PDelta" in txt and "geomTransf Corotational" not in txt
    txt = O.tcl(mod, "2a", tmp_path / "x.out", None, (0.1, 10, 1.0), transf="Corotational")
    assert "geomTransf PDelta" in txt and "geomTransf Corotational" in txt
    assert "geomTransf PDelta" not in O.tcl(mod, "1a", tmp_path / "y.out", None, (1.0, 1, 1.0))


@pytest.mark.skipif(not O.OPENSEES.exists(), reason="sem OpenSees.exe")
def test_opensees_segunda_ordem_com_abracadeiras_que_giram(tmp_path):
    """A 2ª ordem do OpenSees chega à carga toda (10 passos) e bate com o motor interno."""
    _, p = _andaime_vento(tmp_path)
    ri = p.rodar("D", "2a", "interno").final.desloc
    ro = p.rodar("D", "2a", "opensees")
    assert len(ro.passos) == 10
    do = ro.final.desloc
    assert np.abs(do[:, :3]).max() == pytest.approx(np.abs(ri[:, :3]).max(), rel=0.03)
