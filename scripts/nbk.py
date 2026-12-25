#!/usr/bin/env python3
"""nbk: create, edit and run Jupyter notebooks in a persistent kernel from the shell.

Notebook
  nbk.py new NB [--title T]           create a notebook (refuses if NB exists: add a section instead)
  nbk.py show NB [SEL...]             no SEL: one line per cell (index, id, [exec count], ERR flag, first line)
                                      with SEL: full source + outputs of those cells (tracebacks included)
  nbk.py add NB [CODE|-] [--file F] [--after SEL | --before SEL] [--md] [--run]
                                      insert a cell (default: at the end); '-' reads the source from stdin
  nbk.py edit NB SEL [CODE|-] [--file F] [--run]
                                      replace the source of one cell (its old outputs are cleared)
  nbk.py rm NB SEL...                 delete cells
Kernel
  nbk.py run NB SEL... [--restart]    execute cells, save outputs into NB, print them and the variables
                                      each cell created or changed; stops at the first error (exit code 1)
  nbk.py exec NB [CODE|-] [--file F]  run code in the same kernel; nothing is saved into NB
  nbk.py vars NB [EXPR...]            no EXPR: the kernel's variables (type, shape, preview)
                                      with EXPR: a closer look (DataFrame: dtypes, nulls, head; object: attributes)
  nbk.py dump NB EXPR PATH            save a kernel variable to .parquet/.csv/.jsonl/.json/.npy/.pkl
  nbk.py restart NB | stop NB | interrupt NB | ps
Checks
  nbk.py lint NB                      cells not run or with errors, duplicates, long cells, classes, mocks/tests,
                                      swallowed exceptions, retry logic, code from tmp/; files the repo gained
                                      outside tmp/ and data/cache/; test or mock files anywhere. Exit code 1 if any

SEL: 0-based index as printed by `show`, a range 3-7, an open range 7- (to the end), a cell id,
or `all` (every code cell). The kernel runs on the Python that runs nbk (use the project's
interpreter), with cwd = the notebook's folder, and keeps its variables until restart/stop.
"""
import argparse, base64, hashlib, json, os, queue, re, signal, subprocess, sys, tempfile, time, uuid, warnings
from pathlib import Path

import nbformat
from jupyter_client import BlockingKernelClient
from jupyter_client.connect import write_connection_file

STATE = Path(tempfile.gettempdir()) / "nbk"
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
MARK = "@@nbk-json@@ "  # prefix of the JSON line the kernel-side helper prints
warnings.filterwarnings("ignore")  # nbformat id warnings etc. would drown the real output

