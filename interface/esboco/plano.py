"""Desfazer/refazer, escolher o plano, entrar/sair do esboço e esboço 3D."""
from __future__ import annotations
import numpy as np
import pyvista as pv
from PySide6.QtCore import Qt
from nucleo import arvore_modelo as A
from nucleo import esboco as S
from nucleo import esboco_cliques as C
from nucleo.copia_rapida import copia
from interface.esboco.util import _txt_ponto


class PlanoMixin:
    """Desfazer/refazer, escolher o plano, entrar/sair do esboço e esboço 3D. (parte de ControleEsboco)."""

    # ---- desfazer / refazer -------------------------------------------------------------------------------------
    def marco(self):
        """Guarda o estado do modelo antes de uma operação (Ctrl+Z volta para ele). nucleo.copia_rapida = o mesmo
        do copy.deepcopy, ~2× mais rápido (18/dez)."""
        self.historico.append(copia(vars(self.m)))
        del self.historico[:-40]
        self.refazer.clear()
        getattr(self.j, "_atualizar_desfazer", lambda: None)()     # botões ↶ ↷ da barra

    def _trocar_estado(self, de: list, para: list, nome: str):
        if not de or not self.j.proj:
            return False
        para.append(dict(vars(self.m)))     # os objetos atuais vão inteiros para a outra pilha (o modelo passa a usar
        vars(self.m).update(de.pop())       # os da pilha): sem copiar o modelo (~0,2 s no grande, rodada 9 de tempo)
        getattr(self.j, "_atualizar_desfazer", lambda: None)()
        self.sel, self.ini, self.arrasto, self.cursor = [], None, None, None
        self.sel_ext, self.pts, self._cota_pend = [], [], []
        self.cota_sel = None
        if self.ativo:
            self._recarregar_planos(self.plano.nome if self.plano else None)
            self._lista()
        if self.membro:
            self._membro_sel([])
        self.j.editor.recarregar()
        self.j._modelo_mudou(desenhar=False)
        self.j.desenhar()
        self.j.log(f"{nome} ({len(self.historico)} para desfazer, {len(self.refazer)} para refazer)")
        return True

    def desfazer(self):
        return self._trocar_estado(self.historico, self.refazer, "Desfeito")

    def refazer_(self):
        return self._trocar_estado(self.refazer, self.historico, "Refeito")

    # ---- acesso ao modelo --------------------------------------------------------------------------------------
    @property
    def m(self):
        return self.j.proj.sap

    @property
    def linhas(self) -> list[dict]:
        return S.esboco_do_modelo(self.m)["linhas"]

    def _planos(self) -> list[S.Plano]:
        return S.planos_do_modelo(self.m)

    def _recarregar_planos(self, nome: str | None = None):
        cb = self.pe.cb_plano
        cb.blockSignals(True)
        cb.clear()
        ps = self._planos()
        for p in ps:
            cb.addItem(p.nome)
        cb.addItem(S.ESBOCO_3D)
        cb.setItemData(len(ps), "Esboço 3D: desenha no espaço; Tab troca o plano seguido (XY → XZ → YZ → livre)",
                       Qt.ToolTipRole)
        if nome == S.ESBOCO_3D:
            cb.setCurrentIndex(len(ps))
            cb.blockSignals(False)
            self._ativar_3d(True)
            return
        k = next((i for i, p in enumerate(ps) if p.nome == nome), 0)
        cb.setCurrentIndex(k)
        cb.blockSignals(False)
        self.modo3d = False
        self.plano = ps[k]

    # ---- escolher o plano (SOLIDWORKS: Esboço → "selecione um plano") ---------------------------------------------
    def iniciar(self, ferramenta: str = "linha"):
        """Botão Esboço / ferramenta fora do esboço: pede o plano (clique num plano da vista ou da árvore). Se um
        plano já está destacado na árvore, entra direto nele."""
        j = self.j
        if self.ativo:
            self.usar(ferramenta)
            return True
        if not j.proj:
            j.novo()
        dest = getattr(j, "destaque", None)
        if isinstance(dest, tuple) and len(dest) >= 2 and dest[0] == "esboco":
            return self.editar_esboco(dest[1], ferramenta)
        if isinstance(dest, tuple) and len(dest) >= 2 and dest[0] == "plano":
            self.entrar(plano=dest[1], ferramenta=ferramenta)
            return True
        if self.membro:
            self.fechar_membro()
        if j.pm_ativo:
            j.fechar_pm(redesenhar=False)
        j.voltar_ao_modelo()
        j._camera, j._sem_camera = "iso", True              # enquadra: os 3 planos inteiros na tela, com o nome
        self.escolhendo, self.plano_sob = ferramenta, None
        self.pep.carregar([p.nome for p in self._planos()] + [S.ESBOCO_3D])
        self.pep.carregar_esbocos(self.nomes_esbocos())
        if j.pilha.indexOf(self.pep) < 0:
            j.pilha.addWidget(self.pep)
        j.pilha.setCurrentWidget(self.pep)
        if getattr(j, "cm", None) is not None:
            j.cm.mostrar("1 Esboço")
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        j.canto.mostrar("plano")
        j.log("Selecione um plano para criar o esboço — clique num plano da vista ou da lista (Esc cancela).")
        j.desenhar()
        return False

    def escolher_plano(self, nome: str | None):
        if not self.escolhendo or not nome:
            return False
        f, nome = self.escolhendo, self._plano_de_face(nome)          # face de chapa → plano nela
        self.escolhendo, self.plano_sob = None, None
        self.j.canto.mostrar(None)
        self.entrar(plano=nome, ferramenta=f)
        return True

    def cancelar_escolha(self):
        if not self.escolhendo:
            return False
        self.escolhendo, self.plano_sob = None, None
        self.j.canto.mostrar(None)
        self.j.pilha.setCurrentIndex(0)
        self.j.log("Esboço cancelado.")
        self.j.desenhar()
        return True

    def passar_plano(self, nome: str | None):
        """Cursor sobre um plano (vista ou árvore): o plano fica realçado, como no SOLIDWORKS."""
        if not (self.escolhendo or self.criando_plano) or nome == self.plano_sob:
            return
        self.plano_sob = nome
        if self.escolhendo:
            self.pep.realcar(nome)                               # a lista marca o mesmo plano
        self.j.desenhar()

    def plano_na_tela(self, x, y) -> str | None:
        return self._face_ou_plano(*self._raio(x, y))                # face de chapa ou plano

    def _desenhar_planos(self, pl):
        """Planos como no SOLIDWORKS: o sob o cursor em azul forte, com 8 alças (cantos e meios das bordas) e o nome
        junto da borda; os outros só em contorno claro, sem alças, para não confundir."""
        fs = max(8, self.j._fonte() - 3)
        self._desenhar_face_sob(pl)
        for p in self._planos():
            C4 = A.retangulo_plano(self.m, p)
            sob = p.nome == self.plano_sob
            fraco = self.plano_sob is not None and not sob
            cor = "#1e90ff" if sob else ("#c5d9ec" if fraco else "#90caf9")
            segs = np.array([(C4[i], C4[(i + 1) % 4]) for i in range(4)]).reshape(-1, 3)
            pl.add_mesh(pv.line_segments_from_points(segs), color=cor, line_width=3 if sob else 1.2, pickable=False)
            if sob:
                pl.add_mesh(pv.PolyData(C4, faces=[4, 0, 1, 2, 3]), color="#90caf9", opacity=0.18, lighting=False,
                            pickable=False)
                alcas = np.vstack([C4, (C4 + np.roll(C4, -1, axis=0)) / 2])          # cantos + meios das bordas
                pl.add_mesh(pv.PolyData(alcas), color="#1e90ff", point_size=10, render_points_as_spheres=True,
                            pickable=False)
            elif not fraco:
                pl.add_mesh(pv.PolyData(C4), color=cor, point_size=6, pickable=False)
            if not fraco:
                pl.add_point_labels(np.array([C4[3] + (C4[2] - C4[3]) * 0.06 + (C4[0] - C4[3]) * 0.06]), [p.nome], font_size=fs + (2 if sob else 0),
                                    text_color=self._pal()["plano_texto" if sob else "plano_texto_fraco"], shape_opacity=0.0, show_points=False,
                                    always_visible=True, pickable=False, bold=sob)
        if self.plano_sob:                                   # nome sempre legível, mesmo com zoom que esconde a borda
            pl.add_text(f"{self.plano_sob} — clique para esboçar neste plano", position=(6, 28), font_size=fs + 1,
                        color=self._pal()["plano_texto"], name="plano_sob")
        o = np.zeros(3)
        pl.add_mesh(pv.PolyData(np.array([o])), color="#d32f2f", point_size=9, render_points_as_spheres=True,
                    pickable=False)

    # ---- entrar / sair -------------------------------------------------------------------------------------------
    def entrar(self, plano: str | None = None, ferramenta: str = "linha", esboco: str | None = None):
        """Esboço NOVO no plano dado (nome; padrão: o último usado ou XY) ou, com esboco, editar esse esboço."""
        j = self.j
        if not j.proj:
            j.novo()
        self.escolhendo, self.plano_sob = None, None
        if self.membro:
            self.fechar_membro()
        if j.pm_ativo:
            j.fechar_pm(redesenhar=False)
        if j.desenhando:
            j.alternar_desenho(False)
        n = S.linhas_das_barras(self.m)                       # barras do modelo viram linhas selecionáveis
        if n:
            j.log(f"Esboço: {n} barra(s) do modelo entraram como linhas (com o perfil de cada uma).")
        if plano is None and self.plano is None:            # 1ª vez: abre no plano com mais linhas do modelo
            sug = S.plano_sugerido(self.m)
            plano = sug.nome if sug is not None else None
        self._copia = copia(S.esboco_do_modelo(self.m))
        self._copia_modelo = copia({k: v for k, v in vars(self.m).items() if k != "esboco"})
        self._barras_mudaram = False
        self.ativo = True
        self._recarregar_planos(plano or (self.plano.nome if self.plano else None))
        self._definir_esboco(esboco)
        self.sel, self.ini = [], None
        j.pilha.setCurrentWidget(self.area_pe)
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        self._docs_direita = j.esconder_direita(True)            # SOLIDWORKS: o esboço ocupa a tela
        j.modo_tela_cheia_esboco(True)
        j.canto.mostrar("esboco")
        if getattr(j, "cm", None) is not None:
            j.cm.mostrar("1 Esboço")                          # o CommandManager acompanha o comando
        self.usar(ferramenta, redesenhar=False)
        self._lista()
        self.normal_a()

    def sair(self, manter: bool = True):
        if not self.ativo:
            return
        self._furo_esboco = self.esboco_nome                  # Furo (Hole Wizard): o esboço dos pontos
        self.medida_sel(limpar=True)
        self.limpar_corte()
        if not manter and self._copia is not None:
            mudou = len(self._copia["linhas"]) != len(self.linhas) or len(self._copia["planos"]) != \
                len(S.esboco_do_modelo(self.m)["planos"])
            self.m.esboco = self._copia
            if self._barras_mudaram:                          # ✗ também desfaz as barras apagadas no esboço
                vars(self.m).update(self._copia_modelo)
                self.j.editor.recarregar()
                self.j._modelo_mudou()
            if mudou or self._barras_mudaram:
                self.j.log("Esboço: alterações descartadas.")
        else:
            self._fechar_esboco()
        if manter and self._copia is not None and (len(self._copia["linhas"]) != len(self.linhas)):
            self.j.modificado = True
            self.j._titulo()
        self.ativo, self.ini, self.sel, self.cursor = False, None, [], None
        self.fim_furo(manter)
        self.esconder_barra_contexto()
        self.sel_ext, self.pts, self.tang, self._cota_pend = [], [], None, []
        self.cota_sel = None
        self._copia = None
        self.j.pilha.setCurrentIndex(0)
        self.j.canto.mostrar(None)
        self.j.barra_estado(None)
        self.j.esconder_direita(False, self._docs_direita)
        self.j.modo_tela_cheia_esboco(False)
        self.j._camera, self.j._sem_camera = "iso", True       # volta para a vista 3D enquadrada
        n = len(self.linhas)
        sem = sum(not ln["perfil"] for ln in self.linhas)
        if manter:
            self.j.log(f"Esboço fechado: {n} linha(s), {sem} sem perfil (use Membro estrutural para virar barra).")
        self.j.arvore.carregar(self.m)                         # FeatureManager mostra o que mudou
        self.j.desenhar()

    def usar(self, ferramenta: str, redesenhar: bool = True, manter_cadeia: bool = False):
        self.ferramenta = ferramenta
        self.pts, self.tang = [], None
        self.dica_linha = None
        if ferramenta != "cota":
            self._cota_pend = []
        if not manter_cadeia:
            self.ini = self.ini3d = None
            if self.modo3d:
                self._ancorar(None)
        self.cursor = None
        if ferramenta not in ("aparar", "tesoura") and hasattr(self, "limpar_corte"):
            self.limpar_corte()
        self.pe.bt_ferr[ferramenta].setChecked(True)
        ajuda = {
            "linha": "Linha: clique no início e nos pontos seguintes (a linha continua do último ponto). Botão "
                     "direito ou Esc termina a cadeia. Desenhe à mão e depois dê a medida com a Cota inteligente "
                     "(ou digite Δu/Δv ou L/ângulo e Enter).",
            "retangulo": "Retângulo: clique em dois cantos opostos (ou digite Δu/Δv a partir do início e Enter).",
            "selecionar": "Selecionar: clique nas linhas (clique de novo tira); duplo clique dá a cota. Del apaga; "
                          "Membro estrutural dá perfil às selecionadas.",
            "cota": "Cota inteligente: clique numa entidade e num lugar vazio (comprimento, raio) ou em duas entidades "
                    "(distância entre pontos, entre linhas paralelas, ponto–linha, ângulo). Duplo clique numa linha: "
                    "comprimento e ângulo.",
            "aparar": "Aparar: passe o mouse — o trecho que sai fica vermelho; clique corta (trecho sem cruzamento é "
                      "apagado); arraste com o botão apertado para cortar tudo o que o mouse cruzar.",
            "tesoura": "Cortar (tesoura): passe o mouse — o trecho que sai fica vermelho; clique corta; arraste com o "
                       "botão apertado para cortar tudo o que o mouse cruzar.",
            "estender": "Estender: clique perto da ponta da linha; ela vai até a próxima entidade.",
            **{k: v[2] for k, v in C.FERRAMENTAS.items()},
        }[ferramenta]
        nome = (f"Esboço 3D, {self._txt_base()}" if self.modo3d else (self.plano.nome if self.plano else "–"))
        self.pe.lb_ajuda.setText(f"Plano: {nome}. {ajuda}")
        if self.ativo:
            self.j.statusBar().showMessage(ajuda.split(":", 1)[-1].strip())
        if redesenhar:
            self.j.desenhar()

    def _plano_escolhido(self, k):
        ps = self._planos()
        if k == len(ps):
            self._ativar_3d(True)
            self._trocar_plano_esboco()
            self.usar(self.ferramenta, redesenhar=False)
            self.normal_a()
            return
        if 0 <= k < len(ps):
            self._marcar_esboco()
            self.modo3d = False
            self.plano = ps[k]
            self._trocar_plano_esboco()
            self.ini = None
            self.usar(self.ferramenta, redesenhar=False)
            self.normal_a()

    # ---- esboço 3D ----------------------------------------------------------------------------------------------
    def _ativar_3d(self, sim: bool = True):
        self.modo3d = sim
        self.ini = self.ini3d = self._snap3d = None
        if sim:
            self.plano = S.plano_3d(self.base3d)

    def _ancorar(self, q3=None):
        """Plano base do esboço 3D passando pelo ponto (o último da cadeia); a cadeia continua dele."""
        if q3 is None:
            q3 = self.ini3d
        self.plano = S.plano_3d(self.base3d, q3)
        self.ini = None if self.ini3d is None else self.plano.para_2d(self.ini3d)

    def tab_3d(self):
        """Tab no esboço 3D: XY → XZ → YZ → livre (só pontos existentes) → XY…"""
        if not (self.ativo and self.modo3d):
            return False
        self.base3d = S.proxima_base_3d(self.base3d)
        self._ancorar()
        self.usar(self.ferramenta, redesenhar=False, manter_cadeia=True)
        self.j.log(f"Esboço 3D: {self._txt_base()}")
        self.j.desenhar()
        return True

    def _txt_base(self) -> str:
        if self.base3d == "livre":
            return "plano LIVRE — o ponto só gruda em pontas, meios e nós existentes (Tab: volta a XY)"
        return f"seguindo o plano {self.base3d} pelo último ponto (Tab troca: XY → XZ → YZ → livre)"

    def novo_plano(self, plano: S.Plano | None = None):
        if plano is None:                                    # SOLIDWORKS: PropertyManager Plano com as referências
            return self.abrir_plano_pm()
        self.marco()
        nomes = {p.nome for p in self._planos()}
        base, k = plano.nome, 2
        while plano.nome in nomes:
            plano.nome = f"{base} ({k})"
            k += 1
        S.esboco_do_modelo(self.m)["planos"].append(plano)
        self._recarregar_planos(plano.nome)
        self.usar(self.ferramenta, redesenhar=False)
        self.j.log(f"Plano criado: {plano.nome} — origem {_txt_ponto(plano.origem)}, normal {_txt_ponto(plano.normal)}")
        self.normal_a()
        return plano

    def normal_a(self):
        """Câmera olhando de frente para o plano (eixo u para a direita, v para cima)."""
        if self.plano is None:
            return
        if self.modo3d:                                  # esboço 3D: vista isométrica, como o SOLIDWORKS
            self.j._camera, self.j._sem_camera = "iso", True
            self.j.desenhar()
            return
        self.j._sem_camera = False
        self.j._camera = "esboco"
        self.j.desenhar()
        self.camera_normal(self.j.vista)
        self.j.vista.render()

    def camera_normal(self, pl):
        p = self.plano
        u0, u1, v0, v1 = self._extensao()
        c = p.para_3d(((u0 + u1) / 2, (v0 + v1) / 2))
        tam = max(u1 - u0, v1 - v0)
        pl.camera.focal_point = tuple(c)
        pl.camera.position = tuple(c + p.normal * 4 * tam)
        pl.camera.up = tuple(p.v)
        pl.enable_parallel_projection()
        pl.camera.parallel_scale = 0.6 * max(u1 - u0, (v1 - v0) * 1.2)
        pl.reset_camera_clipping_range()

    def _extensao(self):
        """Retângulo (u0, u1, v0, v1) do plano que cobre o modelo e o esboço, com folga."""
        p = self.plano
        P = [p.para_2d(q) for q in list(self.m.juntas.values()) + S.pontos_do_esboco(self.m)]
        if not P:
            return -3000.0, 3000.0, -3000.0, 3000.0
        P = np.array(P)
        lo, hi = P.min(axis=0), P.max(axis=0)
        folga = max(0.3 * float((hi - lo).max()), 20.0)          # ajusta ao esboço (pequeno ou grande)
        return lo[0] - folga, hi[0] + folga, lo[1] - folga, hi[1] + folga
