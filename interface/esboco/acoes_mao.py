"""Mão francesa na vista (pedido de 17/dez): botão "Mão francesa" da aba 3 Treliça e pau de carga → PropertyManager
com o braço (clique numa linha do esboço — início na torre, fim na ponta — ou num nó da torre, ou a origem e o
ângulo digitados), a inclinada (escora por baixo ou tirante por cima, altura ou ângulo, onde encontra a viga), os
feixes (nº de tubos da viga, da inclinada, do pendural e da transversal; passo), pendurais (quantidade ou posições),
transversais no ponto de carga, repetição ao longo da torre (quantidade, distância, sentido, uma ou duas faces) e a
ligação na torre. A prévia (verde) acompanha cada valor; ✓ cria a feature (nucleo.trelica3d, tipo "mao") com os
tubos afastados e as abraçadeiras do andaime. Clicar num tubo dela abre a feature para editar; editando, o clique
marca o tubo (Delete tira) — o reforço tubo a tubo continua no Ajustar/Incluir tubo.

Mixin colocado antes de AcoesEnvolveMixin em ControleEsboco: com a ferramenta "mao" responde aqui, nas outras passa
adiante (super)."""
from __future__ import annotations

import numpy as np

from interface.esboco.acoes_soldagem import CONF
from interface.esboco.acoes_trelica import TIPOS
from interface.esboco.mao_pendurais import MaoPenduraisMixin
from nucleo import andaime as A
from nucleo import esboco as S
from nucleo import ligar_features as LF
from nucleo import mao_francesa as MF
from nucleo import mao_francesa_extra as MX
from nucleo import trelica3d as T3

MODO = MF.TIPO
_MM = (10.0, 1e6, " mm", 1)
_COORD = (-1e7, 1e7, " mm", 1)
_N = (1.0, 20.0, "", 0)
P = MF.PADRAO
ORIGEM = ("mf_comp", "mf_dir", "mf_ox", "mf_oy", "mf_oz")
INTEIROS = ("mf_n_viga", "mf_n_inc", "mf_n_pend", "mf_n_transv", "mf_pendurais", "mf_transv", "mf_qtd", "mf_n_col")
CABOS = ("mf_cabo_pos", "mf_anc_x", "mf_anc_y", "mf_anc_z", "mf_anc_dz", "mf_cabo_d")
INCLINADA = ("mf_inclinada", "mf_modo", "mf_altura", "mf_angulo", "mf_ponto", "mf_n_inc", "mf_inc_ini", "mf_alturas",
             "mf_pontos")
