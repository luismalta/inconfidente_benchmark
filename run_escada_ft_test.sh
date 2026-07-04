#!/usr/bin/env bash
# Roda os arms de FT (S3, S4) no TESTE 240 (DinFinetuned, context enxuto) e
# tabula a ESCADA COMPLETA S0-S4 (junta com os baselines já curados). Autônomo.
# S3 = s3-enxuto (SFT 1e-4); S4 = s4-lr8e-6 (melhor ORPO no dev).
set -uo pipefail
cd "$(dirname "$0")"
DATE="$(date +%Y%m%d)"
CUR="$HOME/Documents/Resultados/fase1-test-ft-$DATE"
BASE_DIR="$(ls -1dt "$HOME"/Documents/Resultados/fase1-test-baselines-* 2>/dev/null | head -1)"
mkdir -p "$CUR"
LOG="$CUR/run.log"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
DS="data/benchmark_transparencia_v2.json"

run_ft() {  # $1=model  $2=slug
  local model="$1" slug="$2" tl
  [[ -f "$CUR/results_$slug.json" ]] && { log ">>> $slug já curado — pulando"; return 0; }
  tl="$(mktemp)"
  log ">>> run $slug (model=$model)"
  if ! uv run text-to-sql-bench run --config config_eval_enxuto.toml \
        --dataset "$DS" --models "$model" --agents DinFinetuned >"$tl" 2>&1; then
    log "  !! FALHOU $slug"; cp "$tl" "$CUR/run_$slug.log"; rm -f "$tl"; return 1
  fi
  local rj; rj="$(grep -oE 'results/[0-9_]+/results\.json' "$tl" | tail -1)"
  cp "$tl" "$CUR/run_$slug.log"; rm -f "$tl"
  [[ -n "$rj" && -f "$rj" ]] && cp "$rj" "$CUR/results_$slug.json" \
    && log "  OK $slug" || { log "  !! $slug sem results.json"; return 1; }
}

log "INÍCIO FT no teste 240 (baselines em: $BASE_DIR)"
run_ft s3-enxuto s3 || true
run_ft s4-lr8e-6 s4 || true

log ">>> Tabulando ESCADA COMPLETA S0-S4 (teste 240)"
python3 - "$CUR" "$BASE_DIR" <<'PY' | tee -a "$LOG"
import json, os, sys
cur, base = sys.argv[1], sys.argv[2]
combo = {}
for p in [os.path.join(base, "results_s0.json"), os.path.join(base, "results_din.json"),
          os.path.join(cur, "results_s3.json"), os.path.join(cur, "results_s4.json")]:
    if os.path.exists(p):
        combo.update(json.load(open(p)).get("metrics_by_combination", {}))
want = [("qwen/qwen3-14b|Raw|S0", "S0 cru"),
        ("qwen/qwen3-14b|Din|S1_ddl", "S1 Din+DDL"),
        ("qwen/qwen3-14b|Din|S2full", "S2full DDL+dom"),
        ("qwen/qwen3-14b|Din|S2enx", "S2enx dom"),
        ("s3-enxuto|DinFinetuned|default", "S3 SFT-enx"),
        ("s4-lr8e-6|DinFinetuned|default", "S4 ORPO-enx")]
print("\n=== ESCADA COMPLETA S0-S4 — EX no TESTE 240 (temp 0) ===")
print(f"{'arm':16}{'EX':>7}{'Easy':>7}{'Med':>7}{'Hard':>7}{'EM':>7}{'null':>7}")
f = lambda x: f"{x:6.1f}" if x is not None else "   -  "
ex_by = {}
for key, name in want:
    m = combo.get(key)
    if not m:
        print(f"{name:16}{'(ausente)':>9}"); continue
    lvl = m.get("metrics_by_level", {})
    exL = lambda L: 100*lvl[L]["execution_accuracy_score"] if L in lvl else None
    exg = 100*m["execution_accuracy_score"]; ex_by[name] = exg
    print(f"{name:16}{f(exg)}{f(exL('Easy'))}{f(exL('Medium'))}{f(exL('Hard'))}"
          f"{f(100*m['exact_match_score'])}{f(100*m.get('null_rate',0))}")
def d(a, b):
    return f"{ex_by[a]-ex_by[b]:+.1f}pp" if a in ex_by and b in ex_by else "n/a"
print("\n--- Atribuição (pp) ---")
print(f"H2a pipeline   (S1-S0)        = {d('S1 Din+DDL','S0 cru')}")
print(f"H2b domínio    (S2full-S1)    = {d('S2full DDL+dom','S1 Din+DDL')}")
print(f"   custo DDL   (S2full-S2enx) = {d('S2full DDL+dom','S2enx dom')}")
print(f"H2c FT         (S3-S2enx)     = {d('S3 SFT-enx','S2enx dom')}")
print(f"H3  preferência(S4-S3)        = {d('S4 ORPO-enx','S3 SFT-enx')}")
print(f"prático: FT-enx vs não-FT-full (S3-S2full) = {d('S3 SFT-enx','S2full DDL+dom')}")
PY
log "FIM. Resumo em $CUR"
