"""미국 금리·신용 모니터용 합성 예시 데이터(실제 값 아님)."""
import json, math, os, random
from datetime import date, timedelta

random.seed(11)
end = date(2026, 12, 16)
d = end - timedelta(days=3 * 365)
lvl, slope, curv, ff, cred, be, usd = 4.3, -0.4, 0.2, 5.33, 0.0, 2.3, 120.0
hist = {}
i = 0
while d <= end:
    wd = d.weekday() < 5
    if wd:
        i += 1
        lvl += random.gauss(0, 0.055); slope += random.gauss(0.0012, 0.02); curv += random.gauss(0, 0.01)
        slope = max(-1.2, min(1.4, slope)); curv = max(-0.5, min(0.6, curv))
        if i % 32 == 0 and ff > 3.6:
            ff -= 0.25
        cred = cred * 0.97 + random.gauss(0, 0.05) + (0.6 if i == 400 else 0)
        be += random.gauss(0, 0.012); be = max(1.8, min(2.8, be)); usd *= math.exp(random.gauss(0, 0.004))
        row = {}
        for k, t in [("m1", 1 / 12), ("m3", .25), ("m6", .5), ("y1", 1), ("y2", 2), ("y3", 3), ("y5", 5), ("y7", 7), ("y10", 10), ("y20", 20), ("y30", 30)]:
            x = t / 2.0
            f1 = (1 - math.exp(-x)) / x
            row[k] = round(lvl - slope * f1 + curv * (f1 - math.exp(-x)) + (ff - lvl) * math.exp(-t / .6) * .9, 2)
        row["r10"] = round(row["y10"] - be, 2); row["be10"] = round(be, 2); row["f5y5"] = round(be + random.gauss(0, .03), 2)
        row["ig"] = round(0.85 + 0.35 * cred, 2); row["bbb"] = round(1.05 + 0.45 * cred, 2); row["hy"] = round(3.0 + 1.6 * cred, 2)
        row["sofr"] = round(ff - 0.02 + random.gauss(0, .01), 2)
        if random.random() > 0.03:
            row["usd"] = round(usd, 4)
        if i % 61 == 0:  # 국채 휴장일(다른 계열만 있음)
            row = {k: v for k, v in row.items() if not k.startswith(("m", "y"))}
        hist[d.isoformat()] = row
    hist.setdefault(d.isoformat(), {})["ff"] = round(ff, 2)
    d += timedelta(days=1)
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixture_usrates.json")
json.dump({"hist": hist}, open(p, "w"), separators=(",", ":"))
print(p, len(hist))