# Runs inside the kernel. Names start with "_" so they never show up in `vars`.
HELPER = r'''
def __nbk_make():
    import io, itertools, json, os, pickle, reprlib, types
    ip = get_ipython()
    R = reprlib.Repr(); R.maxstring = R.maxother = 70; R.maxlist = R.maxtuple = R.maxset = R.maxdict = 4
    def short(v, n=70):
        try:
            if type(v).__module__ == "numpy" and hasattr(v, "item") and getattr(v, "ndim", 1) == 0:
                v = v.item()  # np.int64(3) -> 3
            R.maxstring = R.maxother = n
            return R.repr(v)
        except Exception as e:
            return f"<repr failed: {e!r}>"
    def user():
        hidden = ip.user_ns_hidden
        return {k: v for k, v in ip.user_ns.items() if not k.startswith("_") and k not in hidden}
    def kind(v):
        if isinstance(v, types.ModuleType): return "module"
        if isinstance(v, type): return "class"
        if isinstance(v, (types.FunctionType, types.BuiltinFunctionType, types.MethodType)): return "function"
        return "data"
    def summ(v):
        t = type(v).__name__
        if t == "DataFrame":
            cols = ", ".join(f"{c}:{d}" for c, d in itertools.islice(v.dtypes.astype(str).items(), 8))
            return t, f"{v.shape[0]}x{v.shape[1]}", cols + (" ..." if v.shape[1] > 8 else "")
        if t == "Series":
            return t, str(len(v)), f"{v.name}:{v.dtype}"
        sh = getattr(v, "shape", None)
        if isinstance(sh, tuple):
            return t, "x".join(map(str, sh)) or "()", str(getattr(v, "dtype", ""))
        if isinstance(v, (str, bytes)):
            return t, f"len {len(v)}", short(v, 50)
        if isinstance(v, dict):
            return t, f"len {len(v)}", ("keys " + short(list(itertools.islice(v, 4)), 60)) if v else ""
        if isinstance(v, (list, tuple, set, frozenset)):
            f = next(iter(v), None)
            return t, f"len {len(v)}", (f"[0] {type(f).__name__} {short(f, 50)}" if len(v) else "")
        return t, "", short(v, 60)
    def snap():
        out = {}
        for k, v in user().items():
            kd = kind(v)
            if kd != "data":
                continue
            try:
                t, size, pre = summ(v)
            except Exception as e:
                t, size, pre = type(v).__name__, "", f"<summary failed: {e!r}>"
            out[k] = [t, size, pre, id(v)]
        print("''' + MARK + r'''" + json.dumps(out, default=str))
    def listing():
        u = user()
        rows = []
        for k, v in u.items():
            if kind(v) == "data":
                try:
                    rows.append((k, *summ(v)))
                except Exception as e:
                    rows.append((k, type(v).__name__, "", f"<summary failed: {e!r}>"))
        if rows:
            w = [max(len(str(r[i])) for r in rows + [("name", "type", "shape", "")]) for i in range(3)]
            print(f"{'name':<{w[0]}}  {'type':<{w[1]}}  {'shape':<{w[2]}}  preview")
            for r in sorted(rows):
                print(f"{r[0]:<{w[0]}}  {r[1]:<{w[1]}}  {r[2]:<{w[2]}}  {r[3]}")
        else:
            print("no data variables")
        for label, kd in (("functions", "function"), ("classes", "class"), ("modules", "module")):
            names = sorted(k for k, v in u.items() if kind(v) == kd)
            if names:
                print(f"{label}: {', '.join(names)}")
    def look(expr):
        try:
            v = eval(expr, ip.user_ns)
        except Exception as e:
            print(f"== {expr}: cannot evaluate: {e!r}"); return
        t = type(v)
        tn = t.__qualname__ if t.__module__ == "builtins" else f"{t.__module__}.{t.__qualname__}"
        print(f"== {expr}: {tn}")
        if t.__name__ == "DataFrame":
            import pandas as pd
            print(f"shape {v.shape}; index {type(v.index).__name__}; memory {v.memory_usage(deep=False).sum() / 2**20:.1f} MB")
            rows = []
            for i in range(min(v.shape[1], 40)):
                s = v.iloc[:, i]
                try:
                    nu = s.nunique()
                except TypeError:
                    nu = "?"  # unhashable values (lists, dicts)
                nn = s.notna()
                rows.append((str(v.columns[i]), str(s.dtype), int((~nn).sum()), nu, short(s[nn].iloc[0], 50) if nn.any() else ""))
            print(pd.DataFrame(rows, columns=["column", "dtype", "nulls", "nunique", "example"]).to_string(index=False))
            if v.shape[1] > 40:
                print(f"... {v.shape[1] - 40} more columns")
            with pd.option_context("display.max_columns", 20, "display.max_colwidth", 60, "display.width", 200):
                print(v.head(5).to_string())
        elif t.__name__ == "Series":
            import pandas as pd
            print(f"len {len(v)}; dtype {v.dtype}; nulls {int(v.isna().sum())}; name {v.name!r}")
            try:
                nu = v.nunique()
            except TypeError:
                nu = None
            if nu is not None and nu <= 20:
                print(v.value_counts(dropna=False).to_string())
            elif pd.api.types.is_numeric_dtype(v):
                print(v.describe().to_string())
            elif nu is not None:
                print(f"nunique {nu}; top values:"); print(v.value_counts().head(10).to_string())
            print("head:"); print(v.head(5).to_string())
        elif isinstance(getattr(v, "shape", None), tuple) and hasattr(v, "dtype"):
            print(f"shape {v.shape}; dtype {v.dtype}")
            try:
                import numpy as np
                a = np.asarray(v)
                if a.size and np.issubdtype(a.dtype, np.number):
                    print(f"min {np.nanmin(a):.6g}  max {np.nanmax(a):.6g}  mean {np.nanmean(a):.6g}  nan {int(np.isnan(a).sum()) if np.issubdtype(a.dtype, np.floating) else 0}")
                print(np.array2string(a, threshold=20, edgeitems=3))
            except Exception as e:
                print(f"<array summary failed: {e!r}>")
        elif isinstance(v, BaseException):
            print(f"repr: {v!r}"); print(f"args: {short(v.args, 300)}")
            for k, a in vars(v).items():
                print(f"  .{k} = {short(a, 300)}")
        elif isinstance(v, dict):
            print(f"len {len(v)}")
            for k, a in itertools.islice(v.items(), 20):
                print(f"  {short(k, 40)}: {type(a).__name__} {short(a, 80)}")
            if len(v) > 20:
                print(f"  ... {len(v) - 20} more")
        elif isinstance(v, (list, tuple, set, frozenset)):
            from collections import Counter
            print(f"len {len(v)}; element types {dict(Counter(type(x).__name__ for x in v).most_common(5))}")
            first = list(itertools.islice(v, 50))
            if first and all(isinstance(x, dict) for x in first):
                print(f"keys in the first {len(first)}: {sorted(set().union(*first), key=str)}")
            for x in first[:5]:
                print(f"  {short(x, 200)}")
        elif isinstance(v, (str, bytes)):
            print(f"len {len(v)}"); print(short(v, 1000))
        elif callable(v) and not isinstance(v, type) and kind(v) == "function":
            import inspect
            try:
                print(f"signature: {v.__name__}{inspect.signature(v)}")
            except (TypeError, ValueError):
                pass
            print((inspect.getdoc(v) or "").split("\n\n")[0])
        else:
            import inspect
            print(f"repr: {short(v, 300)}")
            attrs = vars(v) if hasattr(v, "__dict__") else {}
            for k, a in list(attrs.items())[:30]:
                print(f"  .{k} = {type(a).__name__} {short(a, 80)}")
            meths = [m for m in dir(v) if not m.startswith("_") and m not in attrs and callable(getattr(v, m, None))]
            if meths:
                print("methods: " + ", ".join(meths[:40]) + (" ..." if len(meths) > 40 else ""))
    def dump(expr, path):
        v = eval(expr, ip.user_ns)
        ext = os.path.splitext(path)[1].lower()
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        tab = hasattr(v, "to_csv")
        if tab and type(v).__name__ == "Series":
            v = v.to_frame()
        if ext == ".parquet" and tab:
            v.to_parquet(path)
        elif ext == ".csv" and tab:
            v.to_csv(path, index=type(v.index).__name__ != "RangeIndex")
        elif ext == ".jsonl" and tab:
            v.to_json(path, orient="records", lines=True, force_ascii=False)
        elif ext == ".jsonl":
            with open(path, "w", encoding="utf-8") as f:
                for x in v:
                    f.write(json.dumps(x, ensure_ascii=False, default=str) + "\n")
        elif ext == ".json":
            with open(path, "w", encoding="utf-8") as f:
                json.dump(v.to_dict(orient="records") if tab else v, f, ensure_ascii=False, default=str, indent=1)
        elif ext == ".npy":
            import numpy as np; np.save(path, np.asarray(v))
        elif ext in (".pkl", ".pickle"):
            with open(path, "wb") as f:
                pickle.dump(v, f)
        else:
            raise ValueError(f"cannot save {type(v).__name__} as {ext or 'no extension'}: use .parquet .csv .jsonl (tables), .json .jsonl .npy .pkl")
        print(f"saved {expr} ({type(v).__name__}) to {path}, {os.path.getsize(path):,} bytes")
    return types.SimpleNamespace(snap=snap, listing=listing, look=look, dump=dump)
__nbk__ = __nbk_make()
del __nbk_make
'''


