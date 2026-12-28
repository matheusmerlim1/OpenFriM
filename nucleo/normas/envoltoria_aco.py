"""Envoltória (Envelope) marcada para o aço, como o SAP2000 26 (erros-23).

O SAP2000 dimensiona uma combinação do tipo Envelope pelos seus dois passos, Max e Min: em cada estação, o maior
(e o menor) valor de CADA esforço entre as combinações envolvidas — P, V2, V3, T, M2 e M3 não concomitantes — e o
Cb/Cm saem do diagrama do passo (envoltória de M3). Medido com o pórtico de testes/bateria_sap_erros23.envoltoria:
pilar com Pmin de C1 e M3min de C2 (razão 0,8319, contra 0,7356 da pior combinação isolada) e viga com o Cb do
diagrama mínimo (1,8846 em vez de 1,9020). Antes o programa ignorava a envoltória e verificava TODAS as
combinações analisáveis (inclusive as de serviço, fora dela).

Erros-25 (temperatura com sinais trocados nas combinações): o SAP2000 também cruza a força normal — P do passo Min
com os momentos (e Cb/Cm) do passo Max e vice-versa. Pilar com gradiente: Pr −98,5 kN (Min) com M3 30,6 e M2 5,3
kN·m (Max), Cb 2,3322 do diagrama Max, razão 0,9619 (antes 0,8951, só Max/Min); viga: Pr −17,0 kN (Min) com M3 24,0
kN·m e Cb 1,2278 do diagrama Max, razão 1,0389 (antes 1,0112). Passos "MaxPmin" e "MinPmax".

marcadas(m, analisaveis) → (lineares marcadas, {envoltória: [lineares que ela envolve]}); passos(dados, envs) →
Combo "<nome> Max" e "<nome> Min" de cada envoltória (None nos membros com estações diferentes: aí ficam os
membros, cada um com seus esforços concomitantes).

Erros-37: combinações Absolute Add, SRSS e Range marcadas para o aço (antes nem analisadas: "ficam só para gravar" —
o SAP2000 as dimensiona e a razão dele saía maior) entram pelos mesmos quatro passos, com o Max/Min de cada esforço
pela regra do tipo sobre os casos que ela soma (fator × resultado de cada um): Absolute Add Max = Σ|f·v|,
SRSS Max = √Σ(f·v)² (Min = −Max nas duas) e Range Max = Σ max(f·v, 0), Min = Σ min(f·v, 0). Medido no pórtico de
testes/bateria_sap_erros37 "casos" (SAP2000 26: pilar com Pr do passo Min e M3 do Max, razões 0,5029 / 0,8003)."""
from __future__ import annotations

import numpy as np

from .lote import Combo

PASSOS = ("Max", "Min", "MaxPmin", "MinPmax")   # cruzados (erros-25): P de um passo, o resto do outro
COLUNAS = ("P", "V2", "V3", "T", "M2", "M3")
MAXMIN = ("Absolute Add", "SRSS", "Range")      # erros-37: Max/Min pela regra do tipo
TIPOS = ("Envelope",) + MAXMIN


class _Membros(list):
    """Nomes que a combinação Max/Min usa (como a lista da envoltória), com o tipo e os pares (nome, fator)."""
    tipo = "Envelope"
    fatores: list = []


def _pares(m, d: dict, ok: set) -> list | None:
    """(nome, fator) dos casos de uma Absolute Add/SRSS/Range: combinação analisável, caso ou padrão estático; None
    se algum não for (envoltória ou não linear dentro: fica de fora, como antes)."""
    from nucleo.sap.modelo_sap import expandir
    out = []
    for caso, f in d["casos"]:
        if caso not in ok:
            if caso in m.combos:
                return None
            try:
                expandir(m, caso)
            except ValueError:
                return None
        out.append((caso, float(f)))
    return out or None


