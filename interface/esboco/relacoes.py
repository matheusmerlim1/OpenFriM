"""Entidades, relações e cotas (PropertyManager Adicionar relações do SOLIDWORKS)."""
from __future__ import annotations
import numpy as np
from PySide6.QtWidgets import QDialog
from nucleo import cota_geo as CG
from nucleo import esboco_prop as PR
from interface.esboco_dialogos import DialogoCotaSel
from nucleo import esboco as S
from nucleo import esboco_cliques as C
from nucleo import esboco_geo as G
from nucleo import esboco_rel as R
from interface.esboco.constantes import FERRAMENTAS


class RelacoesMixin:
    """Entidades, relações e cotas (PropertyManager Adicionar relações do SOLIDWORKS). (parte de ControleEsboco)."""

    # ---- entidades, relações e cotas (como o PropertyManager Adicionar relações do SOLIDWORKS) ----------------------
    def _no_plano(self, *P) -> bool:
        return self.plano is not None and all(abs(self.plano.distancia(q)) < 1 for q in P)

    def entidade_na_tela(self, x, y, tol_px: float = 9.0) -> str | None:
        """Ref da entidade sob o cursor: ponto (ponta de linha/arco, centro, ponto de esboço, origem) > linha > arco."""
        e = S.esboco_do_modelo(self.m)
        pts = [(np.zeros(3), "O")]
        for ln in e["linhas"]:
            if self._no_plano(ln["a"], ln["b"]) and self._meu(ln):
                pts += [(ln["a"], f"L{ln['id']}.a"), (ln["b"], f"L{ln['id']}.b")]
        for o in e["arcos"]:
            if self._no_plano(o["c"]) and self._meu(o):
                pts.append((o["c"], f"A{o['id']}.c"))
                if not o.get("circulo"):
                    pts += [(o["a"], f"A{o['id']}.a"), (o["b"], f"A{o['id']}.b")]
        pts += [(o["p"], f"P{o['id']}") for o in e["pontos"] if self._no_plano(o["p"]) and self._meu(o)]
        c = np.array([x, y], float)
        d = np.linalg.norm(self._tela([q for q, _ in pts]) - c, axis=1)
        k = int(np.argmin(d))
        if d[k] < tol_px:
            return pts[k][1]
        k = self.linha_na_tela(x, y)
        if k is not None:
            return f"L{self.linhas[k]['id']}"
        melhor = None
        for o in e["arcos"]:
            if not self._no_plano(o["c"]) or not self._meu(o):
                continue
            T = self._tela(G.pontos_arco(o, 4.0))
            A, B = T[:-1], T[1:]
            V = B - A
            t = np.clip(np.einsum("ij,ij->i", c - A, V) / np.maximum(np.einsum("ij,ij->i", V, V), 1e-12), 0, 1)
            dd = float(np.min(np.linalg.norm(A + V * t[:, None] - c, axis=1)))
            if dd < tol_px and (melhor is None or dd < melhor[0]):
                melhor = (dd, f"A{o['id']}")
        return melhor[1] if melhor else None

    def alternar_ref(self, ref: str):
        """Clique de seleção: liga/desliga a entidade (linhas em self.sel; pontos e arcos em self.sel_ext)."""
        if ref[0] == "L" and "." not in ref:
            k = next(i for i, ln in enumerate(self.linhas) if f"L{ln['id']}" == ref)
            self.selecionar([i for i in self.sel if i != k] if k in self.sel else self.sel + [k], self.sel_ext)
        else:
            ext = [x for x in self.sel_ext if x != ref] if ref in self.sel_ext else self.sel_ext + [ref]
            self.selecionar(self.sel, ext)

    def refs_sel(self) -> list[str]:
        """Seleção em refs, na ordem que as relações esperam: pontos, linhas, arcos."""
        pts = [x for x in self.sel_ext if "." in x or x[0] in "PO"]
        arcos = [x for x in self.sel_ext if x[0] == "A" and "." not in x]
        return pts + [f"L{self.linhas[k]['id']}" for k in self.sel if k < len(self.linhas)] + arcos

    def estado(self):
        """Estado de definição (cache: só recalcula quando o esboço muda)."""
        e = S.esboco_do_modelo(self.m)
        if not (e["linhas"] or e["arcos"] or e["pontos"]):
            return None
        P = [ln[k] for ln in e["linhas"] for k in "ab"] + [o[k] for o in e["arcos"] for k in "cab"] + \
            [o["p"] for o in e["pontos"]]
        ass = (len(e["linhas"]), len(e["arcos"]), len(e["pontos"]), len(e["relacoes"]), len(e["cotas"]),
               round(float(np.sum(np.abs(P))), 4), len(self.m.juntas),
               tuple(bool(ln.get("perfil")) for ln in e["linhas"]))
        if self._est[0] != ass:
            try:
                self._est = (ass, R.estado_guardado(self.m))
            except Exception:                                       # nunca derruba o desenho
                self._est = (ass, None)
        return self._est[1]

    def _painel_rel(self):
        if not self.j.proj:
            return
        self.medida_sel()
        refs = self.refs_sel()
        try:
            tipos = R.relacoes_possiveis(self.m, refs)
        except Exception:
            tipos = []
        self.pe.rel.mostrar_possiveis(tipos, refs)
        self.pe.rel.carregar(S.esboco_do_modelo(self.m))
        st = self.estado()
        self.pe.rel.mostrar_estado(st)
        ents = [r for r in refs if "." not in r and r != "O"]
        pr = None
        pl = None if self.modo3d else self.plano
        try:
            if len(ents) == 1 and len(refs) == 1:
                pr = PR.propriedades(self.m, pl, ents[0], st)
            elif len(refs) == 1 and refs[0] != "O":                 # ponta de linha/arco: coordenadas do ponto
                pr = PR.propriedades_ponto(self.m, pl, refs[0], st)
        except Exception:                                           # nunca derruba a seleção
            pr = None
        self.pe.prop.carregar(pr)
        self.pe.prop.mostrar_relacoes(tipos if pr is not None else [])
        self.pe.prop.setVisible(pr is not None)
        multi = pr is None and bool(refs)                            # 2+ entidades, ou uma ponta / a origem
        if multi:
            try:
                e = S.esboco_do_modelo(self.m)
                linarc = [r for r in refs if "." not in r and r[0] in "LA"]
                cons = (all(R.entidade(e, r).get("construcao") for r in linarc) if linarc else None)
                self.pe.multi.carregar([PR.nome_ref(r) for r in refs], PR.relacoes_da_selecao(self.m, refs),
                                       PR.estado_da_selecao(self.m, refs, st), tipos, cons)
            except Exception:  # noqa: BLE001 — painel é só informação
                multi = False
        self.pe.multi.setVisible(multi)
        self.pe.g_prop.setVisible(pr is not None or multi)
        self.atualizar_barra_contexto(refs, tipos)              # Horizontal / Vertical junto da linha (SW)

    def mudar_parametros(self, d: dict):
        """Propriedades da linha: comprimento/ângulo/pontas digitados → a linha muda respeitando as relações."""
        refs = [r for r in self.refs_sel() if r[0] == "L" and "." not in r]
        if len(refs) != 1 or self.plano is None or (self.modo3d and "comprimento" not in d):
            return False
        self.marco()
        try:
            if self.modo3d:                                      # 3D: só o comprimento (as pontas são X, Y, Z)
                PR.mudar_linha_3d(self.m, refs[0], d["comprimento"])
            else:
                PR.mudar_linha(self.m, self.plano, refs[0], **d)
        except ValueError as ex:
            vars(self.m).update(self.historico.pop())
            self._painel_rel()                                   # volta os campos ao valor de antes
            self._aviso("Propriedades", str(ex))
            self.pe.prop.lb_info.setText(f"⚠ {ex}")
            self.j.desenhar()
            return False
        self._depois_de_mudar(f"{refs[0]}: " + ", ".join(f"{k} = {v}" for k, v in d.items()))
        return True

    def mudar_ponto(self, valor):
        """Propriedades do ponto: X, Y, Z (esboço 3D) ou (u, v) digitados → o ponto anda respeitando as relações."""
        refs = self.refs_sel()
        if len(refs) != 1 or refs[0] == "O" or not R.eh_ponto(refs[0]):
            return False
        self.marco()
        try:
            PR.mover_ponto(self.m, None if self.modo3d else self.plano, refs[0], valor)
        except ValueError as ex:
            vars(self.m).update(self.historico.pop())
            self._painel_rel()
            self._aviso("Propriedades", str(ex))
            return False
        self._depois_de_mudar(f"{PR.nome_ref(refs[0])}: " + ", ".join(f"{v:.3f}" for v in valor))
        self._painel_rel()
        return True

    def _apagar_rel_prop(self, tipo: str, k: int):
        self.marco()
        (R.remover_relacao if tipo == "rel" else R.remover_cota)(self.m, k)
        self._depois_de_mudar("Relação/cota apagada.")

    def _aviso(self, titulo, msg):
        """Mensagem sem janela modal (não trava o desenho nem os testes): vai para o log e para o painel."""
        self.j.log(f"{titulo}: {msg}")
        self.pe.rel.lb_sel.setText(f"⚠ {titulo}: {msg}")

    def _depois_de_mudar(self, texto: str | None = None):
        self.j.modificado = True
        if texto:
            self.j.log(texto)
        self._lista()
        self.j.desenhar()

    def plano_da_cota(self, refs, pos=None):
        """Plano em que a cota fica: o do esboço; no esboço 3D — ou se a entidade sai do plano do esboço (cota do
        esboço 3D vista num esboço 2D) — um plano que passa pela própria entidade (23/dez: a altura da coluna saía
        achatada no pé dela, no plano do piso)."""
        if self.plano is None or (not self.modo3d and CG.no_plano(self.m, refs, self.plano)):
            return self.plano
        return CG.plano_cota(self.m, refs, self.plano, pos)

    def _base_pl(self):
        p = self.plano
        return None if (p is None or self.modo3d) else (p.origem, p.u, p.v)

    def _relacoes_auto(self, auto):
        """Relações que o SOLIDWORKS põe sozinho ao desenhar (H/V, ponto médio, coincidente). Redundante/conflito:
        simplesmente não entra. Encaixe que virou ponta (linha dividida) não precisa de relação."""
        e = S.esboco_do_modelo(self.m)
        for tipo, refs in auto:
            alvo = R.entidade(e, refs[-1])
            if tipo in ("ponto_medio", "coincidente") and alvo is not None and refs[-1][0] == "L":
                q = R.coord(e, refs[0])
                if min(np.linalg.norm(q - alvo["a"]), np.linalg.norm(q - alvo["b"])) <= R.TOL:
                    continue
            try:
                R.adicionar_relacao(self.m, tipo, refs)
            except ValueError:
                pass

    def adicionar_relacao(self, tipo: str):
        refs = self.refs_sel()
        self.marco()
        try:
            R.adicionar_relacao(self.m, tipo, refs)
        except ValueError as ex:
            self.historico.pop()
            self._aviso(R.RELACOES.get(tipo, tipo), str(ex))
            return False
        self._depois_de_mudar(f"Relação {R.RELACOES[tipo]}: {', '.join(refs)}")
        self._painel_rel()                       # como no SW: a seleção fica e a relação aparece em "existentes"
        return True

    def apagar_relacao(self):
        x = self.pe.rel.escolhido()
        if x is None:
            return False
        self.marco()
        (R.remover_relacao if x[0] == "rel" else R.remover_cota)(self.m, x[1])
        self._depois_de_mudar("Relação/cota apagada.")
        return True

    def editar_cota(self, k: int, valor: float | None = None):
        c = S.esboco_do_modelo(self.m)["cotas"][k]
        if valor is None:
            un = "°" if c["tipo"] in ("angulo", "angulo_eixo") else " mm"
            valor, ok = self._pedir_valor(R.COTAS.get(c["tipo"], c["tipo"]), c["valor"], un)
            if not ok:
                return False
        return self._cotar(c["tipo"], c["refs"], valor, c.get("base"))

    def _cotar(self, tipo, refs, valor, base=None):
        base = base if base is not None else self._base_pl()
        self.marco()
        try:
            alvo = R.alvo_angulo(self.m, refs, valor, base) if tipo == "angulo" else None
            R.adicionar_cota(self.m, tipo, refs, valor, base=base, alvo=alvo)
        except ValueError as ex:
            self.historico.pop()
            self._aviso("Cota", str(ex))
            return False
        self._depois_de_mudar(f"Cota: {R.COTAS[tipo]} {', '.join(refs)} = {valor:g}")
        return True

    def cotar_selecao(self, refs: list[str] | None = None, tipo: str | None = None, valor: float | None = None):
        """Cota inteligente de 1 ou 2 entidades. Linha sozinha: diálogo de comprimento e ângulo."""
        refs = self.refs_sel() if refs is None else refs
        if not 1 <= len(refs) <= 2:
            self._aviso("Cota inteligente", "selecione 1 ou 2 entidades")
            return False
        if len(refs) == 1 and refs[0][0] == "L" and "." not in refs[0] and tipo is None:
            k = next(i for i, ln in enumerate(self.linhas) if f"L{ln['id']}" == refs[0])
            return self.dialogo_cota(k)
        if not R.cotas_possiveis(self.m, refs):
            self._aviso("Cota inteligente", f"não há cota entre {', '.join(refs)}")
            return False
        if tipo is None or valor is None:
            d = DialogoCotaSel(self.j, self.m, refs, self._base_pl())
            if d.exec() != QDialog.Accepted:
                return False
            tipo, valor = d.tipo(), d.valor()
        return self._cotar(tipo, refs, valor)

    def medida_sel(self, limpar: bool = False) -> str:
        """Como o SOLIDWORKS: linha selecionada → "Comprimento: … mm" no canto inferior direito (várias: soma)."""
        from PySide6.QtWidgets import QLabel
        lb = getattr(self, "_lb_medida", None)
        if lb is None:
            lb = self._lb_medida = QLabel("")
            self.j.statusBar().addPermanentWidget(lb)
        ls = [] if limpar else [self.linhas[k] for k in self.sel if k < len(self.linhas)]
        Ls = [float(np.linalg.norm(np.asarray(ln["b"], float) - np.asarray(ln["a"], float))) for ln in ls]
        txt = "" if not Ls else (f"Comprimento: {Ls[0]:.2f} mm" if len(Ls) == 1 else
                                 f"Comprimento total: {sum(Ls):.2f} mm ({len(Ls)} linhas)")
        lb.setText(txt.replace(".", ","))
        return lb.text()

    def _clique_cota(self, x, y):
        """Cota inteligente (SOLIDWORKS): clique na entidade (ou em duas); o clique seguinte num lugar vazio coloca a
        cota ali e abre a caixa Modificar. Entre dois pontos o lugar escolhe: acima/abaixo horizontal, ao lado
        vertical, na diagonal alinhada."""
        ref = self.entidade_na_tela(x, y)
        colocar = ref is None or len(self._cota_pend) == 2 or (self._cota_pend and ref == self._cota_pend[-1])
        pc = self.plano_da_cota(self._cota_pend) if colocar else self.plano
        q = pc.raio(*self._raio(x, y)) if pc is not None else None
        uv = None if q is None else pc.para_2d(q)
        if colocar:
            if not self._cota_pend or uv is None:
                return None
            refs, self._cota_pend = self._cota_pend, []
            pts = [r for r in refs if "." in r or r[0] in "PO"]
            return self.cotar_em(pts + [r for r in refs if r not in pts], uv, plano=pc)
        self._cota_pend.append(ref)
        self.pe.rel.lb_sel.setText(f"Cota: {', '.join(self._cota_pend)} — clique onde a cota fica"
                                   + (" (ou noutra entidade)" if len(self._cota_pend) == 1 else ""))
        self.j.desenhar()
        return None

    def cotar_em(self, refs: list[str], uv, valor: float | None = None, plano=None):
        """Cria a cota das entidades `refs` colocada em `uv` (do `plano`, por padrão o do esboço). Valor: caixa
        Modificar com o valor atual."""
        plano = plano or self.plano
        try:
            tipo, refs = CG.tipo_e_refs(self.m, refs, plano, uv)   # o lugar do cursor escolhe (SOLIDWORKS)
        except ValueError:
            self._aviso("Cota inteligente", f"não há cota entre {', '.join(refs)}")
            return False
        base = self._base_pl()
        if base is None and tipo in ("distancia_h", "distancia_v"):    # esboço 3D: entre dois pontos = distância real
            tipo = "distancia"
        try:
            atual = R.valor_atual(self.m, tipo, refs, base)
        except Exception:                                           # noqa: BLE001
            atual = 0.0
        if valor is None:
            un = "°" if tipo in ("angulo", "angulo_eixo") else " mm"
            valor, ok = self._pedir_valor(R.COTAS[tipo], abs(atual) if tipo not in ("angulo", "angulo_eixo")
                                          else atual, un)
            if not ok:
                return False
        if not self._cotar(tipo, refs, valor):
            return False
        c = next(c for c in S.esboco_do_modelo(self.m)["cotas"] if c["tipo"] == tipo and c["refs"] == list(refs))
        c["pos"] = plano.para_3d(uv)
        self.j.desenhar()
        return True

    def _clique_multiplo(self, r):
        """Ferramentas de vários cliques (retângulos, círculo, arcos, ponto, linha pelo meio)."""
        uv = r[0]
        if self.modo3d:
            self._aviso(FERRAMENTAS[self.ferramenta], "use um plano (no esboço 3D só Linha e Retângulo)")
            return None
        if self.ferramenta == "arco_tangente" and not self.pts:
            self.tang = C.tangente_em(self.m, self.plano, uv)
            if self.tang is None:
                self._aviso("Arco tangente", "comece na ponta de uma linha ou de um arco")
                return None
        self.pts.append(np.asarray(uv, float))
        if len(self.pts) < C.CLIQUES[self.ferramenta]:
            self.j.desenhar()
            return None
        pts, self.pts = self.pts, []
        self.marco()
        try:
            novas = C.criar(self.m, self.plano, self.ferramenta, pts, self.pe.ck_construcao.isChecked(), self.tang)
        except ValueError as ex:
            self.historico.pop()
            self._aviso(FERRAMENTAS[self.ferramenta], str(ex))
            return None
        self.tang = None
        self._depois_de_mudar(f"{FERRAMENTAS[self.ferramenta]}: {', '.join(novas)}")
        return novas

    def _aparar_estender(self, x, y):
        ref = self.entidade_na_tela(x, y)
        q = self.plano.raio(*self._raio(x, y)) if self.plano is not None else None
        if ref is None or q is None or ref == "O" or ref[0] == "P":
            return None
        ref = ref.split(".")[0]
        self.marco()
        try:
            if self.ferramenta in ("aparar", "tesoura"):
                txt = G.aparar(self.m, self.plano, ref, q)
            else:
                txt = "estendida" if G.estender(self.m, self.plano, ref, q) else ""
        except ValueError as ex:
            self.historico.pop()
            self._aviso(FERRAMENTAS[self.ferramenta], str(ex))
            return None
        if not txt:
            self.historico.pop()
            self._aviso("Estender", "não há entidade na direção da linha")
            return None
        self.sel, self.sel_ext = [], []
        self._depois_de_mudar(f"{FERRAMENTAS[self.ferramenta]}: {ref} {txt}")
        return txt