GUARDA = ("mf_gc_alt", "mf_gc_onde", "mf_gc_recuo")
CAMPOS = [
    ("mf_suporte", "Suporte da viga", "opcao", P["mf_suporte"], MX.SUPORTE),
    ("mf_inclinada", "Inclinada", "opcao", P["mf_inclinada"], MF.INCLINADA),
    ("mf_modo", "Inclinação definida por", "opcao", P["mf_modo"], MF.MODOS_INC),
    ("mf_altura", "Altura da inclinada na torre", "num", P["mf_altura"], _MM),
    ("mf_angulo", "Ângulo com a horizontal", "num", P["mf_angulo"], (1.0, 89.0, " °", 1)),
    ("mf_ponto", "Encontro com a viga (da torre; 0 = ponta)", "num", P["mf_ponto"], (0.0, 1e6, " mm", 1)),
    ("mf_inc_ini", "Início da inclinada (da raiz da viga)", "num", P["mf_inc_ini"], (0.0, 1e6, " mm", 1)),
    ("mf_alturas", "Várias inclinadas: altura de cada", "texto", "", "ex.: 1500; 2000 (mm na torre; vazio = uma)"),
    ("mf_pontos", "Várias inclinadas: encontro de cada", "texto", "", "ex.: 3000; 4000 (mm da raiz)"),
    ("mf_n_viga", "Tubos no feixe da viga", "num", P["mf_n_viga"], _N),
    ("mf_n_inc", "Tubos no feixe da inclinada", "num", P["mf_n_inc"], _N),
    ("mf_passo", "Passo entre tubos do feixe", "num", P["mf_passo"], (10.0, 1000.0, " mm", 1)),
    ("mf_pendurais", "Pendurais (igualmente espaçados)", "num", P["mf_pendurais"], (0.0, 20.0, "", 0)),
    ("mf_pend_pos", "Posição de cada pendural", "texto", "",
     "ex.: 600; (1500, -200, 3000); 2400 — mm a partir da torre ou ponto X, Y, Z (vazio = iguais; ou use a tabela)"),
    ("mf_n_pend", "Tubos em cada pendural", "num", P["mf_n_pend"], _N),
    ("mf_transv", "Transversais (ponto de carga)", "num", P["mf_transv"], (0.0, 20.0, "", 0)),
    ("mf_n_transv", "Tubos em cada transversal", "num", P["mf_n_transv"], _N),
    ("mf_transv_recuo", "1ª transversal: recuo da ponta", "num", P["mf_transv_recuo"], (0.0, 1e6, " mm", 1)),
    ("mf_transv_passo", "Distância entre transversais", "num", P["mf_transv_passo"], _MM),
    ("mf_transv_pos", "Posição de cada transversal", "texto", "", "ex.: 1000; 2000 (mm da raiz; vazio = acima)"),
    ("mf_transv_lado", "Transversais", "opcao", P["mf_transv_lado"], MX.LADOS),
    ("mf_planta", "Diagonal em planta entre as mãos", "opcao", P["mf_planta"], MX.PLANTA),
    ("mf_balanco", "Transversal além da última mão", "num", P["mf_balanco"], (0.0, 1e5, " mm", 1)),
    ("mf_qtd", "Quantidade de mãos francesas", "num", P["mf_qtd"], (1.0, 50.0, "", 0)),
    ("mf_dist", "Distância entre elas", "num", P["mf_dist"], _MM),
    ("mf_repetir", "Repetir", "opcao", P["mf_repetir"], MF.REPETIR),
    ("mf_faces", "Faces da torre", "opcao", P["mf_faces"], MF.FACES),
    ("mf_largura", "Largura da torre (duas faces)", "num", P["mf_largura"], _MM),
    ("mf_ligacao", "Ligação na torre", "opcao", P["mf_ligacao"], MF.LIGACOES),
    ("mf_alcance", "Alcance até a barra da torre", "num", P["mf_alcance"], (1.0, 1e5, " mm", 1)),
    ("diametro", "Diâmetro do tubo", "num", A.TUBO_D, (5.0, 2000.0, " mm", 1)),
    ("parede", "Parede do tubo", "num", A.TUBO_T, (0.5, 200.0, " mm", 1)),
    ("mf_sobra", "Pendural: ponta além do feixe", "num", P["mf_sobra"], (0.0, 5000.0, " mm", 1)),
    ("mf_cabo_pos", "Cabos: posição de cada", "texto", "",
     "ex.: 1500; (3000, 0, 2500) — mm da raiz ou ponto X, Y, Z (vazio = pendurais)"),
    ("mf_anc_x", "Ancoragem dos cabos X", "num", 0.0, _COORD),
    ("mf_anc_y", "Ancoragem dos cabos Y", "num", 0.0, _COORD),
    ("mf_anc_z", "Ancoragem dos cabos Z", "num", 0.0, _COORD),
    ("mf_anc_dz", "Ancoragem: sobe a cada cabo", "num", 0.0, (-1e5, 1e5, " mm", 1)),
    ("mf_cabo_d", "Diâmetro do cabo", "num", P["mf_cabo_d"], (1.0, 500.0, " mm", 1)),
    ("mf_coluna", "Coluna na raiz (abaixo da viga; 0 = sem)", "num", 0.0, (0.0, 1e5, " mm", 1)),
    ("mf_n_col", "Tubos na coluna", "num", 1, _N),
    ("mf_gc_h", "Guarda-corpo: altura (0 = sem)", "num", 0.0, (0.0, 5000.0, " mm", 1)),
    ("mf_gc_alt", "Guarda-corpo: altura de cada corrimão", "texto", "", "ex.: 1000; 500 (mm acima da viga)"),
    ("mf_gc_onde", "Guarda-corpo: postes", "opcao", P["mf_gc_onde"], MX.GC_ONDE),
    ("mf_gc_recuo", "Guarda-corpo: poste recuado da ponta", "num", 0.0, (0.0, 1e5, " mm", 1)),
    ("lig_ext", "Outras peças", "opcao", "nao", LF.OPCOES),
    ("rotuladas", "Ligações", "opcao", True, {True: "Abraçadeiras rotuladas (viga contínua)", False: "Tudo rígido"}),
    ("afastados", "Tubos", "opcao", True, {True: "Afastados, com abraçadeira (como na obra)",
                                          False: "No mesmo nó (eixos se cruzam)"}),
    ("mf_comp", "Comprimento do braço (sem linha)", "num", P["mf_comp"], _MM),
    ("mf_dir", "Direção em planta (sem linha)", "num", P["mf_dir"], (-360.0, 360.0, " °", 1)),
    ("mf_ox", "Origem X (sem linha)", "num", 0.0, _COORD),
    ("mf_oy", "Origem Y (sem linha)", "num", 0.0, _COORD),
    ("mf_oz", "Origem Z (sem linha)", "num", 0.0, _COORD)]
