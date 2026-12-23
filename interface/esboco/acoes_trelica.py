"""Pau de carga e andaime na vista: Treliça (a linha do esboço vira N tubos com montantes e diagonais), Torre (o
contorno fechado em planta sobe com pilares, horizontais e contraventamentos), Andaime (o retângulo vira grade de vãos
com níveis de tubo Ø48,3) e Cabo (estai que só trabalha à tração). Clicar numa barra de uma treliça/torre/andaime abre
a feature inteira para editar (o conjunto é tratado como um só); tubo a tubo: acoes_tubos.py. Usa o mesmo PropertyManager e os mesmos cliques/✓/✗ das ferramentas de soldagem (acoes_soldagem)."""
from __future__ import annotations

import numpy as np
import pyvista as pv

from interface.esboco.acoes_soldagem import CONF
from interface.esboco.acoes_tubos import CONF_TUBOS, MODOS_TUBOS
from nucleo import andaime as A
from nucleo import cabos as CB
from nucleo import esboco as S
from nucleo import ligar_features as LF
from nucleo import trelica3d as T3
from nucleo import trelica_geo as TG
from nucleo import trelica_orientar as TO

_MM = (10.0, 1e6, " mm", 1)
_SIM_NAO = {True: "Diagonais e montantes rotulados nas pontas", False: "Tudo soldado (ligações rígidas)"}
FORMAS = {"grade": "Retângulo em planta (grade de vãos)", "envolve": "Em volta de um objeto (pilar, coluna…)"}


_EXC = (-1000.0, 1000.0, " mm", 1)
_DICA_PERFIL = ('Perfil do catálogo (digite um trecho para filtrar) ou paramétrico em mm/pol: U 3"x1.1/2"x1/8", '
                'L 1.1/2"x1/8", 2L 1.1/2"x1/8"+8, 2LU 1.1/2"x1/8" (2 L soldadas em U), SHS 50x3, '
                'TUBO 48.3x3.2, CHATA 50x6')


def _perfis(papeis) -> list[tuple]:
    """Por função: perfil (catálogo ou paramétrico), orientação (automática + giro), ponto no nó e excentricidade
    (nucleo/trelica_orientar.py) — orientação e ponto só valem para perfil aberto (campos_trelica habilita)."""
    out = []
    for p, r in papeis:
        out += [(f"p_{p}", f"{r} — perfil", "secao", T3.PADRAO[f"p_{p}"], None),
                (f"g_{p}", f"{r} — orientação", "opcao", 0.0, TO.GIROS),
                (f"i_{p}", f"{r} — ponto no nó", "opcao", "eixo", TO.INSERCAO),
                (f"e_{p}", f"{r} — excentricidade (+ para fora da face)", "num", 0.0, _EXC),
                (f"l2_{p}", f"{r} — deslocamento no eixo local 2", "num", 0.0, _EXC),
                (f"l3_{p}", f"{r} — deslocamento no eixo local 3", "num", 0.0, _EXC)]
    return out


