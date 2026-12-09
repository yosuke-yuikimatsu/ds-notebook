#!/usr/bin/env python3
"""Check what the ds-notebook skill needs in this project, and optionally fix the safe parts.

Run from the project root with the project's Python (the kernel will use the same one):
    python <skill-dir>/scripts/nb_doctor.py [--notebook NB.ipynb] [--fix]

--fix only touches the project: creates tmp/, adds it to .gitignore, installs the nb-scout, nb-critic,
nb-checker and nb-reviewer subagents and the /nb-setup command into .qwen/. Exit code 1 if something blocks work.
"""
import argparse, importlib, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
NBK = Path(__file__).resolve().parent / "nbk.py"
rows, blocking = [], 0


def report(level, what, detail="", fix=""):
    global blocking
    blocking += level == "FAIL"
    rows.append(f"[{level:<4}] {what}" + (f": {detail}" if detail else "") + (f"\n         fix: {fix}" if fix else ""))


def has(mod):
    try:
        return getattr(importlib.import_module(mod), "__version__", "ok")
    except Exception:
        return None


def check_python():
    report("OK", "python", f"{sys.version.split()[0]} at {sys.executable}")
    venv = next((Path(v) for v in (".venv", "venv") if Path(v, "pyvenv.cfg").exists()), None)
    if venv and Path(sys.prefix).resolve() != venv.resolve():
        py = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        report("WARN", "project venv not used", f"{venv}/ exists but this is {sys.prefix}",
               f"re-run with {py} so the kernel sees the project's packages")


def check_packages():
    missing = [m for m in ("jupyter_client", "ipykernel", "nbformat") if not has(m)]
    if missing:
        report("FAIL", "kernel packages missing", ", ".join(missing), f"{sys.executable} -m pip install ipykernel nbformat")
    else:
        report("OK", "kernel packages", "jupyter_client, ipykernel, nbformat")
    ds = {m: has(m) for m in ("pandas", "numpy", "scipy", "sklearn", "statsmodels", "matplotlib")}
    absent = [m for m, v in ds.items() if not v]
    report("OK" if not absent else "INFO", "DS stack", ", ".join(f"{m} {v}" for m, v in ds.items() if v)
           + (f"; not installed: {', '.join(absent)}" if absent else ""))
    return not missing


def check_kernel():
    tmp = Path(tempfile.mkdtemp()) / "nbk_doctor.ipynb"
    import nbformat
    nb = nbformat.v4.new_notebook()
    nb.cells = [nbformat.v4.new_code_cell("import sys; print(sys.executable)")]
    nbformat.write(nb, tmp)
    t0 = time.time()
    r = subprocess.run([sys.executable, str(NBK), "run", str(tmp), "0"], capture_output=True, text=True, timeout=180)
    subprocess.run([sys.executable, str(NBK), "stop", str(tmp)], capture_output=True)
    if r.returncode == 0:
        report("OK", "kernel start + run cell", f"{time.time() - t0:.1f}s")
    else:
        report("FAIL", "kernel start + run cell", (r.stdout + r.stderr).strip()[-600:],
               f"{sys.executable} -m pip install -U ipykernel jupyter_client")


def check_notebook(path):
    p = Path(path)
    if not p.exists():
        return report("FAIL", "notebook", f"{p} not found")
    import nbformat
    try:
        nb = nbformat.read(p, as_version=4)
    except Exception as e:
        return report("FAIL", "notebook", f"cannot parse {p}: {e!r}")
    code = [c for c in nb.cells if c.cell_type == "code"]
    errs = [i for i, c in enumerate(nb.cells) if any(o.output_type == "error" for o in c.get("outputs", []))]
    report("OK" if not errs else "WARN", "notebook", f"{p}: {len(nb.cells)} cells ({len(code)} code)"
           + (f"; error outputs in cells {errs}" if errs else ""))
    if any("id" not in c for c in nb.cells):
        report("INFO", "notebook has no cell ids (nbformat < 4.5)", "nbk falls back to cell indices")


