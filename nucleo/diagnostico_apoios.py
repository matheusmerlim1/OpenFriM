"""Sugestões do diagnóstico de andaime para ABRAÇADEIRAS e APOIOS (parte de nucleo.diagnostico_andaime):

- abraçadeira que escorrega (EN 12811-1, Tabela C.1; resultado do Analisar abraçadeiras) → abraçadeira de segurança
  encostada (as duas resistem juntas: 2·Fs,d, razão ÷ 2), abraçadeira de classe maior / trocar a giratória por fixa
  (razão × Fs,k atual / Fs,k nova) ou dividir a carga com mais um tubo no feixe do tubo 2, cada um com a sua
  abraçadeira (÷ (n+1)/n);
- pé com arrancamento (F3 < 0: a base levanta) → ancorar/amarrar ou lastro, contraventar em planta;
- pé com reação alta (≥ 1,5 × a média dos apoios) → distribuir em mais pés (vão menor), base maior; reação
  horizontal grande → mudar o tipo de apoio dos montantes / diagonal em planta / amarrar à estrutura."""
from __future__ import annotations

import math

from nucleo import abracadeiras as AB
from nucleo import diagnostico_papeis as PP
from .idioma import formatar as _f
from .idioma import t as _t
from .texto_br import num as _b

RODAR = "Estimativa com os esforços atuais: rode a análise e o Analisar abraçadeiras de novo para confirmar"
FATOR_ALTA = 1.5                         # reação "alta": ≥ 1,5 × a média dos apoios
CLASSE_MAIOR = "BB"                      # ortogonal de maior escorregamento na Tabela C.1 (Fs,k = 25 kN)
G = 9.81


def _minusc(s: str) -> str:
    return s[:1].lower() + s[1:]


def _fsk(tipo: str, classe: str) -> float | None:
    t = AB.TABELA_C1.get(tipo, {})
    rk = t.get(classe) or t.get(classe[:1], {})
    return rk.get("Fs")


def sugestoes_abracadeira(x: dict, abrac_res: dict | None) -> list[dict]:
    """O que fazer com a abraçadeira x (item de falha do diagnóstico, tipo "abracadeira") que escorrega."""
    g = str(x.get("governa", ""))
    if not (g.startswith("Fs") or g == "(10)"):
        return []
    r, tipo = float(x["razao"]), x.get("tipo_abr", "RA")
    classe = (abrac_res or {}).get("classe", "B")
    n, papel2 = int(x.get("tubos", 1) or 1), x.get("papel2") or "tubo"
    feat = x.get("feature") or _t("andaime")
    tubo1 = g in ("Fs1", "Fs", "(10)")
    lado = (_t("logo abaixo desta, no tubo que passa (montante/tubo 1)") if tubo1 else
            _f("encostada a esta, {} (tubo 2), do lado para onde ele escorrega", PP.frase(papel2, "n")))
    out = [{"acao": "abracadeira_seguranca", "razao": r / 2, "onde": _t("montagem (anotar na memória/desenho)"),
            "texto": _f("abraçadeira de segurança encostada {}: as duas resistem juntas ao escorregamento (2·Fs,d) — "
                        "razão {} → {}. Onde: na montagem (o programa não modela a abraçadeira de segurança: anote "
                        "na memória e no desenho). {}.", lado, _b(r), _b(r / 2), _t(RODAR))}]
    fs0 = _fsk(tipo, classe)
    fs1 = _fsk("RA", CLASSE_MAIOR)
    if fs0 and fs1 and fs1 > fs0:
        r2 = r * fs0 / fs1
        if tipo == "SW":
            igual = _fsk("RA", classe)
            obs = (" " + _f("(na mesma classe {} a fixa tem o mesmo Fs,k = {} kN: o ganho vem da classe {})", classe,
                            _b(igual, 0), CLASSE_MAIOR) if igual == fs0 else "")
            preso = _f("{} passa a ser presa por abraçadeira fixa num tubo ortogonal" if PP.feminino(papel2) else
                       "{} passa a ser preso por abraçadeira fixa num tubo ortogonal", PP.frase(papel2, "o"))
            out.append({"acao": "abracadeira_fixa", "razao": r2, "onde": _t("Analisar abraçadeiras → 'Classe da "
                        "abraçadeira'"), "texto": _f("trocar a giratória (SW) por ortogonal/fixa (RA) classe {} (Fs,k "
                                                     "{} → {} kN, Tabela C.1){}: razão {} → {}. Onde: {}; Analisar "
                                                     "abraçadeiras → 'Classe da abraçadeira' = {}. {}.", CLASSE_MAIOR,
                                                     _b(fs0, 0), _b(fs1, 0), obs, _b(r), _b(r2), preso, CLASSE_MAIOR,
                                                     _t(RODAR))})
        else:
            out.append({"acao": "abracadeira_classe", "razao": r2, "onde": _t("Analisar abraçadeiras → 'Classe da "
                        "abraçadeira'"), "texto": _f("abraçadeira {} classe {} (Fs,k {} → {} kN, EN 74-1 / Tabela "
                                                     "C.1): razão {} → {}. Onde: Analisar abraçadeiras → 'Classe da "
                                                     "abraçadeira' = {} (vale para todas). {}.",
                                                     _minusc(_t(AB.TIPOS.get(tipo, tipo))), CLASSE_MAIOR, _b(fs0, 0),
                                                     _b(fs1, 0), _b(r), _b(r2), CLASSE_MAIOR, _t(RODAR))})
    r3 = r * n / (n + 1)
    out.append({"acao": "dividir_carga", "razao": r3, "n": n, "n2": n + 1, "onde": _t("Ajustar tubo"),
                "texto": _f("dividir a carga com mais uma abraçadeira: mais um tubo no feixe {} ({} → {}), cada tubo "
                            "com a sua abraçadeira — razão {} → {}. Onde: Ajustar tubo (aba 3) → clique {} ({}) → "
                            "'Tubos juntos (feixe)' = {}. {}.", PP.frase(papel2, "d"), n, n + 1, _b(r), _b(r3),
                            PP.frase(papel2, "n"), feat, n + 1, _t(RODAR))})
    return out


