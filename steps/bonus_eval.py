#!/usr/bin/env python3
"""Bonus · evaluate extra adapters WITHOUT touching the main results of step 3.

    python steps/bonus_eval.py --adapter adapters/n21-both --tag both --batch 4
    python steps/bonus_eval.py --summary          # rebuild results/bonus/summary.md only

Runs only the adapted side (tool·zero + sql·few) with the same plan as step 3 (same dev task IDs, k, temperature,
batch). The base side is reused from results/base-*.json, which step 3 already scored on those exact task IDs,
so nothing in results/*.json, compare.json or summary.md is overwritten. Output: results/bonus/<tag>-*.json
and results/bonus/summary.md (one table: base best · main adapter · every bonus adapter).
"""
import argparse
import json

from _common import ROOT, banner

from labkit import data, evaluate

ap = argparse.ArgumentParser()
ap.add_argument("--adapter")
ap.add_argument("--tag", help="short name for this adapter, e.g. r4, lr5e-5, qv70, both")
ap.add_argument("--note", default="", help="config note shown in the summary table")
ap.add_argument("--k", type=int, default=3)
ap.add_argument("--temperature", type=float, default=0.7)
ap.add_argument("--batch", type=int, default=4, help="keep the same batch as the main step-3 run")
ap.add_argument("--summary", action="store_true", help="only rebuild results/bonus/summary.md")
a = ap.parse_args()

OUT = ROOT / "results" / "bonus"
OUT.mkdir(parents=True, exist_ok=True)


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


if not a.summary:
    assert a.adapter and a.tag, "--adapter and --tag are required"
    from labkit.generate import HFBackend
    dev = [t for t in data.load_tasks() if t["split"] == "dev"]
    be = HFBackend(adapter=str(ROOT / a.adapter))
    for c, mode in (("tool", "zero"), ("sql", "few")):
        banner(f"{a.tag} · {c} · {mode}")
        r = evaluate.run(be, [t for t in dev if t["contract"] == c], c, mode=mode, k=a.k,
                         temperature=a.temperature, batch_size=a.batch, label="live")
        main = load(ROOT / "results" / f"adapted-{c}-{mode}.json")
        assert r["task_ids"] == main["task_ids"], "bonus run must use the same task IDs as step 3"
        r.update(name=f"{a.tag}-{c}-{mode}", adapter=a.adapter, adapter_origin="student", evaluation="live",
                 note=a.note, batch=a.batch)
        meta = ROOT / a.adapter / "train_meta.json"
        if meta.exists():
            r["train_meta"] = load(meta)
        (OUT / f"{a.tag}-{c}-{mode}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")

# ---- summary: base best + main adapter + every bonus adapter, same task IDs ----
res = ROOT / "results"
base_tool = max((load(res / f"base-tool-{m}.json") for m in ("zero", "few")), key=lambda r: r["pass_k"])
rows = [("base (best: " + base_tool["mode"] + ")", "—", base_tool, load(res / "base-sql-few.json")),
        ("n21-lora (main)", "r=16 α=32 all-linear lr 2e-4 · tool", load(res / "adapted-tool-zero.json"),
         load(res / "adapted-sql-few.json"))]
for p in sorted(OUT.glob("*-tool-zero.json")):
    tag = p.name[: -len("-tool-zero.json")]
    sql = OUT / f"{tag}-sql-few.json"
    if sql.exists():
        t = load(p)
        rows.append((tag, t.get("note", ""), t, load(sql)))
lines = ["# Bonus · adapter variants on the same 60 + 60 dev task IDs (k = 3)", "",
         "| run | config | tool pass^k | tool pass^1 | tool tok/solved | sql pass^k | sql format |",
         "|---|---|---|---|---|---|---|"]
for name, note, t, s in rows:
    lines.append(f"| {name} | {note} | {t['pass_k']:.2f} | {t['pass1']:.2f} | {t['tokens_per_solved']} | "
                 f"{s['pass_k']:.2f} | {s['format']:.2f} |")
(OUT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
