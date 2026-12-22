"""Guarda-corpo na vista (pedido de 22/dez: "adiciona um icone para modelar guarda corpo. seleciona uma linha que pode
ser criada ou criar a linha. e ele gera o guarda corpo"): botão "Guarda-corpo" da aba 3 Treliça e pau de carga →
clique nas linhas do esboço que são o piso (uma ou várias, encadeadas: polilinha aberta ou fechada; clique de novo
tira) — ou CRIE a linha ali mesmo: clique em nós/barras do modelo (nó = um ponto; barra = as duas pontas dela) ou
digite os pontos "X; Y; Z / X; Y; Z / …" no campo "Criar linha"; no ✓ esses pontos viram linhas do esboço.
PropertyManager com altura, comprimento máximo entre postes, alturas das travessas, rodapé, afastamento da linha,
perfil dos postes, do corrimão, das travessas e do rodapé (Tipo › Norma › tamanho, como a Treliça), material,
ligações, apoio no pé e "Na análise": como estrutura (barras) ou só como peso (carga distribuída na linha — prática
do SAP2000 para plataformas). A prévia (verde, com os perfis) acompanha cada valor; ✓ cria a feature
(nucleo/trelica3d.py, tipo "guardacorpo" — nucleo/guarda_corpo.py). Clicar numa barra dela abre a feature para
editar (editando: o clique marca o tubo, Delete tira; clicar numa linha do esboço põe/tira ela do guarda-corpo).

Mixin colocado ANTES de AcoesPegaVigaMixin em ControleEsboco: com a ferramenta "guardacorpo" responde aqui; nas
outras passa adiante (super)."""
from __future__ import annotations

import numpy as np

from interface.esboco.acoes_soldagem import CONF
from interface.esboco.acoes_trelica import _DICA_PERFIL, TIPOS
from nucleo import esboco as S
from nucleo import guarda_corpo as GC
from nucleo import trelica3d as T3

MODO = GC.TIPO
P = GC.PADRAO
_MM = (10.0, 1e5, " mm", 1)
_DICA_PTS = "ex.: 0; 0; 0 / 6000; 0; 0 / 6000; 3000; 0 (mm) — ou clique em nós/barras na vista"
SO_ESTRUTURA = ("rotuladas", "apoio")


def _materiais(m) -> dict:
    return {"": "Padrão do modelo", **{k: k for k in sorted(m.materiais)}}


CAMPOS = [
    ("gc_h", "Altura do guarda-corpo (corrimão)", "num", P["gc_h"], (100.0, 5000.0, " mm", 1)),
    ("gc_vao", "Comprimento máximo entre postes", "num", P["gc_vao"], _MM),
    ("gc_trav", "Travessas: altura de cada (vazio = meia altura; 0 = sem)", "texto", "",
     "ex.: 550 ou 400; 750 (mm acima do piso)"),
    ("gc_rodape", "Rodapé: altura (0 = sem)", "num", P["gc_rodape"], (0.0, 1000.0, " mm", 1)),
    ("gc_afast", "Afastamento da linha (+ esquerda, − direita)", "num", P["gc_afast"], (-1e4, 1e4, " mm", 1)),
    ("gc_pontos", "Criar linha: pontos X; Y; Z (separe com /)", "texto", "", _DICA_PTS),
    ("p_poste", "Postes — perfil", "secao", P["p_poste"], None),
    ("p_corrimao", "Corrimão — perfil", "secao", P["p_corrimao"], None),
    ("p_travessao", "Travessas — perfil", "secao", P["p_travessao"], None),
    ("p_rodape", "Rodapé — perfil", "secao", P["p_rodape"], None),
    ("material", "Material", "opcao", "", _materiais),
    ("rotuladas", "Ligações", "opcao", False, {False: "Soldadas (rígidas)",
                                               True: "Corrimão e travessas rotulados nos postes"}),
    ("apoio", "Apoio no pé dos postes", "opcao", "nenhum", T3.APOIOS_BASE),
    ("gc_analise", "Na análise", "opcao", P["gc_analise"], GC.ANALISE)]