def files(nb):
    nb = Path(nb).resolve()
    key = f"{nb.stem}-{hashlib.sha1(str(nb).encode()).hexdigest()[:8]}"
    STATE.mkdir(parents=True, exist_ok=True)
    return STATE / f"{key}.json", STATE / f"{key}.meta", STATE / f"{key}.log"


def alive(pid):
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def tail(path, n=25):
    try:
        return "\n".join(Path(path).read_text(errors="replace").splitlines()[-n:])
    except OSError:
        return ""


def start(nb):
    cf, meta, log = files(nb)
    write_connection_file(str(cf), ip="127.0.0.1", key=os.urandom(16).hex().encode())
    kw = {"creationflags": 0x08 | 0x200} if os.name == "nt" else {"start_new_session": True}  # detached
    env = {k: v for k, v in os.environ.items() if k != "JPY_PARENT_PID"}  # don't die with this process
    p = subprocess.Popen([sys.executable, "-m", "ipykernel_launcher", "-f", str(cf)],
                         cwd=Path(nb).resolve().parent, stdin=subprocess.DEVNULL,
                         stdout=open(log, "w"), stderr=subprocess.STDOUT, env=env, **kw)
    meta.write_text(json.dumps({"pid": p.pid, "notebook": str(Path(nb).resolve()), "python": sys.executable}))


def ready(kc, pid, timeout):
    end = time.time() + timeout
    while time.time() < end and alive(pid):
        kc.kernel_info()
        try:
            if kc.get_shell_msg(timeout=1)["msg_type"] == "kernel_info_reply":
                kc.get_iopub_msg(timeout=0.5)  # iopub delivers too, so no output gets lost
                return True
        except queue.Empty:
            pass
    return False


def connect(nb):
    cf, meta, log = files(nb)
    pid = json.loads(meta.read_text())["pid"] if meta.exists() and cf.exists() else None
    new = not (pid and alive(pid))
    if new:
        start(nb)
        pid = json.loads(meta.read_text())["pid"]
    kc = BlockingKernelClient(connection_file=str(cf))
    kc.load_connection_file()
    kc.start_channels(hb=False)
    if not ready(kc, pid, 90 if new else 15):
        sys.exit(f"nbk: kernel is not responding (pid {pid}). Last lines of {log}:\n{tail(log)}\n"
                 f"Try: nbk.py restart {nb}")
    if new:
        print(f"[nbk] NEW KERNEL ({sys.executable}). Its state is empty: run the notebook's setup "
              f"cells (imports, data loading) before the cell you need.\n")
    return kc, pid


