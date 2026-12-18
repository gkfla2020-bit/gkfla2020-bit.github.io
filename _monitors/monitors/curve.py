"""곡선 맞춤(Nelson-Siegel), 듀레이션, 주성분 분석, 기간별 변화 — 입력은 {날짜: {계열: 연%}}."""
from __future__ import annotations
from datetime import date, timedelta
import numpy as np


def ns_basis(tau: np.ndarray, lam: float) -> np.ndarray:
    x = tau / lam
    f1 = (1 - np.exp(-x)) / x
    return np.column_stack([np.ones_like(tau), f1, f1 - np.exp(-x)])


def ns_fit(tau, y) -> dict:
    """λ 격자 탐색 + 각 λ에서 최소제곱으로 β를 구한다(Diebold-Li 방식의 단순화)."""
    tau, y = np.asarray(tau, float), np.asarray(y, float)
    def at(lam):
        X = ns_basis(tau, lam)
        b, *_ = np.linalg.lstsq(X, y, rcond=None)
        return {"lam": float(lam), "b": [float(v) for v in b], "sse": float(np.sum((X @ b - y) ** 2))}

    grid = np.exp(np.linspace(np.log(0.25), np.log(15), 120))
    fits = [at(l) for l in grid]
    i = int(np.argmin([f["sse"] for f in fits]))
    best = fits[i]
    # 격자 이웃 구간에서 황금분할로 다듬기(log λ 기준)
    a, c = np.log(grid[max(i - 1, 0)]), np.log(grid[min(i + 1, len(grid) - 1)])
    g = (np.sqrt(5) - 1) / 2
    for _ in range(40):
        x1, x2 = c - g * (c - a), a + g * (c - a)
        if at(np.exp(x1))["sse"] < at(np.exp(x2))["sse"]:
            c = x2
        else:
            a = x1
    ref = at(np.exp((a + c) / 2))
    if ref["sse"] <= best["sse"]:
        best = ref
    best["rmse_bp"] = float(np.sqrt(best["sse"] / len(y)) * 100)
    return best


def ns_curve(fit: dict, tau) -> list[float]:
    return [float(v) for v in ns_basis(np.asarray(tau, float), fit["lam"]) @ np.asarray(fit["b"])]


def ns_forward(fit: dict, tau) -> list[float]:
    tau = np.asarray(tau, float); x = tau / fit["lam"]; b0, b1, b2 = fit["b"]
    return [float(v) for v in b0 + b1 * np.exp(-x) + b2 * x * np.exp(-x)]


def par_duration(y_pct: float, T: float, f: int = 2) -> dict:
    """액면(쿠폰=수익률) 채권의 수정 듀레이션·컨벡시티·DV01(액면 1억원당 원)."""
    y = y_pct / 100
    n = max(1, int(round(T * f)))
    t = np.arange(1, n + 1) / f
    cf = np.full(n, 100 * y / f); cf[-1] += 100
    d = (1 + y / f) ** (-(t * f))
    pv = cf * d; P = pv.sum()
    mac = float((t * pv).sum() / P); mod = mac / (1 + y / f)
    k = t * f
    conv = float((pv * k * (k + 1)).sum() / (P * f * f * (1 + y / f) ** 2))
    return {"mac": mac, "mod": mod, "conv": conv, "dv01_1e8": mod * P / 100 * 1e8 * 1e-4}


def asof(dates: list[str], target: str) -> str | None:
    """target 이전(같은 날 포함) 마지막 관측일."""
    lo = [d for d in dates if d <= target]
    return lo[-1] if lo else None


def changes(hist: dict, keys: list[str], last: str) -> dict:
    dates = sorted(hist)
    i = dates.index(last)
    d0 = date.fromisoformat(last)
    refs = {
        "1d": dates[i - 1] if i >= 1 else None,
        "1w": asof(dates, (d0 - timedelta(days=7)).isoformat()),
        "1m": asof(dates, (d0 - timedelta(days=30)).isoformat()),
        "ytd": asof(dates, f"{d0.year - 1}-12-31"),
        "1y": asof(dates, (d0 - timedelta(days=365)).isoformat()),
    }
    out = {"ref": refs, "bp": {}}
    for k in keys:
        now = hist[last].get(k)
        out["bp"][k] = {h: (round((now - hist[r][k]) * 100, 1) if now is not None and r and hist[r].get(k) is not None else None) for h, r in refs.items()}
    return out


def pca(hist: dict, keys: list[str], window: int = 250) -> dict | None:
    """국고채 만기별 일간 변화(bp)의 주성분: 수준·기울기·곡률."""
    dates = [d for d in sorted(hist) if all(hist[d].get(k) is not None for k in keys)]
    if len(dates) < 40:
        return None
    lv = np.array([[hist[d][k] for k in keys] for d in dates[-(window + 1):]]) * 100
    dx = np.diff(lv, axis=0)
    C = np.cov(dx, rowvar=False)
    w, V = np.linalg.eigh(C)
    o = np.argsort(w)[::-1]; w, V = w[o], V[:, o]
    for j in range(3):  # 부호 맞추기: 1주성분은 모두 +, 2주성분은 장기 쪽 +, 3주성분은 가운데 +
        ref = {0: V[:, j].sum(), 1: V[-1, j] - V[0, j], 2: V[len(keys) // 2, j] - (V[0, j] + V[-1, j]) / 2}[j]
        if ref < 0:
            V[:, j] *= -1
    today = dx[-1]
    return {"keys": keys, "n": int(len(dx)), "from": dates[-len(dx) - 1], "explained": [float(v) for v in (w[:3] / w.sum())],
            "loadings": [[float(v) for v in V[:, j]] for j in range(3)], "today_score": [float(today @ V[:, j]) for j in range(3)],
            "daily_sd_bp": [float(np.sqrt(w[j])) for j in range(3)]}