def marcadas(m, analisaveis) -> tuple[list[str], dict]:
    """Combinações "Strength" analisáveis e as envoltórias "Strength" (recursivo: envoltória de envoltórias)."""
    ok = {c for c in analisaveis if (m.combos.get(c) or {}).get("tipo") not in TIPOS}   # erros-37: só lineares
    lin, envs = [], {}

    def _membros(nome, pilha):
        d = m.combos.get(nome)
        if nome in ok:
            return [nome]
        if not d or d.get("tipo") != "Envelope" or nome in pilha:
            return []
        return [x for caso, _f in d["casos"] for x in _membros(caso, pilha + (nome,))]

    for k, d in m.combos.items():
        if d.get("aco") != "Strength":
            continue
        if k in ok:
            lin.append(k)
        elif d.get("tipo") == "Envelope":
            mem = list(dict.fromkeys(_membros(k, ())))
            if mem:
                envs[k] = mem
        elif d.get("tipo") in MAXMIN and (pares := _pares(m, d, ok)):
            envs[k] = _Membros(dict.fromkeys(n for n, _ in pares))
            envs[k].tipo, envs[k].fatores = d["tipo"], pares
    return list(dict.fromkeys(lin)), envs


def _mesmas_estacoes(cds) -> bool:
    a = cds[0]
    return all(c.frames == a.frames and np.array_equal(np.asarray(c.xs, float), np.asarray(a.xs, float))
               for c in cds[1:])


def _copia(cd: Combo, nome: str) -> Combo:
    novo = object.__new__(Combo)
    for k in Combo.__slots__:
        setattr(novo, k, getattr(cd, k))
    novo.nome, novo._mh, novo._ext = nome, None, None
    return novo


def passos(dados: list, envs: dict) -> tuple[list, list[str]]:
    """(Combo dos passos Max/Min de cada envoltória, membros que entram isolados — estações diferentes)."""
    por_nome = {cd.nome: cd for cd in dados}
    out, soltos = [], []
    for env, mem in envs.items():
        cds = [por_nome[c] for c in mem if c in por_nome]
        if not cds:
            continue
        tipo = getattr(mem, "tipo", "Envelope")
        if len(cds) > 1 and not _mesmas_estacoes(cds):
            soltos += [c.nome for c in cds] if tipo == "Envelope" else []    # Max/Min por regra: sem passos
            continue
        if tipo == "Envelope":
            ext = {k: (np.max(np.vstack([getattr(c, k) for c in cds]), axis=0),
                       np.min(np.vstack([getattr(c, k) for c in cds]), axis=0)) for k in COLUNAS}
        elif len(cds) < len(mem):
            continue
        else:
            ext = _ext_regra(tipo, [(por_nome[n], f) for n, f in mem.fatores])
        for passo, (i_p, i_m) in zip(PASSOS, ((0, 0), (1, 1), (1, 0), (0, 1))):
            novo = _copia(cds[0], f"{env} {passo}")
            for k in COLUNAS:
                setattr(novo, k, ext[k][i_p if k == "P" else i_m])
            out.append(novo)
    return out, list(dict.fromkeys(soltos))


def _ext_regra(tipo: str, pares: list) -> dict:
    """{esforço: (Max, Min)} da Absolute Add / SRSS / Range sobre [(Combo, fator)] (mesmas estações)."""
    out = {}
    for k in COLUNAS:
        V = np.vstack([f * np.asarray(getattr(c, k), float) for c, f in pares])
        if tipo == "Range":
            out[k] = (np.clip(V, 0.0, None).sum(axis=0), np.clip(V, None, 0.0).sum(axis=0))
        else:
            mx = np.abs(V).sum(axis=0) if tipo == "Absolute Add" else np.sqrt((V * V).sum(axis=0))
            out[k] = (mx, -mx)
    return out


