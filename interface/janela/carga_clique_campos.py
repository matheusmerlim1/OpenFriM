"""Campos do painel de cargas e fixações (separado de interface/janela/carga_clique.py em 23/dez): o que cada tipo
pede e o que aparece/liga conforme as escolhas. Cargas: padrão (+ cor do padrão), MODO da direção (alinhada a uma
coordenada, componentes numa carga só, alinhada a um plano — nucleo/carga_direcoes), direção, valor, componentes
(Fx … Mz no nó; qx qy qz / Px Py Pz na barra, global ou local), plano/sentido/ângulo, trapézio, trecho, repartir.
Fixação: tipo de apoio, GDL, atrito, base em concreto."""
from __future__ import annotations

from nucleo import carga_clique as CC
from nucleo import carga_direcoes as CD
from nucleo.edicao.constantes import APOIOS

SIM = {"": "Não", "sim": "Sim"}
ROT_COMP = {"dist": ("qx", "qy", "qz", "q1", "q2", "q3"), "ponto": ("Px", "Py", "Pz", "P1", "P2", "P3")}


def campos(j) -> list:
    t, p = j.cc_tipo, j._cc_par
    if t == "sapata":                                           # sapata sob o apoio (22/dez)
        from interface.janela import sapata_painel as SPP
        return SPP.campos(j)
    if t == "apoio":
        ops = {k: k for k in APOIOS if k != "Livre"}
        ops.update({"Livre": "Livre (tirar o apoio)", CC.APOIO_PERSONALIZADO: CC.APOIO_PERSONALIZADO})
        return [("apoio", "Tipo de apoio", "opcao", p["apoio"], ops),
                ("gdl", "GDL presos (Personalizado)", "texto", p["gdl"], "ex.: U1 U2 U3 R3"),
                ("atrito", "Deslizante com atrito", "opcao", p["atrito"], SIM),
                ("mu", "Coeficiente de atrito μ", "num", p["mu"], (0.0, 2.0, "", 3)),
                ("chumbador", "Base em concreto (chumbadores)", "marcar", p["chumbador"], "sim"),
                ("fc", "Concreto f'c", "num", j._cc_fc(), (10.0, 120.0, " MPa", 1))]
    un = CC.UNIDADE[t]
    barra = t in ("dist", "ponto")
    dirs = dict(CC.DIRECOES) if t != "momento" else {k: f"Eixo {v.split()[0].replace('Gravidade', '−Z')}"
                                                     for k, v in CC.DIRECOES.items() if k != "Gravity"}
    if barra:
        dirs.update(CD.LOCAIS)
    d = p["direcao"] if p["direcao"] in dirs else next(iter(dirs))
    pls = list(CD.planos(j.proj.sap))
    out = [("padrao", "Padrão de carga", "perfil", p["padrao"], list(j.proj.sap.padroes)),
           ("modo", "Modo da direção", "opcao", p.get("modo") or CD.modo(p), CD.MODOS),
           ("direcao", "Direção" if t != "momento" else "Eixo do momento", "opcao", d, dirs),
           ("plano", "Plano", "opcao", p.get("plano") if p.get("plano") in pls else pls[0], {n: n for n in pls}),
           ("sentido", "Sentido", "opcao", p.get("sentido") or "normal", CD.SENTIDOS),
           ("ang", "Ângulo no plano (de u para v)", "num", p.get("ang", 0.0), (-360.0, 360.0, " °", 1)),
           ("valor", "Valor" if t != "dist" else "Valor (início)", "num", p["valor"], (-1e6, 1e6, f" {un}", 3))]
    if barra:
        out.append(("sistema", "Sistema dos componentes", "opcao", p.get("sistema") or "global", CD.SISTEMAS))
    for k in CC.COMPONENTES.get(t, ()):
        rot = ROT_COMP[t][("fx", "fy", "fz").index(k)] if barra else k.capitalize()
        suf = f" {un}" if barra else " kN" if k[0] == "f" else " kN·m"
        out.append((k, rot, "num", p.get(k, 0.0), (-1e6, 1e6, suf, 3)))
    if t == "dist":
        out += [("variavel", "Variação", "opcao", p["variavel"], {"": "Uniforme", "trap": "Trapézio"}),
                ("valor_fim", "Valor no fim", "num", p["valor_fim"], (-1e6, 1e6, f" {un}", 3)),
                ("trecho", "Onde", "opcao", p["trecho"], {"": "Barra inteira", "sim": "Trecho (de / até)"}),
                ("a", "De (a partir do nó I)", "num", p["a"], (0, 1e7, " mm", 1)),
                ("b", "Até", "num", p["b"], (0, 1e7, " mm", 1))]
    if t == "ponto":
        out += [("medida", "Distância medida em", "opcao", p["medida"],
                 {"abs": "mm a partir do nó I", "rel": "fração de L (0–1)"}),
                ("dist", "Distância", "num", p["dist"], (0, 1e7, "", 3))]
    reps = {k: v for k, v in CC.REPARTE.items() if k != "pressao" or t == "dist"}
    out.append(("reparte", "Aplicar", "opcao", p["reparte"] if p["reparte"] in reps else "item", reps))
    if t == "dist":
        out.append(("area", "Área carregada", "num", p["area"], (0, 1e7, " m²", 3)))
    return out


