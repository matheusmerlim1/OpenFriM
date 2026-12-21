"""Chumbadores de fabricante além do Hilti (21/dez): catálogo Âncora (químicos QEP585/QEP400/AQI380PRO/QPO300/AQA e
mecânicos PBA/CBA/PCE) pela carga admissível do fabricante, conferida à mão; tipo químico/mecânico em toda família;
"Automático — todos os produtos" (critério do mínimo, filtro de tipo, genérico só com verificação completa, nada
passa → o mais resistente); reações × 1,0 na carga admissível; gravação no .$2k (arquivo antigo continua lendo)."""
from pathlib import Path

import pytest

from nucleo import chumbadores as CH
from nucleo import chumbadores_aci as A
from nucleo import chumbadores_adm as ADM
from nucleo import chumbadores_auto as AU
from nucleo import chumbadores_catalogo as K
from nucleo import modelador as M
from nucleo.projeto import Projeto

PBA = "ancora-pba"
KGF = 9.80665


def test_toda_familia_tem_tipo_metodo_fonte_e_dados_copiados_do_catalogo():
    fams = K.familias()
    assert {f["tipo"] for f in fams.values()} == {"químico", "mecânico"}
    assert all(f.get("fonte") for f in fams.values())
    assert K.por_tipo()["químico"][0] == "hilti-has-d" and PBA in K.por_tipo()["mecânico"]
    assert K.rotulo("hilti-has-d") == "Hilti HIT-HY 200 + HAS-D — químico (ETA-18/0972)"
    assert "mecânico (carga admissível do fabricante)" in K.rotulo(PBA)
    # Âncora, Catálogo Técnico 2019 — valores da tabela (kgf), um por produto
    it = K.item(PBA, "1/2h80")
    assert (it["nu"], it["vu"], it["s_min"], it["c_min"]) == (4900, 3030, 240, 120)
    assert K.item("ancora-qep585", "5/8h192")["nu"] == 13259 and K.item("ancora-qep585", "5/8h192")["vu"] == 8017
    assert K.item("ancora-aqi380pro", "1h288")["nu"] == 21848
    assert K.item("ancora-qpo300", "3/4h170")["nu"] == 9759 and K.item("ancora-aqa", "1-1/4h280")["nu"] == 42196
    assert K.item("ancora-cba", "3/4h180")["nu"] == 8230 and K.item("ancora-pce", "10h80")["vu"] == 3720
    assert K.familia(PBA)["fs"] == {"estatica": 4, "variavel": 7, "choque": 10, "dinamica": 15}
    assert K.tamanhos(PBA)[:3] == ("1/4h35", "1/4h50", "5/16h40")          # diâmetro e, nele, o embutimento
    assert K.texto_tamanho(PBA, "1/2h80") == '1/2" hef 80'
    assert K.texto_tamanho("ancora-pce", "8h45") == "Ø8 hef 45" and K.texto_tamanho("ancora-cba", "1/4h55") == \
        '1/4" prof. 55'
    with pytest.raises(ValueError):
        K.familia("bandeirante-cb")                 # só dimensões, sem carga: fora do catálogo verificável


