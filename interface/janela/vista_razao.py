"""Vista "Razão (norma)": cores da razão de cada barra (faixas do SAP2000) nas linhas, no diagrama ou — com
"Resultados: perfis" — nos perfis 3D (19/dez: antes a razão ficava sempre nas linhas e o botão perfis ↔ linhas não
mudava nada nesta vista; o feixe de N tubos aparece com os N tubos, como nas outras vistas de resultado)."""
from __future__ import annotations

import numpy as np
import pyvista as pv

from interface.editor import fmt
from nucleo.normas import instavel as IV
from interface.janela import legenda_caixa as LC
from interface.janela.constantes import FAIXAS_AISC, faixa_aisc


def _rgb(valores) -> np.ndarray:
    """Cor da faixa da razão (como no SAP2000) de cada valor, em RGB de 0 a 255 — a cor de cada valor DISTINTO uma vez
    (22/dez: era um pv.Color por ponto do sólido, ~3 s por desenho num prédio de 438 barras) e um pv.Color por
    COR (r55: as faixas são 5 — andaime de 12 mil barras, ~13 mil razões distintas: 0,17 s → ~0,01 s)."""
    if isinstance(valores, np.ndarray) and valores.dtype == np.float64:
        v = valores.reshape(-1)                         # r62: já são floats (o sólido: ~280 mil pontos, 30 ms)
    else:
        v = np.asarray([float(x) for x in valores], float).reshape(-1)
    if not len(v):
        return np.zeros((0, 3), np.uint8)
    uni, inv = np.unique(v, return_inverse=True)
    hexa = [faixa_aisc(float(x)) for x in uni]
    rgb = {h: pv.Color(h).int_rgb for h in dict.fromkeys(hexa)}
    cores = np.array([rgb[h] for h in hexa], np.uint8).reshape(-1, 3)
    return cores[inv.reshape(-1)]


def _memo(j, nome, objs, vals, fazer):
    """Tempo r60: contas da razão guardadas por versão do modelo (interface.janela.versao_modelo.memo_varios) para
    os mesmos objetos (modelo, geometria, verificação) — trocar a combinação ou selecionar uma barra na vista Razão
    não as refaz (andaime de 11 mil barras: ~200 ms por troca)."""
    from interface.janela.versao_modelo import memo_varios
    return memo_varios(j, nome, objs, vals, fazer, 4)


def desenhar_razao(j, pl, combo, pts, g, pts_s, elem_s, fs, tam, rot_p, rot_t) -> tuple[str, bool]:
    """Desenha a razão da norma; devolve (cabeçalho, se os perfis 3D foram desenhados)."""
    aisc = j.aisc
    so_eixos = not len(g["elementos"]) and len(elem_s)  # r49: modelo em CASCAS — a malha não tem elemento de barra
    if so_eixos:                                        # ("vista indisponível: … 'cor' … shape (0, 3)"): a razão
        pts, g = pts_s, {"barra": np.asarray(fs), "elementos": np.asarray(elem_s)}   # vai nos eixos das barras

    def cores():
        r = np.array([aisc.get(f, {}).get("razao", 0.0) for f in g["barra"]])
        return r, _rgb(r)
    gk = (g["barra"].tobytes(), g["elementos"].tobytes(), pts.tobytes())     # geometria() devolve cópias: pelo valor
    raz_e, rgb_e = _memo(j, "razao_cores", (j.proj.sap, aisc), gk[:1], cores)
    malha = j._linhas(pts, g["elementos"])
    malha.cell_data["barra"] = g["barra"]
    malha.cell_data["cor"] = rgb_e.copy()
    solidos = None
    if j.ac_diagrama.isChecked():                       # razão como diagrama (faixa com as cores do SAP)
        from interface.janela.diagrama_vista import diagrama

        def diag():
            P, F, V = diagrama(j, pts, g, raz_e, tam)
            return P, F, V, _rgb(V)
        Pd, Fd, Vd, rgb_d = _memo(j, "razao_diagrama", (j.proj.sap, aisc), gk + (tam,), diag)
        pl.add_mesh(malha, color=j._cores()["texto"], line_width=2, pickable=True)
        if len(Fd):
            dg = pv.PolyData(Pd.copy(), faces=Fd.copy())
            dg.point_data["cor"] = rgb_d.copy()
            pl.add_mesh(dg, scalars="cor", rgb=True, opacity=0.9, pickable=False, name="diagrama")
    else:
        if j.ck_perfis_res.isChecked() and not so_eixos:
            solidos = j.solidos_deformados(combo, pts, raz_e)
        if solidos is not None:                         # linhas finas só para o clique; o sólido mostra a razão
            pl.add_mesh(malha, color="#455a64", line_width=1, opacity=0.25, pickable=True)
            from interface.janela.solidos_base import com_normais
            sol = com_normais(j, solidos)               # r62: geometria das normais guardada, como nas outras vistas
            sol.point_data["cor"] = _rgb(sol.point_data["resultado"])
            pl.add_mesh(sol, scalars="cor", rgb=True, smooth_shading=True, ambient=0.3, diffuse=0.7,
                        pickable=False, name="perfil_resultado")
        else:
            pl.add_mesh(malha, scalars="cor", rgb=True, line_width=6, pickable=True)
            from interface.janela.feixe_vista import marcar_feixes
            marcar_feixes(j, pl, pts, g["elementos"], g["barra"])
    LC.legenda_caixa(j, pl, [[t, c] for _, c, t in FAIXAS_AISC], "rectangle", (0.14, 0.2), "legenda_razao")
    lim_fig = getattr(j, "_razao_limite_fig", None)        # figura da memória: "barra: razão" só acima do limite
    if lim_fig is not None:
        from nucleo.memoria_calculo.razao_rotulos import rotuladas
        meio = pts_s[elem_s].mean(axis=1)
        pos = {}
        for k, f in enumerate(fs):
            pos.setdefault(f, meio[k])
        j._rotulos_razao = rotuladas(aisc, lim_fig)
        for f, r in j._rotulos_razao:
            if f in pos:
                rot_p.append(pos[f])
                rot_t.append(f"{f}: {IV.texto(r, 2, fmt)}")
    elif j.ck_valores.isChecked():
        def valores():
            meio = pts_s[elem_s].mean(axis=1)
            raz = np.array([aisc.get(f, {}).get("razao", 0.0) for f in fs])
            ks = j._espalhar(meio, raz, 0.035 * tam)
            return [meio[k] for k in ks], [IV.texto(raz[k], 2, fmt) if raz[k] >= 0.005 else "0" for k in ks]
        vp, vt = _memo(j, "razao_valores", (j.proj.sap, pts_s, elem_s, fs, aisc), (tam,), valores)
        rot_p.extend(vp)
        rot_t.extend(vt)
    f_pior, pior = _memo(j, "razao_pior", (aisc,), (), lambda: max(aisc.items(), key=lambda kv: kv[1]["razao"]))
    cab = (f"Razão {pior.get('norma', 'AISC 360-16')} ({pior['metodo']}) — envoltória de "
           f"{len(j.proj.combos_aco())} combinação(ões); máxima {IV.texto(pior, 2, fmt)} na barra {f_pior}")
    return cab, solidos is not None
