"""Grupos e bolinhas de canto do Membro estrutural (22/dez, como Weldments › Structural Member do SOLIDWORKS).

- Grupos: o painel guarda os grupos (pm.gr); self.sel = linhas do grupo ATIVO. Clicar linhas na vista põe/tira do
  grupo ativo (uma linha só fica num grupo do membro); clicar num grupo da lista carrega as linhas e a configuração
  dele; a prévia 3D mostra cada grupo com a sua rotação/alinhamento/espelho; ✓ e Recarregar criam todos de uma vez.
- Segmentos do caminho: a lista do grupo ativo; clicar num item destaca a linha na vista (cor própria) e mostra o
  perfil que ela já tem; Del / botão direito › Remover tira do grupo.
- Bolinhas: cada encontro das linhas do membro ganha uma bolinha na prévia; clicar abre o popup de canto (o mesmo
  do botão Canto); a escolha vale na prévia e vai para e["cantos"] no ✓ — o mesmo dado do botão Canto."""
from __future__ import annotations

import numpy as np
import pyvista as pv
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QListWidgetItem

from interface.esboco import membro_grupos as MGU
from nucleo import esboco as S
from nucleo.esboco_modelo import membro_grupos as MG

COR_OUTROS, COR_DESTAQUE = "#7e57c2", "#00bcd4"
COR_BOLA, COR_BOLA_OK, COR_BOLA_ATIVA = "#90a4ae", "#43a047", "#ff8f00"


