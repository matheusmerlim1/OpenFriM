"""Chumbador de catálogo pelo método da CARGA ADMISSÍVEL DO FABRICANTE (21/dez; unidades: N, mm, MPa).

Para produtos cujo catálogo só traz cargas últimas por chumbador (média de ensaios) e um fator de segurança global —
hoje a linha Âncora (Catálogo Técnico 2019): químicos QEP585, QEP400, AQI380PRO, QPO300, AQA e mecânicos PBA, CBA,
PCE. Não é verificação por norma (nem ACI 318 nem EN 1992-4): é a regra do fabricante, e o resultado diz isso.

- Solicitação: reações das combinações de SERVIÇO (fator 1,0; combinação já majorada também entra com 1,0, a favor
  da segurança), distribuídas como no chumbador genérico (nucleo/chumbadores_aci.forcas: placa rígida, tração linear
  dos momentos com o lado comprimido desprezado, corte ÷ n + torção).
- Carga admissível de UM chumbador: Nadm = Nult/Fs e Vadm = Vult/Fs, com Nult e Vult da tabela do produto
  (concreto de 30 MPa) e Fs do fabricante pelo tipo de carga (Âncora, Dados técnicos p. 143: estática 4, variável 7,
  choque 10, dinâmica 15). Verifica o chumbador mais tracionado e o mais cortado.
- Interação: o catálogo não dá regra de interação nem redução por grupo/borda → usamos a linear
  N/Nadm + V/Vadm ≤ 1,0 no chumbador mais solicitado (a de 1,2 do ACI não tem fonte para esses produtos).
- Limites do catálogo (fora deles as cargas da tabela não valem; razão = pior limite/valor > 1 = não atende;
  dentro deles a verificação não aparece): espaçamento ≥ s mín e
  borda ≥ c mín da tabela ("distância mínima recomendada"), fck ≥ 30 MPa (concreto dos ensaios; acima disso não se
  aumenta a carga) e espessura do concreto ≥ 1,5 × embutimento (Âncora, Dados técnicos p. 144)."""
from __future__ import annotations

from nucleo import chumbadores_catalogo as K

KGF = 9.80665                      # N por kgf
H_EMB = 1.5                        # espessura mínima do concreto = 1,5 × embutimento (Dados técnicos p. 144)
ROTULOS = {"adm_tracao": "tração ≤ Nadm = Nult/Fs (carga admissível do fabricante)",
           "adm_corte": "corte ≤ Vadm = Vult/Fs (carga admissível do fabricante)",
           "interacao": "interação linear N/Nadm + V/Vadm ≤ 1,0 (sem regra no catálogo)",
           "limites": "limites do catálogo (s mín, c mín, fck dos ensaios, espessura)"}
NOTA = ("Chumbador de catálogo pelo método da CARGA ADMISSÍVEL DO FABRICANTE (não é verificação por norma): reações "
        "de serviço (fator 1,0) contra Nadm = Nult/Fs e Vadm = Vult/Fs de um chumbador, com as cargas últimas da "
        "tabela do produto (concreto de 30 MPa) e o fator de segurança do fabricante pelo tipo de carga; interação "
        "linear N/Nadm + V/Vadm ≤ 1,0 (o catálogo não dá regra); sem redução por grupo ou borda (o catálogo não "
        "dá) — por isso espaçamento e borda abaixo do mínimo da tabela, fck abaixo de 30 MPa ou concreto mais fino "
        "que 1,5 × o embutimento NÃO ATENDEM.")


def _it(ch) -> dict:
    return K.item(ch["produto"], ch["d"])


def fs(ch: dict) -> float:
    """Fator de segurança do fabricante para o tipo de carga do chumbador."""
    return float(K.familia(ch["produto"])["fs"][ch.get("carga_fs") or "estatica"])


def _n(fam: dict, v: float) -> float:
    return float(v) * (KGF if fam.get("unidade") == "kgf" else 1e3)


def admissiveis(ch: dict) -> tuple[float, float]:
    """(Nadm, Vadm) de UM chumbador (N)."""
    fam, it = K.familia(ch["produto"]), _it(ch)
    f = fs(ch)
    return _n(fam, it["nu"]) / f, _n(fam, it["vu"]) / f


def limites(ch: dict) -> list[tuple[float, str]]:
    """[(razão, texto)] dos limites do catálogo: razão > 1 = fora (s, c, fck, espessura)."""
    fam, it = K.familia(ch["produto"]), _it(ch)
    nome = f"{fam['curto']} {K.texto_tamanho(ch['produto'], ch['d'])}"
    out = []
    for k, n in (("sx", "colunas"), ("sy", "linhas")):
        if int(ch[n]) > 1:
            out.append((it["s_min"] / max(float(ch[k]), 1e-9),
                        f"espaçamento {k} = {float(ch[k]):.0f} mm < s mín = {it['s_min']:.0f} mm ({nome}, catálogo)"))
    if ch.get("borda") is not None:
        out.append((it["c_min"] / float(ch["borda"]),
                    f"borda {float(ch['borda']):.0f} mm < c mín = {it['c_min']:.0f} mm ({nome}, catálogo)"))
    out.append((float(fam["fck_ref"]) / float(ch["fc"]),
                f"fck = {float(ch['fc']):.0f} MPa < {fam['fck_ref']:.0f} MPa do concreto dos ensaios do catálogo"))
    if ch.get("ha"):
        out.append((H_EMB * it["hef"] / float(ch["ha"]),
                    f"espessura ha = {float(ch['ha']):.0f} mm < 1,5 × embutimento = {H_EMB * it['hef']:.0f} mm "
                    "(catálogo)"))
    return out


def avisos(ch: dict) -> list[str]:
    out = [t for r, t in limites(ch) if r > 1.0 + 1e-9]
    if not ch.get("ha"):
        out.append(f"espessura do concreto não informada: o catálogo pede h ≥ 1,5 × embutimento = "
                   f"{H_EMB * _it(ch)['hef']:.0f} mm")
    return out


def resistencias(ch: dict, f: dict | None = None) -> dict:
    """Cargas admissíveis (N) de um chumbador: {chave: valor} (mesma forma dos outros métodos)."""
    na, va = admissiveis(ch)
    return {"adm_tracao": na, "adm_corte": va}


def razoes(ch: dict, f: dict) -> dict:
    """{chave: razão}: tração e corte do chumbador mais solicitado ÷ admissível, interação linear e limites."""
    na, va = admissiveis(ch)
    T, V = f["T"], f["V"]
    r = {"adm_tracao": float(T.max()) / na, "adm_corte": float(V.max()) / va, "interacao": None}
    if T.max() > 1e-9 and V.max() > 1e-9:
        r["interacao"] = float((T / na + V / va).max())
    pior = max((x for x, _ in limites(ch)), default=0.0)
    r["limites"] = pior if pior > 1.0 + 1e-9 else None              # dentro dos limites: não governa
    return r
