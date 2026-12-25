"""Andaime envolvendo objeto na vista (pedido de 17/dez): opção "Forma: Em volta de um objeto" do botão Andaime (a
mesma ferramenta, sem botão duplicado; trocar a forma troca o painel) → PropertyManager com o eixo do objeto
central (clique numa linha do esboço, numa barra/coluna ou num nó — ou o centro e a direção digitados), o raio de
atuação (ou a folga até o objeto), nº de montantes, altura, passo dos anéis, diagonais e pontas sobrando. A prévia
(verde) e o objeto (cilindro transparente) acompanham cada valor; ✓ cria a feature (nucleo.trelica3d, tipo
"envolve") com os tubos afastados e as abraçadeiras do andaime. Clicar num tubo dela abre a feature para editar.

Mixin colocado ANTES de AcoesTrelicaMixin em ControleEsboco: com a ferramenta "envolve" responde aqui, nas outras
passa para a treliça/andaime (super)."""
from __future__ import annotations

import math

import numpy as np
import pyvista as pv

from interface.esboco.acoes_soldagem import CONF
from interface.esboco.acoes_trelica import FORMAS, TIPOS
from nucleo import ligar_features as LF
from nucleo import andaime as A
from nucleo import andaime_envolve as AV
from nucleo import esboco as S
from nucleo import trelica3d as T3

MODO = AV.TIPO
_MM = (10.0, 1e6, " mm", 1)
_COORD = (-1e7, 1e7, " mm", 1)
_DIR = (-1.0, 1.0, "", 3)
EIXO = ("env_cx", "env_cy", "env_cz", "env_ux", "env_uy", "env_uz")
CAMPOS = [
    ("forma", "Forma", "opcao", "envolve", FORMAS),
    ("montantes", "Montantes em volta", "num", 4, (3.0, 24.0, "", 0)),
    ("env_modo", "Raio definido por", "opcao", "raio", AV.MODOS_RAIO),
    ("env_raio", "Raio de atuação", "num", AV.PADRAO["env_raio"], _MM),
    ("env_obj_d", "Ø / largura do objeto", "num", AV.PADRAO["env_obj_d"], (0.0, 1e6, " mm", 1)),
    ("env_folga", "Folga objeto → tubo", "num", AV.PADRAO["env_folga"], (0.0, 1e5, " mm", 1)),
    ("altura", "Altura (ao longo do eixo)", "num", 6000.0, _MM),
    ("env_base", "Início acima do pé do eixo", "num", 0.0, _COORD),
    ("nivel", "Passo entre anéis", "num", 1500.0, _MM),
    ("diagonais", "Diagonais nas faces", "opcao", "zigue", AV.DIAGONAIS),
    ("env_prolong", "Pontas além do canto", "num", AV.PADRAO["env_prolong"], (0.0, 5000.0, " mm", 1)),
    ("env_giro", "Giro do polígono", "num", AV.PADRAO["env_giro"], (-180.0, 180.0, " °", 1)),
    ("base", "Pé", "opcao", True, {True: "Anel no pé", False: "Pé livre"}),
    ("diametro", "Diâmetro do tubo", "num", A.TUBO_D, (5.0, 2000.0, " mm", 1)),
    ("parede", "Parede do tubo", "num", A.TUBO_T, (0.5, 200.0, " mm", 1)),
    ("apoio", "Apoio dos montantes", "opcao", "rotula", T3.APOIOS_BASE),
    ("rotuladas", "Ligações", "opcao", True, {True: "Braçadeiras rotuladas (montante contínuo)", False: "Tudo rígido"}),
    ("lig_ext", "Outras peças", "opcao", "nao", LF.OPCOES),
    ("afastados", "Tubos", "opcao", True, {True: "Afastados, com abraçadeira (como na obra)",
                                          False: "No mesmo nó (eixos se cruzam)"}),
    ("env_cx", "Centro X (sem linha)", "num", 0.0, _COORD),
    ("env_cy", "Centro Y (sem linha)", "num", 0.0, _COORD),
    ("env_cz", "Centro Z (sem linha)", "num", 0.0, _COORD),
    ("env_ux", "Eixo — direção X", "num", 0.0, _DIR),
    ("env_uy", "Eixo — direção Y", "num", 0.0, _DIR),
    ("env_uz", "Eixo — direção Z", "num", 1.0, _DIR)]
CONF_ENVOLVE = {MODO: ("Andaime envolvendo objeto", "Clique no eixo do objeto central: linha do esboço, barra (coluna) "
                       "ou nó — ou digite o centro e a direção do eixo (inclinado vale). Ajuste montantes, raio ou "
                       "folga, altura e passo: a prévia acompanha; ✓ cria com as abraçadeiras.", CAMPOS)}
