"""Ferramentas de soldagem na vista, como os Weldments do SOLIDWORKS: Aparar/Estender, Tampa de extremidade, Reforço,
Cordão de solda, Corte extrudado, Furo e Chanfro. Botão → cliques na vista (barra, nó ou chapa) → PropertyManager com
os parâmetros → ✓ aplica (com desfazer), ✗/Esc cancela."""
from __future__ import annotations

import numpy as np

from nucleo import acessorios as ACC
from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo.chapa_recursos import FUROS_ISO273

_ESP = (0.5, 500.0, " mm", 1)
CONF = {
    "aparar": ("Aparar/Estender", "Clique na barra que muda (a ponta mais perto do limite anda até ele) e depois na "
               "barra-limite. Repita para outras; ✓ ou Esc termina.", []),
    "aparar_perfil": ("Aparar/Estender", "clique nos perfis a aparar e depois no limite (face, plano ou perfis).",
                      []),                                      # painel próprio: acoes_aparo / painel_aparo
    "tampa": ("Tampa de extremidade", "Clique na barra, perto da ponta que leva a tampa.",
              [("espessura", "Espessura", "num", 6.0, _ESP),
               ("direcao", "Direção", "opcao", "fora", {"fora": "Para fora", "dentro": "Para dentro"}),
               ("recuo", "Recuo", "num", 0.0, (0.0, 500.0, " mm", 1))]),
    "reforco": ("Reforço", "Clique no nó do canto ou nas duas barras.", []),      # campos: acoes_reforco
    "solda": ("Cordão de solda", "Clique no nó onde as barras se encontram: o cordão contorna a ponta da 2ª barra.",
              [("perna", "Perna do filete", "num", 6.0, (1.0, 100.0, " mm", 1))]),
    "corte": ("Corte extrudado", "Clique na chapa e escolha o esboço com os contornos do corte (paralelo à chapa; o "
              "corte atravessa toda a espessura).", [("esboco", "Esboço do corte", "opcao", None, {})]),
    "furo": ("Furo", "Clique na face da chapa: abre um esboço nela para posicionar os furos (Hole Wizard).",
             [("parafuso", "Parafuso", "opcao", "M20", {**{k: f"{k} — furo {v:g} mm" for k, v in FUROS_ISO273.items()},
                                                         "outro": "Outro diâmetro"}),
              ("diametro", "Diâmetro do furo", "num", 22.0, (1.0, 500.0, " mm", 1))]),
    "chanfro": ("Chanfro", "Clique nos cantos da chapa (cada clique, um canto).",
                [("d", "Distância", "num", 20.0, (0.5, 1000.0, " mm", 1))]),
}


MODOS_TRELICA = ("trelica", "torre", "andaime", "envolve", "plataforma", "pegaviga", "guardacorpo", "contrav", "mao",
                 "combinar", "cabo", "tubo", "remover_tubo", "incluir_tubo")  # acoes_trelica/tubos


