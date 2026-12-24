"""Pega viga na vista (pedido de 17/dez): botão "Pega viga" da aba 3 Treliça e pau de carga → clique na viga de aço
(perfil I/H/W/U que já está no modelo; um pedaço de viga partida vale a viga inteira) → PropertyManager com o lado
(embaixo da mesa de baixo ou em cima da de cima), transversais partidas na alma ou inteiras, trecho da viga,
quantidade (ou encher o trecho) e espaçamento das transversais, pontas além da mesa (a fileira de dentro pode ter
outra), feixes por papel, folgas, longarinas (quantidade, lado, posição, por fora ou na fileira de dentro),
montantes ao lado da mesa (grelha trava-viga — nucleo/pega_viga_grelha.py), largura do grampo de viga, ligação do
grampo, o tubo e "Outras peças" (abraçadeira onde cruza outra feature — a Mão francesa ancora nesses tubos). A prévia
(verde) acompanha cada valor, com os grampos
(bolinhas laranja) e os tubos que batem no perfil em vermelho; o texto diz o que vai ser criado e os avisos (colisão,
sem espaço para o grampo). ✓ cria a feature (nucleo/trelica3d.py, tipo "pegaviga" — nucleo/pega_viga.py) com as
abraçadeiras do andaime e os grampos (links até a viga). Clicar num tubo dela abre a feature para editar; editando, o
clique marca o tubo (Delete tira).

Mixin colocado ANTES de AcoesPlataformaMixin em ControleEsboco: com a ferramenta "pegaviga" responde aqui; nas outras
passa adiante (super)."""
from __future__ import annotations

import numpy as np
import pyvista as pv

from interface.esboco.acoes_soldagem import CONF
from interface.esboco.acoes_trelica import TIPOS
from nucleo import andaime as A
from nucleo import ligar_features as LF
from nucleo import pega_viga as PV
from nucleo import pega_viga_conf as PVC
from nucleo import pega_viga_grelha as PG
from nucleo import trelica3d as T3

MODO = PV.TIPO
P = PV.PADRAO
_MM = (0.0, 1e5, " mm", 1)
_N = (1.0, 20.0, "", 0)
INTEIROS = ("pv_n", "pv_long_n", "pv_n_fora", "pv_n_dentro", "pv_n_long", "pv_n_mont")
MONT = ("pv_n_mont", "pv_mont_L", "pv_mont_ext", "pv_mont_y", "pv_mont_dx")
VIGA = ("pv_ax", "pv_ay", "pv_az", "pv_bx", "pv_by", "pv_bz", "pv_secao", "pv_forma", "pv_d", "pv_bf", "pv_tf", "pv_tw",
        "pv_ang", "pv_card")                          # a viga: vem do clique (ou da feature), não do painel