def check_scratch(fix):
    s, what = Path("tmp"), "work dir for probes, plans and subagents"
    if not s.exists():
        if fix:
            s.mkdir(parents=True)
            report("OK", what, "created tmp/")
        else:
            report("WARN", what, "tmp/ missing", "nb_doctor.py --fix (or mkdir tmp)")
    else:
        report("OK", what, "tmp/")
    if not shutil.which("git") or subprocess.run(["git", "rev-parse"], capture_output=True).returncode:
        return report("INFO", "not a git repo", "skipping .gitignore check")
    if subprocess.run(["git", "check-ignore", "-q", "tmp/task/x.py"]).returncode == 0:
        return report("OK", "tmp/ is git-ignored")
    if fix:
        gi = Path(".gitignore")
        text = gi.read_text() if gi.exists() else ""
        gi.write_text(text + ("\n" if text and not text.endswith("\n") else "") + "tmp/\n")
        report("OK", "tmp/ is git-ignored", "added to .gitignore")
    else:
        report("WARN", "tmp/ is not git-ignored", "probe scripts and plans could get committed", "add `tmp/` to .gitignore (or --fix)")


def check_qwen(fix):
    home = Path.home() / ".qwen"
    targets = {f"{n} subagent": (f"agents/{n}.md", (SKILL / "agents" / f"{n}.md").read_text(encoding="utf-8"))
               for n in ("nb-scout", "nb-critic", "nb-checker", "nb-reviewer")}
    targets["/nb-setup command"] = ("commands/nb-setup.md", (SKILL / "assets" / "nb-setup.md").read_text(encoding="utf-8")
                                    .replace("{DOCTOR}", f'"{sys.executable}" "{Path(__file__).resolve()}"'))
    for what, (rel, want) in targets.items():
        found = [p for p in (Path(".qwen") / rel, home / rel) if p.exists()]
        if found and found[0].read_text(encoding="utf-8") == want:
            report("OK", what, str(found[0]))
            continue
        # a copy from another version of the skill runs that version's rules
        state = f"differs from this skill version: {found[0]}" if found else "not installed"
        if not fix:
            report("WARN", what, state, "nb_doctor.py --fix (installs into ./.qwen/)")
            continue
        dst = Path(".qwen") / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(want, encoding="utf-8")
        report("OK", what, f"{'updated' if found else 'installed'} {dst}")


def check_companions():
    roots = [Path(".qwen/skills"), Path.home() / ".qwen/skills", Path(".agents/skills"), Path.home() / ".agents/skills",
             Path.home() / ".claude/skills", *(Path.home() / ".qwen/extensions").glob("*/skills")]
    names = {"ponytail": "ponytail", "pstack (poteto-mode)": "poteto-mode",
             "thermo-nuclear-code-quality-review": "thermo-nuclear-code-quality-review"}
    found = {k: any((r / v / "SKILL.md").exists() for r in roots) for k, v in names.items()}
    report("INFO", "companion skills", ", ".join(f"{k} {'found' if v else 'not found'}" for k, v in found.items()))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--notebook")
    ap.add_argument("--fix", action="store_true")
    a = ap.parse_args()
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(encoding="utf-8", errors="backslashreplace")
    check_python()
    if check_packages():
        check_kernel()
    if a.notebook:
        check_notebook(a.notebook)
    check_scratch(a.fix)
    check_qwen(a.fix)
    check_companions()
    print("\n".join(rows))
    print(f"\nnbk for this project:  \"{sys.executable}\" \"{NBK}\" "
          "<new|show|add|edit|rm|run|exec|vars|dump|restart|stop> NB ...")
    print("READY" if not blocking else f"NOT READY: {blocking} blocking problem(s) above")
    sys.exit(1 if blocking else 0)


if __name__ == "__main__":
    main()
