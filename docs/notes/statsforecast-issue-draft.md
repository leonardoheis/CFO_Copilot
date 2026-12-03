# Draft: statsforecast GitHub issue (not posted)

Draft for review. Post at https://github.com/Nixtla/statsforecast/issues/new
only if decided; delete this file either way.

---

**Title:** AutoARIMA raises `RuntimeError: resid length must be >= ncond` instead of skipping the candidate (regression in 2.1.0)

### What happened + What you expected to happen

On some 12-point quarterly series, `AutoARIMA(season_length=4).fit(y)` raises
instead of returning a model:

```
RuntimeError: Internal error: resid length (12) must be >= ncond (13)
```

One candidate in the search cannot be fitted, which is expected; but the
error aborts the whole search instead of skipping that candidate.

#### Step by step

1. **The search picks the differencing.** On the series below, `nsdiffs`
   selects `D = 1` and `ndiffs` then selects `d = 2`. That uses
   `d + D*m = 2 + 4 = 6` of the 12 points:

   | t | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
   |---|---|---|---|---|---|---|---|---|---|---|---|---|
   | `y` | 9.308 | 9.155 | 9.244 | 9.123 | 9.167 | 9.192 | 9.335 | 9.342 | 9.465 | 9.462 | 9.548 | 9.511 |
   | seasonal diff | — | — | — | — | -0.142 | +0.037 | +0.091 | +0.220 | +0.298 | +0.269 | +0.212 | +0.169 |
   | + 1st diff | — | — | — | — | — | +0.179 | +0.054 | +0.129 | +0.078 | -0.028 | -0.057 | -0.044 |
   | + 2nd diff | — | — | — | — | — | — | -0.125 | +0.075 | -0.051 | -0.107 | -0.029 | +0.014 |

2. **The caps allow `p <= 3` and `P <= 1`** at this length
   (`min(max_p, n // 3, m - 1)` and `floor(n / 3 / m)`).

3. **The stepwise search tries ARIMA(3,2,0)(1,1,0)[4].** Its AR part reaches
   `p + P*m = 3 + 4 = 7` quarters back, so its first residual is at
   `ncond = d + D*m + p + P*m = 2 + 4 + 3 + 4 = 13`, past the last point
   (t = 11). It cannot produce a single residual.

4. **The guard added in #1073 (released in 2.1.0) catches this**, in
   `arima_css` in `src/arima.cpp`, and throws `std::logic_error`. pybind11
   has no specific translation for `std::logic_error`, so Python receives
   `RuntimeError`.

5. **`myarima` only skips `ValueError`.** Each candidate is fitted inside
   `try: ... except ValueError:` (`python/statsforecast/arima.py`, lines
   1071 and 1136 in v2.1.1; 1258 on `main`), which returns
   `{"ic": inf}` for a candidate that cannot be fitted. The `RuntimeError`
   passes through it, out of `auto_arima_f` and `AutoARIMA.fit`. Candidates
   already fitted and those not yet tried are lost with it.

Call path: `AutoARIMA.fit` → `auto_arima_f` → `myarima` → `arima` →
`arma_css_op` → `arima_css` → `_lib.arima.arima_css` (C++).

**Expected:** the candidate is skipped and the search returns the best
remaining model, as `myarima` already does for a `ValueError`.

**Before 2.1.0** the same candidate did not raise:
`std::fill_n(resid.begin(), ncond, 0.0)` wrote past the end of `resid`. The
guard is right to stop that; only its exception type is wrong.

#### How R's `forecast` handles it