CAMPOS = [
    ("pv_lado", "Lado da viga", "opcao", P["pv_lado"], PV.LADOS),
    ("pv_modo", "Transversais", "opcao", P["pv_modo"], PV.MODOS),
    ("pv_ini", "Trecho: início (da ponta i)", "num", P["pv_ini"], (0.0, 1e6, " mm", 1)),
    ("pv_fim", "Trecho: fim (0 = até o fim)", "num", P["pv_fim"], (0.0, 1e6, " mm", 1)),
    ("pv_n", "Quantidade de transversais (0 = encher o trecho)", "num", P["pv_n"], (0.0, 200.0, "", 0)),
    ("pv_esp", "Espaçamento das transversais", "num", P["pv_esp"], (10.0, 1e5, " mm", 1)),
    ("pv_proj", "Ponta além da mesa (cada lado)", "num", P["pv_proj"], _MM),
    ("pv_proj_dentro", "Ponta da fileira de dentro (0 = igual)", "num", P["pv_proj_dentro"], _MM),
    ("pv_n_fora", "Tubos no feixe da fileira de fora", "num", P["pv_n_fora"], _N),
    ("pv_n_dentro", "Tubos no feixe da fileira de dentro", "num", P["pv_n_dentro"], _N),
    ("pv_folga", "Folga tubo → mesa", "num", P["pv_folga"], (0.0, 500.0, " mm", 1)),
    ("pv_folga_alma", "Folga tubo → alma (partidas)", "num", P["pv_folga_alma"], (0.0, 500.0, " mm", 1)),
    ("pv_long_n", "Longarinas em cada lado", "num", P["pv_long_n"], (0.0, 20.0, "", 0)),
    ("pv_long_lado", "Lado das longarinas", "opcao", P["pv_long_lado"], PV.LONG_LADOS),
    ("pv_long_pos", "Altura das longarinas", "opcao", P["pv_long_pos"], PG.LONG_POS),
    ("pv_n_long", "Tubos no feixe de cada longarina", "num", P["pv_n_long"], _N),
    ("pv_long_y", "1ª longarina: distância da alma (0 = na ponta)", "num", P["pv_long_y"], _MM),
    ("pv_long_esp", "Distância entre longarinas", "num", P["pv_long_esp"], (10.0, 1e5, " mm", 1)),
    ("pv_long_sobra", "Longarina além da última transversal", "num", P["pv_long_sobra"], _MM),
    ("pv_mont_lado", "Montantes ao lado da mesa", "opcao", P["pv_mont_lado"], PG.MONT_LADOS),
    ("pv_n_mont", "Tubos no feixe de cada montante", "num", P["pv_n_mont"], _N),
    ("pv_mont_L", "Comprimento do montante", "num", P["pv_mont_L"], (10.0, 1e5, " mm", 1)),
    ("pv_mont_ext", "Montante além da fileira de fora", "num", P["pv_mont_ext"], (-1e5, 1e5, " mm", 1)),
    ("pv_mont_y", "Montante: distância da alma (0 = na mesa)", "num", P["pv_mont_y"], _MM),
    ("pv_mont_dx", "Montante: ao longo da viga (0 = 1 Ø)", "num", P["pv_mont_dx"], (-1e5, 1e5, " mm", 1)),
    ("pv_grampo", "Largura do grampo de viga", "num", P["pv_grampo"], (0.0, 1000.0, " mm", 1)),
    ("pv_ligacao", "Grampo de viga no modelo", "opcao", P["pv_ligacao"], PV.LIGACOES),
    ("diametro", "Diâmetro do tubo", "num", A.TUBO_D, (5.0, 2000.0, " mm", 1)),
    ("parede", "Parede do tubo", "num", A.TUBO_T, (0.5, 200.0, " mm", 1)),
    ("rotuladas", "Abraçadeiras", "opcao", True, {True: "Rotuladas (como o andaime)", False: "Tudo rígido"}),
    ("lig_ext", "Outras peças", "opcao", "nao", LF.OPCOES)]
CONF_PEGAVIGA = {MODO: ("Pega viga", "Clique na viga de aço (perfil I, H, W ou U já modelado). Ajuste o lado, as "
                        "transversais, o trecho, as longarinas e os grampos: a prévia acompanha (grampos em laranja, "
                        "tubo que bate no perfil em vermelho); ✓ cria com as abraçadeiras e os grampos de viga.",
                        CAMPOS)}
CONF.update(CONF_PEGAVIGA)
TIPOS[MODO] = PV.TIPO                         # clicar num tubo da feature (em qualquer ferramenta) abre ela aqui


