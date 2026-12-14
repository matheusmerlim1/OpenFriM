"""Motores PyNite e Code_Aster: mesma resposta do solver interno (PyNite) e arquivos/leitura do Code_Aster."""
import numpy as np
import pytest

from nucleo import aster_leitura as AL
from nucleo import motor_code_aster as CA
from nucleo import motor_pynite as PN
from nucleo.modelo import Barra, Ligacao, Material, Modelo, No, Secao
from nucleo.projeto import ANALISES_MOTOR, MOTORES, motor_disponivel, motores_instalados
from nucleo.solver import resolver_1a_ordem, resolver_2a_ordem

pynite = pytest.mark.skipif(not PN.disponivel(), reason="PyNite não instalado")


def portico(plano: bool = False) -> Modelo:
    """Pórtico com barra inclinada por β, carga distribuída local, rótula em y'/z' e (3D) barras fora do plano."""
    m = Modelo()
    z = 0 if plano else 3000
    for i, p in enumerate([(0, 0, 0), (0, 4000, 0), (5000, 4000, 0), (5000, 0, 0), (5000, 4000, z), (5000, 0, z)], 1):
        m.nos.append(No(i, *p))
    for i in (1, 4, 6):
        m.nos[i - 1].restricao = (True,) * 6
    m.nos[1].carga = (10, -50, 0 if plano else 7, 0, 0, 0)
    m.secoes.append(Secao(1, "W", 5000, 8e7, 2e7, 3e5, 0, 0, 0))
    m.materiais.append(Material(1, "aço", 200, 0.3, 0.25))
    m.barras += [Barra(1, 1, 2, 1, 1, beta=0 if plano else 0.3),
                 Barra(2, 2, 3, 1, 1, carga_unif=(0, -0.01, 0 if plano else 0.004)), Barra(3, 4, 3, 1, 1)]
    if not plano:
        m.barras += [Barra(4, 3, 5, 1, 1, beta=1.0, lig_j=Ligacao(kz=0, ky=0)), Barra(5, 6, 5, 1, 1)]
    # barra inclinada com carga nos 3 eixos locais (no Code_Aster FX/FY/FZ seriam globais: regressão 14/dez)
    m.barras.append(Barra(len(m.barras) + 1, 1, 3, 1, 1, beta=0 if plano else 0.4,
                          carga_unif=(0.002, -0.006, 0 if plano else 0.003)))
    return m


def _rel(a, b):
    return np.abs(a - b).max() / np.abs(a).max()


@pynite
@pytest.mark.parametrize("plano", [True, False])
def test_pynite_1a_ordem_igual_ao_solver_interno(plano):
    m = portico(plano)
    ref = resolver_1a_ordem(m)
    (r,), _, _ = PN.rodar(m, "1a")
    assert _rel(ref.desloc, r.desloc) < 1e-9
    assert _rel(ref.esforcos, r.esforcos) < 1e-9            # mesmos eixos locais (β, barra vertical) e rótula
    assert _rel(ref.reacoes, r.reacoes) < 1e-9


@pynite
@pytest.mark.parametrize("plano", [True, False])
def test_pynite_2a_ordem_perto_do_solver_interno(plano):
    m = portico(plano)
    ref = resolver_2a_ordem(m)
    (r,), _, _ = PN.rodar(m, "2a")
    assert r.tipo == "2a-elastica"
    assert _rel(ref.desloc, r.desloc) < 1e-3                 # P-Δ com rigidez geométrica um pouco diferente
    assert _rel(ref.esforcos, r.esforcos) < 1e-3


def test_pynite_recusa_o_que_nao_representa():
    m = portico(True)
    m.barras[0].lig_i = Ligacao(kz=1e6, ky=np.inf)
    assert any("semirrígida" in f for f in PN.nao_suportado(m))
    m.vinculos = [(2, 3, (True,) * 6)]
    assert any("vínculos" in f for f in PN.nao_suportado(m))
    with pytest.raises(ValueError, match="flambagem"):
        PN.rodar(portico(True), "flamb")


@pynite
def test_projeto_roda_com_pynite(tmp_path):
    from nucleo import modelador as M
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    m.padroes["DEAD"].peso_proprio = 0.0
    m.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    a, b = M.adicionar_no(m, 0, 0, 3000), M.adicionar_no(m, 6000, 0, 3000)
    M.adicionar_barra(m, a, b, "W250X32.7")
    M.definir_apoio(m, a, (True, True, True, False, False, False))
    M.definir_apoio(m, b, (True, True, True, False, False, False))
    pj = Projeto.abrir(M.escrever_s2k(m, tmp_path / "v.$2k"), tmp_path / "t")
    pj.sap.padroes["DEAD"].peso_proprio = 1.0
    combo = pj.combos[0]
    r_int = pj.rodar(combo, "1a", "interno")
    r_pn = pj.rodar(combo, "1a", "pynite")
    assert r_pn.motor == "pynite"
    # perfil do catálogo tem área de cisalhamento: o PyNite (Euler-Bernoulli) despreza → flecha ~2,5 % menor e aviso
    assert _rel(r_int.final.desloc, r_pn.final.desloc) < 0.05
    assert any("cortante" in a for a in r_pn.avisos)
    assert sum(r["F3"] for r in pj.reacoes(r_pn)) == pytest.approx(sum(r["F3"] for r in pj.reacoes(r_int)))


