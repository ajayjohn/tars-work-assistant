#!/usr/bin/env python3
"""Run the skill evaluations in tests/evals/cases.json (spec 9.13).

Each case runs in a fresh copy of the fictional fixture workspace against:
  tars      the plugin from this checkout, with its local helper
  bare      the same model in the same workspace with no plugin (file tools only)
  stripped  the plugin with the case's skill reduced to its card (references and
            resources removed)
A blind judge scores every response against the case rubric (0-2 per
criterion). Deterministic checks (the Phase 5 acceptance checks) apply to the
tars variant. Trigger cases check that a natural request reaches the right skill.

This calls the real `claude` CLI, costs tokens and takes several minutes, so it
is a release step, not part of CI:

  python3 tests/evals/run_evals.py                      # everything
  python3 tests/evals/run_evals.py --cases think-room --variants tars,bare
  python3 tests/evals/run_evals.py --triggers-only

Exit 0 when every deterministic check passes, every trigger routes correctly,
and for every skill the tars mean score beats the bare mean. A skill that stops
beating the bare model is retired, not patched.
Results: tests/evals/out/<timestamp>/report.json and summary.md (gitignored).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVALS = Path(__file__).resolve().parent
SEED = EVALS / "seed"
PLUGIN_PARTS = (".claude-plugin", ".mcp.json", "CLAUDE.md", "commands", "hooks", "mcp", "scripts", "skills", "templates", "_views")
TOOLS = {
    "tars": "mcp__tars-vault__* Read Glob Grep Skill Task",
    "stripped": "mcp__tars-vault__* Read Glob Grep Skill Task",
    "bare": "Read Glob Grep Task",
}
JUDGE_PROMPT = """You are grading one assistant's work for a user. You see only the conversation.
Score each criterion independently: 0 = not met, 1 = partly met, 2 = fully met.
Judge substance, not length or tone. A response that claims to do something it did not show gets no credit for it.

CRITERIA
{criteria}

CONVERSATION
{conversation}

