"""Memória de cálculo do andaime no SMath Studio (.sm) — no formato da memória de andaime da equipe (SMath) (pedido de 15/dez): premissas,
resumo executivo, documentos de referência, dimensões, resistências, cargas, verificações do PIOR CASO com as contas
vivas (o SMath refaz: flambagem pela E3, interação H1-1, seção dos tubos pela equação (9) e abraçadeiras pela
expressão (10) da EN 12811-1, com a errata do CEN), quadro-
resumo, conclusão e, no fim, as análises do programa (imagens, tabela das abraçadeiras e o passo a passo AISC).
Os números vêm de nucleo.memoria_andaime.dados."""
from __future__ import annotations

from pathlib import Path

from nucleo import abracadeiras as AB
from nucleo import feixe_conjunto as FC
from nucleo.relatorio_analise import _num, identificacao


def _cab(r, d: dict, dados: dict, proj) -> None:
    ident = identificacao(dados)
    if dados.get("cliente") or dados.get("documento"):
        r.texto(" — ".join(x for x in (dados.get("cliente", ""), dados.get("documento", "")) if x), negrito=True,
                alinhamento="center")
    if ident:
        r.texto("; ".join(f"{a}: {b}" for a, b in ident) + ".", alinhamento="left")
    r.titulo("1. Premissas", nivel=1)
    r.texto("Andaime tubular (tubo e abraçadeira) analisado como pórtico espacial no OpenFriM, análise linear de 1ª "
            "ordem, com as cargas e combinações do modelo. Tubos verificados pela AISC 360 (ASD — tensões admissíveis) "
            "com K = 1 e comprimento destravado = distância entre abraçadeiras (nós). Abraçadeiras verificadas pela "
            "EN 12811-1:2003 com a errata do CEN (10.3.3.5, Tabela C.1, expressão (10) com 2·MB,d), com Ed = γF·E e "
            "Rd = Rk/γM; abraçadeiras que escorregam e giram (sem momento), hipótese a favor da segurança aceita pelo "
            "10.2.3.4.1. Tubos verificados também pela EN 12811-1 10.3.3.2, equação (9) — interação de seção força "
            "normal × momento com γF = 1,5 e γM = 1,1; a flambagem continua pela AISC 360 E3. Pés: reação máxima "
            "informada para o dimensionamento da base (sapata/apoio).")
    if any(FC.eh_conjunto(s) for s in getattr(getattr(proj, "sap", None), "secoes", {}).values()):
        r.texto(FC.HIPOTESE)                        # feixes em ação conjunta (Steiner; PA a cada 250 mm)
    if dados.get("premissas"):
        r.texto(dados["premissas"])
    r.titulo("2. Resumo executivo", nivel=1)
    sit = "ATENDE" if d["atende"] else "NÃO ATENDE"
    r.texto(f"Fator de utilização máximo FU = {d['fu_max']:.2f} — o andaime {sit} às verificações do pior caso de "
            f"cada tipo de tubo e de abraçadeira ({len(d['quadro'])} verificações; quadro no item 8).", negrito=True)
    r.titulo("3. Documentos de referência", nivel=1)
    r.texto("AISC 360 — Specification for Structural Steel Buildings (ASD).\nEN 12811-1:2003 (com a errata do CEN; "
            "UNE-EN 12811-1:2005) — Temporary works equipment, Part 1: Scaffolds — Performance requirements and "
            "general design (10.3.3.2: tubos; Anexo C: abraçadeiras).\n"
            "EN 74-1 — Couplers, spigot pins and baseplates for use in falsework and scaffolds.\nNBR 6494 — "
            "Segurança nos andaimes.\nNR-18 e NR-35 — Segurança no trabalho em altura." +
            (f"\n{dados['referencias']}" if dados.get("referencias") else ""), alinhamento="left")


