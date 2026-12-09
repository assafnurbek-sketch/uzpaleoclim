import math
import random

random.seed(42)
vals = [math.sin(i * 0.05) + random.gauss(0, 0.3) for i in range(200)]

print("N:", len(vals))
print("Min:", round(min(vals), 3))
print("Max:", round(max(vals), 3))
