"""Actas históricas de nuevas ediciones: no se reconstruyen actas inexistentes."""
import random
from models import Team
from sqlalchemy.orm import selectinload

def squad_snapshot(team):
    return [{"id":p.id,"name":p.full_name,"position":p.position,"club":team.name,
             "number":p.dorsal,"overall":round(p.overall or 50,2),"shooting":round(p.shooting or 50,2),
             "defending":round(p.defending or 50,2),"starter":bool(p.is_titular)}
            for p in sorted(team.players,key=lambda p:(p.dorsal or 999,p.id)) if p.is_active]

def lineups(squad):
    starters=[]
    for pos,n in (("GK",1),("DEF",4),("MID",4),("FWD",2)):
        candidates=sorted([p for p in squad if p["position"]==pos],key=lambda p:(not p.get("starter",True),-p["overall"],p["id"]))
        starters+=candidates[:n]
    other=sorted([p for p in squad if p not in starters],key=lambda p:(-p["overall"],p["id"]))
    starters+=other[:max(0,11-len(starters))]
    return starters, [p for p in other if p not in starters][:9]

def technical(match,a,b,rng):
    events=[]; sides={}
    for side,t in (("home",a),("away",b)):
        first,bench=lineups(t.get("squad",[]))
        sides[side]={"starters":[p["id"] for p in first],"bench":[p["id"] for p in bench]}
        if not first:continue
        changes=[]
        outfield=[p for p in first if p["position"]!="GK"]
        for minute,pin in zip(sorted(rng.sample(range(55,86),3)),[p for p in bench if p["position"]!="GK"][:3]):
            eligible=[p for p in outfield if p["position"]==pin["position"]]
            if not eligible:continue
            pout=rng.choice(eligible);outfield.remove(pout)
            changes.append((minute,pout,pin))
            events.append({"minute":minute,"type":"substitution","team_id":t["id"],"player":pin["name"],"player_out":pout["name"]})
        def on_pitch(m):
            active=first[:]
            for minute,pout,pin in changes:
                if minute<=m:active.remove(pout);active.append(pin)
            return active
        def add(m,typ):
            players=on_pitch(m)
            weights=[max(1,p.get("shooting",50))*(3 if p["position"]=="FWD" else 1 if p["position"]=="MID" else .18) for p in players]
            p=rng.choices(players,weights=weights if typ=="goal" else None,k=1)[0]
            events.append({"minute":m,"type":typ,"team_id":t["id"],"player":p["name"],"player_dorsal":p.get("number")})
        for _ in range(match[side+"_score"]):add(rng.randint(1,90),"goal")
        for _ in range(rng.randrange(4)):add(rng.randint(1,90),"yellow_card")
    match["technical"]={"lineups":sides,"events":sorted(events,key=lambda e:e["minute"])}

def archive_details(session,value):
    # Work with actual participants only, not all thousands of eligible clubs.
    ids={t["id"] for tr in value["tournaments"].values() for t in tr["entrants"] if isinstance(t["id"],int)}
    clubs={t.id:t for t in session.query(Team).options(selectinload(Team.players)).filter(Team.id.in_(ids))}
    for key,tr in value["tournaments"].items():
        for t in tr["entrants"]:
            club=clubs.get(t["id"])
            if club is not None:
                t.update(city=club.city,stadium=club.stadium,founded=club.founded,squad=squad_snapshot(club))
        byid={t["id"]:t for t in tr["entrants"]}
        for i,m in enumerate(tr["matches"]):
            a,b=byid[m["home"]],byid[m["away"]]
            if a.get("squad") and b.get("squad"):
                technical(m,a,b,random.Random(f'{value["seed"]}:{value["year"]}:{value["gender"]}:{key}:{i}'))
    return value