CONF.update(CONF_ENVOLVE)
TIPOS[MODO] = AV.TIPO                         # clicar num tubo da feature (em qualquer ferramenta) abre ela aqui


def largura_secao(s: dict | None) -> float:
    """Ø do objeto pela seção da barra: tubo/círculo = diâmetro; outras = diagonal da seção (o que precisa caber)."""
    if not s:
        return 0.0
    t3, t2 = float(s.get("t3", 0) or 0), float(s.get("t2", 0) or 0)
    return t3 if str(s.get("Shape", "")) in ("Pipe", "Circle") else math.hypot(t2, t3)


class AcoesEnvolveMixin:
    """Andaime envolvendo objeto. (parte de ControleEsboco, antes de AcoesTrelicaMixin)."""

    def _carregar_trelica(self, modo: str):
        if modo != MODO:
            return super()._carregar_trelica(modo)
        titulo, ajuda, campos = CONF_ENVOLVE[MODO]
        self.pfs.carregar(titulo, ajuda, campos)
        from interface.esboco.cotas_outros import registrar_env
        registrar_env(self)                                    # foco num campo de medida: cota na vista
        self.campos_trelica()

    def _valores(self) -> dict:
        """Valores do painel da treliça/andaime sem a "Forma" (só escolhe a ferramenta, não vai para a feature)."""
        v = super()._valores()
        v.pop("forma", None)
        return v

    def _valores_envolve(self) -> dict:
        v = self.pfs.valores()
        v.pop("forma", None)
        v["montantes"] = int(v["montantes"])
        return v

    def campos_trelica(self):
        """Raio OU objeto/folga habilitados conforme o modo; centro/direção só sem linha; texto com o resumo."""
        if self._forma_trocada():
            return None
        if self.ferr_solda != MODO:
            return super().campos_trelica()
        cs, v = self.pfs.campos, self.pfs.valores()
        folga = v["env_modo"] == "folga"
        cs["env_raio"].setEnabled(not folga)
        cs["env_folga"].setEnabled(folga)
        for k in EIXO:
            cs[k].setEnabled(not self._fs.get("linhas"))
        self.pfs.definir_sel(self.texto_envolve())

    def _forma_trocada(self) -> bool:
        """Andaime: "Forma" diferente da ferramenta aberta → troca o painel (Andaime ⇄ envolvendo objeto), depois do
        sinal do combo. Editando uma feature a forma fica a dela."""
        w = self.pfs.campos.get("forma") if self.ferr_solda in ("andaime", MODO) else None
        if w is None:
            return False
        alvo = MODO if self.ferr_solda == MODO else "grade"
        if w.currentData() == alvo:
            return False
        if self._fs.get("editar"):
            w.blockSignals(True)
            w.setCurrentIndex(max(0, w.findData(alvo)))
            w.blockSignals(False)
            return False
        from PySide6.QtCore import QTimer
        novo = MODO if w.currentData() == MODO else "andaime"
        QTimer.singleShot(0, self, lambda: self.ferr_solda in ("andaime", MODO) and self.iniciar_solda(novo))
        return True

    def texto_envolve(self) -> str:
        """O que foi escolhido + o que vai ser criado (montantes, anéis, diagonais, raio e folga até o objeto)."""
        fs = self._fs
        sel = f"Editando {fs['editar']}" if fs.get("editar") else fs.get("sel", "Eixo: centro e direção digitados")
        v = self._valores_envolve()
        try:
            t = {**T3.PADRAO, **v, "tipo": MODO}
            R = AV.raio_da_feature(t)
            n = AV.resumo(self.segmentos_previa())
        except ValueError as ex:
            return f"{sel}\n{ex}"
        folga = AV.folga_real(R, v["env_obj_d"], v["montantes"], v["diametro"], bool(v["afastados"]))
        txt = (f"{sel}\n{v['montantes']} montantes · {n.get('longarina', 0)} tubos de anel · "
               f"{n.get('diagonal', 0)} diagonais\nraio {R:.0f} mm · folga até o objeto {folga:.0f} mm")
        return txt + (" — BATE NO OBJETO" if folga < 0 else "")

    def clique_trelica(self, x, y) -> bool:
        """Linha do esboço = eixo; barra = coluna (eixo, altura e Ø pela seção); nó = centro com eixo vertical;
        tubo de uma feature envolvente = abre para editar (editando: marca o tubo, Delete tira)."""
        if self.ferr_solda != MODO:
            return super().clique_trelica(x, y)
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
            L = float(np.linalg.norm(np.asarray(ln["b"], float) - np.asarray(ln["a"], float)))
            self._fs = {"linhas": [ln["id"]], "sel": f"Eixo: linha do esboço ({L:.0f} mm)"}
            self.pfs.definir("altura", max(L, 10.0))
            self.pfs.definir("env_base", 0.0)
            pts = [(np.asarray(ln["a"], float) + np.asarray(ln["b"], float)) / 2]
        else:
            f = j.entidade_na_tela(x, y, "barras")
            t = T3.da_barra(m, f) if f is not None else None
            if t is not None and t["tipo"] == MODO:
                return self._editar_feature(t)
            if f is not None:
                pts = self._eixo_da_barra(f)
            else:
                no = j.entidade_na_tela(x, y, "nos")
                if no is None:
                    j.log("Andaime envolvendo objeto: clique numa linha do esboço, numa barra (coluna) ou num nó.")
                    return False
                c = np.asarray(m.juntas[no], float)
                self._eixo_digitado(c, (0.0, 0.0, 1.0), f"Centro no nó {no}, eixo vertical")
                pts = [c]
        self._fs_pts = pts
        self.campos_trelica()
        j.desenhar()
        return True

    def _eixo_digitado(self, c, u, sel: str):
        self._fs = {"linhas": [], "sel": sel}
        for k, x in zip(EIXO, (*c, *u)):
            self.pfs.definir(k, float(x))

    def _eixo_da_barra(self, f: int) -> list:
        """A barra é o objeto: eixo do pé (ponta mais baixa) ao topo, altura = comprimento, Ø pela seção, raio
        pela folga."""
        m = self.m
        a, b = (np.asarray(m.juntas[m.barras[f][q]], float) for q in ("i", "j"))
        if b[2] < a[2]:
            a, b = b, a
        L = float(np.linalg.norm(b - a))
        self._eixo_digitado(a, (b - a) / L, f"Objeto: barra {f} ({m.barras[f]['secao']}, {L:.0f} mm)")
        self.pfs.definir("altura", max(L, 10.0))
        self.pfs.definir("env_base", 0.0)
        d = largura_secao(m.secoes.get(m.barras[f]["secao"]))
        if d > 0:
            self.pfs.definir("env_obj_d", d)
            self.pfs.definir("env_modo", "folga")
        return [(a + b) / 2]

    def segmentos_previa(self) -> list:
        if self.ferr_solda != MODO:
            return super().segmentos_previa()
        t = {**T3.PADRAO, **self._valores_envolve(), "tipo": MODO, "linhas": list(self._fs.get("linhas", [])),
             "nome": "prévia"}
        try:
            return T3.segmentos(self.m, t)
        except ValueError:
            return []

    def eixo_previa(self):
        """(centro, direção) do eixo com os valores atuais; None se inválido."""
        ls = {ln["id"]: ln for ln in self.linhas}
        ids = [i for i in self._fs.get("linhas", []) if i in ls]
        try:
            return AV.eixo_da_feature(self._valores_envolve(), ls[ids[0]] if ids else None)
        except ValueError:
            return None

    def desenhar_trelica(self, pl):
        """Prévia dos tubos (super) e o objeto central como cilindro transparente."""
        super().desenhar_trelica(pl)
        pl.remove_actor("envolve_objeto")
        if self.ferr_solda != MODO:
            return
        v, eixo = self._valores_envolve(), self.eixo_previa()
        if eixo is None or v["env_obj_d"] <= 0:
            return
        c, u = eixo
        meio = c + u * (v["env_base"] + v["altura"] / 2)
        cil = pv.Cylinder(center=meio, direction=u, radius=v["env_obj_d"] / 2, height=v["altura"], resolution=32)
        pl.add_mesh(cil, color="#90a4ae", opacity=0.3, pickable=False, name="envolve_objeto")

    def aplicar_trelica(self) -> bool:
        """✓: cria (ou refaz) a feature envolvente — com linha do esboço ou com o centro/direção do painel."""
        if self.ferr_solda != MODO:
            return super().aplicar_trelica()
        from nucleo.ligar_tubos import eh_ligacao
        j, m, fs = self.j, self.m, self._fs
        v = self._valores_envolve()
        j.marco()
        try:
            t = T3.editar(m, fs["editar"], **v) if fs.get("editar") else T3.nova(m, MODO, fs.get("linhas", []), **v)
        except ValueError as ex:
            j.log(f"Andaime envolvendo objeto: {ex}.")
            return False
        n_abr = sum(1 for f in t["barras"] if f in m.barras and eh_ligacao(m, f))
        j.log(f"{t['nome']}: {len(t['barras'])} barra(s), {n_abr} abraçadeira(s) — tubo Ø{t['diametro']:g} × "
              f"{t['parede']:g} mm, raio {AV.raio_da_feature(t):.0f} mm.")
        return True