class AcoesGruposMixin:
    """Grupos + bolinhas de canto do Membro estrutural. (parte de ControleEsboco)."""

    _seg_destaque = None
    _cantos_membro: dict = {}
    _canto_membro_aberto = None

    def ligar_grupos(self):
        """Sinais do painel (chamado no __init__ do ControleEsboco)."""
        pm = self.pmb
        pm.lista_grupos.currentRowChanged.connect(lambda r: self.gr_ativar(r) if r >= 0 else None)
        pm.bt_novo_grupo.clicked.connect(lambda *_: self.gr_novo())
        pm.bt_excluir_grupo.clicked.connect(lambda *_: self.gr_excluir())
        pm.remover_segmentos.connect(self.gr_remover)
        pm.segmento_clicado.connect(self.gr_destacar)
        pm.lista.itemClicked.connect(lambda it: self.gr_destacar(it.data(Qt.UserRole))
                                     if it.data(Qt.UserRole) is not None else None)
        for s in MGU.sinais_config(pm):
            s.connect(self._gr_config_mudou)
        for s in MGU.sinais_config(pm)[2:]:                   # espelho / canto (rotação e alinhamento já redesenham)
            s.connect(self.marcar_mudanca)
            s.connect(lambda *_: self.j.desenhar() if self.membro else None)

    # ---- estado ----------------------------------------------------------------------------------------------------
    def gr_iniciar(self, grupos: list[dict] | None = None, membro: str = "", ativo: int = 0):
        """Painel abrindo: um Grupo1 vazio (membro novo) ou os grupos do membro editado."""
        pm = self.pmb
        pm.gr = grupos or [MG.grupo_novo("Grupo1", linhas=[], **MGU.config(pm))]
        for g in pm.gr:
            g.setdefault("linhas", [])
        pm.gr_ativo = min(max(0, ativo), len(pm.gr) - 1)
        pm.membro_nome = membro
        self._cantos_membro, self._seg_destaque = {}, None
        self._fechar_popup_membro()
        self.sel = list(pm.gr[pm.gr_ativo]["linhas"])         # antes dos campos: eles redesenham (gr_grupos)
        MGU.mostrar_config(pm, pm.gr[pm.gr_ativo])
        MGU.encher_grupos(pm)

    def gr_carregar_membro(self, nome: str, barras) -> list[int]:
        """Editar pela árvore: todos os grupos do membro, com as linhas e a configuração de cada um; ativo = o grupo
        das barras clicadas."""
        e = S.esboco_do_modelo(self.m)
        reg = MG.do_membro(e, nome) or {"grupos": []}
        por = MG.linhas_do_membro(e, nome)
        grupos = [dict(g, linhas=list(por.get(g["nome"], []))) for g in reg.get("grupos", [])]
        grupos += [MG.grupo_novo(n, linhas=ks) for n, ks in por.items() if n not in {g["nome"] for g in grupos}]
        alvo = set(barras)
        ativo = next((i for i, g in enumerate(grupos) if alvo & set(S.barras_das_linhas(self.m, g["linhas"]))), 0)
        self.gr_iniciar(grupos, nome, ativo)
        return self.sel

    def gr_grupos(self) -> list[dict]:
        """Os grupos como estão (o ativo com as linhas e a configuração do painel)."""
        pm = self.pmb
        g = MGU.ativo(pm)
        g["linhas"] = list(self.sel)
        g.update(MGU.config(pm))
        return pm.gr

    def gr_sel_mudou(self):
        """self.sel mudou (clique na vista, lista, Todas, Limpar): grava no grupo ativo e tira dos outros grupos."""
        pm = self.pmb
        for i, g in enumerate(pm.gr):
            if i == pm.gr_ativo:
                g["linhas"] = list(self.sel)
            else:
                g["linhas"] = [k for k in g.get("linhas", []) if k not in self.sel]
        if self._seg_destaque is not None and not any(self._seg_destaque in g["linhas"] for g in pm.gr):
            self._seg_destaque = None
        self.gr_encher()

    def gr_encher(self):
        """Lista de grupos + Segmentos do caminho do grupo ativo (e os arcos escolhidos)."""
        pm = self.pmb
        MGU.encher_grupos(pm)
        lst = pm.lista
        lst.blockSignals(True)
        lst.clear()
        for k in self.sel:
            ln = self.linhas[k]
            it = QListWidgetItem(f"{MGU.nome_segmento(k, ln)}  ({np.linalg.norm(ln['b'] - ln['a']):.0f} mm)", lst)
            it.setData(Qt.UserRole, k)
            it.setToolTip(ln.get("perfil") or "sem perfil")
            if k == self._seg_destaque:
                it.setSelected(True)
        for ref in self.sel_ext:
            if ref[0] == "A" and "." not in ref:
                lst.addItem(f"{ref}  arco (vira barras retas de até 10°)")
        lst.blockSignals(False)

    def _gr_config_mudou(self, *_):
        pm = self.pmb
        if pm._gr_carregando or not pm.gr:
            return
        MGU.ativo(pm).update(MGU.config(pm))
        MGU.encher_grupos(pm)

    # ---- ações dos botões / lista ----------------------------------------------------------------------------------
    def gr_ativar(self, i: int):
        from interface.esboco.recarregar import sem_desenhar
        pm = self.pmb
        if i == pm.gr_ativo or not 0 <= i < len(pm.gr):
            return
        self.gr_grupos()
        pm.gr_ativo = i
        self.sel, self._seg_destaque = list(pm.gr[i]["linhas"]), None
        ocup, self._rb_ocupado = self._rb_ocupado, True          # trocar de grupo não é alteração
        try:
            with sem_desenhar(self.j):
                MGU.mostrar_config(pm, pm.gr[i])
        finally:
            self._rb_ocupado = ocup
        self.gr_encher()
        self.j.desenhar()

    def gr_novo(self) -> str:
        pm = self.pmb
        self.gr_grupos()
        nome = MG.nome_grupo_livre(g["nome"] for g in pm.gr)
        pm.gr.append(MG.grupo_novo(nome, linhas=[], **MGU.config(pm)))
        pm.gr_ativo = len(pm.gr) - 1
        self.sel, self._seg_destaque = [], None
        self.gr_encher()
        self.marcar_mudanca()
        self.j.log(f"Membro estrutural: {nome} — clique nas linhas do grupo e ajuste a configuração dele.")
        self.j.desenhar()
        return nome

    def gr_excluir(self, i: int | None = None) -> bool:
        pm = self.pmb
        self.gr_grupos()
        i = pm.gr_ativo if i is None else i
        if len(pm.gr) <= 1 or not 0 <= i < len(pm.gr):
            return False
        nome = pm.gr.pop(i)["nome"]
        pm.gr_ativo = min(pm.gr_ativo if pm.gr_ativo < i else max(0, pm.gr_ativo - 1), len(pm.gr) - 1)
        self.sel, self._seg_destaque = list(pm.gr[pm.gr_ativo]["linhas"]), None
        MGU.mostrar_config(pm, pm.gr[pm.gr_ativo])
        self.gr_encher()
        self.marcar_mudanca()
        self.j.log(f"Membro estrutural: {nome} excluído (as linhas dele saem do membro no ✓).")
        self.j.desenhar()
        return True

    def gr_remover(self, ks):
        self._membro_sel([k for k in self.sel if k not in set(ks)])

    def gr_destacar(self, k: int | None):
        """Item da lista clicado: a linha fica em destaque na vista (sem mexer na câmera) + o perfil dela."""
        self._seg_destaque = k
        if k is not None:
            self.pmb.mostrar_atual(k, self._linha_com_barra(k), self.m)
        self.j.desenhar()

    def gr_coord(self, r: dict):
        """Por coordenadas: as barras criadas entram no grupo ativo (linhas do esboço criadas para elas)."""
        from nucleo.esboco_modelo.membros import _no_segmento
        pm, m = self.pmb, self.m
        S.linhas_das_barras(m)
        ls = S.esboco_do_modelo(m)["linhas"]
        e = S.esboco_do_modelo(m)
        pm.membro_nome = pm.membro_nome or MG.nome_livre(e)
        g = MGU.ativo(pm)
        for f in list(r["novas"]) + list(r["trocadas"]):
            b = m.barras.get(f)
            if b is None:
                continue
            pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
            for k, ln in enumerate(ls):
                if _no_segmento(pi, ln["a"], ln["b"], 1.0) and _no_segmento(pj, ln["a"], ln["b"], 1.0):
                    ln["membro"], ln["grupo"] = pm.membro_nome, g["nome"]
                    if k not in g["linhas"]:
                        g["linhas"].append(k)
                    if k not in self.sel:                     # self.sel = linhas do grupo ativo
                        self.sel.append(k)
        reg = MG.do_membro(e, pm.membro_nome)
        if reg is None:
            reg = {"nome": pm.membro_nome}
            MG.lista(e).append(reg)
        reg["secao"] = r["secao"]
        reg["grupos"] = [{k: v for k, v in x.items() if k != "linhas"} for x in pm.gr]

    # ---- bolinhas de canto ------------------------------------------------------------------------------------------
    def _de_linha(self) -> dict:
        return {k: g["nome"] for g in self.gr_grupos() for k in g["linhas"]}

    def bolinhas_membro(self) -> list[tuple[np.ndarray, list[int]]]:
        """[(ponto, linhas)] dos encontros das linhas do membro (painel aberto no modo Linhas)."""
        from interface.esboco import membro_coordenadas as MC
        if not self.membro or MC.modo(self.pmb) != MC.LINHAS:
            return []
        ks = [k for k in self._de_linha() if k < len(self.linhas)]
        return MG.encontros(self.linhas, ks)

    def valores_canto_membro(self, p, ks) -> dict | None:
        """Canto do encontro: escolha da bolinha nesta sessão > gravado no modelo (botão Canto / ✓ anterior; o
        "auto" segue o padrão atual do grupo) > padrão do grupo."""
        v = self._cantos_membro.get(MG.chave_ponto(p))
        if v is not None:
            return v
        c = MG.canto_do_modelo(self.m, S.esboco_do_modelo(self.m), p, ks)
        if c is not None and not c.get("auto"):
            return c
        return MG.canto_padrao(self.gr_grupos(), self._de_linha(), ks)

    def clique_bolinha_membro(self, x, y, tol_px: float = 8.0) -> bool:
        bs = self.bolinhas_membro()
        if not bs:
            return False
        d = np.linalg.norm(self._tela([p for p, _ in bs]) - np.array([x, y], float), axis=1)
        i = int(np.argmin(d))
        return self.abrir_canto_membro(i) if d[i] < tol_px else False

    def abrir_canto_membro(self, i: int) -> bool:
        """Bolinha i clicada: popup de canto (o mesmo do botão Canto) junto dela."""
        bs = self.bolinhas_membro()
        if not 0 <= i < len(bs):
            return False
        p, ks = bs[i]
        chave = MG.chave_ponto(p)
        v = dict(self.valores_canto_membro(p, ks) or {"tratamento": "nenhum", "folga": 0.0, "ligacao": "rigida",
                                                     "juntar": False})
        ordem = [k for k in v.get("ordem", []) if k in ks]
        v["ordem"] = ordem + [k for k in ks if k not in ordem]
        de = self._de_linha()
        nomes = {k: f"{MGU.nome_segmento(k, self.linhas[k])} ({de.get(k, '')})" for k in ks}
        nomes["_no"] = f"({p[0]:.0f}, {p[1]:.0f}, {p[2]:.0f})"
        pc = self._popup_membro()
        self._canto_membro_aberto = (chave, self._cantos_membro.get(chave))
        pc.carregar({"no": chave, **v}, nomes)
        x, y = self._tela([p])[0]
        vista = self.j.vista
        dpr = vista.devicePixelRatioF() or 1.0
        pc.mostrar_em(x / dpr, vista.height() - y / dpr)
        self.j.log(f"Canto {nomes['_no']}: escolha o acabamento (vale na prévia); ✓ do popup guarda, o ✓ do "
                   "membro grava — o botão Canto mostra a mesma escolha.")
        self.j.desenhar()
        return True

    def _popup_membro(self):
        pc = getattr(self, "_pc_membro", None)
        if pc is None:
            from interface.esboco.popup_canto import PopupCanto
            pc = self._pc_membro = PopupCanto(self.j.vista)
            pc.mudou.connect(self._pc_membro_mudou)
            pc.ok.connect(self._pc_membro_ok)
            pc.cancelar.connect(self._pc_membro_cancelar)
        return pc

    def _pc_membro_mudou(self):
        if self._canto_membro_aberto is not None:
            self._cantos_membro[self._canto_membro_aberto[0]] = self._pc_membro.valores()
            self.j.desenhar()

    def _pc_membro_ok(self):
        if self._canto_membro_aberto is not None:
            self._cantos_membro[self._canto_membro_aberto[0]] = self._pc_membro.valores()
            self.marcar_mudanca()
        self._fechar_popup_membro()
        self.j.desenhar()

    def _pc_membro_cancelar(self):
        if self._canto_membro_aberto is not None:
            chave, antes = self._canto_membro_aberto
            if antes is None:
                self._cantos_membro.pop(chave, None)
            else:
                self._cantos_membro[chave] = antes
        self._fechar_popup_membro()
        self.j.desenhar()

    def _fechar_popup_membro(self):
        self._canto_membro_aberto = None
        pc = getattr(self, "_pc_membro", None)
        if pc is not None:
            pc.hide()

    # ---- vista -----------------------------------------------------------------------------------------------------
    def desenhar_grupos(self, pl):
        """Linhas dos outros grupos (roxo), o segmento destacado (ciano) e as bolinhas dos cantos."""
        pm, ls = self.pmb, self.linhas
        outros = [k for i, g in enumerate(pm.gr) if i != pm.gr_ativo for k in g.get("linhas", []) if k < len(ls)]
        for nome, idx, cor, w in (("membro_outros_grupos", outros, COR_OUTROS, 5),
                                  ("membro_destaque", [self._seg_destaque] if self._seg_destaque is not None
                                   and self._seg_destaque < len(ls) else [], COR_DESTAQUE, 10)):
            if idx:
                P = np.array([[ls[k]["a"], ls[k]["b"]] for k in idx], float).reshape(-1, 3)
                pl.add_mesh(pv.line_segments_from_points(P), color=cor, line_width=w, pickable=False, name=nome)
            else:
                pl.remove_actor(nome)
        aberto = self._canto_membro_aberto[0] if self._canto_membro_aberto else None
        sem, com, ativa = [], [], []
        for p, ks in self.bolinhas_membro():
            v = self.valores_canto_membro(p, ks)
            (ativa if MG.chave_ponto(p) == aberto else com if v and v["tratamento"] != "nenhum" else sem).append(p)
        for nome, pts, cor, tam in (("membro_bolas", sem, COR_BOLA, 14), ("membro_bolas_ok", com, COR_BOLA_OK, 14),
                                    ("membro_bola_ativa", ativa, COR_BOLA_ATIVA, 20)):
            if pts:
                pl.add_mesh(pv.PolyData(np.array(pts, float)), color=cor, point_size=tam,
                            render_points_as_spheres=True, pickable=False, name=nome)
            else:
                pl.remove_actor(nome)

    def previa_grupos(self, pl):
        """Prévia 3D: cada grupo com a sua configuração e os cantos aparados (bolinha ou padrão do grupo)."""
        from interface.perfil_ui import desenhar_solido, malha_perfis
        from nucleo import cantos as K
        from nucleo import esboco_geo as G
        from nucleo import perfil_3d as P
        pm, ls = self.pmb, self.linhas
        sec = pm.seletor.secao
        if not sec:
            return
        itens: dict = {}
        for i, g in enumerate(self.gr_grupos()):
            card, ang = MG.efetivo(sec, g["cardinal"], g["ang"], g.get("esp_h"), g.get("esp_v"))
            for k in g["linhas"]:
                a, b = np.asarray(ls[k]["a"], float), np.asarray(ls[k]["b"], float)
                if np.linalg.norm(b - a) > 1e-6:
                    itens[k] = [P.aneis_3d(a, b, sec, card, ang), b - a, None, None]
        for p, ks in self.bolinhas_membro():
            v = self.valores_canto_membro(p, ks)
            ks2 = [k for k in (v or {}).get("ordem", ks) if k in itens]
            if not v or v["tratamento"] == "nenhum" or len(ks2) < 2:
                continue
            pontas = {k: MG.ponta(ls[k], p) for k in ks2}
            dirs = {k: MG._dir(ls[k], p) for k in ks2}
            sol = {k: (itens[k][0], itens[k][1]) for k in ks2}
            for (k, lado), plano in K.planos_no(p, ks2, pontas, dirs, sol, v["tratamento"],
                                                float(v.get("folga", 0.0))).items():
                itens[k][2 if lado == "i" else 3] = plano
        lista = []
        for an, vet, pi, pj in itens.values():
            ai, aj = K.cortar(an, vet, pi, pj)
            lista.append((ai, vet, aj))
        card, ang = MG.efetivo(sec, pm.seletor.cardinal, pm.sp_ang.value(), pm.ck_esp_h.isChecked(),
                               pm.ck_esp_v.isChecked())
        for o in S.esboco_do_modelo(self.m)["arcos"]:               # arcos: trechos retos, sem canto
            if f"A{o['id']}" in self.sel_ext:
                for a, b in G.segmentos_arco_membro(o):
                    if np.linalg.norm(np.asarray(b) - np.asarray(a)) > 1e-6:
                        lista.append((P.aneis_3d(a, b, sec, card, ang), np.asarray(b) - np.asarray(a)))
        desenhar_solido(pl, malha_perfis(lista), "#ffb74d", arestas="#4e342e", largura=1.6, nome="previa_perfil")
