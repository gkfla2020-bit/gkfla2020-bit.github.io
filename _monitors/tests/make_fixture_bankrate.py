"""은행 예대금리 예시 데이터(합성, 실제 값 아님): 2019년부터 월별. 기준금리 인상·인하 주기를 넣었다."""
import json, os
import numpy as np
rng = np.random.default_rng(11)
ms = [f"{y}-{m:02d}" for y in range(2019, 2027) for m in range(1, 13)][:-1]  # 2026-11까지
def base(m):
    path = [("2019-01", 1.75), ("2019-08", 1.5), ("2019-11", 1.25), ("2020-03", 0.75), ("2020-06", 0.5), ("2021-09", 0.75), ("2021-12", 1.0), ("2022-02", 1.25),
            ("2022-05", 1.75), ("2022-08", 2.5), ("2022-11", 3.25), ("2023-02", 3.5), ("2024-11", 3.25), ("2024-12", 3.0), ("2025-03", 2.75), ("2025-06", 2.5)]
    v = path[0][1]
    for s, x in path:
        if m >= s:
            v = x
    return v
B = np.array([base(m) for m in ms])
lag = np.convolve(np.r_[np.full(3, B[0]), B], np.ones(4) / 4, "valid")[: len(ms)]
mk = lambda add, beta, s: np.round(lag * beta + add + np.cumsum(rng.normal(0, s, len(ms))) * .15 + rng.normal(0, .03, len(ms)), 2)
S = {"base": B, "loan": mk(1.7, .95, .02), "corp": mk(1.75, .95, .02), "large": mk(1.55, .95, .02), "sme": mk(1.9, .95, .02), "hh": mk(1.6, .9, .03),
     "mort": mk(1.2, .85, .03), "credit": mk(3.3, .9, .04), "dep": mk(0.35, .9, .015), "td": mk(0.33, .9, .015), "cd_iss": mk(0.45, .95, .02)}
hist = {k: {m: float(v) for m, v in zip(ms, a)} for k, a in S.items()}
hist["base"] = {m: float(v) for m, v in zip(ms, B) if m == ms[0] or base(m) != base(ms[ms.index(m) - 1])}  # 바뀐 달만 남겨도 이어 써야 한다
json.dump({"hist": hist, "codes": {k: "예시" for k in S}}, open(os.path.join(os.path.dirname(__file__), "fixture_bankrate.json"), "w"), separators=(",", ":"))
print(len(ms))