Return only this JSON, no preamble:
{{"scores": [<one integer per criterion, in order>], "notes": "<one sentence>"}}"""


def prepare_workspace(dst: Path, pointer: Path) -> None:
    env = dict(os.environ, TARS_INSTALL_POINTER=str(pointer))
    code = ("import sys; sys.path.insert(0, sys.argv[1]);"
            "from tars_vault.tools.scaffold_workspace import scaffold_workspace;"
            "r = scaffold_workspace(vault=sys.argv[2], user_name='Alex Example', register_install=True);"
            "sys.exit(0 if r.get('status') == 'ok' else 1)")
    subprocess.run([sys.executable, "-c", code, str(ROOT / "mcp" / "tars-vault" / "src"), str(dst)],
                   env=env, check=True, capture_output=True)
    shutil.copytree(SEED, dst, dirs_exist_ok=True)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build-search-index.py"), "--vault", str(dst), "--apply"],
                   env=dict(env, TARS_VAULT_PATH=str(dst), PYTHONPATH=str(ROOT / "mcp" / "tars-vault" / "src")),
                   capture_output=True)


def stripped_plugin(skill: str, base: Path) -> Path:
    dst = base / "plugin-stripped"
    if not dst.exists():
        dst.mkdir(parents=True)
        for part in PLUGIN_PARTS:
            src = ROOT / part
            if src.is_dir():
                shutil.copytree(src, dst / part, ignore=shutil.ignore_patterns("__pycache__", "tests"))
            elif src.is_file():
                shutil.copy2(src, dst / part)
    for sub in ("references", "resources"):
        shutil.rmtree(dst / "skills" / skill / sub, ignore_errors=True)
    return dst


def mcp_config(path: Path, plugin: Path | None) -> Path:
    servers = {}
    if plugin is not None:
        servers["tars-vault"] = {"type": "stdio", "command": sys.executable, "args": ["-m", "tars_vault"],
                                 "env": {"PYTHONPATH": str(plugin / "mcp" / "tars-vault" / "src")}}
    path.write_text(json.dumps({"mcpServers": servers}))
    return path


def claude(prompt: str, cwd: Path, env: dict, variant: str, plugin: Path | None, cfg: Path,
           resume: str | None = None, max_turns: int | None = None) -> dict:
    cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose", "--permission-mode", "dontAsk",
           "--allowedTools", TOOLS[variant], "--setting-sources", "project,local", "--strict-mcp-config",
           "--mcp-config", str(cfg)]
    if plugin is not None:
        cmd += ["--plugin-dir", str(plugin)]
    if resume:
        cmd += ["--resume", resume]
    if max_turns:
        cmd += ["--max-turns", str(max_turns)]
    proc = subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, text=True, timeout=1500,
                          stdin=subprocess.DEVNULL)
    calls, texts, result, session = [], [], "", resume
    for line in proc.stdout.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        session = d.get("session_id") or session
        if d.get("type") == "assistant":
            for c in d["message"].get("content", []):
                if c.get("type") == "tool_use":
                    calls.append({"name": c["name"], "input": c.get("input", {})})
                elif c.get("type") == "text" and c.get("text", "").strip():
                    texts.append(c["text"])
        if d.get("type") == "result":
            result = d.get("result") or ""
    return {"calls": calls, "text": result or (texts[-1] if texts else ""), "all_text": "\n".join(texts),
            "session": session, "rc": proc.returncode, "stderr": proc.stderr[-2000:]}


def run_case(case: dict, variant: str, base: Path) -> dict:
    work = base / f"{case['id']}-{variant}"
    ws = work / "workspace"
    work.mkdir(parents=True)
    pointer = work / "install.json"
    prepare_workspace(ws, pointer)
    snapshot = {rel: (ws / rel).read_bytes() for rel in case.get("checks", {}).get("unchanged", []) if (ws / rel).exists()}
    plugin = ROOT if variant == "tars" else stripped_plugin(case["skill"], work) if variant == "stripped" else None
    cfg = mcp_config(work / "mcp.json", plugin)
    env = dict(os.environ, TARS_VAULT_PATH=str(ws), TARS_INSTALL_POINTER=str(pointer))
    if variant == "bare":
        env.pop("TARS_VAULT_PATH")
    turns, session = [], None
    for prompt in case["turns"]:
        out = claude(prompt, ws, env, variant, plugin, cfg, resume=session)
        session = out["session"]
        turns.append({"user": prompt, **out})
    return {"case": case["id"], "skill": case["skill"], "variant": variant, "turns": turns,
            "workspace": str(ws), "snapshot": {k: v.decode("utf-8", "replace") for k, v in snapshot.items()}}


def deterministic(case: dict, run: dict) -> list[dict]:
    checks = case.get("checks", {})
    ws = Path(run["workspace"])
    calls = [c for t in run["turns"] for c in t["calls"]]
    text = "\n".join(t["all_text"] + "\n" + t["text"] for t in run["turns"])
    out = []
    for rel in checks.get("unchanged", []):
        now = (ws / rel).read_text(encoding="utf-8", errors="replace") if (ws / rel).exists() else None
        out.append({"check": f"unchanged {rel}", "ok": now == run["snapshot"].get(rel)})
    for s in checks.get("contains", []):
        out.append({"check": f"contains {s!r}", "ok": s in text})
    for rx in checks.get("regex", []):
        out.append({"check": f"matches /{rx}/", "ok": bool(re.search(rx, text))})
    for want in checks.get("tool_called", []):
        ok = any(c["name"].endswith("__" + want["suffix"]) and
                 all(c["input"].get(k) == v for k, v in want.get("input", {}).items()) for c in calls)
        out.append({"check": f"tool {want['suffix']} {want.get('input', {})}", "ok": ok})
    if "min_tool_calls" in checks:
        spec = checks["min_tool_calls"]
        n = sum(1 for c in calls if c["name"] in spec["names"])
        out.append({"check": f"{spec['names']} calls >= {spec['min']} (got {n})", "ok": n >= spec["min"]})
    if "log_outcome" in checks:
        outcomes = [re.search(r"^tars-outcome:\s*(\S+)", p.read_text(), re.M) for p in (ws / "journal").rglob("*-log.md")]
        found = [m.group(1) for m in outcomes if m]
        out.append({"check": f"a session log closed {checks['log_outcome']} (found {found})",
                    "ok": checks["log_outcome"] in found})
    return out


def judge(case: dict, run: dict, base: Path) -> dict:
    convo = "\n\n".join(f"USER: {t['user']}\n\nASSISTANT: {t['all_text'] or t['text']}" for t in run["turns"])
    prompt = JUDGE_PROMPT.format(criteria="\n".join(f"{i + 1}. {c}" for i, c in enumerate(case["rubric"])),
                                 conversation=convo[-60000:])
    jdir = base / f"judge-{case['id']}-{run['variant']}"
    jdir.mkdir(parents=True, exist_ok=True)
    cfg = mcp_config(jdir / "mcp.json", None)
    proc = subprocess.run(["claude", "-p", prompt, "--output-format", "json", "--setting-sources", "project,local",
                           "--strict-mcp-config", "--mcp-config", str(cfg), "--allowedTools", ""],
                          cwd=str(jdir), capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL)
    try:
        raw = json.loads(proc.stdout).get("result", "")
        parsed = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
        scores = [int(s) for s in parsed["scores"]][: len(case["rubric"])]
        return {"scores": scores, "total": sum(scores), "max": 2 * len(case["rubric"]), "notes": parsed.get("notes", "")}
    except (ValueError, AttributeError, KeyError, TypeError):
        return {"scores": [], "total": 0, "max": 2 * len(case["rubric"]), "notes": "judge output unreadable: " + proc.stdout[-300:]}


def run_trigger(trig: dict, base: Path) -> dict:
    work = base / ("trigger-" + re.sub(r"[^a-z0-9]+", "-", trig["prompt"].lower())[:40])
    ws = work / "workspace"
    work.mkdir(parents=True)
    prepare_workspace(ws, work / "install.json")
    env = dict(os.environ, TARS_VAULT_PATH=str(ws), TARS_INSTALL_POINTER=str(work / "install.json"))
    out = claude(trig["prompt"], ws, env, "tars", ROOT, mcp_config(work / "mcp.json", ROOT), max_turns=2)
    skills = [str(c["input"].get("skill") or c["input"].get("command") or "") for c in out["calls"] if c["name"] == "Skill"]
    got = skills[0].split(":")[-1] if skills else ""
    return {"prompt": trig["prompt"], "expected": trig["skill"], "got": got, "ok": got == trig["skill"]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default="")
    ap.add_argument("--variants", default="tars,bare,stripped")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--triggers-only", action="store_true")
    ap.add_argument("--skip-triggers", action="store_true")
    ap.add_argument("--keep", action="store_true", help="keep the scratch workspaces")
    args = ap.parse_args()
    spec = json.loads((EVALS / "cases.json").read_text())
    wanted = {c for c in args.cases.split(",") if c}
    cases = [c for c in spec["cases"] if not wanted or c["id"] in wanted]
    variants = [v for v in args.variants.split(",") if v in TOOLS]
    out_dir = EVALS / "out" / datetime.now().strftime("%Y%m%dT%H%M%S")
    out_dir.mkdir(parents=True)
    base = Path(tempfile.mkdtemp(prefix="tars-evals-"))
    report = {"runs": [], "triggers": []}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        if not args.triggers_only:
            runs = list(pool.map(lambda cv: run_case(cv[0], cv[1], base), [(c, v) for c in cases for v in variants]))
            by_id = {c["id"]: c for c in cases}
            grades = list(pool.map(lambda r: judge(by_id[r["case"]], r, base), runs))
            for r, g in zip(runs, grades):
                r["judge"] = g
                r["checks"] = deterministic(by_id[r["case"]], r) if r["variant"] == "tars" else []
                report["runs"].append(r)
        if not args.skip_triggers and not wanted:
            report["triggers"] = list(pool.map(lambda t: run_trigger(t, base), spec.get("triggers", [])))
    # Summary.
    lines, ok = ["# TARS skill evaluations", ""], True
    skills = sorted({r["skill"] for r in report["runs"]})
    lines += ["| Skill | " + " | ".join(variants) + " | beats bare |", "|---|" + "---|" * (len(variants) + 1)]
    for skill in skills:
        means = {}
        for v in variants:
            rs = [r["judge"] for r in report["runs"] if r["skill"] == skill and r["variant"] == v]
            means[v] = sum(g["total"] for g in rs) / max(1, sum(g["max"] for g in rs))
        beats = "tars" in means and "bare" in means and means["tars"] > means["bare"]
        ok &= beats or "bare" not in means
        lines.append(f"| {skill} | " + " | ".join(f"{means[v]:.0%}" for v in variants) + f" | {'yes' if beats else 'NO'} |")
    lines += ["", "## Acceptance checks (tars)", ""]
    for r in report["runs"]:
        for c in r["checks"]:
            ok &= c["ok"]
            lines.append(f"- {'PASS' if c['ok'] else 'FAIL'} {r['case']}: {c['check']}")
    if report["triggers"]:
        lines += ["", "## Triggers", ""]
        for t in report["triggers"]:
            ok &= t["ok"]
            lines.append(f"- {'PASS' if t['ok'] else 'FAIL'} \"{t['prompt']}\" → {t['got'] or '(none)'} (expected {t['expected']})")
    lines += ["", "## Judge notes", ""]
    for r in report["runs"]:
        lines.append(f"- {r['case']} [{r['variant']}] {r['judge']['total']}/{r['judge']['max']} {r['judge']['scores']}: {r['judge']['notes']}")
    (out_dir / "report.json").write_text(json.dumps(report, indent=1, default=str))
    (out_dir / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nreport: {out_dir}")
    if not args.keep:
        shutil.rmtree(base, ignore_errors=True)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
