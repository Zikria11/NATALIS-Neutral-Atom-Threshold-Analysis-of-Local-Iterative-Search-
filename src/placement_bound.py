"""Toy exact-integer model of first-compatible movement grouping.
Distance entries are square-rooted distances in integer units, not real hardware.
Each option moves one atom, or two atoms for a gate. No reuse in this toy.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Option:
    targets: tuple
    moves: tuple  # each move: (source coordinate, target coordinate, movement cost)
    lookahead: int

def compatible(axis, a, b):
    return all((x < a and y < b) or (x > a and y > b) or (x == a and y == b)
               for x,y in axis.items())

def extend(groups, option):
    groups = [(x.copy(), y.copy(), m) for x,y,m in groups]
    for (a,b),(c,d),cost in option.moves:
        for i,(x,y,m) in enumerate(groups):
            if compatible(x,a,c) and compatible(y,b,d):
                x[a]=c
                y[b]=d
                groups[i]=(x,y,max(m,cost))
                break
        else:
            groups.append(({a:c},{b:d},cost))
    return groups

def bound(groups, lookahead, jobs, consumed):
    s = sum(m for _,_,m in groups)
    m = max((m for _,_,m in groups), default=0)
    d = 0
    h = lookahead
    for job in jobs:
        options = [o for o in job if consumed.isdisjoint(o.targets)]
        if not options:
            return float("inf")
        d = max(d,min(max((v for _,_,v in o.moves),default=0) for o in options))
        h += min(o.lookahead for o in options)
    return s + max(0,d-m) + h