def test_lista_de_motores_e_analises():
    assert set(MOTORES) == {"opensees", "interno", "pynite", "code_aster"}
    assert "inel2" not in ANALISES_MOTOR["pynite"] and "flamb" in ANALISES_MOTOR["code_aster"]
    assert motor_disponivel("interno")


# ---------------------------------------------------------------- Code_Aster
def test_code_aster_malha_e_comandos():
    m = portico(False)
    mail = CA.malha(m)
    assert mail.startswith("TITRE") and "COOR_3D" in mail and mail.rstrip().endswith("FIN")
    assert "N7 " in mail                                     # nó duplicado da rótula da barra 4 (ponta j)
    assert "E4 N3 N7" in mail and "GROUP_MA\nG4\nE4" in mail
    comm = CA.comandos(m, "1a")
    assert "MECA_STATIQUE" in comm and "POU_D_E" in comm and "EFGE_ELNO" in comm
    assert "VECT_Y" in comm and "LIAISON_DDL" in comm and "FORCE_POUTRE" in comm
    assert "('N5', 'N7'), DDL=('DRZ', 'DRZ')" in comm        # só a torção (x' = Z) segue ligada na rótula
    compile(comm, "calculo.comm", "exec")                     # Python válido
    c2 = CA.comandos(m, "2a")
    # P-Δ como o interno (o GROT_GDEP dava 11 % na passarela e divergia no piperack além da carga crítica, 14/dez)
    assert "COMB_MATR_ASSE" in c2 and "NOM_CMP=('N',)" in c2 and "GROT_GDEP" not in c2
    assert "OPENFRIM_PDELTA_NAO_CONVERGIU" not in c2 and "NAO_CONVERGIU" in c2    # o .mess repete o .comm
    compile(c2, "calculo.comm", "exec")
    cf = CA.comandos(m, "flamb")
    assert "MODE_FLAMB" in cf and "RIGI_GEOM" in cf
    compile(cf, "calculo.comm", "exec")
    with pytest.raises(ValueError):
        CA.comandos(m, "inel2")


def test_code_aster_plano_trava_fora_do_plano():
    m = portico(True)
    m.barras[1].lig_j = Ligacao(kz=0, ky=0)
    comm = CA.comandos(m, "1a")
    assert "_F(GROUP_NO='N2', DZ=0.0, DRX=0.0, DRY=0.0)," in comm
    assert "_F(GROUP_NO='N7', DZ=0.0, DRX=0.0, DRY=0.0)," in comm      # nó da rótula também
    assert "DDL=('DRZ', 'DRZ')" not in comm                             # rótula: RZ liberado


def test_code_aster_export_sem_espaco(tmp_path):
    e = CA.export(tmp_path, "flamb")
    assert "F comm " in e and " D 1" in e and " R 35" in e
    assert " R 35" not in CA.export(tmp_path, "1a")


def _tabela(cab, linhas):
    out = ["#", "#ASTER 17.0 CONCEPT TD CALCULE LE 14/12/2026", " ".join(cab)]
    out += [" ".join(str(v) for v in lin) for lin in linhas]
    return "\n".join(out) + "\n"


def test_code_aster_leitura_volta_ao_formato_do_opensees():
    """Tabelas sintéticas montadas da resposta do solver interno → resultados() devolve o mesmo (sinais e pontas)."""
    m = portico(False)
    ref = resolver_1a_ordem(m)
    n = len(m.nos)
    desl = _tabela(["INTITULE", "NOEUD", "NUME_ORDRE"] + list(CA.DDL),
                   [["DESL", f"N{i + 1}", 1, *ref.desloc[i]] for i in range(n)])
    reac = _tabela(["INTITULE", "NOEUD", "NUME_ORDRE"] + list(CA.DDL),
                   [["REAC", i + 1, 1, *(ref.reacoes[i] + 999.0 * ~np.array(m.nos[i].restricao))]   # nº em vez de nome
                    for i in range(n)])    # 999: resíduo nas direções livres (no P-Δ é −KG·d) — ignorado, 14/dez
    pontas = CA.nos_malha(m)
    linhas = []
    for e, b in enumerate(m.barras):
        i, j = pontas[b.id]
        linhas.append(["ESF", f"E{b.id}", f"N{i}", 1, *(-ref.esforcos[e, :6])])   # interno = −força de extremidade em i
        linhas.append(["ESF", f"E{b.id}", f"N{j}", 1, *ref.esforcos[e, 6:]])
    esf = _tabela(["INTITULE", "MAILLE", "NOEUD", "NUME_ORDRE"] + list(AL.ESF), linhas)
    r = CA.resultados(m, "1a", {"desl": desl, "reac": reac, "esf": esf})
    assert np.allclose(r.desloc, ref.desloc) and np.allclose(r.esforcos, ref.esforcos)
    assert np.allclose(r.reacoes, ref.reacoes)


