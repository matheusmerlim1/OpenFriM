"""Automático entre TODOS os chumbadores (21/dez, pedido "faz o automático procurar em todos os produtos"):
Tipo de chumbador = "Automático — todos os produtos" (produto D.TODOS). Testa, no mesmo arranjo, borda e concreto:

- o genérico (barra roscada, ACI 318-19 Cap. 17): os diâmetros da família digitada (métrica ou polegada) com as hef
  do automático do genérico (nucleo/chumbadores.hefs_genericos) — só quando a verificação é completa: pré-concretado,
  ou pós-instalado com o Np do fabricante (sem Np o arrancamento/aderência não é verificado e ele passaria sem essa
  conta, então fica de fora);
- o vergalhão CA-50 (nucleo/chumbadores_vergalhao; só pré-concretado): a série V8…V32 com as mesmas hef e a ponta
  (reta/gancho) digitada — compete com o genérico; no empate (mesmo diâmetro e embutimento) vence a barra roscada;
- cada tamanho de cada família do catálogo (nucleo/chumbadores_catalogo): com ETA pela EN 1992-4 (fora da faixa de
  fck do ETA o produto não entra) e os de catálogo pela carga admissível do fabricante (nucleo/chumbadores_adm,
  reações × 1,0); filtro opcional: só químicos ou só mecânicos (aí o genérico não entra).

"Mínimo" (critério escolhido na janela, D.CRITERIOS): "diametro" = menor diâmetro nominal e, no mesmo diâmetro, menor
embutimento; "hef" = menor embutimento e, no mesmo, menor diâmetro. Empate: genérico, vergalhão, produto com ETA,
carga admissível do fabricante, e na ordem do catálogo. O primeiro dessa ordem com razão ≤ 1 é o escolhido; se nada
passa, sai o mais resistente (a menor razão) como NÃO ATENDE.
Ressalto pré-concretado (chumbador concretado junto com o ressalto): só o genérico e o vergalhão — os produtos do
catálogo são pós-instalados (furo no concreto pronto) e entram só com o tipo pós-instalado escolhido."""
from __future__ import annotations

from nucleo import chumbadores as CH
from nucleo import chumbadores_catalogo as K
from nucleo import chumbadores_dados as D

NOTA = ("Automático entre todos os produtos: testa o genérico (só pré-concretado ou com Np do fabricante), o "
        "vergalhão CA-50 (só pré-concretado) e cada tamanho de cada produto do catálogo no mesmo arranjo; escolhe o "
        "primeiro que passa pelo critério (menor diâmetro e depois menor embutimento, ou o inverso; no empate "
        "genérico, vergalhão, ETA e catálogo nessa ordem); se nada passa, mostra o mais resistente.")
_RANK = {"generico": 0, "vergalhao": 1, "eta": 2, "adm": 3}


def candidatos(ch: dict) -> list[tuple[tuple, dict, bool]]:
    """[(chave de ordem, chumbador, adm)] na ordem do critério — adm = verifica com as reações × 1,0."""
    base = {**ch, "auto": False, "origem": D.TODOS}
    out = []
    n = 0
    if ch["auto_tipos"] == "todos" and (ch["tipo"] == "pre" or ch.get("np")):
        verg = D.vergalhao(ch["d"])                       # escolhido o vergalhão: a barra roscada volta ao padrão
        rosca = {**base, "produto": None, **({"material": D.PADRAO["material"]} if verg else {})}
        grupos = [("generico", rosca, D.METRICOS if verg else D.familia(ch["d"]))]
        if ch["tipo"] == "pre":
            grupos.append(("vergalhao", {**base, "produto": None, "material": D.VERGALHAO}, D.VERGALHOES))
        for rank, b, dias in grupos:
            for d in dias:
                for h in CH.hefs_genericos(ch, d):
                    out.append(((D.diametro(d)[0], h, _RANK[rank], n), {**b, "d": d, "hef": h}, False))
                    n += 1
    so_generico = ch.get("ligacao") in ("ressalto", "laje") and ch["tipo"] == "pre"    # produtos são pós-instalados
    for fid, fam in ({} if so_generico else K.familias()).items():
        if ch["auto_tipos"] != "todos" and fam["tipo"] != ch["auto_tipos"]:
            continue
        adm = K.admissivel(fid)
        if not adm and float(ch["fc"]) < float(fam["fck_min"]) - 1e-9:
            continue                                                 # abaixo da menor classe do ETA
        for d in K.tamanhos(fid):
            it = K.item(fid, d)
            c = {**CH.normalizar({**ch, "produto": fid, "d": d, "auto": False}), "origem": D.TODOS}
            out.append(((float(it["d_mm"]), float(it["hef"]), _RANK["adm" if adm else "eta"], n), c, adm))
            n += 1
    if ch["auto_criterio"] == "hef":
        out.sort(key=lambda x: (x[0][1], x[0][0], x[0][2], x[0][3]))
    else:
        out.sort(key=lambda x: x[0])
    return out


def automatico_todos(ch: dict, cargas: list, cargas_adm: list) -> tuple[dict, dict]:
    """(chumbador escolhido, resultado de verificar) — o primeiro que passa na ordem do critério; nada passa: o de
    menor razão. cargas = reações com o fator dos estados-limites; cargas_adm = as mesmas × 1,0."""
    melhor = None
    for _, c, adm in candidatos(ch):
        res = CH.verificar(c, cargas_adm if adm else cargas)
        if res["razao"] <= 1.0:
            return c, res
        if melhor is None or res["razao"] < melhor[1]["razao"]:
            melhor = (c, res)
    if melhor is None:
        raise ValueError("automático entre todos os produtos: nenhum candidato (confira o filtro de tipo e o f'c)")
    return melhor
