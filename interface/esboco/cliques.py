"""Cliques do esboço: colocar pontos, arrastar, cotar, selecionar e apagar."""
from __future__ import annotations
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QListWidgetItem, QMessageBox
from nucleo import esboco as S
from nucleo import esboco_cliques as C
from nucleo import esboco_geo as G
from nucleo import esboco_rel as R
from interface.esboco.util import _txt_ponto


class CliquesMixin:
    """Cliques do esboço: colocar pontos, arrastar, cotar, selecionar e apagar. (parte de ControleEsboco)."""

    def clique(self, x, y):
        if self.escolhendo:
            return self.escolher_plano(self.plano_na_tela(x, y))
        if self.membro:
            if self.clique_bolinha_membro(x, y):                         # bolinha de canto: popup do canto
                return
            k = self.linha_na_tela(x, y)
            if k is not None:
                self.pmb.mostrar_atual(k, self._linha_com_barra(k), self.m)   # perfil que a linha já tem
                self._membro_sel([i for i in self.sel if i != k] if k in self.sel else self.sel + [k])
                return
            ref = self.entidade_na_tela(x, y) if self.plano is not None else None
            if ref and ref[0] == "A" and "." not in ref:                 # arco: membro curvo (trechos retos)
                self.sel_ext = [r for r in self.sel_ext if r != ref] if ref in self.sel_ext else self.sel_ext + [ref]
                self._membro_sel(self.sel)
            return
        if self.convertendo and self.clique_fora(x, y):           # Converter: modo de escolha (cada clique converte)
            return
        kc = self.cota_na_tela(x, y) if self.ferramenta in ("selecionar", "cota") else None
        if kc is not None:                                          # clicou no valor: seleciona e arrasta a cota
            self.marco()
            self.cota_sel = kc
            self._cota_pend = []
            self.arrasto = {"cota": kc, "xy": (x, y), "mexeu": False}
            self.j.desenhar()
            return
        if self.cota_sel is not None:
            self.cota_sel = None
        if self.ferramenta == "selecionar":
            q = self.ponta_na_tela(x, y)
            if q is not None:                                         # botão apertado numa ponta: arrastar
                self.marco()
                self.arrasto = {"atual": q.copy(), "inicio": q.copy(), "xy": (x, y)}
                return
            ref = self.entidade_na_tela(x, y)
            if ref is not None:
                self.alternar_ref(ref)
            else:
                self.clique_fora(x, y)                                # linha de outro esboço: para Converter
            return
        if self.ferramenta == "cota":
            return self._clique_cota(x, y)
        if self.ferramenta in ("tesoura", "aparar"):           # Aparar: clique corta; arrastando corta o que cruzar
            return self.clique_tesoura(x, y)
        if self.ferramenta == "estender":
            return self._aparar_estender(x, y)
        r = self.ponto(x, y)
        if r is None:
            return
        if self.ferramenta in C.CLIQUES and self.ferramenta != "linha_centro":
            return self._clique_multiplo(r)
        self._ult = (r[1], r[2], self._snap_ref)
        if self.ini is None and not self.modo3d:
            self._ini_info = (r[2], self._snap_ref)
        self.colocar(r[0])

    def ponta_na_tela(self, x, y, tol_px: float = 9.0):
        """Ponta de linha do plano do esboço sob o cursor (3D) ou None."""
        p = self.plano
        pts = [ln[e] for ln in self.linhas for e in ("a", "b")
               if abs(p.distancia(ln["a"])) < 1 and abs(p.distancia(ln["b"])) < 1]
        esb = S.esboco_do_modelo(self.m)
        pts += [o["p"] for o in esb["pontos"] if abs(p.distancia(o["p"])) < 1]
        pts += [o[k] for o in esb["arcos"] if abs(p.distancia(o["c"])) < 1
                for k in (("c",) if o.get("circulo") else ("c", "a", "b"))]
        if not pts:
            return None
        d = np.linalg.norm(self._tela(pts) - np.array([x, y], float), axis=1)
        k = int(np.argmin(d))
        return np.asarray(pts[k], float) if d[k] < tol_px else None

    def arrastar(self, x, y):
        """Mouse com o botão apertado numa ponta: o ponto (e as linhas e o nó ligados nele) acompanha o cursor."""
        if "tesoura" in self.arrasto:                               # Power trim: corta o que o mouse cruzar
            return self.arrastar_tesoura(x, y)
        if "cota" in self.arrasto:                                  # arrastando a cota: muda onde ela fica
            c = S.esboco_do_modelo(self.m)["cotas"][self.arrasto["cota"]]
            q = self.plano_da_cota(c["refs"], c.get("pos")).raio(*self._raio(x, y))
            if q is None:
                return
            c["pos"] = np.asarray(q, float)
            self.arrasto["mexeu"] = True
            self.j.desenhar()
            return
        r = self.ponto(x, y, ignorar=self.arrasto["atual"])
        if r is None:
            return
        novo = self.plano.para_3d(r[0])
        if np.linalg.norm(novo - self.arrasto["atual"]) < 1e-6:
            return
        try:
            res = R.arrastar(self.m, self.arrasto["atual"], novo)   # respeita relações e cotas
        except ValueError:
            return                                                   # preso por relação/cota: não anda
        self.arrasto["atual"] = novo = np.asarray(res.get("pos", novo), float)   # linha fixa: projetado nela
        r = (self.plano.para_2d(novo), *r[1:])
        if res.get("no") is not None:
            self.arrasto["no"] = res["no"]
        self.cursor = r
        self.j.desenhar()

    def soltar(self, x, y):
        """Fim do arrasto. Sem movimento = clique: seleciona a linha."""
        a, self.arrasto = self.arrasto, None
        if a is None:
            return None
        if "tesoura" in a:
            return self.soltar_tesoura(a)
        if "cota" in a:
            if not a["mexeu"] and self.historico:
                self.historico.pop()
            else:
                self.j.modificado = True
            self.j.desenhar()
            return None
        if np.linalg.norm(a["atual"] - a["inicio"]) < 1e-6:
            if self.historico:
                self.historico.pop()                                  # não mexeu: não conta para o Ctrl+Z
            ref = self.entidade_na_tela(*a["xy"])                     # como no SOLIDWORKS: seleciona o ponto
            if ref is not None:
                self.alternar_ref(ref)
            return None
        self.j.modificado = True
        self.j.log(f"Ponto movido: {_txt_ponto(a['inicio'])} → {_txt_ponto(a['atual'])}"
                   + (f" (nó {a['no']} e as barras ligadas a ele)" if a.get("no") is not None else ""))
        if a.get("no") is not None:
            self._barras_mudaram = True
            self.j.editor.recarregar()
            self.j._modelo_mudou()
        self._lista()
        self.cursor = None
        self.j.desenhar()
        return a["atual"]

    def limpar_selecao(self):
        self.selecionar([])

    def colocar(self, uv):
        """Ponto do esboço (clicado ou digitado) para a ferramenta ativa."""
        uv = np.asarray(uv, float)
        if self.modo3d:
            return self._colocar_3d(uv)
        if self.ini is None:
            self.ini = uv
            self.j.desenhar()
            return None
        self.marco()
        novas = []
        cons = self.pe.ck_construcao.isChecked()
        auto = []
        if self.ferramenta == "retangulo":
            try:
                ls = G.retangulo_canto(self.m, self.plano, self.ini, uv, construcao=cons)
            except ValueError:
                self.historico.pop()
                return None
            novas = [self.linhas.index(o) for o in ls]
            self.ini = None
        else:
            centro = self.ferramenta == "linha_centro"
            k = S.adicionar_linha(self.m, self.plano.para_3d(self.ini), self.plano.para_3d(uv), self.plano.nome,
                                  construcao=cons or centro, centro=centro)
            if k is not None:
                novas.append(k)
                ref = f"L{self.linhas[k]['id']}"
                rel, enc, sref = getattr(self, "_ult", ("", "", None))
                auto = C.relacoes_automaticas(enc, rel, "b", ref, sref)
                if self._ini_info is not None:
                    auto += [a for a in C.relacoes_automaticas(self._ini_info[0], "", "a", ref, self._ini_info[1])]
            self._ini_info = None
            self._ult = ("", "", None)
            self.ini = uv
        if novas:
            self._relacoes_auto(auto)
            pontas = {tuple(self.linhas[k][e]) for k in novas for e in ("a", "b")}
            lig = sum(S.ligar_ponto(self.m, q) for q in pontas if not self.linhas[novas[0]].get("construcao"))
            if lig:
                self.j.log(f"Esboço: linha ligada no meio de {lig} outra(s) (a outra foi dividida no ponto).")
            self.j.modificado = True
            self._lista()
        self.j.desenhar()
        return novas

    def _colocar_3d(self, uv):
        q3 = self._snap3d if self._snap3d is not None else self.plano.para_3d(uv)
        self._snap3d = None
        if self.ini3d is None:
            self.ini3d = np.asarray(q3, float)
            self._ancorar()
            self.j.desenhar()
            return None
        self.marco()
        novas = []
        if self.ferramenta == "retangulo":
            try:
                pares = S.retangulo(self.plano, self.ini, self.plano.para_2d(q3))
            except ValueError:
                return None
            self.ini3d = None
        else:
            pares = [(self.ini3d, q3)]
            self.ini3d = np.asarray(q3, float)
        for a, b in pares:
            k = S.adicionar_linha(self.m, a, b, S.ESBOCO_3D)
            if k is not None:
                novas.append(k)
        self._ancorar()
        if novas:
            for q in {tuple(self.linhas[k][e]) for k in novas for e in ("a", "b")}:
                S.ligar_ponto(self.m, q)
            self.j.modificado = True
            self._lista()
        self.j.desenhar()
        return novas

    def comecar_em(self, uv):
        self.ini = np.asarray(uv, float)
        self.j.desenhar()

    def inserir_digitado(self):
        if not self.ativo or self.ferramenta not in ("linha", "retangulo"):
            self.usar("linha")
        if self.ini is None:
            self.ini = np.array([self.pe.sp_u0.value(), self.pe.sp_v0.value()])
        if self.pe.rb_polar.isChecked() and self.ferramenta == "linha":
            uv = S.ponto_digitado(self.ini, comprimento=self.pe.sp_comp.value(), angulo=self.pe.sp_ang.value())
        else:
            uv = S.ponto_digitado(self.ini, du=self.pe.sp_du.value(), dv=self.pe.sp_dv.value())
        return self.colocar(uv)

    def fim_cadeia(self):
        self.ini = self.ini3d = None
        self.pts, self.tang, self._cota_pend = [], None, []
        self.j.desenhar()

    def cotar(self, k: int, comprimento: float | None = None, angulo: float | None = None, ref: int | None = None):
        """Cota inteligente: a linha k passa a ter o comprimento e/ou o ângulo dados (nucleo.esboco.cotar_linha)."""
        ln = self.linhas[k]
        if ln["perfil"]:
            QMessageBox.information(self.j, "Cota inteligente",
                                    f"A linha L{k + 1} já é membro ({ln['perfil']}): as barras não acompanham a cota. "
                                    "Apague o membro (aba Barras) ou desenhe outra linha.")
            return False
        self.marco()
        try:
            S.cotar_linha(self.m, self.plano, k, comprimento, angulo, ref)
        except ValueError as e:
            self.historico.pop()
            QMessageBox.information(self.j, "Cota inteligente", str(e))
            return False
        partes = ([f"{comprimento:g} mm"] if comprimento is not None else []) + \
                 ([f"{angulo:g}°" + (f" com L{ref + 1}" if ref is not None else "")] if angulo is not None else [])
        self.j.log(f"Cota: L{k + 1} = {', '.join(partes)}")
        self.j.modificado = True
        self._lista()
        self.j.desenhar()
        return True

    def selecionar(self, idx, ext: list[str] | None = None):
        self.sel = sorted(set(idx))
        if ext is not None:
            self.sel_ext = list(ext)
        elif not idx:
            self.sel_ext = []
        lst = self.pe.lista
        lst.blockSignals(True)
        for r in range(lst.count()):
            lst.item(r).setSelected(lst.item(r).data(Qt.UserRole) in self.sel)
        lst.blockSignals(False)
        self._painel_rel()
        self.j.desenhar()

    def _lista_mudou(self):
        self.sel = sorted(it.data(Qt.UserRole) for it in self.pe.lista.selectedItems())
        self._painel_rel()
        self.j.desenhar()

    def _lista(self):
        lst = self.pe.lista
        lst.blockSignals(True)
        lst.clear()
        for k, ln in enumerate(self.linhas):
            L = np.linalg.norm(ln["b"] - ln["a"])
            it = QListWidgetItem(f"L{k + 1}  {L:.0f} mm  {ln['perfil'] or '(sem perfil)'}  — "
                                 f"{_txt_ponto(ln['a'])} → {_txt_ponto(ln['b'])}")
            it.setData(Qt.UserRole, k)
            it.setToolTip(ln["plano"] or "")
            lst.addItem(it)
            it.setSelected(k in self.sel)
        lst.blockSignals(False)
        self._painel_rel()

    def apagar_selecionadas(self):
        if self.cota_sel is not None:
            k, self.cota_sel = self.cota_sel, None
            self.marco()
            R.remover_cota(self.m, k)
            self._depois_de_mudar("Cota apagada.")
            return 1
        ext = [x for x in self.sel_ext if x[0] in "AP" and "." not in x]
        if not self.sel and not ext:
            return 0
        self.marco()
        e = S.esboco_do_modelo(self.m)
        for x in ext:
            o = R.entidade(e, x)
            if o is not None:
                e["arcos" if x[0] == "A" else "pontos"].remove(o)
        R.limpar_referencias(e)
        self.sel_ext = []
        r = S.remover_linhas(self.m, self.sel, apagar_barras=True) if self.sel else {"linhas": 0, "barras": []}
        n = r["linhas"] + len(ext)
        self.j.log(f"Esboço: {n} linha(s) apagada(s)" + (f" e {len(r['barras'])} barra(s) do modelo"
                                                          if r["barras"] else ""))
        self.sel = []
        self.j.modificado = True
        if r["barras"]:
            self._barras_mudaram = True
            self.j.editor.recarregar()
            self.j._modelo_mudou(desenhar=False)
        self._lista()
        self.j.desenhar()
        return n
