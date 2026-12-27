"""Plotter fora da tela reaproveitado nas figuras de um lote (rodada 12 de tempo, 23/dez).

Cada figura da memória/PowerPoint abria um pv.Plotter novo: ~0,05 s para criar e ~0,08 s no 1º Render (contexto
OpenGL), em centenas de figuras. Dentro de `lote(j)` o plotter de cada tamanho de imagem é um só; ao devolvê-lo,
ele volta ao estado de um plotter novo: sem atores, luzes, legendas e barras de cores (clear), sem a faixa das
legendas (legenda_faixa) nem a camada de cima (simbolos._camada_sobre), viewport inteiro, sem o widget dos eixos,
com a câmera do plotter novo (cópia guardada ao criar) e "ainda não desenhado" (no pyvista, render() só desenha
depois da 1ª imagem pedida: com o plotter já usado, os render() do meio do desenho desenhavam de verdade e o
widget dos eixos saía 1 desenho adiantado — rótulos X/Y/Z 1 px fora do lugar). Fora do lote: plotter novo e
fechado no fim, como antes.
Um tamanho por vez (rodada 27 de tempo): ao pedir outro tamanho, os plotters livres (devolvidos) dos outros
tamanhos são fechados — cada um segura o contexto OpenGL e as imagens do tamanho dele (~100 MB a 1600 × 1000 px).
A memória faz as figuras do Word (1600 × 1000), depois as do PowerPoint (1400 × 720) e mais 1–2 do Word: o pico
de RAM da memória do galpão médio caiu ~100 MB, por ~0,1 s de um plotter recriado.
Rodada 34: o plotter livre de outro tamanho não é fechado — muda de tamanho (window_size) e serve. Criar um plotter
custa ~0,3 s (contexto OpenGL) e fechá-lo ~0,14 s: eram 3 criações e 3 fechamentos por relatório (~1,2 s); as
imagens saem as mesmas (conferido nos usuários simulados: galpão, pórtico e andaime, todas as figuras).
Rodada 40: o plotter livre não fecha no fim do lote — fica de reserva na janela (j.RESERVA_PLOTTER) para o próximo
lote (fechar ~0,2 s no fim de cada relatório, criar ~0,3 s + 1º desenho ~0,08 s no seguinte); reservar() cria e
desenha um enquanto o diálogo do relatório está aberto; liberar() fecha (ao fechar a janela).
Rodada 41: antes de fechar um plotter ou mudar o tamanho dele, a leitura de pixels pendente (captura.imagem_depois)
é entregue."""
from __future__ import annotations

from contextlib import contextmanager

import pyvista as pv

from interface.janela import captura as CA
from interface.janela import limpar_plotter as LP


@contextmanager
def lote(j):
    """Figuras dentro do bloco reaproveitam o plotter (aninhado: o de fora vale)."""
    if getattr(j, "_plotters_lote", None) is not None:
        yield
        return
    j._plotters_lote, j._plotters_uso = {}, []
    reserva = j.__dict__.pop("_plotter_reserva", None)      # r40: o do lote anterior (ou o do diálogo)
    if reserva is not None:
        j._plotters_lote[reserva[0]] = reserva[1]
    try:
        yield
    finally:
        CA.terminar()
        pool, uso, j._plotters_lote, j._plotters_uso = j._plotters_lote, j._plotters_uso, None, []
        j._memo_lote = {}
        guardar = getattr(j, "RESERVA_PLOTTER", False)
        for tam, item in pool.items():
            if guardar and not any(item[0] is p for p in uso):      # livre (devolvido: já no estado de novo)
                j._plotter_reserva, guardar = (tam, item), False
            else:
                item[0].close()


def _criar(tamanho) -> tuple:
    """Plotter novo e o que zerar() precisa para voltar a ele: (plotter, câmera, camera_set, nº de camadas)."""
    pl = pv.Plotter(off_screen=True, window_size=tamanho)
    from vtkmodules.vtkRenderingCore import vtkCamera   # não 'import vtk'
    cam = vtkCamera()
    cam.DeepCopy(pl.renderer.GetActiveCamera())
    return pl, cam, pl.renderer.camera_set, pl.ren_win.GetNumberOfLayers()


def reservar(j, tamanho=(1600, 1000)) -> None:
    """Plotter de reserva pronto antes do relatório (r40, chamado com o diálogo aberto): criado e já desenhado uma
    vez (contexto OpenGL) e de volta ao estado de novo (zerar, como o de um lote depois da 1ª figura). Só em
    janela com RESERVA_PLOTTER, fora de um lote e sem reserva."""
    if (not getattr(j, "RESERVA_PLOTTER", False) or getattr(j, "_plotters_lote", None) is not None
            or getattr(j, "_plotter_reserva", None) is not None):
        return
    tam = tuple(int(x) for x in tamanho)
    item = _criar(tam)
    try:
        item[0].ren_win.Render()
        zerar(*item)
    except Exception:  # noqa: BLE001 — sem reserva: o lote cria, como antes
        item[0].close()
        return
    j._plotter_reserva = (tam, item)


def liberar(j) -> None:
    """Fecha o plotter de reserva (janela fechando)."""
    reserva = j.__dict__.pop("_plotter_reserva", None) if hasattr(j, "__dict__") else None
    if reserva is not None:
        CA.terminar()
        reserva[1][0].close()