def _dimensoes_materiais(r, d: dict) -> None:
    r.titulo("4. Dimensões", nivel=1)
    dim = d["dim"]
    if dim:
        r.atribuir("C", f"{_num(dim['C'] / 1000, 3)}'m", "Comprimento (maior lado em planta)")
        r.atribuir("L", f"{_num(dim['L'] / 1000, 3)}'m", "Largura")
        r.atribuir("H", f"{_num(dim['H'] / 1000, 3)}'m", "Altura do conjunto de tubos")
    r.texto(f"{d['n_tubos']} barras de tubo no modelo (cada trecho entre abraçadeiras).", alinhamento="left")
    r.titulo("5. Resistência dos materiais", nivel=1)
    for s in d["secoes"]:
        r.titulo(f"Tubo {s['nome']} — {s['material']}", nivel=2)
        r.atribuir("D", f"{_num(s['D'], 1)}'mm", "Diâmetro externo")
        r.atribuir("t", f"{_num(s['t'], 2)}'mm", "Espessura")
        r.atribuir("A", f"{_num(s['A'], 1)}'mm^2", "Área")
        r.atribuir("I", f"{_num(s['I'], 0)}'mm^4", "Momento de inércia")
        r.calcular("r", "sqrt(I/A)", unidade="mm", descricao="Raio de giração", casas=2)
        r.atribuir("F.y", f"{_num(s['Fy'], 0)}'MPa", "Escoamento")
        r.atribuir("E", f"{_num(s['E'], 0)}'MPa", "Módulo de elasticidade")
    ab = d.get("abrac")
    if ab:
        r.titulo(f"Abraçadeiras — EN 12811-1 Tabela C.1, classe {ab['classe']}", nivel=2)
        r.atribuir("γ.M", _num(ab["gama_m"], 2), "Coeficiente do material (10.3.2.2)")
        for t in ("RA", "SW") + tuple(p for p in ("PA", "PA_F") if any(x["tipo"] == p for x in d.get("abracadeiras", []))):
            rk = AB.TABELA_C1[t].get(ab["classe"]) or AB.TABELA_C1[t][ab["classe"][:1]]
            sfx = t.lower().replace("_", "")
            r.atribuir(f"F.sk{sfx}", f"{_num(rk['Fs'], 1)}'kN", f"{AB.TIPOS[t]}: escorregamento característico")
            r.calcular(f"F.sd{sfx}", f"F.sk{sfx}/γ.M", unidade="kN", descricao="Escorregamento de cálculo", casas=2)


def _cargas(r, d: dict) -> None:
    r.titulo("6. Cargas", nivel=1)
    r.atribuir("P.tubos", f"{_num(d['peso'], 3)}'kN", "Peso próprio dos tubos")
    for c in d["cargas"]:
        partes = []
        if c["peso_proprio"]:
            partes.append(f"peso próprio × {c['peso_proprio']:g}")
        if c["nos"]:
            partes.append(f"{c['nos']} carga(s) nodal(is), vertical total {abs(c['Fz_nos']):.2f} kN")
        if c["barras"]:
            partes.append(f"{c['barras']} carga(s) em barra")
        r.texto(f"Padrão {c['nome']}: {', '.join(partes) or 'sem cargas'}.", alinhamento="left")
    for nome, cb in d["combinacoes"].items():
        r.texto(f"Combinação {nome}: " + " + ".join(f"{f:g}·{p}" for p, f in cb.get("casos", [])) + ".",
                alinhamento="left")
    if d.get("abrac"):
        r.atribuir("γ.F", _num(d["abrac"]["gama_f"], 2), "Coeficiente das ações nas abraçadeiras (EN 12811-1 10.3.2.1)")