def execute(kc, pid, code, timeout, history=True):
    msg_id = kc.execute(code, store_history=history, allow_stdin=False)
    outs, count, clear_next, t0 = [], None, False, time.time()
    while True:
        try:
            msg = kc.get_iopub_msg(timeout=1)
        except queue.Empty:
            if not alive(pid):
                return outs, count, "died"
            if timeout and time.time() - t0 > timeout:
                return outs, count, "timeout"
            continue
        if msg["parent_header"].get("msg_id") != msg_id:
            continue
        t, c = msg["msg_type"], msg["content"]
        if t == "status" and c["execution_state"] == "idle":
            for o in outs:
                if o.output_type == "stream":
                    o.text = cr(o.text)
            return outs, count, "error" if any(o.output_type == "error" for o in outs) else "ok"
        if t == "execute_input":
            count = c.get("execution_count")
        elif t == "clear_output":
            clear_next = c.get("wait", False)
            if not clear_next:
                outs.clear()
        elif t in ("stream", "display_data", "execute_result", "error"):
            if clear_next:
                outs, clear_next = [], False
            o = nbformat.v4.output_from_msg(msg)
            if t == "stream" and outs and outs[-1].output_type == "stream" and outs[-1].name == o.name:
                outs[-1].text += o.text
            else:
                outs.append(o)


def helper(kc, pid, call, timeout=120):
    """Run a kernel-side helper call; return (its stdout, a one-line error or None)."""
    outs, _, status = execute(kc, pid, HELPER + "\n" + call, timeout, history=False)
    text = "".join(o.text for o in outs if o.output_type == "stream" and o.name == "stdout")
    err = next((f"{o.ename}: {o.evalue}" for o in outs if o.output_type == "error"), None)
    return text, err or (None if status == "ok" else f"helper {status}")


def snapshot(kc, pid):
    text, err = helper(kc, pid, "__nbk__.snap()", timeout=30)
    line = next((l for l in text.split("\n") if l.startswith(MARK)), None)
    try:
        return json.loads(line[len(MARK):]) if line and not err else None
    except ValueError:
        return None


def var_diff(before, after):
    if before is None or after is None:
        return ""
    fmt = lambda k: f"{k} ({' '.join(x for x in after[k][:2] if x)})"
    new = [fmt(k) for k in after if k not in before]
    changed = [fmt(k) for k in after if k in before and after[k] != before[k]]
    gone = [k for k in before if k not in after]
    parts = [f"{label}: {', '.join(xs[:8])}" + (f" +{len(xs) - 8} more" if len(xs) > 8 else "")
             for label, xs in (("new", new), ("changed", changed), ("deleted", gone)) if xs]
    return "[vars] " + " | ".join(parts) if parts else ""


def cr(text):  # keep only the final state of \r-redrawn lines (progress bars)
    return "\n".join(l.rsplit("\r", 1)[-1] for l in text.replace("\r\n", "\n").split("\n"))


def clip(text, n, width=400):
    lines = [l if len(l) <= width else l[:width] + " ..." for l in text.rstrip("\n").split("\n")]
    if len(lines) <= n:
        return "\n".join(lines)
    h = n // 3
    return "\n".join(lines[:h] + [f"... [{len(lines) - n} lines cut, see `show`/the notebook] ..."] + lines[h - n:])


def render(outs, tag, n):
    parts = []
    for i, o in enumerate(outs):
        if o.output_type == "stream":
            parts.append(("[stderr]\n" if o.name == "stderr" else "") + clip(o.text, n))
        elif o.output_type == "error":
            tb = ANSI.sub("", "\n".join(o.get("traceback", []))) or f"{o.ename}: {o.evalue}"
            parts.append(clip(tb, 2 * n))
        else:
            d = o.get("data", {})
            for mime in ("image/png", "image/jpeg"):
                if mime in d:
                    p = STATE / "img" / f"{tag}_{i}.{mime[6:]}"
                    p.parent.mkdir(exist_ok=True)
                    p.write_bytes(base64.b64decode(d[mime]))
                    parts.append(f"[image saved: {p}]")
            if "text/plain" in d:
                parts.append(clip(d["text/plain"], n))
    return "\n".join(parts)


def read(nb):
    return nbformat.read(nb, as_version=4)


def write(path, nb):
    if nb.nbformat_minor < 5 or any("id" not in c for c in nb.cells):  # cell ids keep `run` outputs on the right cell
        nb.nbformat_minor = max(nb.nbformat_minor, 5)
        for c in nb.cells:
            c.setdefault("id", uuid.uuid4().hex[:8])
    nbformat.write(nb, path)


def select(nb, sel):
    idx = []
    for s in sel:
        if s == "all":
            idx += [i for i, c in enumerate(nb.cells) if c.cell_type == "code"]
        elif re.fullmatch(r"\d+", s):
            idx.append(int(s))
        elif re.fullmatch(r"\d+-\d*", s):
            a, b = s.split("-")
            idx += range(int(a), int(b) + 1 if b else len(nb.cells))
        else:
            hit = [i for i, c in enumerate(nb.cells) if c.get("id") == s]
            if not hit:
                sys.exit(f"nbk: no cell with id {s!r} (see `nbk.py show`)")
            idx += hit
    bad = [i for i in idx if i >= len(nb.cells)]
    if bad:
        sys.exit(f"nbk: notebook has {len(nb.cells)} cells (0..{len(nb.cells) - 1}); got {bad}")
    return idx


def one(nb, sel):
    idx = select(nb, [sel])
    if len(idx) != 1:
        sys.exit(f"nbk: {sel!r} must name one cell")
    return idx[0]