def test_pba_carga_admissivel_conferida_a_mao():
    """4 × Âncora PBA 1/2" hef 80 (parabolt), 250 × 250 mm, fck 30, longe de bordas, ha 200 mm; reação de serviço:
    arrancamento 20 kN e corte 12 kN em X → 5 kN de tração e 3 kN de corte em cada chumbador (fator 1,0).
    Nadm = 4 900 kgf × 9,80665 / 4 = 12 013,1 N;  Vadm = 3 030 × 9,80665 / 4 = 7 428,5 N (Fs 4, carga estática)
    tração 5 000/12 013,1 = 0,4162; corte 3 000/7 428,5 = 0,4038; interação linear 0,4162 + 0,4038 = 0,8200."""
    ch = CH.normalizar({"produto": PBA, "d": "1/2h80", "sx": 250, "sy": 250, "fc": 30, "ha": 200})
    assert ch["hef"] == 80.0 and ch["tipo"] == "pos"
    assert CH.texto(ch) == ('4 × Âncora PBA 1/2" hef 80 (parabolt) — mecânico, carga admissível do fabricante '
                            "(Fs 4)")
    na, va = ADM.admissiveis(ch)
    assert na == pytest.approx(12013.146, rel=1e-6) and va == pytest.approx(7428.537, rel=1e-6)
    R = [-12e3, 0, -20e3, 0, 0, 0]
    r = ADM.razoes(ch, A.forcas(ch, R))
    assert r["adm_tracao"] == pytest.approx(0.41621, abs=1e-5) and r["adm_corte"] == pytest.approx(0.40385, abs=1e-5)
    assert r["interacao"] == pytest.approx(0.82006, abs=1e-5) and r["limites"] is None
    res = CH.verificar(ch, [("C1", R, CH.fator(None, "C1", ch))])                 # fator 1,0 sem consultar o modelo
    assert res["fator"] == 1.0 and res["governa"] == "interacao" and res["razao"] == pytest.approx(0.82006, abs=1e-5)
    assert "linear" in CH.rotulo_governa({**res, "ch": ch}) and CH.avisos_geometria(ch) == []
    # carga dinâmica: Fs 15 → Nadm = 48 052,6/15 = 3 203,5 N
    assert ADM.admissiveis({**ch, "carga_fs": "dinamica"})[0] == pytest.approx(4900 * KGF / 15)


@pytest.mark.parametrize("mud, texto", [({"sx": 200}, "s mín = 240 mm"), ({"fc": 25}, "30 MPa"),
                                        ({"ha": 100}, "1,5 × embutimento = 120 mm"), ({"borda": 100}, "c mín = 120")])
def test_fora_dos_limites_do_catalogo_nao_atende(mud, texto):
    """s = 200 < 240, fck 25 < 30, ha 100 < 1,5 × 80 e borda 100 < 120: cargas da tabela não valem → razão 1,2."""
    ch = CH.normalizar({"produto": PBA, "d": "1/2h80", "sx": 250, "sy": 250, "fc": 30, "ha": 200, **mud})
    res = CH.verificar(ch, [("C1", [0, 0, -1e3, 0, 0, 0], 1.0)])
    assert res["governa"] == "limites" and res["razao"] == pytest.approx(1.2)
    assert any(texto in a for a in CH.avisos_geometria(ch))


def _sem_np(**kw):
    return CH.normalizar({"produto": "todos", "sx": 300, "sy": 300, "fc": 30, "ha": 400, **kw})


def _carga(N, V=0.0):
    R = [-V, 0, -N, 0, 0, 0]
    return [("C1", R, 1.6)], [("C1", R, 1.0)]


def test_automatico_todos_escolhe_o_minimo_pelo_criterio():
    """Força bruta: entre todos os candidatos que passam, o escolhido é o menor (diâmetro, embutimento) — ou
    (embutimento, diâmetro) no critério "hef"; produto escolhido é dito no texto."""
    for crit, chave in (("diametro", lambda k: (k[0], k[1])), ("hef", lambda k: (k[1], k[0]))):
        ch = _sem_np(auto_criterio=crit, tipo="pre")
        cl, ca = _carga(120e3, 20e3)
        passam = [(chave(k), c) for k, c, adm in AU.candidatos(ch) if CH.verificar(c, ca if adm else cl)["razao"] <= 1]
        esp, res = CH.automatico(ch, cl, ca)
        assert res["razao"] <= 1.0 and esp["origem"] == "todos" and not esp["auto"]
        k_esp = next(chave(k) for k, c, _ in AU.candidatos(ch) if c == esp)
        assert k_esp == min(k for k, _ in passam)
    assert CH.texto(ch).startswith("4 × automático entre todos os produtos")


