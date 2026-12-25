"""Position-aware initial XIs and immutable match-day snapshots.

Only broad positions exist in the player model; no invented wings or roles.
The tactical shape is descriptive: it does not modify the goal model.
"""
from collections import Counter

SHAPES = ((4, 4, 2), (4, 3, 3), (4, 5, 1), (3, 5, 2), (3, 4, 3), (5, 3, 2), (5, 4, 1))
POSITIONS = ("GK", "DEF", "MID", "FWD")


def choose(squad):
    """Return player dictionaries, ordered by line; prefer the strongest valid XI."""
    ranked = sorted(squad, key=lambda p: (not p.get("starter", True), -(p.get("overall") or 0), p["id"]))
    groups = {pos: [p for p in ranked if p.get("position") == pos] for pos in POSITIONS}
    options = []
    for shape in SHAPES:
        counts = (1, *shape)
        if all(len(groups[pos]) >= n for pos, n in zip(POSITIONS, counts)):
            xi = [p for pos, n in zip(POSITIONS, counts) for p in groups[pos][:n]]
            rating = sum((p.get("overall") or 0) + (2 if p.get("starter", True) else 0) for p in xi)
            options.append((rating, xi))
    if options:
        first = max(options, key=lambda item: item[0])[1]
    else:
        # Respect actual available players; do not invent footballers or roles.
        first = groups["GK"][:1]
        for p in ranked:
            if p not in first and p.get("position") != "GK" and len(first) < 11:
                first.append(p)
        if not first:
            first = ranked[:1]
    rest = [p for p in ranked if p not in first]
    bench = sorted(rest, key=lambda p: p.get("position") != "GK")[:9]
    return first, bench


def formation(starters):
    counts = Counter(p.get("position") for p in starters)
    if len(starters) != 11 or counts["GK"] != 1 or sum(counts[p] for p in POSITIONS) != 11:
        return None
    shape = tuple(counts[p] for p in POSITIONS[1:])
    return "-".join(map(str, shape)) if all(shape) else None


def player_snapshot(p):
    return {"id": p.id, "name": p.full_name, "position": p.position,
            "number": p.dorsal}


def side_snapshot(team, xi, bench):
    starters = [player_snapshot(p) for p in xi]
    return {"name": team.name, "team_id": team.id, "formation": formation(starters),
            "starters": starters, "bench": [player_snapshot(p) for p in bench]}
