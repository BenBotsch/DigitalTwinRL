from math import isfinite, isclose

def battery_step(e, request, dt=0.25, lo=1.0, hi=9.0,
                 limit=4.0, eta_c=0.95, eta_d=0.95):
    if not all(map(isfinite, (e, request, dt, lo, hi, limit, eta_c, eta_d))):
        raise ValueError("nonfinite")
    if not (0 <= lo <= e <= hi and dt > 0 and limit >= 0
            and 0 < eta_c <= 1 and 0 < eta_d <= 1):
        raise ValueError("invalid state")
    lower = max(-limit, -(e - lo) * eta_d / dt)
    upper = min(limit, (hi - e) / (eta_c * dt))
    p = min(upper, max(lower, request))
    new_e = e + dt * (eta_c * max(p, 0) - max(-p, 0) / eta_d)
    if not lo - 1e-10 <= new_e <= hi + 1e-10:
        raise ArithmeticError("energy balance")
    return new_e, p

assert isclose(battery_step(5, -5)[0], 5 - 1 / 0.95)
assert battery_step(9, 3) == (9, 0)
assert battery_step(1, -3) == (1, 0)