def test_code_aster_flambagem_char_crit_positivo():
    m = portico(True)
    n = len(m.nos)
    vazio = _tabela(["INTITULE", "NOEUD"] + list(CA.DDL), [])
    crit = _tabela(["NUME_ORDRE", "CHAR_CRIT"], [[1, -4.5], [2, 2.0], [3, 9.0]])    # negativo = carga invertida
    modos = _tabela(["INTITULE", "NOEUD", "NUME_ORDRE"] + list(CA.DDL),
                    [["MODO", f"N{i + 1}", k, k, 0, 0, 0, 0, 0] for k in (1, 2, 3) for i in range(n)])
    r = CA.resultados(m, "flamb", {"desl": vazio, "reac": vazio, "esf": _tabela(["MAILLE", "NOEUD"], []),
                                   "crit": crit, "modos": modos})
    assert [round(lam, 6) for lam, _ in r.modos] == [2.0, 9.0] and r.fator_carga == pytest.approx(2.0)
    assert np.abs(r.modos[0][1][:, :3]).max() == pytest.approx(1.0)


def test_code_aster_sem_instalacao_da_mensagem_clara(monkeypatch):
    monkeypatch.setattr(CA, "procurar", lambda: None)
    with pytest.raises(RuntimeError, match="Code_Aster não encontrado"):
        CA.rodar(portico(True), "1a")


aster = pytest.mark.skipif(not CA.disponivel(), reason="Code_Aster não instalado")


@aster
@pytest.mark.parametrize("plano", [True, False])
def test_code_aster_1a_ordem_igual_ao_solver_interno(tmp_path, plano):
    """Rodado de verdade (Code_Aster 17.4 Windows, 14/dez): sinais, eixos locais, rótula e carga distribuída."""
    m = portico(plano)
    ref = resolver_1a_ordem(m)
    (r,), _ = CA.rodar(m, "1a", tmp_path)
    assert _rel(ref.desloc, r.desloc) < 1e-5 and _rel(ref.esforcos, r.esforcos) < 1e-5
    assert _rel(ref.reacoes, r.reacoes) < 1e-5


@aster
@pytest.mark.parametrize("plano", [True, False])
def test_code_aster_2a_ordem_igual_ao_solver_interno(tmp_path, plano):
    """P-Δ no Code_Aster (KE + KG(N) iterado) + KG·d nos esforços = o P-Δ do interno (antes, com GROT_GDEP, 0,2–2 %).
    Resta 0,04 % no 3D: a barra inclinada tem carga axial no vão e o Code_Aster usa o N de cada ponto de Gauss, o
    interno um N só por barra."""
    m = portico(plano)
    ref = resolver_2a_ordem(m)
    assert _rel(ref.desloc, resolver_1a_ordem(m).desloc) > 3e-4            # a 2ª ordem pesa neste pórtico
    (r,), _ = CA.rodar(m, "2a", tmp_path)
    for a, b in ((r.desloc, ref.desloc), (r.esforcos, ref.esforcos), (r.reacoes, ref.reacoes)):
        assert _rel(a, b) < (2e-4 if plano else 1e-3)


@aster
def test_code_aster_flambagem_perto_do_solver_interno(tmp_path):
    """λ1 = 11,75 (Code_Aster) × 10,94 (interno) no 3D e 8,74 × 8,59 no plano: o Code_Aster põe a torção na rigidez
    geométrica (POU_D_E), o interno a tira de propósito (sem Cw ela dava λ baixo) — a diferença é de formulação."""
    from nucleo.solver import flambagem_elastica
    m = portico(False)
    lam, _ = flambagem_elastica(m)
    (r,), _ = CA.rodar(m, "flamb", tmp_path)
    assert r.fator_carga == pytest.approx(lam[0], rel=0.10)
    plano = portico(True)                          # pórtico plano: flamba fora do plano (eixo fraco), como no interno
    lam_p, _ = flambagem_elastica(plano)
    (rp,), _ = CA.rodar(plano, "flamb", tmp_path)
    assert rp.fator_carga == pytest.approx(lam_p[0], rel=0.03)


