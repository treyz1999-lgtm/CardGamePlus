"""Small measurement primitives; no application imports or production hooks."""
import math
from time import perf_counter


def summary(values):
    """Nearest-rank percentiles; retain samples so aggregation is auditable."""
    if not values:
        return {"count": 0, "median_ms": None, "p95_ms": None, "p99_ms": None}
    ordered = sorted(values)
    n = len(ordered)
    median = (ordered[(n - 1) // 2] + ordered[n // 2]) / 2
    return {
        "count": n, "median_ms": median,
        "p95_ms": ordered[math.ceil(.95 * n) - 1],
        "p99_ms": ordered[math.ceil(.99 * n) - 1],
        "min_ms": ordered[0], "max_ms": ordered[-1],
        "samples_ms": values,
    }


def timed(operation):
    start = perf_counter()
    result = operation()
    return result, (perf_counter() - start) * 1000
