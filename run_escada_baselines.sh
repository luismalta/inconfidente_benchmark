#!/usr/bin/env bash
# Roda os baselines NÃO-treinados da escada (S0, S1, S2full, S2enx) no TESTE 240,
# base M* = qwen3-14b. Dois runs (Raw p/ S0; Din 3-param p/ S1/S2full/S2enx),
# cura cada um e tabula o EX por arm. Autônomo (~11h). NÃO inclui S3/S4 (FT,
# DinFinetuned) nem refs — são passos à parte.
set -uo pipefail
cd "$(dirname "$0")"
DATE="$(date +%Y%m%d)"
CUR="$HOME/Documents/Resultados/fase1-test-baselines-$DATE"
mkdir -p "$CUR"
LOG="$CUR/run.log"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }

run_cfg() {  # $1=config  $2=slug
  local cfg="$1" slug="$2" tl
  if [[ -f "$CUR/results_$slug.json" ]]; then
    log ">>> $slug já curado — pulando"; return 0
  fi
  tl="$(mktemp)"
  log ">>> run $slug ($cfg)"
  if ! uv run text-to-sql-bench run --config "$cfg" >"$tl" 2>&1; then
    log "  !! FALHOU $slug (ver $CUR/run_$slug.log)"; cp "$tl" "$CUR/run_$slug.log"; rm -f "$tl"; return 1
  fi
  local rj; rj="$(grep -oE 'results/[0-9_]+/results\.json' "$tl" | tail -1)"
  cp "$tl" "$CUR/run_$slug.log"; rm -f "$tl"
  if [[ -n "$rj" && -f "$rj" ]]; then
    cp "$rj" "$CUR/results_$slug.json"
    log "  OK $slug → results_$slug.json"
  else
    log "  !! $slug sem results.json"; return 1
  fi
}

log "INÍCIO baselines no teste 240"
run_cfg config_s0_raw.toml s0 || true
run_cfg config_baselines_din.toml din || true

log ">>> Tabulando escada (baselines)"
python3 - "$CUR" <<'PY' | tee -a "$LOG"
import json, os, sys
cur = sys.argv[1]
want = [("qwen/qwen3-14b|Raw|S0", "S0 (cru)"),
        ("qwen/qwen3-14b|Din|S1_ddl", "S1 (Din+DDL)"),
        ("qwen/qwen3-14b|Din|S2full", "S2full (DDL+dom)"),
        ("qwen/qwen3-14b|Din|S2enx", "S2enx (dom)")]
combo = {}
for f in ("results_s0.json", "results_din.json"):
    p = os.path.join(cur, f)
    if os.path.exists(p):
        combo.update(json.load(open(p)).get("metrics_by_combination", {}))
print("\n=== Escada baselines — EX no TESTE 240 (qwen3-14b, temp 0) ===")
print(f"{'arm':18}{'EX':>7}{'Easy':>7}{'Med':>7}{'Hard':>7}{'EM':>7}{'null':>7}{'n':>5}")
f = lambda x: f"{x:6.1f}" if x is not None else "   -  "
for key, name in want:
    m = combo.get(key)
    if not m:
        print(f"{name:18}{'(ausente)':>7}"); continue
    lvl = m.get("metrics_by_level", {})
    ex = lambda L: 100*lvl[L]["execution_accuracy_score"] if L in lvl else None
    print(f"{name:18}{f(100*m['execution_accuracy_score'])}{f(ex('Easy'))}"
          f"{f(ex('Medium'))}{f(ex('Hard'))}{f(100*m['exact_match_score'])}"
          f"{f(100*m.get('null_rate',0))}{m.get('total_cases',0):>5}")
print("\nAtribuição: S1-S0=pipeline | S2full-S1=domínio | S2full-S2enx=custo do DDL")
PY
log "FIM. Resumo em $CUR"
