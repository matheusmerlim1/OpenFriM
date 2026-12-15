"""Aparar e estender entidades do esboço (cortes de linhas e arcos)."""
from __future__ import annotations
import numpy as np
from nucleo.esboco import Plano, esboco_do_modelo, nova_linha
from nucleo.geo_esboco.arcos import _entidades_plano, _inter_circ_circ, _inter_reta_circ, _no_arco2, angulo_no_arco, ponto_no_arco, varredura
from nucleo.geo_esboco.entidades import novo_arco


def cortes_linha(m, plano: Plano, ln: dict, prolongar: bool = False) -> list[float]:
    """Parâmetros t (0–1 dentro da linha) onde as outras entidades do plano cortam a linha."""
    a2, b2 = plano.para_2d(ln["a"]), plano.para_2d(ln["b"])
    ts = []
    for k, o in _entidades_plano(m, plano, f"L{ln['id']}"):
        if k == "L":
            c2, d2 = plano.para_2d(o["a"]), plano.para_2d(o["b"])
            d1, dd = b2 - a2, d2 - c2
            den = d1[0] * dd[1] - d1[1] * dd[0]
            if abs(den) < 1e-12:
                continue
            w = c2 - a2
            t = (w[0] * dd[1] - w[1] * dd[0]) / den
            s = (w[0] * d1[1] - w[1] * d1[0]) / den
            if -1e-9 <= s <= 1 + 1e-9:
                ts.append(t)
        else:
            c2 = plano.para_2d(o["c"])
            r = float(np.linalg.norm(np.asarray(o["a"]) - np.asarray(o["c"])))
            for t in _inter_reta_circ(a2, b2, c2, r):
                if _no_arco2(plano, o, a2 + t * (b2 - a2)):
                    ts.append(t)
    if not prolongar:
        ts = [t for t in ts if -1e-9 <= t <= 1 + 1e-9]
    return sorted(ts)


def cortes_arco(m, plano: Plano, o: dict) -> list[float]:
    """Ângulos (rad, a partir de a, 0–varredura) onde as outras entidades cortam o arco."""
    c2 = plano.para_2d(o["c"])
    r = float(np.linalg.norm(np.asarray(o["a"]) - np.asarray(o["c"])))
    pts = []
    for k, x in _entidades_plano(m, plano, f"A{o['id']}"):
        if k == "L":
            a2, b2 = plano.para_2d(x["a"]), plano.para_2d(x["b"])
            pts += [a2 + t * (b2 - a2) for t in _inter_reta_circ(a2, b2, c2, r) if -1e-9 <= t <= 1 + 1e-9]
        else:
            r2 = float(np.linalg.norm(np.asarray(x["a"]) - np.asarray(x["c"])))
            pts += [p for p in _inter_circ_circ(c2, r, plano.para_2d(x["c"]), r2) if _no_arco2(plano, x, p)]
    th = varredura(o)
    return sorted({round(a, 12) for a in (angulo_no_arco(o, plano.para_3d(p)) for p in pts) if a <= th + 1e-9})


def aparar(m, plano: Plano, ref: str, q3) -> str:
    """Aparo inteligente: tira o trecho da entidade (entre cruzamentos) onde se clicou. Sem cruzamento, apaga a
    entidade inteira. Devolve o que foi feito."""
    from nucleo.esboco_rel import entidade, limpar_referencias
    e = esboco_do_modelo(m)
    o = entidade(e, ref)
    if o is None:
        raise ValueError("entidade não encontrada")
    if o.get("perfil"):
        raise ValueError(f"{ref} já é membro — apare antes de virar barra")
    if ref[0] == "L":
        a2, b2 = plano.para_2d(o["a"]), plano.para_2d(o["b"])
        d = b2 - a2
        t0 = float(np.clip((plano.para_2d(q3) - a2) @ d / (d @ d), 0, 1))
        ts = [t for t in cortes_linha(m, plano, o) if 1e-6 < t < 1 - 1e-6]
        antes = max([t for t in ts if t < t0], default=None)
        depois = min([t for t in ts if t > t0], default=None)
        if antes is None and depois is None:
            e["linhas"].remove(o)
            limpar_referencias(e)
            return "apagada"
        if antes is not None and depois is not None:
            nv = nova_linha(e, plano.para_3d(a2 + depois * d), o["b"], o["plano"], construcao=o.get("construcao", False),
                            centro=o.get("centro", False))
            o["b"] = plano.para_3d(a2 + antes * d)
            from nucleo.esboco_rel import ao_dividir_linha
            ao_dividir_linha(e, o["id"], nv["id"])
            return "trecho do meio retirado"
        if antes is not None:
            o["b"] = plano.para_3d(a2 + antes * d)
        else:
            o["a"] = plano.para_3d(a2 + depois * d)
        e["cotas"] = [c for c in e["cotas"] if ref not in c["refs"]]
        return "ponta aparada"
    # arco / círculo
    ang = angulo_no_arco(o, q3)
    cs = [a for a in cortes_arco(m, plano, o)]
    if o.get("circulo"):
        if len(cs) < 2:
            e["arcos"].remove(o)
            limpar_referencias(e)
            return "apagado"
        antes = max([a for a in cs if a < ang], default=cs[-1])
        depois = min([a for a in cs if a > ang], default=cs[0])
        o["a"], o["b"], o["circulo"] = ponto_no_arco(o, depois), ponto_no_arco(o, antes), False
        return "círculo virou arco"
    cs = [a for a in cs if 1e-6 < a < varredura(o) - 1e-6]
    antes = max([a for a in cs if a < ang], default=None)
    depois = min([a for a in cs if a > ang], default=None)
    if antes is None and depois is None:
        e["arcos"].remove(o)
        limpar_referencias(e)
        return "apagado"
    if antes is not None and depois is not None:
        novo_arco(e, o["c"], ponto_no_arco(o, depois), o["b"], o["n"], o["plano"], False, o.get("construcao", False))
        o["b"] = ponto_no_arco(o, antes)
        return "trecho do meio retirado"
    if antes is not None:
        o["b"] = ponto_no_arco(o, antes)
    else:
        o["a"] = ponto_no_arco(o, depois)
    return "ponta aparada"


