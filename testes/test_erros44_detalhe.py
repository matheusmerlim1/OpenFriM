"""Erros 44 — detalhamento: 2ª folha do mesmo tipo (Nova folha › Prancha geral com a folha 3 aberta) tinha as mesmas
vistas ("g:iso"…) da 1ª e as edições de uma mexiam na outra; balões do usuário nas vistas ortogonais automáticas."""
import pytest

from nucleo.detalhe import estado as E, folha, folhas as FL
from testes.detalhe_modelos import portico


pytestmark = pytest.mark.usefixtures("folhas_separadas")    # folha única: test_detalhe_unica


@pytest.fixture()
def m():
    return portico()


def _vistas(d, fid):
    return {v.id: v for fo in d.folhas if fo.id == fid for v in fo.vistas}


def test_segunda_prancha_geral_tem_vistas_proprias(m):
    est = E.novo()
    est["folhas"] = [dict(f) for f in FL.PADRAO] + [{"id": "f4", "tipo": "geral"}, {"id": "f5", "tipo": "vistas"}]
    d0 = folha.gerar(m, est, {})
    v3, v4 = _vistas(d0, "f3"), _vistas(d0, "f4")
    assert set(v3) == {"g:portico", "g:iso", "g:superior", "g:lateral"}
    assert set(v4) == {"f4/g:portico", "f4/g:iso", "f4/g:superior", "f4/g:lateral"}
    assert all(c["id"].startswith("f4/g:") for v in v4.values() for c in v.cotas)
    v5 = _vistas(d0, "f5")
    assert set(v5) == {"f5/frontal", "f5/superior", "f5/lateral"} and v5["f5/superior"].pai == "f5/frontal"
    assert all(c["id"].startswith(v.id + ":") for v in v5.values() for c in v.cotas)
    # mover / escalar a vista da folha 3 não mexe na da 4 (antes: as duas iam juntas)
    est["vistas"]["g:iso"] = {"pos": [60.0, 60.0], "escala": 200}
    c0 = next(c["id"] for c in _vistas(d0, "f2")["frontal"].cotas)
    est["cotas"][c0] = {"oculta": True}
    d1 = folha.gerar(m, est, {})
    assert _vistas(d1, "f3")["g:iso"].centro == (60.0, 60.0) and _vistas(d1, "f3")["g:iso"].escala == 200
    assert _vistas(d1, "f4")["f4/g:iso"].centro == v4["f4/g:iso"].centro
    assert _vistas(d1, "f4")["f4/g:iso"].escala == v4["f4/g:iso"].escala
    assert not any(c["oculta"] for c in _vistas(d1, "f5")["f5/frontal"].cotas)
    # e o contrário: a edição da 2ª vale só para ela
    est["vistas"]["f4/g:iso"] = {"apagada": True}
    d2 = folha.gerar(m, est, {})
    assert "f4/g:iso" not in _vistas(d2, "f4") and "g:iso" in _vistas(d2, "f3")


def test_sem_a_folha_padrao_a_primeira_do_tipo_fica_sem_prefixo(m):
    """Projeto antigo com a prancha geral criada sem a f3: as edições gravadas como "g:iso" continuam valendo."""
    est = E.novo()
    est["folhas"] = [{"id": "f1", "tipo": "conjunto"}, {"id": "f4", "tipo": "geral"}, {"id": "f6", "tipo": "geral"}]
    assert FL.prefixos(est["folhas"]) == {"f1": "", "f4": "", "f6": "f6/"}
    est["vistas"]["g:iso"] = {"pos": [70.0, 80.0]}
    d = folha.gerar(m, est, {})
    assert _vistas(d, "f4")["g:iso"].centro == (70.0, 80.0) and "f6/g:iso" in _vistas(d, "f6")
    assert FL.base("f6/g:iso") == "g:iso" and FL.base("frontal") == "frontal"


def test_balao_do_usuario_aparece_nas_vistas_automaticas(m):
    """Autobalão / ferramenta Balão na folha 2 (frontal…) e na prancha geral gravava os balões no estado, mas só as
    vistas inseridas pelo usuário os desenhavam — na frontal automática ficavam invisíveis."""
    f = next(iter(m.barras))
    est = E.novo()
    est["baloes_usuario"] = [{"id": 1, "vista": "frontal", "barra": f, "pos": [10.0, 10.0]},
                             {"id": 2, "vista": "g:superior", "barra": f, "pos": [5.0, 5.0]}]
    d = folha.gerar(m, est, {})
    fr, su = _vistas(d, "f2")["frontal"], _vistas(d, "f3")["g:superior"]
    assert [b["id"] for b in fr.baloes] == ["u:1"] and [b["id"] for b in su.baloes] == ["u:2"]
    assert fr.baloes[0]["numero"] == d.lista.por_barra[f] and fr.cotas
    assert all(not v.baloes for v in _vistas(d, "f2").values() if v.id != "frontal")


@pytest.mark.parametrize("fmt", ["A4R", "A3R", "A2R", "A1R", "A3", "A2"])
def test_prancha_geral_em_pe_sem_vistas_sobrepostas(m, fmt):
    """Folha em pé: o carimbo ocupa a largura toda e a coluna à esquerda dele ficava com largura negativa (A4R) ou de
    poucos mm — vistas a 1:500/1:1000, a isométrica por cima do pórtico e da superior."""
    from nucleo.detalhe import formatos as F
    est = E.novo()
    est["formato"] = fmt
    fo = next(f for f in folha.gerar(m, est, {}).folhas if f.tipo == "geral")
    mol, car, tab = F.moldura(fmt), F.carimbo(fmt), fo.extras["tabela"]
    caixas = []
    for v in fo.vistas:
        hw, hh = v.meia
        r = F.Ret(v.centro[0] - hw, v.centro[1] - hh, 2 * hw, 2 * hh)
        assert mol.contem(r) and not r.cruza(car) and not r.cruza(tab), (fmt, v.id)
        assert v.escala <= (500 if fmt == "A4R" else 250), (fmt, v.id, v.escala)       # antes: 1:1000
        caixas.append((v.id, r))
    for i, (a, ra) in enumerate(caixas):
        for b, rb in caixas[i + 1:]:
            assert not ra.cruza(rb), (fmt, a, b)


@pytest.mark.parametrize("cod", ["en", "es"])
def test_nomes_das_vistas_traduzidos(cod, m):
    """Em inglês o PDF saía com "VISTA FRONTAL", "VISTA LATERAL ESQUERDA"… (só a isométrica tinha tradução); em
    espanhol, "ESQUERDA"/"DIREITA"."""
    from nucleo import idioma as I
    from nucleo.detalhe import primitivas as PR, projecao as P
    antes = I.atual()
    try:
        I.definir(cod)
        nomes = [I.t(s) for s in P.NOMES.values()]
        assert not any(w in s for s in nomes for w in ("ESQUERDA", "DIREITA"))
        if cod == "en":
            assert not any("VISTA" in s for s in nomes)
            d = folha.gerar(m, E.novo(), {})
            txt = [str(p[4]) for k in range(len(d.folhas)) for g, _ in PR.absolutas(PR.grupos(d, k)) for p in g.prims
                   if p[0] == "t"]
            assert not [s for s in txt if "VISTA" in s or "ESQUERDA" in s]
    finally:
        I.definir(antes)