def head(i, c, extra=""):
    return f"-- cell {i} [{c.get('id', '-')}] {extra}".rstrip()


def source(a):
    if a.file:
        return Path(a.file).read_text(encoding="utf-8").rstrip("\n")
    if a.code == "-":
        return sys.stdin.read().rstrip("\n")
    if a.code is None:
        sys.exit("nbk: give the code as an argument, '-' to read it from stdin, or --file PATH")
    return a.code


def cmd_new(a):
    p = Path(a.nb)
    if p.exists():
        sys.exit(f"nbk: {p} exists. Add a section to it (`nbk.py add`) instead of starting a new notebook")
    check_edit_lock(a.nb, followup=False)
    nb = nbformat.v4.new_notebook(metadata={
        "kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
        "language_info": {"name": "python"}})
    if a.title:
        nb.cells.append(nbformat.v4.new_markdown_cell(f"# {a.title}"))
    p.parent.mkdir(parents=True, exist_ok=True)
    write(p, nb)
    print(f"[nbk] created {p}" + (f" with a title cell 0 [{nb.cells[0].id}]" if a.title else ""))
    return 0


def cmd_show(a):
    nb = read(a.nb)
    if a.sel:
        for i in select(nb, a.sel):
            c = nb.cells[i]
            print(head(i, c, c.cell_type if c.cell_type != "code" else f"[{c.get('execution_count') or ' '}]"))
            print(c.source)
            if c.get("outputs"):
                print("-- outputs:\n" + render(c.outputs, f"{Path(a.nb).stem}_c{i}", a.max_lines))
        return 0
    errs = []
    for i, c in enumerate(nb.cells):
        first = next((l.strip() for l in c.source.splitlines() if l.strip()), "")[:90]
        if c.cell_type == "code":
            err = any(o.output_type == "error" for o in c.get("outputs", []))
            errs += [i] if err else []
            mark = f"[{c.get('execution_count') or ' '}]" + (" ERR" if err else "")
        else:
            mark = "md" if c.cell_type == "markdown" else c.cell_type
        print(f"{i:>3} {c.get('id', '-'):<10} {mark:<9} {first}")
    print(f"{len(nb.cells)} cells" + (f"; error outputs in cells {errs}" if errs else ""))
    return 0


def cmd_add(a):
    check_edit_lock(a.nb, followup=a.followup)
    nb = read(a.nb)
    src = source(a)
    if a.after is not None:
        pos = one(nb, a.after) + 1
    elif a.before is not None:
        pos = one(nb, a.before)
    else:
        pos = len(nb.cells)
    cell = (nbformat.v4.new_markdown_cell if a.md else nbformat.v4.new_code_cell)(src)
    nb.cells.insert(pos, cell)
    write(a.nb, nb)
    print(f"[nbk] added {'markdown' if a.md else 'code'} cell {pos} [{cell.id}]"
          + (f"; cells after it moved down by one" if pos < len(nb.cells) - 1 else ""))
    return run_cells(a, [pos]) if a.run and not a.md else 0


def cmd_edit(a):
    check_edit_lock(a.nb, followup=a.followup)
    nb = read(a.nb)
    i = one(nb, a.sel)
    c = nb.cells[i]
    c.source = source(a)
    if c.cell_type == "code":
        c.outputs, c.execution_count = [], None
    write(a.nb, nb)
    print(f"[nbk] replaced the source of {c.cell_type} cell {i} [{c.get('id', '-')}]")
    return run_cells(a, [i]) if a.run and c.cell_type == "code" else 0


def cmd_rm(a):
    check_edit_lock(a.nb, followup=a.followup)
    nb = read(a.nb)
    idx = sorted(set(select(nb, a.sel)), reverse=True)
    for i in idx:
        c = nb.cells.pop(i)
        first = next((l.strip() for l in c.source.splitlines() if l.strip()), "")[:70]
        print(f"[nbk] deleted cell {i} [{c.get('id', '-')}] {c.cell_type}: {first}")
    write(a.nb, nb)
    print(f"[nbk] {len(nb.cells)} cells left; indices after {min(idx)} shifted (see `show`)")
    return 0


def cmd_run(a):
    nb = read(a.nb)
    return run_cells(a, select(nb, a.sel))


def run_cells(a, idx):
    nb = read(a.nb)
    todo = [i for i in idx if nb.cells[i].cell_type == "code"]
    if getattr(a, "restart", False):
        cmd_stop(a, quiet=True)
    kc, pid = connect(a.nb)
    done, status, i = {}, "ok", None
    before = snapshot(kc, pid)
    for i in todo:
        c, t0 = nb.cells[i], time.time()
        outs, count, status = execute(kc, pid, c.source, a.timeout)
        done[i] = (c.get("id"), outs, count)
        print(head(i, c, f"{status.upper()} {time.time() - t0:.1f}s"))
        text = render(outs, f"{Path(a.nb).stem}_c{i}", a.max_lines)
        if text:
            print(text)
        if status in ("ok", "error"):
            after = snapshot(kc, pid)
            diff = var_diff(before, after)
            if diff:
                print(diff)
            before = after
        if status != "ok":
            break
    save(a.nb, done)
    left = todo[todo.index(i) + 1:] if status != "ok" else []
    msg = {"error": "cell raised; fix the cause, then re-run it",
           "timeout": f"still running in the kernel after {a.timeout}s; its output is lost here. "
                      "Wait or `interrupt`, and write long jobs' results to disk incrementally",
           "died": f"kernel died (OOM? segfault?). Kernel log tail:\n{tail(files(a.nb)[2])}"}.get(status)
    print(f"[nbk] ran {len(done)}/{len(todo)} cells, outputs saved to {a.nb}"
          + (f"\n[nbk] cell {i}: {msg}" if msg else "") + (f"\n[nbk] not run: {left}" if left else ""))
    return 0 if status == "ok" else 1


