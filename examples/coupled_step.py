from math import isfinite

from battery_step import battery_step

def coupled(e, request, net_without_battery, max_import, max_export):
    if not all(map(isfinite, (request, net_without_battery, max_import, max_export))):
        raise ValueError("nonfinite")
    if min(max_import, max_export) < 0:
        raise ValueError("grid limit")
    low = max(battery_step(e, -4)[1], -max_export - net_without_battery)
    high = min(battery_step(e, 4)[1], max_import - net_without_battery)
    if low > high:
        raise ValueError("infeasible")
    e2, p = battery_step(e, min(high, max(low, request)))
    return e2, p, net_without_battery + p

assert coupled(5, -5, 3.2, 8, 0)[1:] == (-3.2, 0.0)
try:
    coupled(1, -3, 10, 5, 0)
except ValueError as exc:
    assert str(exc) == "infeasible"
else:
    raise AssertionError("infeasible state accepted")