CONF_GC = {MODO: ("Guarda-corpo", "Clique nas linhas do esboço que são o piso do guarda-corpo (encadeadas; clique de "
                  "novo tira) — ou crie a linha: clique em nós/barras do modelo ou digite os pontos. Ajuste altura, "
                  "vão máximo entre postes, travessas e perfis: a prévia acompanha; ✓ cria.", CAMPOS)}
CONF.update(CONF_GC)
TIPOS[MODO] = GC.TIPO                         # clicar numa barra da feature (em qualquer ferramenta) abre ela aqui


def ler_pontos(txt: str) -> list[np.ndarray]:
    """"0;0;0 / 6000;0;0" → pontos (mm). ValueError com o ponto ruim."""
    from nucleo.unidades_texto import ponto_mm
    return [np.array(ponto_mm(p), float) for p in str(txt or "").split("/") if p.strip()]


def _fmt(p) -> str:
    from interface.editor_abas.util import fmt
    return "; ".join(fmt(float(c), 1) for c in p)


class AcoesGuardaCorpoMixin:
    """Guarda-corpo. (parte de ControleEsboco, antes de AcoesPegaVigaMixin)."""

    def _carregar_trelica(self, modo: str):
        if modo != MODO:
            return super()._carregar_trelica(modo)
        from interface.seletor_grupos import grupos_por_tipo
        grupos = grupos_por_tipo(self.m)
        titulo, ajuda, campos = CONF_GC[MODO]
        self.pfs.carregar(titulo, ajuda, [(c[0], c[1], c[2], c[3], grupos if c[2] == "secao" else
                                           c[4](self.m) if callable(c[4]) else c[4]) for c in campos])
        for c in campos:
            if c[2] == "secao":
                self.pfs.campos[c[0]].setToolTip(_DICA_PERFIL)
        from interface.esboco.cotas_guarda_corpo import registrar
        registrar(self)                                        # foco num campo de medida: cota na vista
        self.campos_trelica()

    def _valores(self) -> dict:
        v = super()._valores()
        if self.ferr_solda == MODO:
            v.pop("gc_pontos", None)                           # pontos da linha nova: não são parâmetro
        return v

    # ---- linha: escolhida, clicada ou digitada ---------------------------------------------------------------------
    def _pontos_gc(self) -> list:
        """Pontos da linha nova: o campo digitado (vermelho se não for ponto) ou os clicados."""
        w = self.pfs.campos.get("gc_pontos")
        if w is None:
            return []
        w.setStyleSheet("")
        try:
            pts = ler_pontos(w.text())
        except ValueError as ex:
            w.setStyleSheet("QLineEdit { color: #c62828; }")
            w.setToolTip(str(ex))
            return self._fs.get("pontos", [])
        w.setToolTip(_DICA_PTS)
        self._fs["pontos"] = pts
        return pts

    def _escrever_pontos_gc(self, pts: list):
        w = self.pfs.campos.get("gc_pontos")
        if w is not None:
            w.blockSignals(True)
            w.setText(" / ".join(_fmt(p) for p in pts))
            w.setStyleSheet("")
            w.blockSignals(False)
        self._fs["pontos"] = [np.asarray(p, float) for p in pts]

    def linhas_gc(self) -> list:
        """Polilinhas do piso: as linhas escolhidas do esboço + a linha nova (pontos)."""
        ls = self.linhas
        por_id = {ln["id"]: k for k, ln in enumerate(ls)}
        segs = [(ls[por_id[i]]["a"], ls[por_id[i]]["b"]) for i in self._fs.get("linhas", []) if i in por_id]
        pts = self._fs.get("pontos", [])
        segs += list(zip(pts[:-1], pts[1:]))
        return GC.cadeias(segs)

    def _feature_previa_gc(self) -> dict:
        nome = self._fs.get("editar")
        t = next((x for x in T3.lista(S.esboco_do_modelo(self.m)) if x["nome"] == nome), {}) if nome else {}
        edic = {k: t[k] for k in ("removidos", "ajustes", "extras") if k in t}
        return {**T3.PADRAO, **edic, **self._valores(), "tipo": MODO, "linhas": [], "nome": "prévia"}

    def segmentos_previa(self) -> list:
        if self.ferr_solda != MODO:
            return super().segmentos_previa()
        try:
            return GC.segmentos_linhas(self._feature_previa_gc(), self.linhas_gc())
        except (ValueError, IndexError):
            return []

    def campos_trelica(self):
        """Perfil das travessas/rodapé só se houver; ligações e apoio só como estrutura; texto com o resumo."""
        if self.ferr_solda != MODO:
            return super().campos_trelica()
        cs, v = self.pfs.campos, self.pfs.valores()
        self._pontos_gc()
        cs["p_rodape"].setEnabled(float(v["gc_rodape"]) > 0)
        cs["p_travessao"].setEnabled(str(v["gc_trav"]).strip() != "0")
        for k in SO_ESTRUTURA:
            cs[k].setEnabled(v["gc_analise"] == "barras")
        self._fs_pts = self._pts_trelica() + list(self._fs.get("pontos", []))
        self.pfs.definir_sel(self.texto_gc())

    def texto_gc(self) -> str:
        """O que foi escolhido + o que vai ser criado (postes, corrimão, travessas, rodapé) + peso por metro."""
        fs = self._fs
        n_l, n_p = len(fs.get("linhas", [])), len(fs.get("pontos", []))
        if not n_l and n_p < 2:
            return "Clique nas linhas do esboço (piso do guarda-corpo) — ou em nós/barras para criar a linha."
        sel = f"Editando {fs['editar']}" if fs.get("editar") else f"{n_l} linha(s)" + (
            f" + linha nova de {n_p} pontos" if n_p >= 2 else "")
        linhas = self.linhas_gc()
        t = self._feature_previa_gc()
        try:
            segs = GC.segmentos_linhas(t, linhas)
            from nucleo.guarda_corpo_peso import peso_total
            W = peso_total(self.m, t, segs)
        except (ValueError, KeyError) as ex:
            return f"{sel}\n{ex}"
        n, L = GC.resumo(segs), GC.comprimento(linhas)
        kgm = W / max(L, 1.0) * 1000 / 9.80665
        txt = (f"{sel} — {L / 1000:.2f} m de linha\n{n.get('poste', 0)} postes · {n.get('corrimao', 0)} trechos de "
               f"corrimão · {n.get('travessao', 0)} de travessa · {n.get('rodape', 0)} de rodapé\n"
               f"Peso: {kgm:.1f} kg/m ({W / max(L, 1.0):.3f} kN/m)").replace(".", ",")
        ang = GC.inclinacao_max(linhas)
        if ang > 1.0:
            txt += (f"\nLinha inclinada (até {ang:.0f}°): postes na vertical, corrimão paralelo à linha, vão medido "
                    "ao longo dela")
        if t["gc_analise"] == "peso":
            txt += ("\nSó peso: carga distribuída nas barras sob a linha (nenhuma barra criada); trecho sem barra: "
                    "concentrada nos apoios mais próximos")
        return txt

    def clique_trelica(self, x, y) -> bool:
        """Linha do esboço: põe/tira; barra de um guarda-corpo: abre (editando: marca o tubo); nó ou outra barra:
        ponto(s) da linha nova."""
        if self.ferr_solda != MODO:
            return super().clique_trelica(x, y)
        j, m, fs = self.j, self.m, self._fs
        k = self.linha_na_tela(x, y)
        if k is not None:
            lid = self.linhas[k]["id"]
            feita = next((t for t in T3.lista(S.esboco_do_modelo(m)) if t["tipo"] == MODO and lid in t["linhas"]),
                         None)
            if feita is not None and feita["nome"] != fs.get("editar"):
                return self._editar_feature(feita)
            ids = fs.setdefault("linhas", [])
            ids.remove(lid) if lid in ids else ids.append(lid)
            return self._gc_mudou()
        n = j.entidade_na_tela(x, y, "nos")
        f = j.entidade_na_tela(x, y, "barras") if n is None else None
        if n is None and f is None:
            j.log("Guarda-corpo: clique numa linha do esboço, num nó ou numa barra.")
            return False
        if f is not None:
            t = T3.da_barra(m, f)
            if t is not None and fs.get("editar") == t["nome"]:
                return self._marcar_tubo(f)
            if t is not None and t["tipo"] == MODO:
                return self._editar_feature(t)
        pts = list(fs.get("pontos", []))
        novos = [m.juntas[n]] if n is not None else [m.juntas[m.barras[f][q]] for q in ("i", "j")]
        if pts and len(novos) == 2 and GC._igual(novos[1], pts[-1]):
            novos = novos[::-1]                                # barra: continua a partir da ponta que já está
        for p in novos:
            if pts and GC._igual(p, pts[-1]):
                continue
            pts.append(np.asarray(p, float).copy())
        self._escrever_pontos_gc(pts)
        return self._gc_mudou()

    def _gc_mudou(self) -> bool:
        self.campos_trelica()
        self.j.desenhar()
        return True

    def _editar_feature(self, t: dict) -> bool:
        ok = super()._editar_feature(t)
        if self.ferr_solda == MODO:
            self._escrever_pontos_gc([])
            self.campos_trelica()
        return ok

    def aplicar_trelica(self) -> bool:
        """✓: a linha nova (pontos) vira linhas do esboço; cria (ou refaz) o guarda-corpo."""
        if self.ferr_solda != MODO:
            return super().aplicar_trelica()
        j, m, fs = self.j, self.m, self._fs
        pts = self._pontos_gc()
        ids = list(fs.get("linhas", []))
        if not ids and len(pts) < 2:
            j.log("Guarda-corpo: escolha a linha do piso (ou crie: clique em nós/barras ou digite os pontos).")
            return False
        v = self._valores()
        try:
            GC.segmentos_linhas({**T3.PADRAO, **v}, self.linhas_gc())   # erro antes de mexer no modelo
        except ValueError as ex:
            j.log(f"Guarda-corpo: {ex}.")
            return False
        j.marco()
        e = S.esboco_do_modelo(m)
        novas = [S.nova_linha(e, a, b)["id"] for a, b in zip(pts[:-1], pts[1:]) if not GC._igual(a, b)]
        ids += novas
        try:
            t = T3.editar(m, fs["editar"], linhas=ids, **v) if fs.get("editar") else T3.nova(m, MODO, ids, **v)
        except ValueError as ex:
            e["linhas"] = [ln for ln in e["linhas"] if ln["id"] not in novas]
            j.log(f"Guarda-corpo: {ex}.")
            return False
        fs["linhas"] = ids
        self._escrever_pontos_gc([])
        aviso = f" AVISO: {t.pop('_aviso')}." if t.get("_aviso") else ""
        if GC.so_peso(t):
            ids = [x for x in str(t.get("gc_cargas", "")).split(";") if x]
            nb, nc = sum(x.startswith("b:") for x in ids), sum(not x.startswith("b:") for x in ids)
            txt = f"{t['gc_w']:.3f} kN/m em {nb} barra(s)" if nb else ""
            if nc:
                txt += (" + " if txt else "") + f"{t.get('gc_conc', 0.0) / 1000:.3f} kN concentrados em {nc} ponto(s)"
            j.log(f"{t['nome']}: só peso — {txt.replace('.', ',')} no padrão {t['gc_padrao']}." + aviso)
        else:
            j.log(f"{t['nome']}: {len(t['barras'])} barra(s) — postes {t['p_poste']}, corrimão {t['p_corrimao']}, "
                  f"altura {t['gc_h']:g} mm." + aviso)
        return True