def save(path, done):
    if not done:
        return
    nb = read(path)  # re-read: the file may have been edited while cells ran
    ids = {c.get("id"): j for j, c in enumerate(nb.cells) if c.get("id")}
    for i, (cid, outs, count) in done.items():
        j = ids.get(cid, i if not cid and i < len(nb.cells) else None)
        if j is None:
            print(f"[nbk] cell {cid} vanished from the notebook; its outputs were not saved")
            continue
        nb.cells[j].outputs, nb.cells[j].execution_count = outs, count
    nbformat.write(nb, path)


def cmd_exec(a):
    code = source(a)
    kc, pid = connect(a.nb)
    outs, _, status = execute(kc, pid, code, a.timeout, history=False)
    text = render(outs, f"{Path(a.nb).stem}_exec", a.max_lines)
    if text:
        print(text)
    if status != "ok" or not text:
        print(f"[nbk] {status}" + ("" if text else ", no output"))
    return 0 if status == "ok" else 1


def cmd_vars(a):
    kc, pid = connect(a.nb)
    calls = [f"__nbk__.look({e!r})" for e in a.expr] or ["__nbk__.listing()"]
    rc = 0
    for call in calls:
        text, err = helper(kc, pid, call, a.timeout)
        if text.strip():
            print(clip(text, a.max_lines if a.expr else 10 ** 6))
        if err:
            print(f"nbk: {err}")
            rc = 1
    return rc


def cmd_dump(a):
    kc, pid = connect(a.nb)
    text, err = helper(kc, pid, f"__nbk__.dump({a.expr!r}, {str(Path(a.path).resolve())!r})", a.timeout)
    print(text.strip() or f"nbk: cannot save {a.expr}: {err}")
    return 1 if err else 0


def cmd_stop(a, quiet=False):
    cf, meta, log = files(a.nb)
    if meta.exists():
        pid = json.loads(meta.read_text())["pid"]
        if alive(pid) and cf.exists():
            kc = BlockingKernelClient(connection_file=str(cf))
            kc.load_connection_file()
            kc.start_channels(hb=False)
            kc.shutdown()
            for _ in range(20):
                if not alive(pid):
                    break
                time.sleep(0.25)
        if alive(pid):
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)
            else:
                os.kill(pid, signal.SIGKILL)
    for f in (cf, meta):
        f.unlink(missing_ok=True)
    if not quiet:
        print("[nbk] kernel stopped")
    return 0


def cmd_restart(a):
    cmd_stop(a, quiet=True)
    connect(a.nb)
    return 0


def cmd_interrupt(a):
    meta = files(a.nb)[1]
    if not meta.exists():
        sys.exit("nbk: no kernel for this notebook")
    if os.name == "nt":
        sys.exit("nbk: interrupt is not supported on Windows; use `restart` (state is lost)")
    os.kill(json.loads(meta.read_text())["pid"], signal.SIGINT)
    print("[nbk] interrupt sent")
    return 0


LINT = [  # (pattern over a code cell's source, what to tell the agent)
    (re.compile(r"^\s*class \w+", re.M), "class definition: the notebook needs a loop or a small function, not a class"),
    (re.compile(r"\b(Mock|MagicMock|mock\.patch|unittest|pytest|requests_mock|responses\.add)\b"),
     "mock/test code: call the real thing and compare with the expected result"),
    (re.compile(r"@dataclass|\bNamedTuple\b|\bTypedDict\b|\(BaseModel\)"), "config/typed object: use plain values"),
    (re.compile(r"except[^:\n]*:\s*(#[^\n]*)?\n?\s*(pass|continue)\b"), "swallowed exception: collect repr(e) and print the count"),
    (re.compile(r"print\(\s*(e|err|exc|ex)\s*\)"), "print(e) alone loses the message: use repr(e) or the traceback"),
    (re.compile(r"\b(tenacity|backoff|Retry\(|retries\s*=|for \w+ in range\(\d+\):[^\n]*\n(?:[^\n]*\n){0,6}?[^\n]*sleep)"),
     "retry logic: keep it only if facts.md shows the error it retries"),
    (re.compile(r"\bfrom tmp\b|\bimport tmp\b|['\"](?:\.\./)*tmp/"),
     "uses tmp/: the notebook must run on its own (cache results in data/cache/)"),
]
TEST_FILE = re.compile(r"(^|/)(test_[^/]*\.py|[^/]*_test\.py|conftest\.py|[^/]*(mock|fake|stub)[^/]*)$", re.I)