def test_dialogo_rodar_recusa_analise_que_o_motor_nao_faz(tmp_path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from interface.analise_ui import DialogoAnalise
    from nucleo import modelador as M
    from nucleo.projeto import ANALISES, Projeto
    m = M.novo_modelo()
    m.secoes["W250X32.7"] = M.secao_catalogo("W250X32.7", "A36")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    M.adicionar_barra(m, a, b, "W250X32.7")
    M.definir_apoio(m, a, (True,) * 6)
    pj = Projeto.abrir(M.escrever_s2k(m, tmp_path / "v.$2k"), tmp_path / "t")
    d = DialogoAnalise(None, pj, ANALISES, "inel2", "pynite", pj.combos[0])
    assert [d.cb_motor.itemData(i) for i in range(d.cb_motor.count())] == list(motores_instalados())
    d.marcar(pj.combos[:1])
    d._ok()
    assert "PyNite não faz" in d.lb_erro.text() and not d.result()


def test_seletor_so_lista_motores_instalados(monkeypatch, tmp_path):
    """Pedido (14/dez): o programa só lista o que está instalado na máquina (o interno sempre)."""
    import nucleo.projeto as P
    monkeypatch.setattr(P, "motor_disponivel", lambda k: k in ("interno", "code_aster"))
    assert list(P.motores_instalados()) == ["interno", "code_aster"]
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    try:
        assert [j.cb_motor.itemData(i) for i in range(j.cb_motor.count())] == ["interno", "code_aster"]
        monkeypatch.setattr(P, "motor_disponivel", lambda k: k in ("interno", "pynite"))
        j.cb_motor.setCurrentIndex(0)
        j.atualizar_motores()                                  # instalou/configurou outro → a lista acompanha
        assert [j.cb_motor.itemData(i) for i in range(j.cb_motor.count())] == ["interno", "pynite"]
        assert j.cb_motor.currentData() == "interno"
    finally:
        j.modificado = False
        j.close()


def test_pynite_da_pasta_do_instalador(monkeypatch, tmp_path):
    """O .exe não leva o PyNite: o instalador extrai em %LOCALAPPDATA%\\Programs\\PyNite e o programa usa de lá."""
    import sys
    (tmp_path / "pacote_ofm_teste").mkdir()
    (tmp_path / "pacote_ofm_teste" / "__init__.py").write_text("X = 1\n")
    monkeypatch.setattr(PN, "PASTA", tmp_path)
    monkeypatch.setattr(sys, "path", list(sys.path))
    PN._usar_pasta()
    import importlib
    assert importlib.import_module("pacote_ofm_teste").X == 1


def test_code_aster_erro_de_rigidez_singular_explica_o_mecanismo():
    """ALGELINE3_81 (shift coincide com autovalor) = rigidez singular → mensagem em português (galpão sem
    contraventamento, 14/dez: o interno dá fator ~1e-13)."""
    log = "x\n ║ <EXCEPTION> <ALGELINE3_81> ║\n ║ Le shift=-0.01 ║\n"
    assert CA._erro(log).startswith("rigidez singular ou mal condicionada")
    assert not CA._erro(" ║ <EXCEPTION> <SUPERVIS_4> ║").startswith("rigidez")


def test_code_aster_flambagem_usa_subespaco_maior():
    """Com o subespaço padrão o Sorensen não achava os 5 modos (plataforma/pórtico, 14/dez)."""
    assert "DIM_SOUS_ESPACE=80" in CA.comandos(portico(False), "flamb")


def test_code_aster_flambagem_relaxa_o_pivo_do_mumps():
    """Com o NPREC=8 padrão o CALC_MODES acusava rigidez singular no piperack (diagonais esbeltas: K mal condicionada,
    menor autovalor 1,5 N/mm × 1e11 na diagonal); com 14 dá λ = 0,3538 (interno 0,3537) — 14/dez."""
    cf = CA.comandos(portico(False), "flamb")
    assert "SOLVEUR=_F(METHODE='MUMPS', NPREC=14)" in cf.split("CALC_MODES")[1].split("\n")[0]


@aster
def test_code_aster_flambagem_do_piperack_e_do_galpao(tmp_path):
    from nucleo import modelador as M
    from nucleo import modelos_prontos as MP
    from nucleo.projeto import Projeto
    from nucleo.solver import flambagem_elastica
    for chave, tol in (("piperack", 0.002), ("galpao", 0.03)):  # galpão: a KG do Code_Aster tem os momentos
        pj = Projeto.abrir(M.escrever_s2k(MP.gerar(chave), tmp_path / f"{chave}.$2k"), tmp_path / chave)
        mod = pj.malha(pj.combos[0])[0]
        (r,), _ = CA.rodar(mod, "flamb")
        assert r.fator_carga == pytest.approx(flambagem_elastica(mod)[0][0], rel=tol), chave
