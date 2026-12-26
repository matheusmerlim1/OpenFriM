"""Figuras da vista 3D para o relatório: a imagem de uma vista (imagem_analise), as da memória de cálculo
(imagens_memoria) e as do PowerPoint (imagens_pptx). Saiu de janela/relatorio.py na rodada 12 de tempo (23/dez), com o
plotter fora da tela reaproveitado entre as figuras de um lote (interface.janela.plotter_lote)."""
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from interface.janela import plotter_lote as PL


TAM_ROTULO_FIG = 30           # px no PNG de 1600 px que vai a 15,5 cm no Word ≈ 9 pt


class FigurasAdiadas(Mapping):
    """{chave: arquivo} das figuras da memória em que parte só é desenhada quando lida (rodada 26 de tempo: as 140
    figuras "vista:combinação" de 70 combinações eram todas desenhadas e a memória usava poucas). Ler a chave
    desenha (uma vez); `in`, len e a ordem das chaves são as de antes."""

    def __init__(self, prontas: dict):
        self._prontas, self._adiadas, self._ordem = prontas, {}, list(prontas)

    def adiar(self, chave: str, fazer) -> None:
        self._adiadas[chave] = fazer
        self._ordem.append(chave)

    def __getitem__(self, chave):
        fazer = self._adiadas.pop(chave, None)
        if fazer is not None:
            fazer()                                      # grava em _prontas (img)
        return self._prontas[chave]

    def __contains__(self, chave) -> bool:
        return chave in self._prontas or chave in self._adiadas

    def __iter__(self):
        return iter(list(self._ordem))

    def __len__(self) -> int:
        return len(self._ordem)