def git_root(nb_path):
    d = Path(nb_path).resolve().parent
    while not d.exists() and d != d.parent:
        d = d.parent
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=d,
                         capture_output=True, text=True).stdout.strip()
    return Path(top).resolve() if top else None


def active_plan(nb_path, include_done=False):
    """Return (plan_path, text, status, stage) for the newest matching plan, or None."""
    top = git_root(nb_path)
    if not top or not (top / "tmp").is_dir():
        return None
    nbp = Path(nb_path).resolve()
    try:
        nbrel = nbp.relative_to(top).as_posix()
    except ValueError:
        nbrel = nbp.name
    plans = sorted((top / "tmp").glob("*/plan.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in plans:
        text = p.read_text(encoding="utf-8-sig", errors="replace")
        st_m = re.search(r"(?m)^Status:\s*(.+)$", text)
        status = st_m.group(1).strip() if st_m else ""
        if not include_done and status.lower().startswith("done"):
            continue
        nb_m = re.search(r"(?m)^Notebook:\s*(.+)$", text)
        nb_line = nb_m.group(1).replace("\\", "/") if nb_m else ""
        if nbrel in nb_line or nbp.name in nb_line:
            sg_m = re.search(r"(?m)^Stage:\s*(.+)$", text)
            stage = sg_m.group(1).strip() if sg_m else ""
            return p, text, status, stage
    return None


def check_task_prereqs(plan_path, plan_text, status, is_final=False):
    tdir = plan_path.parent
    issues = []
    facts = tdir / "facts.md"
    if not facts.exists():
        issues.append(f"missing {facts.name} in {tdir}")
    else:
        ft = facts.read_text(encoding="utf-8-sig", errors="replace")
        cm = re.search(r"(?ms)^## Checked\s*\n(.*?)(?:^## |\Z)", ft)
        if not cm or not re.search(r"(?m)^-\s+\S", cm.group(1)):
            issues.append(f"{facts.name} has no '- ' evidence entries under ## Checked")
    if not (status.lower().startswith("agreed") or (is_final and status.lower().startswith("done"))):
        issues.append(f"plan.md Status is {status!r}: wait for user agreement and set 'agreed'")
    if re.search(r"(?m)^## Decisions\b", plan_text) and not list(tdir.glob("critic*/report.md")):
        issues.append(f"missing critic/report.md in {tdir}: run nb-critic before building")
    return issues


def check_edit_lock(nb_path, followup=False):
    if not git_root(nb_path):
        return
    ap = active_plan(nb_path)
    if not ap:
        if followup:
            return
        sys.exit(f"nbk: no active tmp/<task>/plan.md matching {nb_path}. "
                 "Complete Stage 1 (facts.md) + Stage 2 (plan.md with System & Context, justified Metrics, "
                 "and nb-critic), get user agreement, and set Status: agreed first. "
                 "(For 1-3 cell follow-up edits in a settled notebook, pass --followup.)")
    plan_path, plan_text, status, _ = ap
    issues = check_task_prereqs(plan_path, plan_text, status)
    if issues:
        sys.exit(f"nbk: {plan_path} is not ready for editing — " + "; ".join(issues))


def cmd_lint(a):
    """Deterministic bloat, hygiene and task-gate checks: run after the build and with --final before reporting."""
    nb, found = read(a.nb), []
    seen = {}
    for i, c in enumerate(nb.cells):
        src = c.source.strip()
        if not src:
            continue
        if src in seen:
            found.append((i, f"duplicate of cell {seen[src]}: delete one"))
        seen.setdefault(src, i)
        if c.cell_type != "code":
            continue
        if not c.get("execution_count") and not c.get("outputs"):
            found.append((i, "not executed: run it (nbk run), the user reads outputs"))
        if any(o.output_type == "error" for o in c.get("outputs", [])):
            found.append((i, "error output: fix the cell or delete it"))
        n = sum(1 for l in src.splitlines() if l.strip() and not l.strip().startswith("#"))
        if n > 40:
            found.append((i, f"{n} code lines: one step per cell, about 30 lines"))
        for rx, msg in LINT:
            if rx.search(c.source):
                found.append((i, msg))
    top = git_root(a.nb)
    if top:
        st = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "--ignored"], cwd=top,
                            capture_output=True, text=True, encoding="utf-8").stdout.splitlines()
        nbrel = Path(a.nb).resolve().relative_to(top).as_posix()
        for l in st:
            f = l[3:].strip('"')
            if ("__pycache__" in f or ".ipynb_checkpoints" in f or f in (".gitignore", "README.md")
                    or f.startswith((".git/", ".qwen/", ".claude/"))):  # nb_doctor --fix writes these
                continue
            if TEST_FILE.search(f):
                found.append(("repo", f"test or mock file {f}: if you made it in this task, delete it and call the real thing"))
            elif l[:2] != "!!" and f != nbrel and not f.startswith(("tmp/", "data/cache/")):
                found.append(("repo", f"{'new' if l[:2] == '??' else 'changed'} file {f}: if you made it in this "
                                      "task, probes go to tmp/ and caches to data/cache/, keep it only if the user "
                                      "asked for it; if you did not, it is the user's: leave it"))
    is_final = getattr(a, "final", False)
    ap = active_plan(a.nb, include_done=is_final)
    if ap:
        plan_path, plan_text, status, stage = ap
        tdir = plan_path.parent
        for msg in check_task_prereqs(plan_path, plan_text, status, is_final=is_final):
            found.append(("task", msg))
        if is_final or stage.startswith("5"):
            unchecked = len(re.findall(r"(?m)^-\s*\[ \]", plan_text))
            if unchecked:
                found.append(("task", f"plan.md still has {unchecked} unchecked step(s) '- [ ]'"))
            checks = sorted(tdir.glob("check-*/report.md"), key=lambda p: p.stat().st_mtime)
            if not checks:
                found.append(("task", f"missing check-*/report.md in {tdir}: run nb-checker before reporting"))
            elif not re.search(r"(?m)^VERDICT:\s*MATCH\b", checks[-1].read_text(encoding="utf-8-sig", errors="replace")):
                found.append(("task", f"latest checker report {checks[-1].parent.name}/report.md is not VERDICT: MATCH"))
            reviews = sorted(tdir.glob("review*/report.md"), key=lambda p: p.stat().st_mtime)
            if not reviews:
                found.append(("task", f"missing review/report.md in {tdir}: run nb-reviewer before reporting"))
            elif not re.search(r"(?m)^VERDICT:\s*PASS\b", reviews[-1].read_text(encoding="utf-8-sig", errors="replace")):
                found.append(("task", f"latest reviewer report {reviews[-1].parent.name}/report.md is not VERDICT: PASS (re-run nb-reviewer into review-2/ after fixing)"))
            if top and not (top / "README.md").exists():
                found.append(("task", f"missing {top / 'README.md'}: document the main experiments and verified results in README.md before finishing"))
    for where, msg in found:
        label = f"cell {where}" if isinstance(where, int) else where
        print(f"{label}: {msg}")
    print(f"[nbk] lint: {len(found)} finding(s)" + ("" if found else ", clean"))
    return 1 if found else 0