CONF_TRELICA = {
    "trelica": ("Treliça (N tubos)", "Clique nas linhas do esboço que viram treliça (clique de novo tira). Cada "
                "linha é o eixo da treliça. Linha que já é treliça abre para editar.",
                [("ref_h", "Posição da treliça na linha", "opcao", "centro", TG.REF_H),   # no alto (22/dez)
                 ("tubos", "Tubos na seção (2 plana, 3 triângulo, 4 retângulo, 5+ polígono)", "num", 3,
                  (1.0, 20.0, "", 0)),
                 ("b0", "Largura no início", "num", T3.PADRAO["b0"], _MM),
                 ("h0", "Altura no início", "num", T3.PADRAO["h0"], _MM),
                 ("b1", "Largura no fim (0 = igual)", "num", 0.0, (0.0, 1e6, " mm", 1)),
                 ("h1", "Altura no fim (0 = igual)", "num", 0.0, (0.0, 1e6, " mm", 1)),
                 ("painel", "Comprimento do painel", "num", T3.PADRAO["painel"], _MM),
                 ("padrao", "Diagonais", "opcao", "x", TG.PADROES),
                 ("rot", "Giro da seção", "num", 0.0, (-180.0, 180.0, " °", 1)),
                 ("faces_d", "Faces com diagonal (3+ banzos)", "opcao", "todas", TG.FACES),
                 ("planta", "Travamento em planta (4+ banzos)", "opcao", "nenhum", TG.PLANTA),
                 ("planta_n", "Planta a cada N painéis", "num", 1.0, (1.0, 1000.0, "", 0)),
                 ("pontas", "Pontas", "opcao", "ambas", TG.PONTAS),
                 ("mont_pontas", "Montantes nas pontas", "opcao", True, _SIM_NAO),
                 ("recuo0", "Recuo no início (− = balanço)", "num", 0.0, (-1e5, 1e5, " mm", 1)),
                 ("recuo1", "Recuo no fim (− = balanço)", "num", 0.0, (-1e5, 1e5, " mm", 1)),
                 ("rotuladas", "Ligações", "opcao", True, _SIM_NAO)]
                + _perfis((("banzo", "Banzos"), ("montante", "Montantes"), ("diagonal", "Diagonais"),
                           ("planta", "Travamento em planta")))),
    "torre": ("Torre (planta)", "Clique numa linha do contorno fechado em planta (ex.: o retângulo) — ou escolha as "
              "linhas uma a uma (2 lados ou as 4, sem precisar se tocarem): cada canto vira um pilar e a torre sobe com a altura dada. Contorno que já é torre abre para editar.",
              [("altura", "Altura", "num", T3.PADRAO["altura"], _MM),
               ("painel", "Altura de cada nível", "num", T3.PADRAO["painel"], _MM),
               ("padrao", "Diagonais nas faces", "opcao", "x", TG.PADROES),
               ("faces_d", "Faces com diagonal", "opcao", "todas", TG.FACES),
               ("planta", "Contraventamento em planta", "opcao", "nenhum", TG.PLANTA),
               ("planta_n", "Planta a cada N painéis", "num", 1.0, (1.0, 1000.0, "", 0)),
               ("apoio", "Pés da torre", "opcao", "nenhum", T3.APOIOS_BASE),
               ("inverter", "Sentido", "opcao", False, {False: "Sobe (normal do plano)", True: "Desce"}),
               ("rotuladas", "Ligações", "opcao", True, _SIM_NAO)]
              + _perfis((("banzo", "Pilares"), ("montante", "Horizontais"), ("diagonal", "Diagonais"),
                         ("planta", "Planta")))),
    "andaime": ("Andaime", "Clique numa linha do retângulo em planta — ou escolha as linhas do esboço uma a uma "
                "(2 lados opostos, 2 a partir de um canto ou as 4; não precisam se tocar): vira andaime com montantes em cada vão, "
                "longarinas, travessas e diagonais por nível. Depois: Ajustar/Remover/Incluir tubo. Andaime que já "
                "existe (ou qualquer tubo dele) abre para editar.",
                [("forma", "Forma", "opcao", "grade", FORMAS),             # envolve: interface/esboco/acoes_envolve.py
                 ("altura", "Altura", "num", T3.PADRAO["altura"], _MM),
                 ("nivel", "Altura de cada nível", "num", T3.PADRAO["nivel"], _MM),
                 ("modo_c", "Pilares no comprimento", "opcao", "iguais", A.MODOS_VAO),
                 ("vao_c", "Vão máx. / distância (compr.)", "num", T3.PADRAO["vao_c"], _MM),
                 ("vaos_c", "Cada vão (compr.)", "texto", "", "ex.: 2000; 2500; 3000 (mm, a partir do 1º canto)"),
                 ("modo_l", "Pilares na largura", "opcao", "iguais", A.MODOS_VAO),
                 ("vao_l", "Vão máx. / distância (larg.)", "num", T3.PADRAO["vao_l"], _MM),
                 ("vaos_l", "Cada vão (larg.)", "texto", "", "ex.: 600; 600 (mm, a partir do 1º canto)"),
                 ("diametro", "Diâmetro do tubo", "num", A.TUBO_D, (5.0, 2000.0, " mm", 1)),
                 ("parede", "Parede do tubo", "num", A.TUBO_T, (0.5, 200.0, " mm", 1)),
                 ("diagonais", "Diagonais nas faces", "opcao", "zigue", A.DIAGONAIS),
                 ("faces", "Faces com diagonal", "opcao", "todas", A.FACES),
                 ("ponta", "Pontas além do montante", "num", 0.0, (0.0, 5000.0, " mm", 1)),
                 ("mont_topo", "Montantes acima do último nível", "num", 0.0, (0.0, 1e5, " mm", 1)),
                 ("n_long", "Tubos em cada longarina", "num", 1, (1.0, 20.0, "", 0)),
                 ("n_trav", "Tubos em cada travessa", "num", 1, (1.0, 20.0, "", 0)),
                 ("n_long_topo", "Longarina do topo (0 = igual)", "num", 0, (0.0, 20.0, "", 0)),
                 ("n_trav_topo", "Travessa do topo (0 = igual)", "num", 0, (0.0, 20.0, "", 0)),
                 ("trav_topo", "Travessa do topo", "opcao", "cima", A.TRAV_TOPO),
                 ("planta", "Diagonal em planta", "opcao", "nenhum", A.PLANTA),
                 ("base", "Pé", "opcao", True, {True: "Longarinas e travessas no pé", False: "Pé livre"}),
                 ("apoio", "Apoio dos montantes", "opcao", "rotula", T3.APOIOS_BASE),
                 ("rotuladas", "Ligações", "opcao", True, {True: "Braçadeiras rotuladas (montante contínuo)",
                                                          False: "Tudo rígido"}),
                 ("afastados", "Tubos", "opcao", True, {True: "Afastados, ligados por abraçadeira (como na obra)",
                                                       False: "No mesmo nó (eixos se cruzam)"}),
                 ("lig_ext", "Outras peças", "opcao", "nao", LF.OPCOES)]),
    "contrav": ("Contraventamento", "Clique em DUAS linhas do esboço (ex.: dois pilares): horizontais e diagonais "
                "entre elas, divididas no mesmo nº de painéis. A mesma linha pode ter vários (um em cada face); para "
                "editar um que já existe, clique num tubo dele (diagonal ou horizontal).",
                [("painel", "Distância máx. entre horizontais", "num", 2000.0, _MM),
                 ("diagonais", "Diagonais", "opcao", "x", A.DIAGONAIS),
                 ("horiz", "Horizontais", "opcao", "todas", A.HORIZONTAIS),
                 ("linhas_tubo", "As duas linhas", "opcao", False, {False: "Já são membros (só o contraventamento)",
                                                                   True: "Criar também como tubo"}),
                 ("diametro", "Diâmetro do tubo", "num", A.TUBO_D, (5.0, 2000.0, " mm", 1)),
                 ("parede", "Parede do tubo", "num", A.TUBO_T, (0.5, 200.0, " mm", 1)),
                 ("rotuladas", "Ligações", "opcao", True, {True: "Rotuladas nas pontas", False: "Rígidas"}),
                 ("lig_ext", "Outras peças", "opcao", "nao", LF.OPCOES)]),
    "cabo": ("Cabo (só tração)", "Clique nas linhas do esboço ou nas barras que são cabos (estais, cabo de içamento). "
             "Na análise o cabo comprimido fica frouxo e sai do cálculo. Use o E do cabo dado pelo fabricante.",
             [("diametro", "Diâmetro do cabo", "num", 20.0, (1.0, 500.0, " mm", 1)),
              ("E", "Módulo E (0 = o do aço)", "num", 0.0, (0.0, 3e5, " MPa", 0))]),
}
TIPOS = {"trelica": "linha", "torre": "torre", "andaime": "andaime", "contrav": "contrav"}
CONF.update(CONF_TRELICA)
CONF.update(CONF_TUBOS)                       # mesmos cliques, ✓/✗ e PropertyManager das ferramentas de soldagem