def _tubo(r, k: int, g: str, c: dict) -> None:
    s = c["secao"]
    r.titulo(f"7.{k} {g} — barra {c['barra']} ({s['nome']}), combinação {c['combo']}", nivel=2)
    r.atribuir("A", f"{_num(s['A'], 1)}'mm^2", "Área")
    r.atribuir("r", f"{_num(s['r'], 2)}'mm", "Raio de giração")
    r.atribuir("F.y", f"{_num(s['Fy'], 0)}'MPa", "Escoamento")
    r.atribuir("E", f"{_num(s['E'], 0)}'MPa", "Módulo de elasticidade")
    r.atribuir("K", "1", "Fator de comprimento efetivo")
    r.atribuir("L.b", f"{_num(c['L'], 0)}'mm", "Comprimento destravado (entre abraçadeiras)")
    r.atribuir("P.r", f"{_num(c['Pr'], 3)}'kN", "Força normal solicitante" + (" (compressão)" if c["compressao"]
                                                                                  else " (tração)"))
    if c["compressao"]:
        r.calcular("λ", "K*L.b/r", descricao="Esbeltez", casas=1)
        r.calcular("F.e", "π^2*E/λ^2", unidade="MPa", descricao="Tensão crítica de Euler (E3-4)", casas=1)
        if s["Fy"] / c["Fe"] <= 2.25:
            r.calcular("F.cr", "0.658^(F.y/F.e)*F.y", unidade="MPa", descricao="Flambagem inelástica (E3-2)", casas=1)
        else:
            r.calcular("F.cr", "0.877*F.e", unidade="MPa", descricao="Flambagem elástica (E3-3)", casas=1)
        r.atribuir("Ω.c", "1.67", "ASD (E1)")
        r.calcular("P.a", "F.cr*A/Ω.c", unidade="kN", descricao="Compressão admissível", casas=2)
    else:
        r.atribuir("Ω.t", "1.67", "ASD (D2, escoamento)")
        r.calcular("P.a", "F.y*A/Ω.t", unidade="kN", descricao="Tração admissível", casas=2)
    r.calcular("FU.P", "P.r/P.a", descricao="Utilização à força normal", casas=3)
    if c["Mr"] > 1e-4 and c["Ma"]:
        r.atribuir("M.r", f"{_num(c['Mr'], 4)}'kN*'m", "Momento solicitante (resultante)")
        r.atribuir("M.a", f"{_num(c['Ma'], 4)}'kN*'m", "Momento admissível Mn/Ωb (F8, do programa)")
        expr = "P.r/P.a + 8/9*M.r/M.a" if c["eq_h1"] == "H1-1a" else "P.r/(2*P.a) + M.r/M.a"
        r.calcular("FU", expr, descricao=f"Interação {c['eq_h1']}", casas=3)
    else:
        r.calcular("FU", "FU.P", casas=3)
    r.verificar("FU <= 1", "1 = atende")
    r.texto(f"Programa ({c['norma']} {c['metodo']}): razão {c['razao']:.3f} ({c['eq']}).", italico=True,
            alinhamento="left")


def _tubo_en(r, k: int, x: dict) -> None:
    """Pior tubo do grupo pela EN 12811-1 10.3.3.2, equação (9) — verificação de SEÇÃO (sem flambagem)."""
    from nucleo.memoria_andaime import GRUPOS
    from nucleo.normas import en12811 as EN
    r.titulo(f"7.{k} {GRUPOS.get(x['papel'], x['papel'])} — seção pela EN 12811-1, equação (9) — barra {x['barra']} "
             f"({x['secao']}), combinação {x['combo']}", nivel=2)
    r.texto("Verificação de seção (10.3.3.2): momento de cálculo ≤ momento plástico reduzido pela força normal. A "
            "flambagem deste tubo está na verificação pela AISC 360 E3 acima.", italico=True, alinhamento="left")
    r.atribuir("D", f"{_num(x['D'], 1)}'mm", "Diâmetro externo")
    r.atribuir("t", f"{_num(x['t'], 2)}'mm", "Espessura")
    r.atribuir("F.y", f"{_num(x['fy'], 0)}'MPa", "Escoamento")
    r.calcular("d.i", "D - 2*t", unidade="mm", descricao="Diâmetro interno", casas=1)
    r.calcular("A", "π*(D^2 - d.i^2)/4", unidade="mm^2", descricao="Área", casas=1)
    r.calcular("W.el", "π*(D^4 - d.i^4)/(32*D)", unidade="mm^3", descricao="Módulo elástico (B.2)", casas=0)
    r.calcular("W.pl", "(D^3 - d.i^3)/6", unidade="mm^3", descricao="Módulo plástico (B.3)", casas=0)
    r.calcular("α.pl", f"min({_num(EN.ALFA_PL_MAX, 2)}, W.pl/W.el)", descricao="Fator de forma, teto 1,25 (B.11)",
               casas=3)
    r.atribuir("γ.M", _num(x.get("_gm", EN.GAMA_M_ELU), 2), "Coeficiente do material (10.3.2.2)")
    r.calcular("N.pld", "A*F.y/γ.M", unidade="kN", descricao="Força normal plástica de cálculo (B.10)", casas=2)
    r.calcular("M.pld", "α.pl*W.el*F.y/γ.M", unidade="kN*m", descricao="Momento plástico de cálculo (B.11)", casas=3)
    r.calcular("V.pld", "2*A*F.y/(π*sqrt(3)*γ.M)", unidade="kN", descricao="Cortante plástico de cálculo (B.12)",
               casas=2)
    r.atribuir("N.d", f"{_num(abs(x['N']) / 1e3, 3)}'kN", "Força normal de cálculo (×γF)")
    r.atribuir("M.d", f"{_num(x['M'] / 1e6, 4)}'kN*'m", "Momento resultante de cálculo (×γF)")
    r.atribuir("V.d", f"{_num(x['V'] / 1e3, 3)}'kN", "Cortante resultante de cálculo (×γF)")
    r.verificar("V.d <= V.pld/3", "Condição da equação (9): 1 = vale")
    if abs(x["N"]) < x["Npl_d"]:
        r.calcular("M.plNd", "M.pld*cos(π/2*N.d/N.pld)", unidade="kN*m", descricao="Equação (9)", casas=3)
        r.calcular("FU", "M.d/M.plNd", descricao="Utilização da seção", casas=3)
    else:
        r.calcular("FU", "N.d/N.pld + M.d/M.pld", descricao="|N| ≥ Npl,d: seção esgotada", casas=3)
    r.verificar("FU <= 1", "1 = atende")
    r.texto(f"Programa: razão {x['razao']:.3f} (governa {x['governa']})." + (f" {x['aviso']}." if x["aviso"] else ""),
            italico=True, alinhamento="left")