def _vao_campos(t: dict) -> str:
    if t.get("tipo") != "andaime":
        return f"montantes a mais ({t['nome']}: Incluir tubo, Função: Montante, ao lado deste pé)"
    vc, vl = float(t.get("vao_c", 0) or 0), float(t.get("vao_l", 0) or 0)
    return (f"{t['nome']} → 'Vão máx. / distância (compr.)' {_b(vc, 0)} → {_b(vc / 2, 0)} mm e/ou "
            f"'(larg.)' {_b(vl, 0)} → {_b(vl / 2, 0)} mm")


def _arrancamento(a: dict, t: dict) -> list[dict]:
    F3 = abs(float(a["F3"]))
    kg = F3 * 1e3 / G
    planta = (f"{t['nome']} → 'Diagonal em planta' = 'Na base e no topo'" if t.get("tipo") == "andaime"
              else f"diagonal em planta na base ({t['nome']}: Incluir tubo, Função: Planta)")
    return [{"acao": "ancorar", "F": F3, "onde": "montagem do pé",
             "texto": f"o pé levanta (F3 = −{_b(F3, 1)} kN): a base só apoia — ancorar o pé (chumbador/amarração "
                      f"para {_b(F3, 1)} kN de tração, com o coeficiente da ancoragem) ou lastro ≥ {_b(kg, 0)} kg no "
                      f"pé. Onde: montagem do pé (no modelo o apoio já segura a tração). {RODAR}."},
            {"acao": "mudar_apoio", "onde": planta,
             "texto": f"ou tirar o arrancamento: contraventar em planta ({planta}) e/ou amarrar o andaime à "
                      f"estrutura existente ({t['nome']} → 'Outras peças') — a força horizontal deixa de virar "
                      f"binário nos pés. {RODAR}."}]


def _alta(r: dict, t: dict, media: float) -> list[dict]:
    out = []
    F = float(r["F"])
    if media > 0 and F >= FATOR_ALTA * media:
        out.append({"acao": "distribuir", "F": F, "media": media, "onde": _vao_campos(t),
                    "texto": f"reação {_b(F / media, 1)}× a média dos apoios ({_b(media, 1)} kN): distribuir em "
                             f"mais pontos — {_vao_campos(t)}: cada pé recebe ~metade (área de influência menor); ou "
                             f"base/sapata maior sob este pé. {RODAR}."})
    H = math.hypot(float(r["F1"]), float(r["F2"]))
    if H > 0.5 and H > 0.2 * abs(float(r["F3"])):
        from nucleo.trelica3d import APOIOS_BASE
        ap = t.get("apoio", "rotula")
        novo = "engaste" if ap != "engaste" else "rotula"
        out.append({"acao": "mudar_apoio", "H": H, "onde": f"{t['nome']} → 'Apoio dos montantes'",
                    "texto": f"reação horizontal {_b(H, 1)} kN no pé ({_b(100 * H / max(abs(float(r['F3'])), 1e-9), 0)}"
                             f" % da vertical): mudar o tipo de apoio — {t['nome']} → 'Apoio dos montantes' "
                             f"({APOIOS_BASE.get(ap, ap)} → {APOIOS_BASE[novo]}, só se a base resistir a "
                             f"momento) — ou diagonal em planta / amarrar à estrutura ('Outras peças'), que levam a "
                             f"força horizontal sem passar pelo pé. {RODAR}."})
    return out


def sugestoes_apoios(proj, reac: dict, mp: dict) -> bool:
    """Acrescenta "sugestoes" aos apoios de pé de andaime em reac["maiores"] e reac["arrancamento"] (in place)."""
    mudou = False
    media = float(reac.get("media", 0.0) or 0.0)
    for a in reac.get("arrancamento", []):
        t = mp["no_feat"].get(a["no"])
        if t is not None:
            a["sugestoes"] = _arrancamento(a, t)
            mudou = True
    for r in reac.get("maiores", []):
        t = mp["no_feat"].get(r["no"])
        if t is not None:
            s = _alta(r, t, media)
            if s:
                r["sugestoes"] = s
                mudou = True
    return mudou