class AcoesTrelicaMixin:
    """Treliça, Torre e Cabo do pau de carga. (parte de ControleEsboco)."""

    def _carregar_trelica(self, modo: str):
        """Campos do PropertyManager com a lista de tubos (perfil: lista editável)."""
        titulo, ajuda, campos = {**CONF_TRELICA, **CONF_TUBOS}[modo]
        grupos = None
        if any(c[2] == "secao" for c in campos):               # Tipo › Norma › tamanho (interface/seletor_perfil)
            from interface.seletor_grupos import grupos_por_tipo
            grupos = grupos_por_tipo(self.m)
        self.pfs.carregar(titulo, ajuda, [(c[0], c[1], c[2], c[3], grupos if c[2] == "secao" else
                                           c[4](self.m) if callable(c[4]) else c[4]) for c in campos])  # destinos
        for c in campos:
            if c[2] == "secao":
                self.pfs.campos[c[0]].setToolTip(_DICA_PERFIL)
        from interface.esboco.cotas_trelica import registrar
        registrar(self)                                        # foco num campo de medida: cota na vista (22/dez)
        self.campos_trelica()

    def campos_trelica(self):
        """Andaime: "Cada vão" só vale no modo lista; o vão máximo/distância, nos outros dois. Treliça/Torre:
        orientação e ponto no nó só para perfil aberto; planta e faces conforme nº de banzos (campos_perfis)."""
        cs = self.pfs.campos
        for s in ("c", "l"):
            if f"modo_{s}" in cs:
                lista = self.pfs.valores()[f"modo_{s}"] == "lista"
                cs[f"vao_{s}"].setEnabled(not lista)
                cs[f"vaos_{s}"].setEnabled(lista)
        from interface.esboco.campos_trelica import habilitar
        habilitar(self.m, cs, self.pfs.valores())
        self.pontos_digitados()                                # Incluir tubo: X; Y; Z digitados (acoes_tubos)

    def clique_trelica(self, x, y) -> bool:
        j, modo = self.j, self.ferr_solda
        if modo in MODOS_TUBOS:
            return self.clique_tubo(x, y)
        fs = self._fs
        if fs.get("editar") and modo in TIPOS:                 # editando: clique num tubo marca, Delete tira (15/dez)
            f = j.entidade_na_tela(x, y, "barras")
            t = T3.da_barra(self.m, f) if f is not None else None
            if t is not None and t["nome"] == fs["editar"]:
                return self._marcar_tubo(f)
        k = self.linha_na_tela(x, y)
        ls = self.linhas
        if k is None:
            f = j.entidade_na_tela(x, y, "barras")
            if modo in ("torre", "andaime") and f is not None and not fs.get("editar") and self._base_de_barras(f):
                return True
            feita = T3.da_barra(self.m, f) if f is not None and modo != "cabo" else None
            if feita is not None:                                  # um tubo da feature: abre ela inteira
                return self._editar_feature(feita)
            if f is None or modo != "cabo":
                j.log(f"{CONF_TRELICA[modo][0]}: clique numa linha do esboço" + (" ou numa barra." if modo == "cabo"
                                                                                   else "."))
                return False
            bs = fs.setdefault("barras", [])
            bs.remove(f) if f in bs else bs.append(f)
        else:
            lid = ls[k]["id"]
            tipo = TIPOS.get(modo)
            feita = next((t for t in T3.lista(S.esboco_do_modelo(self.m)) if t["tipo"] == tipo and lid in t["linhas"]),
                         None) if tipo and modo != "contrav" else None    # 23/dez: pilar de um contrav. → outro
            if feita is not None:                                  # editar a que já existe
                return self._editar_feature(feita)
            if modo in ("torre", "andaime"):                       # contorno fechado: 1 clique; senão linha a linha
                ids = [] if fs.get("editar") else list(fs.get("linhas", []))
                ids.remove(lid) if lid in ids else ids.append(lid)
                self._fs = fs = {"linhas": ids[-4:]}
                j.log(f"{CONF_TRELICA[modo][0]}: " + self._base_escolhida(fs["linhas"]))
            else:
                fs.pop("editar", None)
                ids = fs.setdefault("linhas", [])
                ids.remove(lid) if lid in ids else ids.append(lid)
                if modo == "contrav":
                    ids[:] = ids[-2:]                              # contraventamento: as 2 últimas linhas
        self._fs_pts = self._pts_trelica()
        n_l, n_b = len(fs.get("linhas", [])), len(fs.get("barras", []))
        self.pfs.definir_sel((f"Editando {fs['editar']}" if fs.get("editar") else
                              f"{n_l} linha(s)" + (f", {n_b} barra(s)" if n_b else "")) or "—")
        j.desenhar()
        return True

    def _base_escolhida(self, ids: list) -> str:
        """Situação das linhas escolhidas para a base do andaime/torre (16/dez: sem desenhar o retângulo — as linhas
        do esboço escolhidas uma a uma, mesmo sem se tocarem)."""
        por_id = {ln["id"]: k for k, ln in enumerate(self.linhas)}
        ks = [por_id[i] for i in ids if i in por_id]
        if len(ks) == 1 and TG.contorno_fechado(self.linhas, ks[0]) is not None:
            return "contorno fechado escolhido — ✓ cria."
        try:
            TG.retangulo_de_linhas([self.linhas[k] for k in ks])
            return f"retângulo pelas {len(ks)} linhas escolhidas — ✓ cria."
        except ValueError:
            return (f"{len(ks)} linha(s) — escolha mais: 2 lados opostos, 2 lados a partir de um canto ou as 4 linhas "
                    "(não precisam se tocar).")

    def _editar_feature(self, t: dict) -> bool:
        """Abre a feature no PropertyManager (troca de ferramenta se ela for de outro tipo)."""
        if t["tipo"] == T3.TUBOS:                              # Tubos-N: Incluir tubo com ela de destino (acoes_tubos)
            return self.editar_tubos(t)
        modo = {v: k for k, v in TIPOS.items()}[t["tipo"]]
        if modo != self.ferr_solda:
            self.iniciar_solda(modo)
        self._fs = {"editar": t["nome"], "linhas": list(t["linhas"])}
        for chave in self.pfs.campos:
            self.pfs.definir(chave, t.get(chave, T3.PADRAO.get(chave, "")))
        self.campos_trelica()
        self._fs_pts = self._pts_trelica()
        self.pfs.definir_sel(f"Editando {t['nome']}")
        self.j.desenhar()
        return True

    def _valores(self) -> dict:
        v = self.pfs.valores()
        if "tubos" in v:
            v["tubos"] = int(v["tubos"])
        return v

    def _base_de_barras(self, f: int) -> bool:
        """Torre/Andaime: clique num tubo horizontal (ex.: topo de um andaime) — o contorno externo daquele nível vira
        linhas de esboço e a peça nova sobe dele, sem apoio nos pés (fica sobre a de baixo)."""
        cantos = A.contorno_barras(self.m, f)
        if cantos is None:
            return False
        e = S.esboco_do_modelo(self.m)
        n = len(cantos)
        ids = [S.nova_linha(e, cantos[i], cantos[(i + 1) % n])["id"] for i in range(n)]
        self._fs = {"linhas": ids[:1], "linhas_ref": ids}
        self.pfs.definir("apoio", "nenhum")
        if "base" in self.pfs.campos:
            self.pfs.definir("base", False)                    # o pé já existe: é o topo da peça de baixo
        self._fs_pts = self._pts_trelica()
        self.pfs.definir_sel(f"Base: contorno das barras na cota {cantos[0][2]:g} mm ({n} lados)")
        self.j.log(f"{CONF_TRELICA[self.ferr_solda][0]}: base no contorno das barras na cota {cantos[0][2]:g} mm — "
                   "pés sem apoio (ficam sobre a estrutura de baixo).")
        self.j.desenhar()
        return True

    def _marcar_tubo(self, f: int) -> bool:
        """Editando a feature: o clique marca/desmarca o tubo inteiro (laranja); Delete tira os marcados."""
        sel = self._fs.setdefault("tubos_sel", [])
        mesmo = self._mesmo_tubo(f)
        if f in sel:
            sel[:] = [b for b in sel if b not in mesmo]
        else:
            sel += [b for b in mesmo if b not in sel]
        self._fs_pts = self._pts_trelica()
        self.pfs.definir_sel(f"Editando {self._fs['editar']}" +
                             (f" — {len(sel)} barra(s) marcada(s): Delete tira" if sel else ""))
        self.j.desenhar()
        return True

    def apagar_tubos_marcados(self) -> bool:
        """Delete com a feature aberta: tira os tubos marcados (fica de fora ao refazer; Ctrl+Z desfaz)."""
        fs, m, j = self._fs, self.m, self.j
        sel = [b for b in fs.get("tubos_sel", []) if b in m.barras]
        if not fs.get("editar") or not sel:
            j.log("Delete: clique antes nos tubos que quer tirar (ficam laranja).")
            return False
        j.marco()
        n = T3.remover_tubos(m, sel)
        fs["tubos_sel"] = []
        self._fs_pts = self._pts_trelica()
        self.pfs.definir_sel(f"Editando {fs['editar']}")
        j.log(f"{fs['editar']}: {n} tubo(s) tirado(s) (Ctrl+Z desfaz).")
        j.editor.recarregar()
        j._modelo_mudou()
        return True

    def _pts_trelica(self) -> list:
        ls = {ln["id"]: ln for ln in self.linhas}
        pts = [(ls[i]["a"] + ls[i]["b"]) / 2 for i in self._fs.get("linhas", []) if i in ls]
        m = self.m
        return pts + [(m.juntas[m.barras[f]["i"]] + m.juntas[m.barras[f]["j"]]) / 2
                      for f in self._fs.get("barras", []) + self._fs.get("tubos_sel", []) if f in m.barras]

    def segmentos_previa(self) -> list:
        """Treliça/torre como vai ficar, com os valores atuais do PropertyManager (para a prévia na vista)."""
        modo = self.ferr_solda
        if modo not in TIPOS or not self._fs.get("linhas"):
            return []
        t = {**T3.PADRAO, **self._valores(), "tipo": TIPOS[modo], "linhas": self._fs["linhas"], "nome": "prévia"}
        try:
            return T3.segmentos(self.m, t)
        except ValueError:
            return []

    def desenhar_trelica(self, pl):
        pl.remove_actor("trelica_previa")
        segs = self.segmentos_previa()
        if segs:
            P = np.array([(a, b) for a, b, _ in segs], float).reshape(-1, 3)
            pl.add_mesh(pv.line_segments_from_points(P), color="#00897b", line_width=2, pickable=False,
                        name="trelica_previa")
        from interface.esboco.campos_trelica import desenhar_perfis
        desenhar_perfis(self, pl, segs)
        from interface.cota_campo import reaplicar
        reaplicar(pl)                                          # cota do campo em foco volta após redesenhar

    def aplicar_trelica(self) -> bool:
        """✓: cria (ou refaz) a treliça/torre/andaime, ou transforma em cabo as linhas/barras escolhidas."""
        j, m, modo, fs = self.j, self.m, self.ferr_solda, self._fs
        if modo in MODOS_TUBOS:
            return self.aplicar_tubo()
        v = self._valores()
        if not fs.get("linhas") and not fs.get("barras"):
            j.log(f"{CONF_TRELICA[modo][0]}: selecione na vista primeiro (Esc cancela).")
            return False
        j.marco()
        try:
            if modo == "cabo":
                return self._aplicar_cabo(v)
            if fs.get("editar"):
                t = T3.editar(m, fs["editar"], **v)
            else:
                t = T3.nova(m, TIPOS[modo], fs["linhas"], **v)
        except ValueError as ex:
            j.log(f"{CONF_TRELICA[modo][0]}: {ex}.")
            return False
        j.log(f"{t['nome']}: {len(t['barras'])} barra(s) — " + (f"tubo Ø{t['diametro']:g} × {t['parede']:g} mm."
              if t["tipo"] in ("andaime", "contrav") else f"banzos/pilares {t['p_banzo']}, diagonais {t['p_diagonal']}."))
        viz = t.pop("_vizinhas", None)
        if viz:
            j.log(f"{t['nome']}: os nós de ligação foram junto; a ponta de {', '.join(viz)} também mudou — edite "
                  "para a mesma medida.")
        return True

    def _aplicar_cabo(self, v: dict) -> bool:
        from nucleo.modelador import importar_linhas
        m, fs = self.m, self._fs
        sec = CB.secao_cabo(m, v["diametro"], v["E"] or None)
        ls = {ln["id"]: ln for ln in self.linhas}
        novas = importar_linhas(m, [(ls[i]["a"], ls[i]["b"]) for i in fs.get("linhas", []) if i in ls], sec) \
            if fs.get("linhas") else []
        for f in list(novas) + [f for f in fs.get("barras", []) if f in m.barras]:
            m.barras[f]["secao"] = sec
            CB.definir(m, f)
        n = len(novas) + len(fs.get("barras", []))
        self.j.log(f"Cabo Ø{v['diametro']:g} mm: {n} barra(s) só à tração ({sec}).")
        return True