class AcoesPegaVigaMixin:
    """Pega viga. (parte de ControleEsboco, antes de AcoesPlataformaMixin)."""

    def _carregar_trelica(self, modo: str):
        if modo != MODO:
            return super()._carregar_trelica(modo)
        titulo, ajuda, campos = CONF_PEGAVIGA[MODO]
        self.pfs.carregar(titulo, ajuda, campos)
        from interface.esboco.cotas_outros import registrar_pv
        registrar_pv(self)                                    # foco num campo de medida: cota na vista
        self.campos_trelica()

    def _viga_pv(self) -> dict | None:
        """Parâmetros da viga: a clicada ou, editando, a da feature."""
        fs = self._fs
        if fs.get("viga"):
            return fs["viga"]
        if fs.get("editar"):
            t = next((x for x in T3.lista(self._esboco_pv()) if x["nome"] == fs["editar"]), None)
            return {k: t[k] for k in VIGA if k in t} if t else None
        return None

    def _esboco_pv(self) -> dict:
        from nucleo.esboco import esboco_do_modelo
        return esboco_do_modelo(self.m)

    def _valores_pv(self) -> dict:
        from interface.esboco.conf_trelica import valores_inteiros
        return valores_inteiros(self.pfs, INTEIROS)

    def _feature_previa_pv(self) -> dict | None:
        """Feature como vai ficar: a viga + os valores do painel (editando: com os tubos tirados/incluídos dela)."""
        viga = self._viga_pv()
        if viga is None:
            return None
        nome = self._fs.get("editar")
        t = next((x for x in T3.lista(self._esboco_pv()) if x["nome"] == nome), {}) if nome else {}
        edic = {k: t[k] for k in ("removidos", "ajustes", "extras") if k in t}
        return {**T3.PADRAO, **viga, **edic, **self._valores_pv(), "tipo": MODO, "linhas": [], "nome": "prévia"}

    def _editar_feature(self, t: dict) -> bool:
        """Abre a feature (super) e põe o resumo com os avisos no texto."""
        ok = super()._editar_feature(t)
        if self.ferr_solda == MODO:
            self.pfs.definir_sel(self.texto_pegaviga())
        return ok

    def campos_trelica(self):
        """Distância entre longarinas só com mais de uma; folga da alma só partindo na alma; texto com o resumo."""
        if self.ferr_solda != MODO:
            return super().campos_trelica()
        cs, v = self.pfs.campos, self.pfs.valores()
        cs["pv_long_esp"].setEnabled(int(v["pv_long_n"]) > 1)
        for k in ("pv_folga_alma", "pv_proj_dentro", "pv_n_dentro"):
            cs[k].setEnabled(v["pv_modo"] == "alma")
        for k in ("pv_long_lado", "pv_long_y", "pv_long_sobra", "pv_long_pos", "pv_n_long"):
            cs[k].setEnabled(int(v["pv_long_n"]) > 0)
        for k in MONT:
            cs[k].setEnabled(v["pv_mont_lado"] != "nenhum")
        self.pfs.definir_sel(self.texto_pegaviga())

    def texto_pegaviga(self) -> str:
        """Viga escolhida + o que vai ser criado (transversais, longarinas, grampos) + avisos da conferência física."""
        fs, t = self._fs, self._feature_previa_pv()
        if t is None:
            return "Clique na viga de aço (perfil I, H, W ou U)."
        sel = f"Editando {fs['editar']}" if fs.get("editar") else fs.get("sel", "Viga escolhida")
        try:
            n = PV.resumo(t)
            av = PVC.avisos(t, T3.segmentos(self.m, t))
        except ValueError as ex:
            return f"{sel}\n{ex}"
        mont = f" · {n['montante']} montantes" if n.get("montante") else ""
        txt = (f"{sel}\n{n['travessa']} transversais · {n['longarina']} longarinas{mont} · {n['grampos']} grampos de "
               f"viga (um par por transversal)")
        return txt + ("".join(f"\nAVISO: {a}" for a in av) if av else "\nSem colisão com o perfil.")

    def clique_trelica(self, x, y) -> bool:
        """Barra de perfil = a viga; tubo de um pega viga = abre para editar (editando: marca o tubo)."""
        if self.ferr_solda != MODO:
            return super().clique_trelica(x, y)
        j, m, fs = self.j, self.m, self._fs
        f = j.entidade_na_tela(x, y, "barras")
        if f is None:
            j.log("Pega viga: clique na viga de aço (perfil I, H, W ou U).")
            return False
        t = T3.da_barra(m, f)
        if t is not None and fs.get("editar") == t["nome"]:
            return self._marcar_tubo(f)
        if t is not None:
            if t["tipo"] == MODO:
                return self._editar_feature(t)
            j.log(f"Pega viga: a barra {f} é um tubo de {t['nome']} — clique na viga de aço.")
            return False
        try:
            viga = PV.dados_da_barra(m, f)
        except ValueError as ex:
            j.log(f"Pega viga: {ex}.")
            return False
        L = float(np.linalg.norm(np.array([viga["pv_bx"], viga["pv_by"], viga["pv_bz"]]) -
                                 np.array([viga["pv_ax"], viga["pv_ay"], viga["pv_az"]])))
        self._fs = {"linhas": [], "viga": viga, "barra": f, "sel": f"Viga: {viga['pv_secao']}, {L:.0f} mm"}
        if self.pfs.valores()["pv_fim"] > L:
            self.pfs.definir("pv_fim", 0.0)
        self._fs_pts = []
        self.campos_trelica()
        j.desenhar()
        return True

    def segmentos_previa(self) -> list:
        if self.ferr_solda != MODO:
            return super().segmentos_previa()
        t = self._feature_previa_pv()
        if t is None:
            return []
        try:
            return T3.segmentos(self.m, t)
        except ValueError:
            return []

    def desenhar_trelica(self, pl):
        """Prévia dos tubos (super), os grampos de viga (bolinhas laranja) e os tubos que batem no perfil (vermelho)."""
        super().desenhar_trelica(pl)
        for nome in ("pegaviga_grampos", "pegaviga_colisao"):
            pl.remove_actor(nome)
        t = self._feature_previa_pv() if self.ferr_solda == MODO else None
        if t is None:
            return
        try:
            g = PV.geometria(t)
            segs = T3.segmentos(self.m, t)
        except ValueError:
            return
        a, x1, e3, e2, _ = g["quadro"]
        pts = np.array([PV.mundo(q, x1, e3, e2, a) for q, *_ in g["grampos"]], float)
        if len(pts):
            pl.add_mesh(pv.PolyData(pts), color="#ff6f00", point_size=12, render_points_as_spheres=True,
                        pickable=False, name="pegaviga_grampos")
        bat = [s for s in segs if PVC.colisoes(t, [s])]
        if bat:
            Q = np.array([(p, q) for p, q, _ in bat], float).reshape(-1, 3)
            pl.add_mesh(pv.line_segments_from_points(Q), color="#d32f2f", line_width=4, pickable=False,
                        name="pegaviga_colisao")

    def aplicar_trelica(self) -> bool:
        """✓: cria (ou refaz) o pega viga na viga escolhida."""
        if self.ferr_solda != MODO:
            return super().aplicar_trelica()
        from nucleo.ligar_tubos import eh_ligacao
        j, m, fs = self.j, self.m, self._fs
        viga = self._viga_pv()
        if viga is None:
            j.log("Pega viga: clique antes na viga de aço (Esc cancela).")
            return False
        v = self._valores_pv()
        j.marco()
        try:
            t = T3.editar(m, fs["editar"], **v) if fs.get("editar") else T3.nova(m, MODO, [], **viga, **v)
        except ValueError as ex:
            j.log(f"Pega viga: {ex}.")
            return False
        n_abr = sum(1 for f in t["barras"] if f in m.barras and eh_ligacao(m, f))
        n_gr = len(PV._meus_links(m, {m.barras[f][q] for f in t["barras"] if f in m.barras for q in ("i", "j")}))
        j.log(f"{t['nome']}: {len(t['barras'])} barra(s), {n_abr} abraçadeira(s), {n_gr} link(s) de grampo de viga — "
              f"tubo Ø{t['diametro']:g} × {t['parede']:g} mm." + (f" AVISO: {t['_aviso']}." if t.get("_aviso") else ""))
        return True