statsforecast's `myarima` ports `forecast::myarima`
([R/newarima2.R](https://github.com/robjhyndman/forecast/blob/9064461609ad7392043c7d8662d7042b0fc740ca/R/newarima2.R#L1145)).
There every candidate fit is wrapped in `try()` (lines 1184–1233), and any
error marks the candidate unusable (lines 1308–1330):

```r
fit <- try(
  stats::arima(x = x, order = order,
               seasonal = list(order = seasonal, period = m), ...),
  silent = TRUE
)
...
if (!inherits(fit, "try-error")) {
  ...                               # score the candidate
} else {
  # Catch errors due to unused arguments
  if (any(grepl("unused argument", fit, fixed = TRUE))) {
    stop(fit[1])                    # a programming error: re-raised
  }
  return(list(ic = Inf))            # any other error: candidate skipped
}
```

R's `try()` catches every error, so a guard like #1073's would only skip the
candidate there. The port narrowed this to `except ValueError:`, so it relies
on the C++ guard raising the one type pybind11 maps to `ValueError`. (Base R's
`ARIMA_CSS` has no such guard:
[src/library/stats/src/arima.c](https://github.com/wch/r-source/blob/dc24059baf41d2c485a8d3d8eb9da4b118079ad5/src/library/stats/src/arima.c#L774)
zeroes `resid[0..ncond)` without checking `ncond <= n`. We have not run R on
this series.)

#### Proposed fix

Throw `std::invalid_argument` in the guard. pybind11 translates it to
`ValueError`, which `myarima` already handles:

```diff
--- a/src/arima.cpp
+++ b/src/arima.cpp
   if (static_cast<size_t>(ncond) > resid.size()) {
-     throw std::logic_error(
+     throw std::invalid_argument(
        "Internal error: resid length (" + std::to_string(resid.size()) +
        ") must be >= ncond (" + std::to_string(ncond) + ")"
      );
   }
```

An alternative is `except (ValueError, RuntimeError):` in `myarima`, but that
would also hide any other `RuntimeError` from the C++ core.

#### Checked

With the guard's error re-raised as `ValueError` (what the change above
does), the series fits and the search returns a model:

```python
import statsforecast.arima as sf_arima

original = sf_arima.arima_css


def guard_as_value_error(*args):
    try:
        return original(*args)
    except RuntimeError as error:
        raise ValueError(str(error)) from error


sf_arima.arima_css = guard_as_value_error
fitted = AutoARIMA(season_length=4).fit(y)  # y from the example below
fitted.model_["arma"]  # (2, 2, 1, 0, 4, 2, 1): ARIMA(2,2,2)(1,1,0)[4]
fitted.predict(h=4)["mean"].round(4)  # [9.5898 9.5433 9.5855 9.5055]
```

The chosen model's `ncond` is 2 + 4 + 2 + 4 = 12, which the guard accepts.
With `ncond` equal to the series length the CSS step yields no residuals and
the model rests on ML alone: 5 ARMA parameters on 6 differenced points. That
is a separate question about short series; this issue is only about the error
type.

### Versions / Dependencies

- statsforecast 2.1.1 (the guard and `except ValueError:` are unchanged on
  `main` as of 2026-12-03)
- numpy 2.3.2
- Python 3.12.4
- Windows 11

### Reproducible example

```python
import numpy as np
from statsforecast.models import AutoARIMA

y = np.array([
    9.3084,
    9.1549,
    9.2440,
    9.1226,
    9.1668,
    9.1924,
    9.3353,
    9.3425,
    9.4647,
    9.4618,
    9.5476,
    9.5112,
])
AutoARIMA(season_length=4).fit(y)
# RuntimeError: Internal error: resid length (12) must be >= ncond (13)

AutoARIMA(season_length=4, max_d=1).fit(y)  # works: no candidate needs 13
```

#### Scope and workaround

Fitting `AutoARIMA(season_length=4)` on 40,800 quarterly series of 7 to 80
points, it raised on 33, all of exactly 12 points (33 of 8,160 such series).
With the default caps and `m = 4`, 12 is the only length where the largest
allowed candidate needs more points than the series has: below 9 there is no
seasonal difference, and from 24 the caps leave room.

`max_d=1` avoids it, but is not equivalent to the fix: it also rules out
`d = 2` candidates that fit, so its model and forecast differ:

| | `model_["arma"]` | `predict(h=4)["mean"]` |
|---|---|---|
| Fixed search | (2, 2, 1, 0, 4, 2, 1) | 9.5898 9.5433 9.5855 9.5055 |
| `max_d=1` workaround | (1, 3, 1, 1, 4, 1, 1) | 9.6087 9.6125 9.7292 9.7114 |

### Issue Severity

Medium: it blocks a fit on valid input; a workaround exists (`max_d=1`).
