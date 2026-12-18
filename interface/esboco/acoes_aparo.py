"""Aparar/Estender de perfil na interface (Trim/Extend dos Weldments do SOLIDWORKS, 18/dez): botão da aba 2 Perfil →
PropertyManager (painel das ferramentas de soldagem + painel_aparo.GruposAparo) → cliques na vista (na linha ou no
SÓLIDO do perfil) enchem a caixa ativa — Corpos a aparar ou Limite de corte (face de perfil, plano de referência,
face de chapa, ou perfis) → a prévia corta/alonga os sólidos ao vivo → ✓ / Recarregar grava a feature
(nucleo.aparar_perfil) com desfazer; ✗ volta tudo. A feature fica na árvore (duplo clique reabre e edita)."""
from __future__ import annotations

import copy

import numpy as np
import pyvista as pv

from nucleo import aparar_perfil as AP
from nucleo import esboco as S

AJUDA = ("Escolha o tipo de canto, clique nos perfis a aparar e depois (caixa Limite de corte) no limite: face de um "
         "perfil, plano ou face de chapa — ou perfis, com Corpos. ✓ grava; Recarregar aplica sem fechar.")
COR_LIMITE = "#d81b60"                     # caixa/limite do SOLIDWORKS: rosa


class AcoesAparoMixin:
    """Aparar/Estender de perfil. (parte de ControleEsboco)."""

    def painel_aparo(self):
        """Os grupos do painel (criados na 1ª vez)."""
        w = getattr(self, "_grupos_aparo", None)
        if w is None:
            from interface.esboco.painel_aparo import GruposAparo
            w = self._grupos_aparo = GruposAparo()
            w.mudou.connect(self.pfs.mudou.emit)              # prévia + Recarregar aceso (_fs_mudou, marcar_mudanca)
            w.alvo_mudou.connect(lambda _: self._texto_sel_aparo())
        return w

    def carregar_aparo(self, a: dict | None = None):
        """Abre o painel vazio (nova feature) ou com a feature `a` (editar)."""
        m = self.m
        w = self.painel_aparo()
        self.pfs.carregar("Aparar/Estender" + (f" — editar {a['nome']}" if a else ""), AJUDA, [])
        self.pfs.usar_extra(w)
        w.carregar(a)
        fs = {"corpos": [], "limites": [], "plano": None}
        if a is not None:
            perto = AP._perto_de_limites(m, a)
            fs["corpos"] = [f for f in (AP.achar(m, r, perto) for r in a["corpos"]) if f is not None]
            fs["limites"] = [g for g in (AP.achar(m, r) for r in a.get("limites", [])) if g is not None]
            fs["plano"] = copy.deepcopy(a.get("plano"))
            fs["editando"], fs["original"] = a["nome"], copy.deepcopy(a)
        self._fs = {**fs, "barras": list(fs["corpos"])}
        self._fs_pts = []
        self._listas_aparo()

    def editar_aparo(self, nome: str) -> bool:
        """Árvore (duplo clique / Editar): reabre a feature no painel."""
        a = AP.por_nome(S.esboco_do_modelo(self.m), nome)
        if a is None:
            return False
        self.iniciar_solda("aparar_perfil")
        self.carregar_aparo(a)
        self.j.desenhar()
        return True

    # ---- listas / texto ---------------------------------------------------------------------------------------------
    def _nome_barra(self, f) -> str:
        m = self.m
        return f"Barra {m.rotulos.get('barras', {}).get(f, f)} ({m.barras[f].get('secao', '?')})"

    def _listas_aparo(self):
        fs, w = self._fs, self.painel_aparo()
        lim = [self._nome_barra(g) for g in fs["limites"] if g in self.m.barras] if w.modo() == "corpos" else \
            ([fs["plano"]["ref"]] if fs.get("plano") else [])
        w.mostrar_listas([self._nome_barra(f) for f in fs["corpos"] if f in self.m.barras], lim)
        self._texto_sel_aparo()

    def _texto_sel_aparo(self):
        w, fs = self.painel_aparo(), self._fs
        if self.ferr_solda != "aparar_perfil":
            return
        alvo = "corpos a aparar" if w.alvo == "corpos" else \
            ("perfis-limite" if w.modo() == "corpos" else "face, plano ou face de chapa do limite")
        self.pfs.definir_sel(f"{len(fs.get('corpos', []))} corpo(s); limite: "
                             f"{'—' if not (fs.get('limites') or fs.get('plano')) else 'escolhido'}. "
                             f"Clique agora: {alvo}.")

    # ---- cliques ---------------------------------------------------------------------------------------------------
    def clique_aparo(self, x, y) -> bool:
        """Clique na vista: perfil (linha ou sólido) entra/sai da caixa ativa; Face/plano: face, plano ou chapa."""
        from nucleo.perfil_raio import perfil_no_raio
        m, w, fs = self.m, self.painel_aparo(), self._fs
        r0, r1 = self._raio(x, y)
        hit = perfil_no_raio(m, r0, r1)
        f = hit["barra"] if hit else self.j.entidade_na_tela(x, y, "barras")
        if w.alvo == "limite" and w.modo() == "plano":
            pl = self._plano_clicado(r0, r1, hit)
            if pl is None:
                self.j.log("Aparar/Estender: clique numa face de perfil, num plano ou numa chapa.")
                return False
            fs["plano"] = pl
        else:
            if f is None:
                self.j.log("Aparar/Estender: clique num perfil (linha ou sólido).")
                return False
            caixa = fs["corpos"] if w.alvo == "corpos" else fs["limites"]
            outra = fs["limites"] if w.alvo == "corpos" else fs["corpos"]
            if f in caixa:
                caixa.remove(f)
            else:
                if f in outra:
                    outra.remove(f)
                caixa.append(f)
            fs["barras"] = list(fs["corpos"])
            if w.alvo == "corpos" and w.tipo() != "fim" and len(fs["corpos"]) == 1:
                w.definir_alvo("limite")                       # meia-esquadria/topo: 1 corpo, agora o limite
        self._listas_aparo()
        self.previa_aparo()
        return True

    def _plano_clicado(self, r0, r1, hit) -> dict | None:
        """Limite Face/plano: a face de perfil, de chapa ou o plano de referência mais perto do olho."""
        from nucleo.arvore_modelo import plano_no_raio
        from nucleo.esboco_face import face_no_raio
        m = self.m
        d = np.asarray(r1, float) - np.asarray(r0, float)
        opc = []
        if hit is not None:
            opc.append((hit["t"] / np.linalg.norm(d), {"o": hit["ponto"], "n": hit["normal"], "barra": hit["barra"],
                                                       "ref": f"Face de {self._nome_barra(hit['barra'])}"}))
        ch = face_no_raio(m, r0, r1)
        if ch is not None:
            opc.append((ch[0], {"o": ch[1]["origem"], "n": ch[1]["normal"], "barra": None,
                                "ref": f"Face {ch[1]['nome']}"}))
        if not opc:
            nome = plano_no_raio(m, r0, r1)
            p = next((q for q in S.planos_do_modelo(m) if q.nome == nome), None) if nome else None
            if p is not None:
                opc.append((0.0, {"o": p.origem, "n": p.normal, "barra": None, "ref": f"Plano {p.nome}"}))
        if not opc:
            return None
        pl = min(opc, key=lambda x: x[0])[1]
        return {**pl, "o": [float(v) for v in pl["o"]], "n": [float(v) for v in pl["n"]]}

    # ---- prévia / gravar ---------------------------------------------------------------------------------------------
    def _feature_aparo(self) -> dict:
        """Feature com o que está no painel (ValueError se falta algo). Editando: os corpos que já estavam guardam o
        eixo original (excluir/editar volta o comprimento certo)."""
        m, fs, v = self.m, self._fs, self.painel_aparo().valores()
        a = AP.montar(m, v["tipo"], [f for f in fs["corpos"] if f in m.barras], v["modo"],
                      [g for g in fs["limites"] if g in m.barras], fs.get("plano"), v["estender"], v["folga"],
                      nome=fs.get("editando"))
        orig = fs.get("original")
        if orig:
            refs = {}
            for r in orig["corpos"] + orig.get("limites", []):
                for g in AP.candidatas(m, r):
                    refs.setdefault(g, r)
            a["corpos"] = [copy.deepcopy(refs.get(r["barra"], r)) for r in a["corpos"]]
            a["limites"] = [copy.deepcopy(refs.get(r["barra"], r)) for r in a["limites"]]
        return a

    def limpar_previa_aparo(self):
        """Tira a prévia do esboço e mostra de novo a feature que está sendo editada."""
        lst = AP.lista(S.esboco_do_modelo(self.m))
        lst[:] = [a for a in lst if not a.get("_previa")]
        for a in lst:
            a.pop("_oculto", None)

    def previa_aparo(self, desenhar: bool = True):
        """Prévia: a feature do painel entra no esboço marcada "_previa" (a vista corta os sólidos; não vai para o
        arquivo nem para o modelo de análise). Editando, a gravada fica no lugar marcada "_oculto" (sem corte na
        vista; salvar com o painel aberto ainda grava ela)."""
        self.limpar_previa_aparo()
        e = S.esboco_do_modelo(self.m)
        if self.painel_aparo().valores()["previa"]:
            try:
                a = self._feature_aparo()
            except ValueError:
                a = None
            if a is not None:
                lst = AP.lista(e)
                orig = AP.por_nome(e, a["nome"]) if a["nome"] else None
                if orig is not None:
                    orig["_oculto"] = True
                lst.insert(len(lst) if orig is None else lst.index(orig) + 1,
                           {**a, "nome": a["nome"] or "_previa", "_previa": True})
        if desenhar:
            self.j.desenhar()

    def aplicar_aparo(self) -> bool:
        """✓ / Recarregar: grava (ou troca a que está sendo editada) com desfazer."""
        j, fs = self.j, self._fs
        self.limpar_previa_aparo()
        try:
            a = self._feature_aparo()
        except ValueError as ex:
            j.log(f"Aparar/Estender: {ex}.")
            self.previa_aparo(desenhar=False)
            return False
        j.marco()
        a, avisos = AP.gravar(self.m, S.esboco_do_modelo(self.m), a)
        fs["editando"], fs["original"] = a["nome"], copy.deepcopy(a)
        fs["corpos"] = [f for f in (AP.achar(self.m, r, AP._perto_de_limites(self.m, a)) for r in a["corpos"])
                        if f is not None]
        fs["limites"] = [g for g in (AP.achar(self.m, r) for r in a["limites"]) if g is not None]
        fs["barras"] = list(fs["corpos"])
        j.log(f"{AP.texto(a)}." + (" Avisos: " + "; ".join(avisos) + "." if avisos else ""))
        self._listas_aparo()
        return True

    def excluir_aparo(self, nome: str) -> bool:
        """Árvore (Del): exclui a feature — as pontas voltam ao comprimento original (com desfazer)."""
        e = S.esboco_do_modelo(self.m)
        if AP.por_nome(e, nome) is None:
            return False
        self.j.marco()
        AP.remover(self.m, e, nome)
        self.j.log(f"{nome} excluído: os perfis voltaram ao comprimento de antes.")
        return True

    # ---- vista -------------------------------------------------------------------------------------------------------
    def desenhar_limites_aparo(self, pl):
        """Limite escolhido em rosa (como a caixa do SOLIDWORKS): perfis-limite engrossados ou um quadrado no plano."""
        fs, m = self._fs or {}, self.m
        for nome in ("aparo_lim", "aparo_plano"):
            pl.remove_actor(nome)
        if self.ferr_solda != "aparar_perfil":
            return
        w = self.painel_aparo()
        if w.modo() == "corpos":
            gs = [g for g in fs.get("limites", []) if g in m.barras]
            if gs:
                segs = np.array([(m.juntas[m.barras[g]["i"]], m.juntas[m.barras[g]["j"]]) for g in gs],
                                float).reshape(-1, 3)
                pl.add_mesh(pv.line_segments_from_points(segs), color=COR_LIMITE, line_width=7, pickable=False,
                            name="aparo_lim", reset_camera=False)
        elif fs.get("plano"):
            o, n = np.asarray(fs["plano"]["o"], float), np.asarray(fs["plano"]["n"], float)
            tam = 300.0
            if m.juntas:
                P = np.array(list(m.juntas.values()), float)
                tam = max(150.0, 0.15 * float(np.ptp(P, axis=0).max()))
            pl.add_mesh(pv.Plane(center=o, direction=n, i_size=tam, j_size=tam), color=COR_LIMITE, opacity=0.35,
                        pickable=False, name="aparo_plano", reset_camera=False)