def novo(j, tamanho) -> pv.Plotter:
    """Plotter fora da tela com window_size=tamanho: o do lote (estado de novo) ou um novo."""
    pool = getattr(j, "_plotters_lote", None)
    tam = tuple(int(x) for x in tamanho)
    if pool is None:
        return pv.Plotter(off_screen=True, window_size=tamanho)
    uso = j.__dict__.setdefault("_plotters_uso", [])
    if tam not in pool:
        CA.terminar()                             # r41: a leitura pendente sai antes de fechar/redimensionar
        livre = None
        for t, v in list(pool.items()):           # um tamanho por vez: os livres dos outros tamanhos saem
            if not any(v[0] is p for p in uso):
                del pool[t]
                if livre is None:
                    livre = v                     # r34: o 1º livre muda de tamanho (criar ~0,3 s, fechar ~0,14 s)
                else:
                    v[0].close()
        if livre is not None:
            livre[0].window_size = tam
            pool[tam] = livre
            uso.append(livre[0])
            return livre[0]
        pool[tam] = _criar(tamanho)
    uso.append(pool[tam][0])
    return pool[tam][0]


def devolver(j, pl) -> None:
    """Fim da figura: fecha o plotter avulso; o do lote volta ao estado de novo."""
    if pl is None:
        return
    pool = getattr(j, "_plotters_lote", None) or {}
    item = next((v for v in pool.values() if v[0] is pl), None)
    if item is None:
        CA.terminar()
        pl.close()
        return
    uso = getattr(j, "_plotters_uso", None) or []
    k = next((i for i, p in enumerate(uso) if p is pl), None)
    if k is not None:
        del uso[k]
    try:
        zerar(*item)
    except Exception:  # noqa: BLE001 — não voltou ao estado de novo: tira do lote e fecha
        CA.terminar()
        for k, v in list(pool.items()):
            if v[0] is pl:
                del pool[k]
        pl.close()


def recomecar_camera(j, pl) -> bool:
    """Mesmo desenho em outro ângulo (r26, imagens do PowerPoint em 4 ângulos): só a câmera volta à do plotter
    novo e o plotter fica "ainda não desenhado", como depois de zerar + desenhar. False = plotter fora do lote."""
    item = next((v for v in (getattr(j, "_plotters_lote", None) or {}).values() if v[0] is pl), None)
    if item is None:
        return False
    _, cam, camera_set, _ = item
    pl.renderer.GetActiveCamera().DeepCopy(cam)
    pl.renderer.camera_set = camera_set
    pl._first_time = True
    pl._rendered = False
    return True


def zerar(pl, cam, camera_set: bool, camadas: int) -> None:
    """O plotter volta ao estado de um pv.Plotter(off_screen=True) recém-criado (do que as figuras mudam)."""
    LP.limpar(pl)                         # r50: o pl.clear() sem tirar os atores um a um
    win, ren = pl.ren_win, pl.renderer
    if ren.axes_widget is not None:
        ren._remove_axes_widget()
    for nome in ("_faixa_legendas", "_ofm_sobre"):
        extra = getattr(pl, nome, None)
        if extra is not None:
            extra.RemoveAllViewProps()
            win.RemoveRenderer(extra)
            delattr(pl, nome)
    win.SetNumberOfLayers(camadas)
    ren.SetViewport(0.0, 0.0, 1.0, 1.0)
    ren.GetActiveCamera().DeepCopy(cam)
    ren.camera_set = camera_set
    pl._first_time = True                 # pyvista: render() não desenha até a 1ª imagem pedida (como no novo)
    pl._rendered = False
    if hasattr(pl, "_ofm_cota_ator"):
        delattr(pl, "_ofm_cota_ator")


def memo(j, nome: str, obj, fazer):
    """Dentro do lote, o valor de fazer() para o mesmo objeto (o modelo não muda entre as figuras: a memória
    desenha com o editor parado) é feito uma vez só; fora do lote, fazer() sempre. Guarda o próprio objeto (não
    o id, que pode ser reaproveitado)."""
    if getattr(j, "_plotters_lote", None) is None:
        return fazer()
    guardado = j.__dict__.setdefault("_memo_lote", {}).get(nome)
    if guardado is not None and guardado[0] is obj:
        return guardado[1]
    v = fazer()
    j._memo_lote[nome] = (obj, v)
    return v


ATORES_CHAVES = 16            # chaves guardadas por nome em atores() (r37); a mais antiga sai


def atores(j, pl, nome: str, chave: tuple, fazer) -> None:
    """Atores que fazer() põe em pl, feitos uma vez por lote para a mesma chave (r36: marcas e rótulos das
    abraçadeiras refeitos em cada uma das 160 figuras do relatório do andaime, ~2,5 s). Na 2ª figura com a mesma
    chave, os MESMOS atores (mesmo nome, na mesma ordem) voltam ao plotter — a cena é a do desenho de antes. Na
    vista da tela ou fora do lote: fazer() sempre. chave = tudo o que muda o desenho (o modelo não muda no lote)."""
    if getattr(j, "_plotters_lote", None) is None or pl is getattr(j, "vista", None):
        fazer()
        return
    memo = j.__dict__.setdefault("_memo_lote", {})
    sap = getattr(getattr(j, "proj", None), "sap", None)     # entrada do memo presa ao modelo, como as demais
    g = memo.get("atores:" + nome)
    if g is None or g[0] is not sap:
        g = memo["atores:" + nome] = (sap, [])
    feitos = g[1]                                           # r37: várias chaves (as vistas do PowerPoint se alternam)
    for ch, lst in feitos:
        if ch == chave:
            for k, a in lst:
                pl.add_actor(a, reset_camera=False, name=k, pickable=bool(a.GetPickable()), render=False)
            return
    antes = dict(pl.renderer.actors)
    fazer()
    feitos.append((chave, [(k, a) for k, a in pl.renderer.actors.items() if antes.get(k) is not a]))
    del feitos[:-ATORES_CHAVES]
