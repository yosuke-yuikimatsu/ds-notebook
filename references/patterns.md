# Cell patterns for real-data runs

Copy and adapt. Each pattern is a cell, not a module.

## Long batch: append as you go, resume after a crash

A kernel restart or a timeout must not cost the calls already made.

```python
import json, time, traceback
from pathlib import Path
cache = Path("../data/cache/decisions_v1.jsonl"); cache.parent.mkdir(parents=True, exist_ok=True)
done = set(pd.read_json(cache, lines=True).id) if cache.exists() and cache.stat().st_size else set()
todo = df[~df.id.isin(done)]
n_err = 0
with cache.open("a", encoding="utf-8") as f:
    for r in todo.itertuples():
        t0 = time.time()
        try:
            resp = client.call(r.text)
            rec = {"id": r.id, "pred": resp.label, "sec": time.time() - t0}
        except Exception as e:
            rec = {"id": r.id, "error": repr(e)}
            n_err += 1
            if n_err == 1:
                traceback.print_exc()
        f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush()
res = pd.read_json(cache, lines=True)
print(len(todo), "new;", len(res), "total;", res.get("error", pd.Series(dtype=str)).notna().sum(), "errors")
```

Progress of a long run from the shell, while the cell runs: `wc -l data/cache/decisions_v1.jsonl`.
If the run will take longer than your shell tool allows, run the cell with nbk in a background shell (`$NBK run nb.ipynb 12 > tmp/run12.log 2>&1 &`) and watch the cache file and the log.

## Concurrency without losing errors

Only when the API allows parallel calls and the sequential ETA is too long.

```python
from concurrent.futures import ThreadPoolExecutor, as_completed
def one(r):
    try:
        return {"id": r.id, "pred": client.call(r.text).label}
    except Exception as e:
        return {"id": r.id, "error": repr(e), "tb": traceback.format_exc()}
with ThreadPoolExecutor(8) as ex:
    out = [f.result() for f in as_completed([ex.submit(one, r) for r in df.itertuples()])]
res = pd.DataFrame(out)
if "tb" in res:
    print(res.tb.dropna().iloc[0])                 # the first failure in full
```

## Timing and ETA from a small batch

```python
t = []
for r in df.sample(10, random_state=0).itertuples():
    t0 = time.time(); client.call(r.text); t.append(time.time() - t0)
print(f"p50 {np.median(t):.2f}s  max {max(t):.2f}s  -> full run ~{np.median(t) * len(df) / 60:.0f} min")
```

## Samples and joins

```python
sample = df.groupby("label", group_keys=False).sample(n=50, random_state=0)   # stratified, if classes are rare
merged = df.merge(res, on="id", how="left", validate="one_to_one")             # fails loudly on duplicate ids
assert len(merged) == len(df)
```

## Look at failures

```python
bad = merged[merged.pred.fillna("<none>") != merged.label]
with pd.option_context("display.max_colwidth", 200):
    display(bad.sample(min(10, len(bad)), random_state=0)[["text", "label", "pred"]])
print(bad.groupby(["label", "pred"], dropna=False).size().sort_values(ascending=False).head(10))
```