def _abracadeira(r, k: int, x: dict) -> None:
    sfx = x["tipo"].lower().replace("_", "")
    r.titulo(f"7.{k} Abraçadeira {AB.TIPOS[x['tipo']].split(' (')[0].lower()} ({x['tipo']}) — nó {x['no']} ({x['papel2']}), combinação "
             f"{x['combo']}", nivel=2)
    for q, desc in (("Fs1", "escorregamento ao longo do tubo 1"), ("Fs2", "escorregamento ao longo do tubo 2")):
        r.calcular(f"F.{q[1:]}", f"γ.F*{_num(x['Ed'][q] / x.get('_gf', 1.5), 3)}'kN", unidade="kN",
                   descricao=f"{desc} (cálculo)", casas=2)
    if x["tipo"] == "RA":
        r.calcular("F.p", f"γ.F*{_num(x['Ed']['Fp'] / x.get('_gf', 1.5), 3)}'kN", unidade="kN",
                   descricao="arrancamento (cálculo)", casas=2)
        if "Fp" in x["Rd"]:
            r.atribuir("F.pd", f"{_num(x['Rd']['Fp'], 2)}'kN", "Arrancamento de cálculo Fp,k/γM")
    if x.get("giro", True):
        if x["tipo"] == "RA" and "Fp" in x["Rd"]:
            r.calcular("u.p", "F.p/F.pd", descricao="Arrancamento — só informação: com abraçadeira que gira o "
                       "programa verifica o escorregamento (10.2.3.4.1 mantém Fs e Fp; Fp não governa)", casas=3)
        r.calcular("FU", f"max(F.s1, F.s2)/F.sd{sfx}", descricao="Escorregamento (abraçadeira que gira: sem "
                   "momento, sem a expressão (10))", casas=3)
    elif x["tipo"] == "RA":
        mb = "MB" in x["Rd"]
        if mb:
            r.calcular("M.B", f"γ.F*{_num(x['Ed']['MB'] / x.get('_gf', 1.5), 4)}'kN*'m", unidade="kN*m",
                       descricao="momento cruciforme (cálculo)", casas=3)
            r.atribuir("M.Bd", f"{_num(x['Rd']['MB'], 3)}'kN*'m", "Momento cruciforme de cálculo MB,k/γM")
        r.calcular("FU", f"(F.s1 + F.s2)/(2*F.sd{sfx})" + (" + F.p/F.pd" if "Fp" in x["Rd"] else "")
                   + (" + M.B/(2*M.Bd)" if mb else ""), descricao="Expressão (10) (abraçadeira rígida)", casas=3)
    else:
        r.calcular("FU", f"max(F.s1, F.s2)/F.sd{sfx}", descricao="Escorregamento", casas=3)
    r.verificar("FU <= 1", "1 = atende")
    r.texto(f"Programa: razão {x['razao']:.3f} (governa {x['governa']})." + (f" {x['aviso']}." if x.get("aviso") else ""),
            italico=True, alinhamento="left")