class ImagensFiguraMixin:
    """Figuras da vista 3D para o relatório e a memória de cálculo. (parte de Janela, pela RelatorioMixin)."""
    def imagem_analise(self, arq, combo: str, vista: str, tamanho=(1600, 1000), camera: str | None = None,
                       marcar: dict | None = None, limpa: bool = False, escala_def: float | None = None,
                       razao_limite: float | None = None, setas_memoria: bool = False, nos_apoio: bool = False,
                       caixa: tuple | None = None, chumbadores: bool = False, metade: dict | None = None,
                       aparar: bool = False, angulos: list | None = None) -> str:
        """PNG da vista 3D (tema claro) mostrando `vista` da combinação `combo`, sem mexer na tela. camera = "iso" |
        "xy" | "xz" | "yz" | "isometrica" | "perspectiva" (None = a da tela); marcar = {"rotulos"|"apoios"|"perfis"|
        "valores": bool} só nesta imagem; escala_def = escala da deformada só nesta imagem (0 = geometria indeformada,
        colorida pelo deslocamento; None = a da tela); razao_limite = na vista da razão, rótulo "barra: razão" só nas
        barras acima dele (as 5 maiores se nenhuma; self._rotulos_razao); setas_memoria = forças concentradas em
        destaque (vermelho, grossas, "Q = … kN", marca no nó); nos_apoio = número dos nós com apoio (figura das
        reações, 20/dez); caixa = enquadrar só essa região (vista ampliada); chumbadores = rótulo do
        chumbador nos apoios (só numa figura da memória, 21/dez: nas demais poluía o desenho); metade = numerar
        só os números pares ou ímpares (nucleo/figura_metades); aparar = sem o branco em volta (pptx_analises.aparar,
        na imagem da tela: o PNG gravado uma vez); angulos = [(arq, camera)]: a mesma figura em vários ângulos,
        desenhada uma vez só (r26; arq/camera ignorados). limpa = sem cabeçalho, sem legenda e sem
        nome da vista: o texto do cabeçalho
        e os dados da legenda ficam em self.ultima_imagem (o PowerPoint os põe como texto e formas editáveis)."""
        antes = (self.cb_combo.currentText(), self.cb_vista.currentText())
        rod_tela = self.rodada()
        cks = {k: getattr(self, f"ck_{k}") for k in (marcar or {})}
        ck_antes = {k: ck.isChecked() for k, ck in cks.items()}
        for cb, t in ((self.cb_combo, combo), (self.cb_vista, vista)):
            cb.blockSignals(True)
            cb.setCurrentText(t)
        for k, ck in cks.items():
            ck.blockSignals(True)
            ck.setChecked(bool(marcar[k]))
        from interface.janela.escolha_resultado import passo_inicial
        rod = self.rodada()                               # outra rodada: o passo dela, não o da barra da tela (r37)
        self._passo_fig = None if rod is rod_tela or rod is None else passo_inicial(rod)
        self._tema_render = "claro"
        cam_antes = self._camera
        self._limpa_fig = limpa
        self._titulo_fig = "" if limpa else None
        self._legenda_dados = None
        self._cab_fig = ""
        self._fator_fig = escala_def
        self._razao_limite_fig = razao_limite
        self._setas_fig = setas_memoria
        self._chumb_fig = chumbadores
        self._metade_fig = metade
        self._tam_rotulo_fig = TAM_ROTULO_FIG if razao_limite is not None else None
        from interface.janela import cache_figuras as CF      # a mesma figura já desenhada: copia (20/dez)
        itens = list(angulos) if angulos else [(arq, camera)]
        prm = {"tamanho": tuple(tamanho), "marcar": marcar, "limpa": limpa, "escala_def": escala_def,
               "razao_limite": razao_limite, "setas": setas_memoria, "nos_apoio": nos_apoio, "caixa": caixa,
               "chumbadores": chumbadores, "metade": metade, **({"aparar": True} if aparar else {})}
        chs = CF.chaves(self, combo, vista, prm, [cam for _, cam in itens])   # r35: comum 1× por figura
        ultimas, off = [None] * len(itens), None
        try:
            for k, (a, _) in enumerate(itens):
                if CF.usar(self, chs[k], a):
                    ultimas[k] = (self.ultima_imagem, self._faixa_fig)
            desenhado = False
            for k, (a, cam) in enumerate(itens):
                if ultimas[k] is not None:
                    continue
                if off is None:
                    off = PL.novo(self, tamanho)          # do lote: reaproveitado
                elif not PL.recomecar_camera(self, off):  # já desenhado: só a câmera volta à de um plotter novo
                    PL.devolver(self, off)
                    off, desenhado = PL.novo(self, tamanho), False
                self._camera = cam_antes
                if not desenhado:
                    off.set_background("white")
                    self._camera_depois = True            # r42: a câmera da tela não vai ao plotter (vem a do ângulo)
                    try:
                        self.desenhar(pl=off)
                    finally:
                        self._camera_depois = False
                    if nos_apoio:
                        self._numeros_apoio(off)
                    desenhado = True
                if cam:
                    self.camera(cam, off)
                else:
                    self._mesma_camera(off)
                if caixa is not None:
                    off.reset_camera(bounds=caixa)
                from interface.janela import legenda_faixa as LF
                self._faixa_fig = LF.separar(off)         # legendas numa faixa, fora do modelo
                if self._faixa_fig is not None:           # a faixa mexeu no plotter: o ângulo seguinte desenha de novo
                    desenhado = None
                from interface.janela import captura as CA   # r35: RGBA (mais rápido); recorte e PNG no 2º plano
                from nucleo import png_fundo as PF        # r26: comprimida 1× (arquivo + cache), 2º plano no lote
                gr = (a, CF.destino(self, chs[k]), CF.ao_gravar(self, chs[k]), CA.aparada if aparar else CA.continua)
                CA.imagem_depois(off, lambda img, g=gr: PF.gravar(img, g[0], g[1], g[2], preparar=g[3], copiar=False))
                self.ultima_imagem = {"arquivo": str(a), "cab": self._cab_fig, "legenda": self._legenda_dados}
                CF.guardar(self, chs[k], a)
                ultimas[k] = (self.ultima_imagem, self._faixa_fig)
                if desenhado is None:
                    PL.devolver(self, off)
                    off, desenhado = None, False
            self.ultima_imagem, self._faixa_fig = ultimas[-1]
        finally:
            self._camera = cam_antes
            self._passo_fig = None
            self._tema_render = None
            self._limpa_fig = False
            self._titulo_fig = None
            self._fator_fig = self._razao_limite_fig = self._tam_rotulo_fig = None
            self._setas_fig = False
            self._chumb_fig = self._metade_fig = None
            PL.devolver(self, off)
            for cb, t in zip((self.cb_combo, self.cb_vista), antes):
                cb.setCurrentText(t)
                cb.blockSignals(False)
            for k, ck in cks.items():
                ck.setChecked(ck_antes[k])
                ck.blockSignals(False)
        return str(itens[-1][0])

    def _numeros_apoio(self, pl):
        """Número de cada nó com apoio (algum grau restrito), em destaque, para a tabela de reações."""
        m = self.proj.sap
        nos = sorted(j for j, r in m.restricoes.items() if any(r) and j in m.juntas)
        if nos:
            self._rotulos(pl, [m.juntas[j] for j in nos], [f"Nó {j}" for j in nos], cor="#b71c1c",
                          tam=TAM_ROTULO_FIG, fora=True)

    def imagens_pptx(self, pasta, combos: list[str], vistas: list[str]) -> list[dict]:
        """Imagens do PowerPoint (_imagens_pptx), com o plotter reaproveitado entre elas (plotter_lote)."""
        from nucleo import png_fundo as PF                # PNG em 2º plano; no fim, todos gravados (r26)
        from interface.janela import captura as CA       # r41: pixels entregues na captura seguinte
        with PL.lote(self), PF.lote(), CA.leituras():
            return self._imagens_pptx(pasta, combos, vistas)

    def _imagens_pptx(self, pasta, combos: list[str], vistas: list[str]) -> list[dict]:
        """Imagens do PowerPoint: cada resultado de cada combinação de 4 ângulos (superior, frontal, perspectiva,
        isométrica), sem cabeçalho nem legenda na imagem — o texto e a escala de cores vão como peças editáveis."""
        from nucleo import legenda_processo as LP
        from nucleo.pptx_analises import ANGULOS, TAMANHO_IMAGEM
        pasta = Path(pasta)
        pasta.mkdir(parents=True, exist_ok=True)
        out = []
        for c in combos:
            for v in vistas:
                vis = [(nome, str(pasta / f"{self.proj._seguro(c)} - {self.proj._seguro(v)} - {nome}.png"))
                       for _, nome in ANGULOS]
                self.imagem_analise(None, c, v, TAMANHO_IMAGEM, limpa=True, escala_def=0.0, aparar=True,   # indeformada
                                    angulos=[(a, cam) for (cam, _), (_, a) in zip(ANGULOS, vis)])   # 1 desenho (r26)
                info = self.ultima_imagem
                out.append({"titulo": f"{c} — {v}", "cab": info.get("cab", ""), "vistas": vis,
                            "legenda": info.get("legenda")})
                LP.antecipar_analise(out[-1])               # r39: a escala em PNG, noutro processo, já
        return out

    def imagens_memoria(self, pasta, combos: list[str], vistas: list[str], **kw) -> dict:
        """Figuras da memória (_imagens_memoria), com o plotter reaproveitado entre elas (plotter_lote)."""
        from nucleo import png_fundo as PF                # PNG em 2º plano; no fim, todos gravados (r26)
        from interface.janela import captura as CA       # r41: pixels entregues na captura seguinte
        with PL.lote(self), PF.lote(), CA.leituras():
            return self._imagens_memoria(pasta, combos, vistas, **kw)

    def _imagens_memoria(self, pasta, combos: list[str], vistas: list[str], deformada: bool = False,
                         razao_limite: float = 0.80, servico: list[str] | None = None) -> dict:
        """Figuras da memória de cálculo (nucleo/memoria_mc): modelo em 3 vistas, apoios, numeração, cargas de cada
        padrão, razão pela norma e cada vista escolhida em cada combinação. {chave: arquivo}. Resultados na geometria
        indeformada, só com as cores (20/dez); deformada=True usa a escala da tela. Razão: rótulo "barra: razão"
        acima de razao_limite; servico = combinações de serviço (figura "servico:<combo>")."""
        pasta = Path(pasta)
        pasta.mkdir(parents=True, exist_ok=True)
        fig = {}
        base = combos[0] if combos else self.cb_combo.currentText()

        def img(chave, combo, vista, **kw):
            arq = pasta / f"{self.proj._seguro(chave.replace(':', ' - '))}.png"
            fig[chave] = self.imagem_analise(arq, combo, vista, **kw)
            return fig[chave]

        img("iso", base, "Modelo (seções)", camera="iso")
        img("planta", base, "Modelo (seções)", camera="xy")
        img("elevacao", base, "Modelo (seções)", camera="xz")
        img("secoes", base, "Modelo (seções)", camera="iso", marcar={"perfis": True})
        img("apoios", base, "Modelo (seções)", camera="iso", marcar={"apoios": True})
        img("numeracao", base, "Modelo (seções)", camera="iso", marcar={"rotulos": True})
        from nucleo.figura_metades import metades
        for k, mt in enumerate(metades(self.proj.sap), 1):    # identificação: pares numa figura, ímpares na outra
            img(f"numeracao_{k}", base, "Modelo (seções)", camera=mt["camera"], marcar={"rotulos": True}, metade=mt)
        img("reacoes", base, "Modelo (seções)", camera="iso", marcar={"apoios": True}, nos_apoio=True)
        from nucleo.icamento_geo import gancho_do_esboco
        if gancho_do_esboco(self.proj.sap) is not None:   # esboço "Içamento": lingas, ângulos e CG (18/dez)
            self._ic_fig = True
            try:
                img("icamento", base, "Modelo (seções)", camera="iso")
            finally:
                self._ic_fig = False
        nomes = {self.cb_combo.itemText(k) for k in range(self.cb_combo.count())}
        for p, pad in self.proj.sap.padroes.items():
            if p in nomes and (pad.nos or pad.barras or pad.pontos or pad.peso_proprio):
                img(f"cargas:{p}", p, "Cargas", camera="iso", marcar={"valores": True}, setas_memoria=True,
                    aparar=True)                                   # recorte rente ao modelo
        if getattr(self, "aisc", None):
            img("razao", base, "Razão (norma)", camera="iso", razao_limite=razao_limite)
            from nucleo.memoria_calculo.razao_rotulos import regiao_ampliada, rotuladas
            cx = regiao_ampliada(self.proj.sap, [f for f, _ in rotuladas(self.aisc, razao_limite)])
            if cx is not None:                            # rótulos juntos numa região: vista ampliada (20/dez)
                img("razao_zoom", base, "Razão (norma)", camera="iso", razao_limite=razao_limite, caixa=cx)
        for c in servico or []:
            if c in nomes:
                img(f"servico:{c}", c, "Deformada", camera="iso", escala_def=0.0)
        out = FigurasAdiadas(fig)                        # r26: cada vista × combinação só quando a memória a usa
        for c in combos:                                 # (pior combinação, flechas; o Apêndice leva as 4 vistas)
            for v in vistas:
                out.adiar(f"{v}:{c}", lambda k=f"{v}:{c}", c=c, v=v: img(k, c, v, camera="iso",
                                                                          escala_def=None if deformada else 0.0))
        return out
