import math
import random

random.seed(42)
n = 600
# 11700 yildan 0 yilgacha (BP) vaqt nuqtalari
ages = [11700 * (1 - i / (n - 1)) for i in range(n)]
vals = [math.sin(i * 0.05) + random.gauss(0, 0.3) for i in range(n)]

low = min(vals)
high = max(vals)
bins = 5
step = (high - low) / bins

def make_hist(sub_vals):
    counts = [0] * bins
    for v in sub_vals:
        idx = int((v - low) / step)
        if idx == bins:
            idx -= 1
        counts[idx] += 1
    total = len(sub_vals)
    return [round(c / total, 3) for c in counts] if total else [0.0] * bins

# 2000 yillik oynalar: 11700..9700, 9700..7700, ..., 1700..0
for start_age in range(11700, 0, -2000):
    end_age = max(0, start_age - 2000)
    sub = [v for a, v in zip(ages, vals) if end_age <= a <= start_age]
    vec = make_hist(sub)
    avg = sum(sub) / len(sub)
    print(f"{start_age:5d}-{end_age:4d} BP | N={len(sub):3d} | avg={avg:+.2f} | hist={vec}")