class AcoesSoldagemMixin:
    """Ferramentas de soldagem. (parte de ControleEsboco)."""

    ferr_solda = None

    def iniciar_solda(self, modo: str) -> bool:
        j = self.j
        if not j.proj:
            j.novo()
        if self.ativo:
            self.sair(True)
        if self.escolhendo_canto:
            self.sair_canto()
        self.fechar_solda()
        if self.chapa_pm:
            self.fechar_chapa()
        self.ferr_solda, self._fs, self._fs_pts = modo, {}, []
        titulo, ajuda, campos = CONF[modo]
        if modo in MODOS_TRELICA:
            self._carregar_trelica(modo)
        elif modo == "reforco":
            self.carregar_reforco()
        elif modo == "aparar_perfil":
            self.carregar_aparo()
        else:
            self.pfs.carregar(titulo, ajuda, campos)
        if j.pilha.indexOf(self.area_pfs) < 0:
            j.pilha.addWidget(self.area_pfs)
        j.pilha.setCurrentWidget(self.area_pfs)
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        j.canto.mostrar("soldagem")
        j.log(f"{titulo}: {ajuda}")
        j.desenhar()
        return True

    # ---- cliques ------------------------------------------------------------------------------------------------
    def _tela(self, p):
        ren = self.j.vista.renderer
        ren.SetWorldPoint(*np.asarray(p, float), 1.0)
        ren.WorldToDisplay()
        return np.array(ren.GetDisplayPoint()[:2])

    def _chapa_no_clique(self, x, y):
        from nucleo.esboco_face import face_no_raio
        r0, r1 = self._raio(x, y)
        achou = face_no_raio(self.m, r0, r1)
        if achou is None:
            return None, None
        nome = achou[1]["nome"].split(" — ")[0]
        c = next((c for c in CH.lista(self.m.esboco) if c["nome"] == nome), None)
        return c, np.asarray(r0, float) + achou[0] * (np.asarray(r1, float) - np.asarray(r0, float))

    def clique_solda(self, x, y) -> bool:
        j, m, modo = self.j, self.m, self.ferr_solda
        if modo in MODOS_TRELICA:
            return self.clique_trelica(x, y)
        if modo == "aparar_perfil":
            return self.clique_aparo(x, y)
        if modo in ("aparar", "tampa"):
            f = j.entidade_na_tela(x, y, "barras")
            if f is None:
                return False
            if modo == "tampa":
                b = m.barras[f]
                ds = [np.linalg.norm(self._tela(m.juntas[b[k]]) - [x, y]) for k in ("i", "j")]
                self._fs = {"barra": f, "ponta": "i" if ds[0] <= ds[1] else "j"}
                self._fs_pts = [m.juntas[b[self._fs["ponta"]]]]
                self.pfs.definir_sel(f"Barra {f}, ponta {self._fs['ponta'].upper()} ({b['secao']})")
            elif "barra" not in self._fs:
                self._fs, self._fs_pts = {"barra": f}, [0.5 * (m.juntas[m.barras[f]["i"]] + m.juntas[m.barras[f]["j"]])]
                self.pfs.definir_sel(f"Barra {f} — agora clique na barra-limite")
            else:
                self._aparar(self._fs["barra"], f)
            j.desenhar()
            return True
        if modo == "reforco":
            return self.clique_reforco(x, y)
        if modo == "solda":
            from nucleo.cantos import barras_no
            no = j.entidade_na_tela(x, y, "nos")
            bs = [f for f, _ in barras_no(m, no)] if no is not None else []
            if len(bs) < 2:
                j.log(f"{CONF[modo][0]}: clique num nó onde chegam duas barras.")
                return False
            self._fs, self._fs_pts = {"no": no, "barras": bs[:2]}, [m.juntas[no]]
            self.pfs.definir_sel(f"Nó {no}: barras {bs[0]} e {bs[1]}" + (f" (de {len(bs)})" if len(bs) > 2 else ""))
            j.desenhar()
            return True
        c, p = self._chapa_no_clique(x, y)
        if c is None or (self._fs.get("chapa") not in (None, c["nome"])):
            j.log(f"{CONF[modo][0]}: clique numa chapa" + (f" ({self._fs['chapa']})." if self._fs.get("chapa") else "."))
            return False
        self._fs["chapa"] = c["nome"]
        if modo == "corte":
            outros = {n: n for n in (x["nome"] for x in m.esboco.get("esbocos", [])) if n != c["esboco"]}
            vals = self.pfs.valores()
            titulo, ajuda, _ = CONF[modo]
            self.pfs.carregar(titulo, ajuda, [("esboco", "Esboço do corte", "opcao", vals.get("esboco"), outros)],
                              f"{c['nome']} (esboço {c['esboco'] or 'das barras'})")
        elif modo == "furo":                                 # Hole Wizard: esboço na face clicada
            return self.abrir_furo_na_face(c, x, y, self.pfs.valores().get("diametro") or 22.0)
        else:
            from nucleo.chapa_recursos import canto_mais_perto
            P, _ = CH.malha_solido(m, c)
            v = canto_mais_perto(m, c, p, max(20.0, 0.05 * float(np.ptp(P, axis=0).max())) if len(P) else 50.0)
            if v is None:
                j.log("Chanfro: clique mais perto de um canto da chapa.")
                return False
            self._fs_pts.append(v)
            self.pfs.definir_sel(f"{c['nome']}: {len(self._fs_pts)} canto(s)")
        j.desenhar()
        return True

    def _aparar(self, f, limite):
        from nucleo.aparar import aparar_estender
        j = self.j
        j.marco()
        try:
            r = aparar_estender(self.m, f, limite)
        except ValueError as ex:
            j.log(f"Aparar/Estender: {ex}.")
        else:
            j.log(f"Barra {f}: ponta {r['ponta'].upper()} {'alongada' if r['delta'] >= 0 else 'encurtada'} "
                  f"{abs(r['delta']):.1f} mm até a barra {limite}.")
            j.editor.recarregar()
            j._modelo_mudou()
        self._fs, self._fs_pts = {}, []
        self.pfs.definir_sel("— clique na barra que muda")

    # ---- ✓ / ✗ --------------------------------------------------------------------------------------------------
    def aplicar_solda(self, fechar: bool = True) -> bool:
        """✓ (fechar=True) ou Recarregar (fechar=False: o painel fica aberto editando o que foi criado)."""
        modo = self.ferr_solda
        if modo is None:
            return False
        if modo in MODOS_TRELICA:
            if not self.aplicar_trelica():
                return False
            self._fechar_pm_solda()
            self.j.editor.recarregar()
            self.j._modelo_mudou()
            return True
        j, m, v = self.j, self.m, self.pfs.valores()
        e = S.esboco_do_modelo(m)
        fs = self._fs
        try:
            if modo == "aparar":
                pass
            elif modo == "aparar_perfil":
                if not self.aplicar_aparo():
                    return False
            elif modo == "tampa" and fs:
                j.marco()
                a = ACC.tampa(m, e, fs["barra"], fs["ponta"], v["espessura"], v["direcao"], v["recuo"],
                              nome=fs.get("editando"))
                fs["editando"] = a["nome"]
                j.log(f"{a['nome']}: {v['espessura']:g} mm na ponta {fs['ponta'].upper()} da barra {fs['barra']}.")
            elif modo == "reforco":
                if not self.aplicar_reforco():
                    return False
            elif modo == "solda" and fs:
                j.marco()
                a = ACC.solda(m, e, fs["no"], fs["barras"], v["perna"], nome=fs.get("editando"))
                fs["editando"] = a["nome"]
                L = ACC.comprimento_solda(m, a)
                j.log(f"{a['nome']}: filete {v['perna']:g} mm (garganta {0.707 * v['perna']:.1f} mm), {L:.0f} mm.")
            elif modo in ("corte", "furo", "chanfro") and fs.get("chapa"):
                c = next(x for x in CH.lista(e) if x["nome"] == fs["chapa"])
                if modo == "corte" and not v.get("esboco"):
                    j.log("Corte extrudado: escolha o esboço do corte.")
                    return False
                j.marco()
                chave = {"corte": "cortes", "furo": "furos_assist", "chanfro": "chanfros"}[modo]
                antes = list(c.get(chave) or [])[:fs.get("n_antes")]    # Recarregar de novo: troca, não repete
                fs["n_antes"] = len(antes)
                if modo == "corte":
                    c["cortes"] = antes + [v["esboco"]]
                else:
                    d = v["diametro"] if modo == "furo" else v["d"]
                    c[chave] = antes + [[*map(float, p), float(d)] for p in self._fs_pts]
                CH.reconstruir(m, c["nome"])
                j.log(f"{c['nome']}: {CONF[modo][0].lower()} aplicado.")
            else:
                j.log(f"{CONF[modo][0]}: selecione na vista primeiro (Esc cancela).")
                return False
        except ValueError as ex:
            j.log(f"{CONF[modo][0]}: {ex}.")
            return False
        if fechar:
            self._fechar_pm_solda()
        j.editor.recarregar()
        j._modelo_mudou()
        return True

    def _fs_mudou(self):
        """Furo: escolher o parafuso põe o diâmetro do furo de passagem (ISO 273). Treliça/torre: prévia acompanha."""
        if self.ferr_solda in MODOS_TRELICA:
            self.campos_trelica()
            self.redesenhar_previa()
        elif self.ferr_solda in ("corte", "chanfro", "tampa"):
            self.j.desenhar()                               # prévia acompanha
        elif self.ferr_solda == "aparar_perfil":          # prévia: perfis aparados/estendidos ao vivo
            self._listas_aparo()
            self.previa_aparo()
        elif self.ferr_solda == "reforco":                # prévia acompanha cada valor
            self.habilitar_campos_reforco()
            self.j.desenhar()
        elif self.ferr_solda == "furo":
            d = FUROS_ISO273.get(self.pfs.valores().get("parafuso"))
            if d is not None and abs(self.pfs.valores()["diametro"] - d) > 1e-9:
                w = self.pfs.campos["diametro"]
                w.blockSignals(True)
                w.setValue(d)
                w.blockSignals(False)
            self.j.desenhar()

    def redesenhar_previa(self):
        """Campo mudado numa ferramenta de andaime/treliça/tubo: refaz SÓ a prévia (atores com nome, que se trocam
        sozinhos) em vez da vista inteira — 0,4–0,6 s por campo no andaime de 6 900 barras (18/dez). Com a 2ª vista
        aberta, fora do painel ou com j.desenhar trocado (recarregar.sem_desenhar), vai por j.desenhar como antes."""
        j = self.j
        pl = getattr(j, "vista", None)
        if self.ferr_solda not in MODOS_TRELICA or pl is None or getattr(j, "vista2", None) is not None \
                or not getattr(j, "proj", None) or "desenhar" in vars(j):
            j.desenhar()
            return
        cam = pl.camera_position
        self.desenhar_tubo_novo(pl)
        self.desenhar_trelica(pl)
        pl.camera_position = cam
        pl.render()

    def fechar_solda(self):
        if self.ferr_solda is not None:
            ref = set(self._fs.get("linhas_ref", []))         # base copiada das barras e cancelada: sai do esboço
            if ref:
                e = S.esboco_do_modelo(self.m)
                e["linhas"][:] = [ln for ln in e["linhas"] if ln["id"] not in ref]
            self._fechar_pm_solda()
            self.j.desenhar()

    def _fechar_pm_solda(self):
        if self.ferr_solda == "aparar_perfil":
            self.limpar_previa_aparo()                      # ✗: a feature editada volta; ✓: já gravada
            self.pfs.usar_extra(None)
        self.ferr_solda, self._fs, self._fs_pts = None, {}, []
        self.j.canto.mostrar(None)
        self.j.pilha.setCurrentIndex(0)

    def texto_lista_soldas(self) -> str:
        ls = ACC.lista_soldas(self.m)
        if not ls:
            return "Nenhum cordão de solda no modelo (aba 2 Perfil › Cordão de solda)."
        linhas = [f"{s['nome']}: nó {s['no']}, barras {s['barras'][0]}–{s['barras'][1]}, filete {s['perna']:g} mm "
                  f"(garganta {s['garganta']:g} mm), {s['comprimento']:.0f} mm, {s['massa']:.3f} kg" for s in ls]
        tot = sum(s["comprimento"] for s in ls)
        return "\n".join(linhas + [f"Total: {tot:.0f} mm de solda, {sum(s['massa'] for s in ls):.3f} kg"])

    def mostrar_lista_soldas(self):
        from PySide6.QtWidgets import QMessageBox
        txt = self.texto_lista_soldas()
        self.j.log("Lista de soldas:\n" + txt)
        if not getattr(self.j, "_fora_da_tela", False):
            QMessageBox.information(self.j, "Lista de soldas", txt)
