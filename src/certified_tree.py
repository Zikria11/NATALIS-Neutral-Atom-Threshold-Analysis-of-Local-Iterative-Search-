"""Research prototype: independent certificate accounting on finite trees.
Not an MQT implementation. Integer scores/bounds for exact arithmetic.
"""
from dataclasses import dataclass
from math import inf
from fractions import Fraction

@dataclass(frozen=True)
class Node:
    guide: int
    bound: int
    children: tuple["Node", ...] = ()
    cost: int | None = None

def ids_certificate(root, capacity, trials, epsilon=Fraction(1,20)):
    if capacity < 0 or trials < 1 or epsilon < 0:
        raise ValueError("invalid search configuration")
    active = root
    queue = []
    discarded = inf
    incumbent = inf
    cap = capacity + trials
    serial = 0
    visited = 0
    goals = 0
    peak = 0
    def push(n):
        nonlocal serial, discarded, peak
        serial += 1
        queue.append((n.guide, serial, n))
        queue.sort(key=lambda x: x[:2])
        if len(queue) > cap:
            discarded = min(discarded, queue.pop()[2].bound)
        peak = max(peak, len(queue))
    while active is not None:
        visited += 1
        if active.cost is not None:
            if active.children:
                raise ValueError("goal with children")
            incumbent = min(incumbent, active.cost)
            goals += 1
            active = None
            if goals < trials and queue:
                active = queue.pop(0)[2]
                cap -= 1
        elif active.children:
            ordered = sorted(active.children, key=lambda n: n.guide)
            active = ordered[0]
            for n in ordered[1:]:
                push(n)
        else:
            active = queue.pop(0)[2] if queue else None
        lower = min(incumbent, discarded,
                    min((x[2].bound for x in queue), default=inf),
                    active.bound if active is not None else inf)
        if incumbent != inf and lower != inf and lower >= 0 and incumbent <= (1+epsilon)*lower:
            return incumbent, lower, True, visited, peak
        if goals >= trials:
            break
    lower = min(incumbent, discarded,
                min((x[2].bound for x in queue), default=inf),
                active.bound if active is not None else inf)
    return incumbent, lower, False, visited, peak