CONF_MAO = {MODO: ("Mão francesa", "Clique na linha do braço (início na torre, fim na ponta) ou num nó da torre — "
                   "ou digite origem, direção e comprimento. Ajuste feixes, pendurais, transversais e a repetição: a "
                   "prévia acompanha; ✓ cria com as abraçadeiras.", CAMPOS)}
CONF.update(CONF_MAO)
TIPOS[MODO] = MF.TIPO                          # clicar num tubo da feature (em qualquer ferramenta) abre ela aqui


class AcoesMaoMixin(MaoPenduraisMixin):
    """Mão francesa. (parte de ControleEsboco, antes de AcoesEnvolveMixin; tabela dos pendurais: mao_pendurais)."""

    def _carregar_trelica(self, modo: str):
        if modo != MODO:
            return super()._carregar_trelica(modo)
        titulo, ajuda, campos = CONF_MAO[MODO]
        self.pfs.carregar(titulo, ajuda, campos)
        from interface.esboco.cotas_mao import registrar
        registrar(self)                                    # foco num campo de medida: cota na vista
        self.mostrar_tabela_pend()
        self.campos_trelica()

    def _valores_mao(self) -> dict:
        from interface.esboco.conf_trelica import valores_inteiros
        return valores_inteiros(self.pfs, INTEIROS)

    def campos_trelica(self):
        """Altura OU ângulo; largura só com duas faces; alcance só ligando na torre; origem só sem linha; resumo."""
        if self.ferr_solda != MODO:
            return super().campos_trelica()
        cs, v = self.pfs.campos, self.pfs.valores()
        cs["mf_altura"].setEnabled(v["mf_modo"] == "altura")
        cs["mf_angulo"].setEnabled(v["mf_modo"] == "angulo")
        cs["mf_largura"].setEnabled(v["mf_faces"] == "duas")
        cs["mf_alcance"].setEnabled(v["mf_ligacao"] == "torre")
        cs["mf_dist"].setEnabled(int(v["mf_qtd"]) > 1)
        cs["mf_pendurais"].setEnabled(not str(v["mf_pend_pos"]).strip())
        lista_t = bool(str(v["mf_transv_pos"]).strip())
        cs["mf_transv_passo"].setEnabled(int(v["mf_transv"]) > 1 and not lista_t)
        for k in ("mf_transv", "mf_transv_recuo"):
            cs[k].setEnabled(not lista_t)
        cabos = v["mf_suporte"] == "cabos"
        for k in CABOS:
            cs[k].setEnabled(cabos)
        for k in INCLINADA:
            cs[k].setEnabled(not cabos and cs[k].isEnabled() if k in ("mf_altura", "mf_angulo") else not cabos)
        for k in GUARDA:
            cs[k].setEnabled(float(v["mf_gc_h"]) > 0)
        cs["mf_n_col"].setEnabled(float(v["mf_coluna"]) > 0)
        for k in ORIGEM:
            cs[k].setEnabled(not self._fs.get("linhas"))
        self.pfs.definir_sel(self.texto_mao())
        self.atualizar_tabela_pend()

    def _feature_previa(self) -> dict:
        return {**T3.PADRAO, **self._valores_mao(), "tipo": MODO, "linhas": list(self._fs.get("linhas", [])),
                "nome": "prévia"}

    def texto_mao(self) -> str:
        """O que foi escolhido + o que vai ser criado (tubos por papel, ângulo, altura e comprimento)."""
        fs = self._fs
        sel = f"Editando {fs['editar']}" if fs.get("editar") else fs.get("sel", "Braço: origem e direção digitadas")
        ls = {ln["id"]: ln for ln in self.linhas}
        ids = [i for i in fs.get("linhas", []) if i in ls]
        try:
            t = self._feature_previa()
            g = MF.geometria(t, ls[ids[0]] if ids else None)
            n = MF.resumo(MF.segmentos(t, ls[ids[0]] if ids else None))
        except ValueError as ex:
            return f"{sel}\n{ex}"
        sup = (f"{len(g['incs'])} inclinada(s), a 1ª com {g['ang']:.1f}° (H = {g['H']:.0f} mm)" if g["incs"] else
               f"{len(g['cabos'] or g['pend'])} cabo(s) por mão")
        return (f"{sel}\n{t['mf_qtd'] * (2 if g['duas'] else 1)} mão(s) francesa(s): braço {g['L']:.0f} mm, "
                f"{sup}\n{n.get('pendural', 0)} pendural(is) · "
                f"{n.get('transversal', 0)} tubo(s) transversal(is) · feixes {t['mf_n_viga']}/{t['mf_n_inc']} tubos")

    def clique_trelica(self, x, y) -> bool:
        """Linha do esboço = braço; nó = origem (raiz na torre); tubo de uma mão francesa = abre para editar
        (editando: marca o tubo, Delete tira)."""
        if self.ferr_solda != MODO:
            return super().clique_trelica(x, y)
        if self.escolhendo_pend():                              # "Escolher na vista" ligado: clique = pendural
            return self.clique_pend(x, y)
        j, m, fs = self.j, self.m, self._fs
        if fs.get("editar"):
            f = j.entidade_na_tela(x, y, "barras")
            t = T3.da_barra(m, f) if f is not None else None
            if t is not None and t["nome"] == fs["editar"]:
                return self._marcar_tubo(f)
        k = self.linha_na_tela(x, y)
        if k is not None:
            ln = self.linhas[k]
            feita = next((t for t in T3.lista(S.esboco_do_modelo(m)) if t["tipo"] == MODO and ln["id"] in t["linhas"]),
                         None)
            if feita is not None:
                return self._editar_feature(feita)
            L = float(np.linalg.norm((np.asarray(ln["b"], float) - np.asarray(ln["a"], float))[:2]))
            self._fs = {"linhas": [ln["id"]], "sel": f"Braço: linha do esboço ({L:.0f} mm em planta)"}
            pts = [np.asarray(ln["a"], float), np.asarray(ln["b"], float)]
        else:
            f = j.entidade_na_tela(x, y, "barras")
            t = T3.da_barra(m, f) if f is not None else None
            if t is not None and t["tipo"] == MODO:
                return self._editar_feature(t)
            no = j.entidade_na_tela(x, y, "nos")
            if no is None:
                j.log("Mão francesa: clique na linha do braço, num nó da torre ou num tubo de uma mão francesa.")
                return False
            c = np.asarray(m.juntas[no], float)
            self._fs = {"linhas": [], "sel": f"Raiz no nó {no}"}
            for k2, val in zip(("mf_ox", "mf_oy", "mf_oz"), c):
                self.pfs.definir(k2, float(val))
            pts = [c]
        self._fs_pts = pts
        self.campos_trelica()
        j.desenhar()
        return True

    def segmentos_previa(self) -> list:
        if self.ferr_solda != MODO:
            return super().segmentos_previa()
        try:
            return T3.segmentos(self.m, self._feature_previa())
        except ValueError:
            return []

    def aplicar_trelica(self) -> bool:
        """✓: cria (ou refaz) a mão francesa — com a linha do braço ou com a origem/direção do painel."""
        if self.ferr_solda != MODO:
            return super().aplicar_trelica()
        from nucleo.ligar_tubos import eh_ligacao
        j, m, fs = self.j, self.m, self._fs
        v = self._valores_mao()
        j.marco()
        try:
            t = T3.editar(m, fs["editar"], **v) if fs.get("editar") else T3.nova(m, MODO, fs.get("linhas", []), **v)
        except ValueError as ex:
            j.log(f"Mão francesa: {ex}.")
            return False
        n_abr = sum(1 for f in t["barras"] if f in m.barras and eh_ligacao(m, f))
        j.log(f"{t['nome']}: {len(t['barras'])} barra(s), {n_abr} abraçadeira(s) — tubo Ø{t['diametro']:g} × "
              f"{t['parede']:g} mm, feixes de {t['mf_n_viga']} (viga) e {t['mf_n_inc']} (inclinada) tubos."
              + (f" Atenção: {t['_aviso']}." if t.get("_aviso") else ""))
        return True

