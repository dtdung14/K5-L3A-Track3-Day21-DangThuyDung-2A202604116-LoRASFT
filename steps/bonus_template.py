#!/usr/bin/env python3
"""Bonus · does sending chat_template_kwargs {enable_thinking: false} matter for the exported GGUF?

    python steps/bonus_template.py --gguf out/n21-Q8_0.gguf --limit 30

Serves ONE existing GGUF with llama-server and runs the same dev slice twice, back to back:
  1. with    chat_template_kwargs = {"enable_thinking": false}   (what step 4 sends)
  2. without chat_template_kwargs                               (= step 4 --no-template-kwargs)
Same file, same server, same task IDs, same k: the only difference is the kwargs. Does not touch
results/export.json; writes results/bonus/template-*.json and results/bonus/template.md.
"""
import argparse
import json
import os
from pathlib import Path

from _common import ROOT, banner

from labkit import data, evaluate, export
import labkit.prompts as P
from labkit.generate import ServerBackend

ap = argparse.ArgumentParser()
ap.add_argument("--gguf", required=True)
ap.add_argument("--contract", default="tool", choices=["tool", "sql"])
ap.add_argument("--k", type=int, default=3)
ap.add_argument("--limit", type=int, default=30)
ap.add_argument("--port", type=int, default=8090)
ap.add_argument("--gpu-layers", type=int, default=int(os.environ.get("N21_GPU_LAYERS", 99)),
                help="99 = whole model on GPU (fast on Colab T4); 0 = CPU like step 4's default on Linux")
a = ap.parse_args()

gguf = Path(a.gguf).resolve()
tools = export.llama_tools()
if not tools["server"]:
    tools.update(export.fetch_binaries())
(ROOT / "out").mkdir(exist_ok=True)
OUT = ROOT / "results" / "bonus"
OUT.mkdir(parents=True, exist_ok=True)

dev = [t for t in data.load_tasks() if t["split"] == "dev" and t["contract"] == a.contract][: a.limit or None]
original = P.chat_kwargs
rows = []
with export.Server(tools["server"], gguf, port=a.port, gpu_layers=a.gpu_layers) as srv:
    for tag, kw in (("kwargs", original), ("no-kwargs", lambda: {})):
        P.chat_kwargs = kw
        banner(f"{gguf.name} · {tag} · chat_template_kwargs={kw()}")
        r = evaluate.run(ServerBackend(srv.url, label=f"{gguf.name} {tag}"), dev, a.contract, mode="zero", k=a.k,
                         label="live")
        r.update(name=f"{gguf.stem} · {tag}", template_kwargs_sent=bool(kw()), gpu_layers=a.gpu_layers)
        (OUT / f"template-{gguf.stem}-{tag}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1),
                                                             encoding="utf-8")
        rows.append(r)
P.chat_kwargs = original
assert rows[0]["task_ids"] == rows[1]["task_ids"]


def mean(r, key):
    return round(sum(t[key] for t in r["trials"]) / len(r["trials"]), 1)


lines = [f"# Bonus · {gguf.name} with vs without chat_template_kwargs ({len(dev)} dev tasks, k = {a.k})", "",
         "| run | kwargs sent | pass^k | pass^1 | format | completion tok / episode | turns / episode | tok/solved |",
         "|---|---|---|---|---|---|---|---|"]
for r in rows:
    lines.append(f"| {r['name']} | {r['template_kwargs_sent']} | {r['pass_k']:.2f} | {r['pass1']:.2f} | "
                 f"{r['format']:.2f} | {mean(r, 'completion_tokens')} | {mean(r, 'turns')} | {r['tokens_per_solved']} |")
fails = [f"- {r['name']}: " + ", ".join(f"{n}× {k}" for k, n in
         __import__('collections').Counter((t['reason'] or '')[:70] for t in r['trials'] if not t['ok']).most_common(4))
         for r in rows]
lines += ["", "Lý do hỏng thường gặp:", *fails]
(OUT / "template.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