def estender(m, plano: Plano, ref: str, q3) -> bool:
    """Estende a ponta da linha mais perto do clique até a próxima entidade na direção dela."""
    from nucleo.esboco_rel import entidade
    e = esboco_do_modelo(m)
    o = entidade(e, ref)
    if o is None or ref[0] != "L":
        raise ValueError("estender: escolha uma linha")
    if o.get("perfil"):
        raise ValueError(f"{ref} já é membro")
    a2, b2 = plano.para_2d(o["a"]), plano.para_2d(o["b"])
    q2 = plano.para_2d(q3)
    lado_b = np.linalg.norm(q2 - b2) <= np.linalg.norm(q2 - a2)
    ts = cortes_linha(m, plano, o, prolongar=True)
    if lado_b:
        cand = [t for t in ts if t > 1 + 1e-6]
        if not cand:
            return False
        o["b"] = plano.para_3d(a2 + min(cand) * (b2 - a2))
    else:
        cand = [t for t in ts if t < -1e-6]
        if not cand:
            return False
        o["a"] = plano.para_3d(a2 + max(cand) * (b2 - a2))
    e["cotas"] = [c for c in e["cotas"] if ref not in c["refs"]]
    return True


def _amostrar_arco(o, a0: float, a1: float, n: int = 48) -> np.ndarray:
    return np.array([ponto_no_arco(o, a0 + (a1 - a0) * k / n) for k in range(n + 1)])


def trecho_aparar(m, plano: Plano, ref: str, q3):
    """Polilinha 3D do trecho que o Aparar tiraria com o clique em q3 (a prévia vermelha da tesoura, como no
    SOLIDWORKS). None se a entidade não puder ser aparada (não achada ou já é membro)."""
    from nucleo.esboco_rel import entidade
    o = entidade(esboco_do_modelo(m), ref)
    if o is None or o.get("perfil") or ref[0] not in "LA":
        return None
    if ref[0] == "L":
        a2, b2 = plano.para_2d(o["a"]), plano.para_2d(o["b"])
        d = b2 - a2
        if d @ d < 1e-12:
            return None
        t0 = float(np.clip((plano.para_2d(q3) - a2) @ d / (d @ d), 0, 1))
        ts = [t for t in cortes_linha(m, plano, o) if 1e-6 < t < 1 - 1e-6]
        antes = max([t for t in ts if t < t0], default=0.0)
        depois = min([t for t in ts if t > t0], default=1.0)
        return np.array([plano.para_3d(a2 + antes * d), plano.para_3d(a2 + depois * d)])
    ang = angulo_no_arco(o, q3)
    cs = cortes_arco(m, plano, o)
    if o.get("circulo"):
        if len(cs) < 2:
            return _amostrar_arco(o, 0.0, 2 * np.pi, 96)
        antes = max([a for a in cs if a < ang], default=cs[-1] - 2 * np.pi)
        depois = min([a for a in cs if a > ang], default=cs[0] + 2 * np.pi)
        return _amostrar_arco(o, antes, depois)
    th = varredura(o)
    cs = [a for a in cs if 1e-6 < a < th - 1e-6]
    antes = max([a for a in cs if a < ang], default=0.0)
    depois = min([a for a in cs if a > ang], default=th)
    return _amostrar_arco(o, antes, depois)