def test_automatico_todos_generico_filtro_empate_e_nada_passa():
    pos = AU.candidatos(_sem_np())
    assert all(c["produto"] for _, c, _ in pos)                   # pós-instalado sem Np: genérico fora (sem aderência)
    pre = AU.candidatos(_sem_np(tipo="pre", d="M12", hef=100))
    ids = [(c["produto"], c["d"]) for _, c, _ in pre]
    assert ids.index((None, "M12")) < ids.index(("hilti-has-d", "M12"))          # empate: genérico antes do ETA
    mec = AU.candidatos(_sem_np(tipo="pre", auto_tipos="mecânico"))
    assert {K.familia(c["produto"])["tipo"] for _, c, _ in mec} == {"mecânico"}
    assert all(not adm for _, c, adm in pre if c["produto"] in (None, "hilti-has-d"))
    assert not any(c["produto"] == "hilti-has-d" for _, c, _ in AU.candidatos(_sem_np(fc=15)))   # fck < C20/25
    ch = _sem_np(tipo="pre")
    cl, ca = _carga(5000e3)                                       # 5 MN: nada passa → o mais resistente
    esp, res = CH.automatico(ch, cl, ca)
    menor = min(CH.verificar(c, ca if adm else cl)["razao"] for _, c, adm in AU.candidatos(ch))
    assert res["razao"] > 1.0 and res["razao"] == pytest.approx(menor)


def _coluna(tmp_path, ch):
    """Pilar de 3 m engastado com chumbador; no topo 10 kN em X e 20 kN para cima (DEAD, combinação de serviço)."""
    m = M.novo_modelo()
    m.secoes["W"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    M.adicionar_barra(m, a, b, "W")
    M.definir_apoio(m, a, (True,) * 6)
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["DEAD"].tipo = "Dead"
    M.carga_nodal(m, "DEAD", b, (10e3, 0, 20e3, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("DEAD", 1.0)])
    CH.definir(m, a, ch)
    m.arquivo = str(tmp_path / "pilar.$2k")
    return Projeto(Path(m.arquivo), tmp_path / "trab", m), a


def test_analise_carga_admissivel_com_fator_1_e_automatico_todos(tmp_path):
    p, a = _coluna(tmp_path, {"produto": PBA, "d": "3/4h120", "sx": 400, "sy": 400, "fc": 30, "ha": 400})
    rod = p.rodar("C1", "1a", "interno")
    (r,) = CH.resultados(p, [rod])
    assert r["fator"] == 1.0                                       # serviço, sem o 1,6 dos estados-limites
    nome, cols, lin = CH.tabela(p, [rod])
    assert len(cols) == len(lin[0]) and "Tração ÷ Nadm (fabricante)" in cols
    assert "CARGA ADMISSÍVEL DO FABRICANTE" in CH.nota_relatorio([r]) and "Catálogo Técnico 2019" in " ".join(
        CH.linhas_log(p, [rod]))
    p.sap.chumbadores[a] = CH.normalizar({**p.sap.chumbadores[a], "produto": "todos", "auto_tipos": "químico"})
    (r,) = CH.resultados(p, [rod])
    assert r["ch"]["origem"] == "todos" and K.familia(r["ch"]["produto"])["tipo"] == "químico"
    assert "químico" in r["texto"] and any("todos os produtos" in t for t in CH.notas([r]))


def test_gravado_no_2k_e_arquivo_antigo(tmp_path):
    from nucleo.conversor_sap import ler_sap
    p, a = _coluna(tmp_path, {"produto": "todos", "auto_criterio": "hef", "auto_tipos": "químico",
                              "carga_fs": "variavel", "sx": 300, "sy": 300})
    M.escrever_s2k(p.sap, tmp_path / "v.$2k")
    lido = ler_sap(tmp_path / "v.$2k").chumbadores[a]
    assert lido == CH.normalizar(p.sap.chumbadores[a]) and lido["auto_tipos"] == "químico" and lido["auto"]
    p.sap.chumbadores[a] = CH.normalizar({"produto": PBA, "d": "5/8h120", "carga_fs": "choque"})
    M.escrever_s2k(p.sap, tmp_path / "w.$2k")
    assert ler_sap(tmp_path / "w.$2k").chumbadores[a]["d"] == "5/8h120"
    linhas = CH.linhas_s2k(p.sap, str)
    for k in ("AutoCriterio", "AutoTipos", "CargaFs"):          # arquivo de antes: padrões
        del linhas[0][k]
    ch = CH.ler_s2k(linhas, int)[a]
    assert (ch["auto_criterio"], ch["auto_tipos"], ch["carga_fs"]) == ("diametro", "todos", "estatica")