def _quadro(r, d: dict) -> None:
    r.titulo("8. Resumo das verificações", nivel=1)
    linhas = [f"{q['verificacao']}: solicitante {q['solicitante']}; admissível {q['admissivel']}; FU = "
              f"{q['fu']:.2f} — {q['situacao']}" for q in d["quadro"]]
    r.texto("Tabela 1 — Verificação / Solicitante / Admissível / FU / Situação\n" + "\n".join(linhas),
            alinhamento="left")
    if d.get("reacao"):
        rc = d["reacao"]
        r.texto(f"Maior reação vertical num pé: {rc['F3']:.2f} kN (junta {rc['Joint']}, {rc['combo']}); horizontal "
                f"no mesmo pé {rc['H']:.2f} kN — para a base/sapata.", alinhamento="left")
    r.titulo("9. Conclusão", nivel=1)
    if d["atende"]:
        r.texto(f"Todas as verificações do pior caso atendem (FU máximo {d['fu_max']:.2f} ≤ 1,00). O andaime está "
                "apto para as cargas consideradas, montado conforme o modelo (tubos, abraçadeiras e travamentos).")
    else:
        ruins = [q["verificacao"] for q in d["quadro"] if q["situacao"] != "OK"]
        r.texto(f"NÃO ATENDE: {'; '.join(ruins)}. Rever a montagem (reforço, menor vão, abraçadeira dupla) ou as "
                "cargas antes da liberação.")
    if d.get("diagnostico"):                    # o que falha e o que fazer (nucleo.diagnostico, como no Word)
        from nucleo.diagnostico_texto import secao_smath
        secao_smath(r, "9.1 Diagnóstico — o que falha e o que fazer", d["diagnostico"], nivel=2)


def gerar(proj, saida, d: dict, aisc: dict | None = None, analises: list[dict] | None = None,
          dados: dict | None = None) -> Path:
    """Grava a memória .sm. d = memoria_andaime.dados(...); analises = imagens (interface: imagens_pptx)."""
    from . import smath_passo
    from .smath import Relatorio
    dados = dados or {}
    r = Relatorio(dados.get("titulo") or "Memória de cálculo — Andaime", autor=dados.get("elaborado") or "OpenFriM")
    if aisc and "diagnostico" not in d:
        from nucleo.diagnostico import diagnosticar
        d = {**d, "diagnostico": diagnosticar(proj, aisc, d.get("abrac"), "1a",
                                              float(dados.get("limite_flecha", 360.0) or 360.0))}
    _cab(r, d, dados, proj)
    _dimensoes_materiais(r, d)
    _cargas(r, d)
    r.titulo("7. Verificações (pior caso de cada tipo)", nivel=1)
    k = 0
    for g, c in d["piores"]:
        k += 1
        _tubo(r, k, g, c)
    gm = d["abrac"]["gama_m"] if d.get("abrac") else 1.1
    for x in d.get("tubos_en", []):
        k += 1
        _tubo_en(r, k, {**x, "_gm": gm})
    gf = d["abrac"]["gama_f"] if d.get("abrac") else 1.5
    for x in d["abracadeiras"]:
        k += 1
        _abracadeira(r, k, {**x, "_gf": gf})
    _quadro(r, d)
    r.titulo("10. Análises do programa", nivel=1)
    r.texto(f"Modelo: {proj.resumo()}.", alinhamento="left")
    if analises:
        from .pptx_analises import legenda_da_analise
        for a in analises:
            vistas = [(arq, nome) for nome, arq in a.get("vistas", []) if arq and Path(arq).exists()]
            if vistas:
                r.titulo(a["titulo"], nivel=2)
                leg = legenda_da_analise(a)
                r.imagens(vistas[:4], colunas=2, lateral=(leg, 130) if leg else None)
    if d.get("abrac"):
        r.titulo("Abraçadeiras — todas (maior razão primeiro)", nivel=2)
        r.texto(AB.resumo(d["abrac"]) + ".\n" + "\n".join(AB.texto_abracadeira(x) for x in sorted(
            d["abrac"]["abracadeiras"], key=lambda x: -x["razao"])[:30]), alinhamento="left")
    if aisc:
        smath_passo.acrescentar(r, proj, aisc, "pior")
    return r.salvar(saida)