def opcoes(opc: dict, envs: dict) -> dict:
    """Acréscimo de 1/3 (combos_13) e λ da flambagem global (kl_global) dos passos: os da envoltória / o menor λ
    dos membros (o maior KL)."""
    c13 = set(opc.get("combos_13") or ())
    novo = {f"{e} {p}" for e in envs if e in c13 for p in PASSOS}
    if novo:
        opc = {**opc, "combos_13": tuple(sorted(c13 | novo))}
    lams = opc.get("kl_global")
    if isinstance(lams, dict):
        extra = {}
        for e, mem in envs.items():
            vs = [lams[c] for c in mem if c in lams]
            if vs:
                v = min(vs) if all(isinstance(x, (int, float)) for x in vs) else vs[0]
                extra.update({f"{e} {p}": v for p in PASSOS})
        opc = {**opc, "kl_global": {**lams, **extra}}
    return opc


def do_passo(m, combo) -> tuple[str, str, list[str]] | None:
    """(envoltória, "Max"/"Min", combinações que ela envolve) de um passo "<envoltória> Max|Min" do aço; None se o
    nome não é passo de uma envoltória do modelo (erros-24: relatório e painel da barra)."""
    nome, _, passo = str(combo or "").rpartition(" ")
    if passo not in PASSOS or (m.combos.get(nome) or {}).get("tipo") not in TIPOS:
        return None
    analisaveis = [k for k, d in m.combos.items() if d.get("tipo") not in TIPOS]
    _lin, envs = marcadas(_SoEnv(m, nome), analisaveis)
    return nome, passo, envs.get(nome, [])


class _SoEnv:
    """Modelo visto com só a envoltória nome marcada para o aço (membros de uma envoltória não marcada)."""

    def __init__(self, m, nome):
        self.combos = {k: ({**d, "aco": "Strength"} if k == nome else {**d, "aco": None}) for k, d in m.combos.items()}
        self._m = m

    def __getattr__(self, k):                      # casos e padrões (Absolute Add/SRSS/Range, erros-37)
        return getattr(self.__dict__["_m"], k)


def texto_passo(m, combo) -> str:
    """Frase que explica o passo Max/Min da envoltória no relatório ("" se combo não é passo de envoltória)."""
    p = do_passo(m, combo)
    if not p:
        return ""
    env, passo, mem = p
    tipo = (m.combos.get(env) or {}).get("tipo")
    if tipo in MAXMIN:
        return (f"{combo}: passo {passo} da combinação {env} ({tipo}) de {', '.join(mem)} — cada esforço pela regra "
                "do tipo (Absolute Add: soma dos valores absolutos; SRSS: raiz da soma dos quadrados; Range: soma dos "
                "positivos no Max e dos negativos no Min), como o SAP2000; Cb/Cm do diagrama dos momentos.")
    if passo in ("MaxPmin", "MinPmax"):
        return (f"{combo}: passo cruzado da envoltória {env} — força normal P do passo {passo[-3:].capitalize()} "
                f"com os momentos e cortantes do passo {passo[:3]} entre {', '.join(mem)}, como o SAP2000; Cb/Cm "
                "do diagrama dos momentos.")
    if passo == "Max":
        return (f"{combo}: passo Max da envoltória {env} — maior valor de cada esforço (P, V2, V3, T, M2, M3) entre "
                f"{', '.join(mem)} em cada estação, não concomitantes, como o SAP2000; Cb/Cm do diagrama do passo.")
    return (f"{combo}: passo Min da envoltória {env} — menor valor de cada esforço (P, V2, V3, T, M2, M3) entre "
            f"{', '.join(mem)} em cada estação, não concomitantes, como o SAP2000; Cb/Cm do diagrama do passo.")


def linhas_tabela(m, combos) -> list[list[str]]:
    """Linhas [envoltória, "Envoltória (passos Max e Min) de …"] das envoltórias marcadas para o aço cujas
    combinações estão em combos (tabela de combinações da memória)."""
    _lin, envs = marcadas(m, list(combos))
    return [[e, f"Envoltória (passos Max e Min) de {', '.join(mem)}" if getattr(mem, "tipo", "Envelope") == "Envelope"
             else f"{mem.tipo} (passos Max e Min) de {', '.join(f'{_f(f)} × {n}' for n, f in mem.fatores)}"]
            for e, mem in envs.items()]


def _f(v: float) -> str:
    return f"{v:g}".replace(".", ",")
