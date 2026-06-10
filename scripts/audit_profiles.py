"""Auditoria de perfil do benchmark transparência.

Classifica cada questão por perfil (dificuldade × filtros × forma da query ×
cobertura de tabela) e reporta a distribuição atual, sinalizando dominância de
perfis (lição de viés da Exp.1) e, no modo `deficit`, quantas questões adicionar
por nível para atingir um alvo balanceado (debiased).

Só leitura + parsing — não toca no banco nem chama modelo.

Uso:
    uv run python scripts/audit_profiles.py                      # resumo (v1)
    uv run python scripts/audit_profiles.py --teto 60            # marca dominância
    uv run python scripts/audit_profiles.py --mode deficit --target 240
    uv run python scripts/audit_profiles.py --extra data/exemplos_adicionais.json
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

import sqlglot
from sqlglot import exp
from rich.console import Console
from rich.table import Table

# --- flags de filtro: regex copiado de inconfidente_finetuning/verify.py ----
# (auto-contido de propósito; os dois pacotes têm venvs separados)
_MUNICIPIO_RE = re.compile(r"municipio\s*=", re.IGNORECASE)
_EXERCICIO_RE = re.compile(r"exercicio\s*=", re.IGNORECASE)
_CITY_RE = re.compile(r"municipio\s*=\s*'([^']+)'", re.IGNORECASE)
_YEAR_RE = re.compile(r"exercicio\s*=\s*'?(\d{4})'?", re.IGNORECASE)
_AGG_RE = re.compile(r"\b(SUM|COUNT|AVG|MIN|MAX)\s*\(", re.IGNORECASE)
_SETOP_RE = re.compile(r"\b(UNION|INTERSECT|EXCEPT)\b", re.IGNORECASE)

console = Console()


def filter_flags(sql: str) -> dict:
    """municipio/exercicio (bool), cidades e anos citados no gold."""
    return {
        "municipio": bool(_MUNICIPIO_RE.search(sql)),
        "exercicio": bool(_EXERCICIO_RE.search(sql)),
        "cities": _CITY_RE.findall(sql),
        "years": _YEAR_RE.findall(sql),
    }


def shape_of(sql: str) -> dict:
    """Forma estrutural do gold via sqlglot (+ regex p/ agregação)."""
    res = {
        "n_joins": 0,
        "aggregation": bool(_AGG_RE.search(sql)),
        "group_by": False,
        "top_n": False,
        "nesting": False,
        "window": False,
        "setop": bool(_SETOP_RE.search(sql)),
        "tables": [],
        "parse_ok": True,
    }
    try:
        tree = sqlglot.parse_one(sql, read="postgres")
    except Exception:
        res["parse_ok"] = False
        return res
    res["n_joins"] = len(list(tree.find_all(exp.Join)))
    res["group_by"] = tree.find(exp.Group) is not None
    has_order = tree.args.get("order") is not None
    has_limit = tree.args.get("limit") is not None
    res["top_n"] = has_order and has_limit
    has_with = tree.find(exp.With) is not None
    n_selects = len(list(tree.find_all(exp.Select)))
    res["nesting"] = has_with or n_selects > 1
    res["window"] = tree.find(exp.Window) is not None
    res["tables"] = sorted({t.name for t in tree.find_all(exp.Table)})
    return res


def joins_bucket(n: int) -> str:
    return "0" if n == 0 else ("1" if n == 1 else "2+")


def profile_of(q: dict) -> dict:
    """Perfil completo de uma questão (campos do dataset + derivado)."""
    sql = q["gold_sql"]
    flags = filter_flags(sql)
    shape = shape_of(sql)
    return {
        "id": q["id"],
        "difficulty": q["difficulty"],
        "municipio": flags["municipio"],
        "exercicio": flags["exercicio"],
        "years": flags["years"],
        "joins": joins_bucket(shape["n_joins"]),
        "aggregation": shape["aggregation"],
        "group_by": shape["group_by"],
        "top_n": shape["top_n"],
        "nesting": shape["nesting"],
        "window": shape["window"],
        "setop": shape["setop"],
        "tables": q.get("tables") or shape["tables"],
        "persona": q.get("persona"),
        "phrasing_style": q.get("phrasing_style"),
        "tags": q.get("tags") or [],
        "parse_ok": shape["parse_ok"],
    }


# --- carga --------------------------------------------------------------------

def load_questions(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    return data.get("benchmark_questions", [])


# --- relatórios ---------------------------------------------------------------

DIFFS = ["easy", "medium", "hard"]
# eixos binários auditados (nome -> chave no perfil)
BIN_AXES = {
    "filtro municipio": "municipio",
    "filtro ano": "exercicio",
    "agregacao": "aggregation",
    "group by": "group_by",
    "top-N (order+limit)": "top_n",
    "aninhamento": "nesting",
}
# teto de dominância por eixo (% máx antes de DOMINANTE); piso = 100 - teto.
# agregação tolera mais (consultas de finanças são naturalmente agregadas).
AXIS_TETO = {
    "municipio": 65,
    "exercicio": 100,   # DB de ano único (2025): filtro de ano é cosmético
    "aggregation": 80,
    "group_by": 70,
    "top_n": 80,        # ranking é forma específica; piso baixo (~20%)
    "nesting": 75,
}
# eixos acoplados à dificuldade: avaliados só nos níveis aplicáveis
AXIS_LEVELS = {"nesting": {"hard"}}


def teto_for(key: str, override: int | None) -> int:
    return override if override else AXIS_TETO.get(key, 60)


def applies(key: str, diff: str) -> bool:
    return diff in AXIS_LEVELS.get(key, set(DIFFS))


def pct(n: int, total: int) -> str:
    return f"{100 * n / total:.0f}%" if total else "-"


def summary(profiles: list[dict], teto_override: int | None) -> None:
    total = len(profiles)
    by_diff = Counter(p["difficulty"] for p in profiles)

    t = Table(title=f"Distribuição por dificuldade (N={total})")
    t.add_column("nível")
    t.add_column("n", justify="right")
    for d in DIFFS:
        t.add_row(d, str(by_diff.get(d, 0)))
    console.print(t)

    # eixos binários: marginal global + por dificuldade + dominância
    t = Table(title="Eixos binários — %True (teto por-eixo)")
    t.add_column("eixo")
    t.add_column("global", justify="right")
    for d in DIFFS:
        t.add_column(d, justify="right")
    t.add_column("flag")
    for label, key in BIN_AXES.items():
        g = sum(1 for p in profiles if p[key])
        row = [label, pct(g, total)]
        for d in DIFFS:
            sub = [p for p in profiles if p["difficulty"] == d]
            n = sum(1 for p in sub if p[key])
            row.append(pct(n, len(sub)))
        # flag calculado só sobre os níveis aplicáveis (ex.: nesting=hard)
        ax_teto = teto_for(key, teto_override)
        applic = [p for p in profiles if applies(key, p["difficulty"])]
        g_app = sum(1 for p in applic if p[key])
        share = 100 * g_app / len(applic) if applic else 0
        flag = ""
        if share > ax_teto:
            flag = "DOMINANTE"
        elif share < (100 - ax_teto):
            flag = "escasso"
        row.append(flag)
        t.add_row(*row)
    console.print(t)
    console.print(
        "[dim]nesting é hard-only: a coluna 'global' é informativa; a flag "
        "considera só os níveis aplicáveis.[/]")

    # joins, persona, phrasing, anos
    for label, key in [
        ("joins", "joins"),
        ("persona", "persona"),
        ("phrasing_style", "phrasing_style"),
    ]:
        c = Counter(p[key] for p in profiles)
        t = Table(title=f"Distribuição: {label}")
        t.add_column(label)
        t.add_column("n", justify="right")
        t.add_column("%", justify="right")
        for val, n in c.most_common():
            t.add_row(str(val), str(n), pct(n, total))
        console.print(t)

    years = Counter(y for p in profiles for y in p["years"])
    t = Table(title="Anos citados em filtros de exercicio")
    t.add_column("ano")
    t.add_column("n", justify="right")
    for y, n in sorted(years.items()):
        t.add_row(y, str(n))
    console.print(t)

    # cobertura de tabela
    tabs = Counter(tb for p in profiles for tb in p["tables"])
    t = Table(title="Cobertura de tabela (questões que citam a tabela)")
    t.add_column("tabela")
    t.add_column("n", justify="right")
    for tb, n in tabs.most_common():
        t.add_row(tb, str(n))
    console.print(t)

    bad = [p["id"] for p in profiles if not p["parse_ok"]]
    if bad:
        console.print(f"[yellow]gold não parseado por sqlglot: {bad}[/]")


def deficit(
    profiles: list[dict], target: int, teto_override: int | None
) -> None:
    per_level = round(target / len(DIFFS))
    by_diff = Counter(p["difficulty"] for p in profiles)

    t = Table(title=f"Déficit por dificuldade (alvo≈{per_level}/nível)")
    t.add_column("nível")
    t.add_column("atual", justify="right")
    t.add_column("alvo", justify="right")
    t.add_column("adicionar", justify="right")
    for d in DIFFS:
        cur = by_diff.get(d, 0)
        add = max(0, per_level - cur)
        t.add_row(d, str(cur), str(per_level), str(add))
    console.print(t)

    # dentro de cada nível, quais lados de cada eixo estão escassos
    t = Table(title="Lados escassos por nível (piso/teto por-eixo)")
    t.add_column("nível")
    t.add_column("eixo")
    t.add_column("lado escasso")
    t.add_column("% atual", justify="right")
    for d in DIFFS:
        sub = [p for p in profiles if p["difficulty"] == d]
        if not sub:
            continue
        for label, key in BIN_AXES.items():
            if not applies(key, d):  # pula eixo acoplado fora do nível
                continue
            ax_teto = teto_for(key, teto_override)
            n_true = sum(1 for p in sub if p[key])
            share_true = 100 * n_true / len(sub)
            if share_true > ax_teto:
                t.add_row(d, label, "False (sem)", pct(
                    len(sub) - n_true, len(sub)))
            elif share_true < (100 - ax_teto):
                t.add_row(d, label, "True (com)", pct(n_true, len(sub)))
    console.print(t)

    # lacunas não-binárias (não capturadas por eixos True/False)
    years = sorted({y for p in profiles for y in p["years"]})
    n_2plus = sum(1 for p in profiles if p["joins"] == "2+")
    g = Table(title="Lacunas não-binárias")
    g.add_column("lacuna")
    g.add_column("estado")
    g.add_column("meta / ação")
    g.add_row("anos no DB", f"{len(years)}: {years}",
              "fixo: DB só tem 2025 → variar só presença do filtro de ano")
    g.add_row("joins ≥2", f"{n_2plus} questões",
              "introduzir consultas multi-join (≥2)")
    console.print(g)
    console.print(
        "[dim]Gerar nos 'lados escassos' + cobrir as lacunas não-binárias, "
        "distribuindo os 'adicionar' por nível.[/]")


# --- consistência de rótulo (níveis DIN) -------------------------------------

RANK = {"easy": 0, "medium": 1, "hard": 2}


def structural_floor(p: dict) -> str:
    """Piso estrutural de dificuldade (DIN adaptado ao star schema).

    nesting/window/set-op ⇒ hard; join ⇒ ≥ medium; resto livre (definido por
    feature, ver rubrica). O rótulo declarado pode ser ≥ este piso, nunca <.
    """
    if p["nesting"] or p["window"] or p["setop"]:
        return "hard"
    if p["joins"] != "0":
        return "medium"
    return "easy"


def consistency(profiles: list[dict]) -> None:
    """Flag só sub-rotulação: declarado ABAIXO do piso estrutural."""
    rows = []
    for p in profiles:
        floor = structural_floor(p)
        if RANK[p["difficulty"]] < RANK[floor]:
            rows.append((
                p["id"], p["difficulty"], floor,
                f"joins={p['joins']} nesting={p['nesting']} "
                f"window={p['window']} setop={p['setop']}"))
    t = Table(
        title=f"Sub-rotulação vs piso estrutural ({len(rows)} violações)")
    t.add_column("id")
    t.add_column("declarado")
    t.add_column("piso (mín)")
    t.add_column("forma")
    for r in rows:
        t.add_row(*r)
    console.print(t)
    if rows:
        console.print(
            "[yellow]Violações: rótulo ABAIXO do piso estrutural — corrigir "
            "(decisão humana).[/]")
    else:
        console.print(
            "[green]Nenhuma violação: todo rótulo ≥ piso estrutural.[/]")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--dataset",
        default="data/benchmark_transparencia_v1.json",
        help="dataset a auditar",
    )
    ap.add_argument("--extra", help="JSON extra a mesclar (ex.: exemplos)")
    ap.add_argument(
        "--mode", choices=["summary", "deficit", "consistency"],
        default="summary")
    ap.add_argument("--target", type=int, default=240, help="alvo (deficit)")
    ap.add_argument(
        "--teto", type=int, default=None,
        help="override do teto por-eixo (%%); se omitido, usa o por-eixo")
    args = ap.parse_args()

    questions = load_questions(Path(args.dataset))
    if args.extra:
        questions += load_questions(Path(args.extra))
    profiles = [profile_of(q) for q in questions]

    if args.mode == "deficit":
        deficit(profiles, args.target, args.teto)
    else:
        if args.mode == "summary":
            summary(profiles, args.teto)
        consistency(profiles)


if __name__ == "__main__":
    main()