def cmd_ps(a):
    for m in sorted(STATE.glob("*.meta")):
        d = json.loads(m.read_text())
        print(f"{d['pid']:>7} {'alive' if alive(d['pid']) else 'dead '} {d['notebook']}  ({d['python']})")
    return 0


def main():
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(encoding="utf-8", errors="backslashreplace")  # agents read utf-8; never crash on output
    sys.stdin.reconfigure(encoding="utf-8")  # heredocs are utf-8; the Windows default code page would garble them
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    cmds = {"new": cmd_new, "show": cmd_show, "add": cmd_add, "edit": cmd_edit, "rm": cmd_rm, "run": cmd_run,
            "exec": cmd_exec, "vars": cmd_vars, "dump": cmd_dump, "stop": cmd_stop, "restart": cmd_restart,
            "interrupt": cmd_interrupt, "ps": cmd_ps, "lint": cmd_lint}
    for name, fn in cmds.items():
        s = sub.add_parser(name)
        s.set_defaults(fn=fn)
        if name != "ps":
            s.add_argument("nb")
        if name == "new":
            s.add_argument("--title")
        if name in ("show", "run", "rm"):
            s.add_argument("sel", nargs="*" if name == "show" else "+")
        if name == "edit":
            s.add_argument("sel")
        if name in ("add", "edit", "exec"):
            s.add_argument("code", nargs="?", help="the source; '-' reads it from stdin")
            s.add_argument("--file", help="read the source from this file")
        if name == "add":
            g = s.add_mutually_exclusive_group()
            g.add_argument("--after")
            g.add_argument("--before")
            s.add_argument("--md", action="store_true", help="a markdown cell")
        if name in ("add", "edit"):
            s.add_argument("--run", action="store_true", help="run the cell right after writing it")
        if name in ("add", "edit", "rm"):
            s.add_argument("--followup", action="store_true", help="allow 1-3 cell follow-up edit without an active plan.md")
        if name == "run":
            s.add_argument("--restart", action="store_true", help="fresh kernel first (top-to-bottom check)")
        if name == "vars":
            s.add_argument("expr", nargs="*")
        if name == "dump":
            s.add_argument("expr")
            s.add_argument("path")
        if name == "lint":
            s.add_argument("--final", action="store_true", help="also check finished steps, nb-checker MATCH and nb-reviewer PASS")
        s.add_argument("--timeout", type=float, default=600, help="seconds per cell (run/exec)")
        s.add_argument("--max-lines", type=int, default=60, help="printed lines per output")
    a = p.parse_args()
    if a.cmd != "new" and getattr(a, "nb", None) and not Path(a.nb).exists():
        sys.exit(f"nbk: {a.nb} not found" + (" (create it with `nbk.py new`)" if a.cmd in ("add", "show") else ""))
    sys.exit(a.fn(a))


if __name__ == "__main__":
    main()
