import math
import random

random.seed(42)
vals = [math.sin(i * 0.05) + random.gauss(0, 0.3) for i in range(600)]

low = min(vals)
high = max(vals)
bins = 5
step = (high - low) / bins

counts = [0] * bins
for v in vals:
    idx = int((v - low) / step)
    if idx == bins:
        idx -= 1
    counts[idx] += 1

for i, c in enumerate(counts):
    a = low + i * step
    b = a + step
    pct = (c / len(vals)) * 100
    print(f"Bin {i+1} [{a:+.2f}, {b:+.2f}]: {c} ta ({pct:.1f}%)")
