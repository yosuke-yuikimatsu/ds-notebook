# Interpreting results: snippets and pitfalls

Read this when you write a takeaway cell, compare two systems, or inherit numbers from someone else's cells.

## Contents
1. Checklist for a takeaway cell
2. Uncertainty: CIs and paired tests
3. Classification, judges and decision APIs
4. Latency and cost
5. Pitfalls that flip conclusions
6. Wording

## 1. Checklist for a takeaway cell

- What: metric, n, data period and slice, filters, label source.
- Baseline: majority class, previous version, random, human-human agreement.
- Uncertainty: 95% CI; paired test for A vs B on the same items.
- Trust: failure/None/timeout rate and how failures entered the metric; class balance; duplicates; leakage; sample vs prod.
- Failure analysis: 5-10 examples grouped into patterns with counts; per-class numbers; the costly error by segment, the existing categorical columns first (topic, channel), then derived ones (length). Compare each segment's rate with the overall rate, not its share of the errors:
  ```python
  for col in ["topic", "channel"]:                       # every categorical column the data has
      seg = df.groupby(col).err.agg(["sum", "size", "mean"]).sort_values("mean", ascending=False)
      print(seg.assign(overall=df.err.mean()).round(3))  # a pattern = a rate far from the overall one, with enough rows
  ```
- Decision: what it means, what is unknown, next step (and how much more data would settle it).

## 2. Uncertainty

Rule of thumb: the 95% CI half-width of a proportion is at most about 1/sqrt(n): n=100 gives +-10 pp, n=400 +-5 pp, n=2500 +-2 pp. Telling two systems apart needs more data than measuring one.

```python
from statsmodels.stats.proportion import proportion_confint
lo, hi = proportion_confint(k, n, method="wilson")          # a proportion (accuracy, error rate)
```

Without statsmodels:

```python
def wilson(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h
```

Bootstrap CI for any metric (F1, kappa, a mean):

```python
def boot_ci(y, p, metric, n=2000, seed=0):
    y, p = np.asarray(y), np.asarray(p)
    idx = np.random.default_rng(seed).integers(0, len(y), (n, len(y)))
    return np.percentile([metric(y[i], p[i]) for i in idx], [2.5, 97.5])
# boot_ci(y, pred, lambda a, b: f1_score(a, b, average="macro"))
```

A vs B on the same items. Use a paired test; two separate CIs that overlap do not prove "no difference", and non-overlap is not the right test either.

```python
from statsmodels.stats.contingency_tables import mcnemar
ok_a, ok_b = (pred_a == y), (pred_b == y)
t = pd.crosstab(ok_a, ok_b); print(t)            # off-diagonal = items where they disagree
print(mcnemar(t, exact=True).pvalue)
# without statsmodels: scipy.stats.binomtest(min(b, c), b + c).pvalue, b and c = off-diagonal counts
```

Paired bootstrap for a difference in any metric: resample item indices once per round and compute `metric(A) - metric(B)` on the same indices; report the 2.5/97.5 percentiles of the difference.

## 3. Classification, judges and decision APIs

```python
from sklearn.metrics import classification_report, cohen_kappa_score
pred = pred.fillna("<none>")                     # a failure is a wrong answer, not a missing row
print(f"coverage {(pred != '<none>').mean():.1%}")
print(pd.crosstab(y, pred, margins=True))         # rows = truth
print(classification_report(y, pred, digits=3, zero_division=0))
print("kappa", cohen_kappa_score(y, pred))        # agreement beyond chance (judges vs humans)
print("majority baseline", y.value_counts(normalize=True).iloc[0])
```

- Imbalanced classes: accuracy hides the minority class; report macro-F1 or balanced accuracy and the per-class recall of the class that is expensive to miss.
- Judges and decision APIs: the parse-failure / None rate; the label distribution of the system vs humans (a judge that says "ok" to everything scores well on mostly-ok data); position and verbosity bias where it applies; agreement per class.
- Scores or confidences: check calibration. Bin by confidence and compare the mean confidence with the accuracy in each bin (`pd.qcut(conf, 5)`). Report how a threshold was chosen; a threshold tuned on the evaluation set inflates the result.

## 4. Latency and cost

- Exclude warm-up calls (model load, connection setup), then report p50/p95/p99 with `np.percentile(t, [50, 95, 99])`, n, the input sizes, and the hardware.
- Throughput under concurrency is a separate number from single-request latency.
- ETA for a batch: seconds per call from 10-20 calls times n, divided by the concurrency.

## 5. Pitfalls that flip conclusions

- Failures dropped from the denominator: accuracy over "answered" items looks better than accuracy over all items. Report both with coverage.
- Simpson's paradox: B wins overall and loses in every slice (or the reverse) when the slice mix differs. Check the main slices.
- Selection bias: which items got human labels, and are they like prod traffic?
- Leakage and duplicates: the same text in the prompt examples or training data and in the eval set; near-duplicate requests counted many times.
- Many slices: with 20 slices, one will "differ significantly" by chance. Treat slice findings as hypotheses.
- Label noise: when humans agree with each other only 85% of the time, a system at 84% may be near the ceiling.

## 6. Wording

- Good: "On 412 prod requests (Nov 1-15), v2 accuracy is 0.81 [0.77; 0.85] vs 0.79 [0.75; 0.83] for v1; the paired difference is not significant (McNemar p=0.31). v2 misses 9 more 'escalate' cases."
- Bad: "v2 is better", "the model performs well", "accuracy improved by 2%" (with no n, CI or baseline).
- Say what would change the conclusion: "about 1500 paired items are needed to detect a 2 pp difference".