def habilitar(j):
    """Liga/desliga e mostra/esconde os campos conforme as escolhas (modo, trapézio, trecho, pressão, Personalizado,
    atrito, norma)."""
    if j.cc_tipo == "sapata":
        from interface.janela import sapata_painel as SPP
        return SPP.habilitar(j)
    c, v, f = j.pcc.campos, j.pcc.valores(), j.pcc.form
    norma = bool(j.cc_norma.id()) if j.cc_tipo in CC.NORMA else False
    md = "eixo" if norma else v.get("modo", "eixo")
    if "modo" in c:
        c["modo"].setEnabled(not norma)
        f.setRowVisible(c["direcao"], md == "eixo")
        for k in ("plano", "sentido"):
            f.setRowVisible(c[k], md == "plano")
        f.setRowVisible(c["ang"], md == "plano" and v.get("sentido") == "angulo")
    if "sistema" in c:
        f.setRowVisible(c["sistema"], md == "comp")
    for k in CC.COMPONENTES["no"]:
        if k in c:
            f.setRowVisible(c[k], md == "comp")
            if j.cc_tipo in ROT_COMP:                          # qx/q1 conforme o sistema
                lb = f.labelForField(c[k])
                i = ("fx", "fy", "fz").index(k) + (3 if v.get("sistema") == "local" else 0)
                if lb is not None:
                    lb.setText(ROT_COMP[j.cc_tipo][i])
    if "valor" in c:
        f.setRowVisible(c["valor"], md != "comp")
        rep, un = v.get("reparte"), CC.UNIDADE[j.cc_tipo]
        c["valor"].setSuffix(" kN/m² (pressão)" if rep == "pressao" else
                             f" {'kN' if j.cc_tipo == 'dist' else un} (total)" if rep == "total" else f" {un}")
    for k in ("valor", "variavel", "valor_fim", "trecho", "a", "b", "reparte", "area", "medida", "dist"):
        if k in c:
            c[k].setEnabled(not norma)
    if "valor_fim" in c:
        uni = md == "comp"                                     # componentes: uniforme (um valor por direção)
        c["valor_fim"].setEnabled(not norma and not uni and v["variavel"] == "trap" and v.get("reparte") == "item")
        c["variavel"].setEnabled(not norma and not uni and v.get("reparte") == "item")
    if "trecho" in c:
        parte = v["trecho"] == "sim" and v.get("reparte") == "item"
        c["trecho"].setEnabled(not norma and v.get("reparte") == "item")
        for k in ("a", "b"):
            f.setRowVisible(c[k], parte)
        f.setRowVisible(c["area"], v.get("reparte") == "pressao")
    if "gdl" in c:
        c["gdl"].setEnabled(v["apoio"] == CC.APOIO_PERSONALIZADO)
        c["mu"].setEnabled(v["atrito"] == "sim")
        j._cc_chumb_mostrar(v["chumbador"] == "sim")
        f.setRowVisible(c["fc"], v["chumbador"] == "sim")
    elif "padrao" in c:
        j._cc_cor_mostrar()                                    # botão da cor do padrão logo abaixo dele
    if "padrao" in c and v["padrao"] in j.proj.sap.padroes:
        j._cc_mostrar_padrao()
    travado = bool((j.cc_gr_atual() or {}).get("travado"))
    j.pcc.grupo.setEnabled(not travado)                        # carga que o painel não representa: só a tabela
