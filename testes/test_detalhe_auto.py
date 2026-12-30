"""Vista de detalhe já detalhada (nucleo/detalhe/detalhe_auto): no nó da treliça e na base do pilar de um galpão
sintético saem cotas, ângulo, símbolos de solda (filete 3 mm; todo o contorno entre tubos) e rótulos com o nº do item,
sem se cobrirem; editar/ocultar pelo estado das cotas; detalhes sem lugar vão para a folha "Detalhes"."""
import re
import itertools

from nucleo.detalhe import ocupacao as OC, primitivas as PR
from testes.detalhe_completo import detalhar
from testes.detalhe_modelos_tipicos import galpao


def _detalhes(d):
    return [(k, v) for k, fo in enumerate(d.folhas) for v in fo.vistas if getattr(v, "circulo", None)]


def test_cotas_soldas_rotulos_nos_detalhes():
    d, _e = detalhar(galpao())
    ds = _detalhes(d)
    assert len(ds) == 2
    for _k, v in ds:
        tipos = [c["tipo"] for c in v.cotas]
        assert "drot" in tipos and "dsolda" in tipos and ({"h", "v", "del", "dang"} & set(tipos)), (v.titulo, tipos)
        rot = [c for c in v.cotas if c["tipo"] == "drot"]
        assert all(c["texto"].startswith(("Item ", "Itens ")) for c in rot)   # "Itens 8, 10:" (peças de topo)
        nums = {int(n) for c in rot for n in re.findall(r"\d+", c["texto"].split(":")[0])}
        assert nums <= {it.numero for it in d.lista.itens}
        sol = [c for c in v.cotas if c["tipo"] == "dsolda"]
        assert all(c["texto"] == "3" for c in sol)


def test_tubo_tubo_todo_contorno_e_angulo():
    d, _e = detalhar(galpao())
    cs = [c for _k, v in _detalhes(d) for c in v.cotas]
    assert any(c["tipo"] == "dsolda" for c in cs)
    assert any(c["tipo"] == "dang" for c in cs)
    for c in cs:
        if c["tipo"] == "dang":
            assert 0 < float(c["texto"].rstrip("°").replace(",", ".")) <= 90


def test_anotacoes_sem_se_cobrir():
    d, _e = detalhar(galpao())
    for _k, v in _detalhes(d):
        cx = []
        for c in v.cotas:
            if c["tipo"] in ("drot", "dsolda"):
                ts = [p for p in PR.prims_cota(c, *v.meia, v.escala, v.cx, v.cy) if p[0] == "t"]
                cx += [OC.caixa(ts)] if ts else []
        for a, b in itertools.combinations(cx, 2):
            assert not a.cruza(b, -0.3)


def test_editar_e_ocultar_pelo_estado():
    m = galpao()
    d, est = detalhar(m)
    _k, v = _detalhes(d)[0]
    c = next(c for c in v.cotas if c["tipo"] == "drot")
    est["cotas"][c["id"]] = {"texto": "MEU TEXTO"}
    s = next(c for c in v.cotas if c["tipo"] == "dsolda")
    est["cotas"][s["id"]] = {"oculta": True}
    from nucleo.detalhe import folha as FO
    d = FO.gerar(m, est, pref={})
    v2 = next(v2 for _k, v2 in _detalhes(d) if v2.id == v.id)
    assert next(x for x in v2.cotas if x["id"] == c["id"])["texto"] == "MEU TEXTO"
    assert next(x for x in v2.cotas if x["id"] == s["id"])["oculta"]


def test_sem_lugar_vai_para_a_folha_de_detalhes():
    d, _e = detalhar(galpao())
    tipos = [fo.tipo for fo in d.folhas]
    for k, v in _detalhes(d):
        if d.folhas[k].tipo == "detalhes":
            assert v.escala <= 25          # a região cresce até os nós inteiros (ampliado.regiao)
    assert tipos.count("detalhes") <= 1
    assert [fo.numero for fo in d.folhas] == list(range(1, len(d.folhas) + 1))
    assert all(fo.campos["folha"].endswith(str(len(d.folhas))) for fo in d.folhas)
