"""Identidad de los clubes de Johto y migración aditiva del catálogo 1.9.7."""
import json
from pathlib import Path
from datetime import datetime
from collections import Counter
from models import Country,Club,Team,TeamSeason,Season,Competition,CompetitionType,Match,MatchStatus,Player

DATA=json.loads(Path(__file__).with_name("catalogo_historico_johto.json").read_text(encoding="utf8"))
ROWS=DATA["clubs"]
BY_KEY={r["key"]:r for r in ROWS}
PROJECTS={"recovery":(1.2,80),"ambitious":(2.0,82),"magnates":(2.5,84)}

def apply_catalog(s,fresh=False):
    """Attach stable keys to the existing seeded teams, never match a duplicate by name alone."""
    country=s.query(Country).filter_by(code="JHT").first()
    if not country:return False
    teams=s.query(Team).filter_by(country_id=country.id,gender="M").order_by(Team.id).all()
    keyed={t.catalog_key:t for t in teams if t.catalog_key in BY_KEY}
    if len(keyed)==292:return True
    # The original seed inserts the clubs in precisely this order, even when another region
    # was initialized first. A partial/custom federation is not silently overwritten.
    originals=[t for t in teams if not t.catalog_key or t.catalog_key in BY_KEY]
    if len(originals)!=292 or any(t.name not in (r["original_name"],r["name"]) or
        (t.catalog_key and t.catalog_key!=r["key"]) for t,r in zip(originals,ROWS)):
        if teams:print("Johto: catálogo no aplicado; el listado existente no coincide con la semilla original.")
        return False
    keyed={r["key"]:t for t,r in zip(originals,ROWS)}
    for r in ROWS:
        t=keyed[r["key"]];t.catalog_key=r["key"];t.name=r["rename"] or r["name"]
        if t.short_name==r["original_name"]:t.short_name=t.name[:50]
        t.city=r["city"]
        if fresh and r.get("historical_role"):
            a,b=(91,88) if t.name=="CA Trigal" else (87,85)
            t.attack=max(t.attack,a);t.defense=max(t.defense,b)
        if r["founded"]:t.founded=int(r["founded"])
        if r["stadium"]:t.stadium=r["stadium"]
        if not r.get("parent"):
            c=t.club or s.query(Club).filter_by(catalog_key=r["key"]).first()
            if not c:c=Club(country_id=country.id,catalog_key=r["key"],name=t.name,city=t.city);s.add(c)
            t.club=c
    s.flush()
    for r in ROWS:
        if r.get("parent"):
            t=keyed[r["key"]];parent=keyed[r["parent"]]
            t.parent_team=parent;t.club=parent.club
    s.flush()
    return True

def profile(s,t):
    r=BY_KEY.get(t.catalog_key)
    if not r and not (t.catalog_key or "").startswith("JHT-NEW-"):return None
    r=dict(r or {"city":t.city,"inspiration":"Lugia" if t.name=="Lugia FC" else None,"notes":"Nueva institución admitida para cubrir una vacante real en Sexta."})
    rival_keys=[]
    for x in DATA["rivalries"]:
        if t.catalog_key in (x["a"],x["b"]):rival_keys.append((x["b"] if x["a"]==t.catalog_key else x["a"],x["label"]))
    rivals=[]
    for key,label in rival_keys:
        other=s.query(Team).filter_by(catalog_key=key).first()
        if other:rivals.append({"id":other.id,"name":other.name,"label":label})
    r["rivalries"]=rivals
    r["parent_team"]={"id":t.parent_team.id,"name":t.parent_team.name} if t.parent_team else None
    r["reserves"]=[{"id":x.id,"name":x.name,"active":x.is_active} for x in s.query(Team).filter_by(parent_team_id=t.id)]
    r["academy"]=t.city=="Malva"
    return r

def rivalry(a,b):
    keys={a.catalog_key,b.catalog_key}
    return next((r["label"] for r in DATA["rivalries"] if keys=={r["a"],r["b"]}),None)

def cup_candidates(s,year,excluded=()):
    rows=s.query(TeamSeason,Competition.division).select_from(TeamSeason).join(Season,TeamSeason.season_id==Season.id).join(Competition,Season.competition_id==Competition.id).filter(
        Competition.country.has(code="JHT"),Competition.gender=="M",Competition.type==CompetitionType.LEAGUE,
        Season.name==str(year)).order_by(Competition.division,TeamSeason.id).all()
    return [(ts.team,d) for ts,d in rows if ts.team.is_active and not ts.team.parent_team_id and ts.team_id not in excluded]

def repair_unplayed_cup(s,year):
    """Preserve any started cup; replace only reserve entrants in an untouched draw."""
    cup=s.query(Season).join(Competition).filter(Competition.country.has(code="JHT"),Competition.gender=="M",
        Competition.type==CompetitionType.CUP,Season.name==str(year)).first()
    if not cup:return
    ms=list(cup.matches)
    if not ms or any(m.status!=MatchStatus.SCHEDULED for m in ms):return
    entrants={t.team_id for t in cup.team_seasons}|{tid for m in ms for tid in (m.home_team_id,m.away_team_id)}
    candidates=cup_candidates(s,year,entrants)
    for ts in list(cup.team_seasons):
        if not ts.team.parent_team_id:continue
        div=s.query(Competition.division).join(Season).join(TeamSeason).filter(TeamSeason.team_id==ts.team_id,Season.name==str(year),
            Competition.type==CompetitionType.LEAGUE,Competition.gender=="M",Competition.country.has(code="JHT")).scalar()
        chosen=next(((t,d) for t,d in candidates if d==div),None) or (candidates[0] if candidates else None)
        if not chosen:raise ValueError("Copa Johto: no hay sustituto elegible")
        candidates.remove(chosen);t=chosen[0]
        for m in ms:
            if m.home_team_id==ts.team_id:m.home_team=t
            if m.away_team_id==ts.team_id:m.away_team=t
        s.add(TeamSeason(season=cup,team=t));s.delete(ts)
    s.flush()

def promotion_allowed(r,d,dest):
    parent=getattr(r.get("team"),"parent_team_id",None)
    return not parent or parent not in dest or dest[parent]<d

def settle_reserves(s,dest,origin,affinity,marks,next_year):
    """Resolve compulsory demotions with best eligible compensating promotions.
    Nominal division totals stay constant; only a reserve forced below D6 disappears.
    """
    from johto_reform import quality
    from seed_johto import make_team,make_players
    def rank(tid):
        old,r=origin[tid]
        return quality(r)
    # Process each boundary from top to bottom. Promoting an independent/parent never
    # creates a conflict for its own reserve. A replacement can itself be displaced later.
    for d in range(1,7):
        while True:
            bad=next((tid for tid,v in dest.items() if v==d and
                not promotion_allowed(origin[tid][1],d,dest)),None)
            if bad is None:break
            t=origin[bad][1]["team"]
            marks[bad]=[("down","Descenso administrativo de filial")]
            if d==6:
                dest.pop(bad);t.is_active=False
                # Retain the team and players for historical match/event references.
                country=t.country
                existing=s.query(Team).filter(Team.country_id==country.id,Team.catalog_key.like("JHT-NEW-%")).count()
                seq=existing+1
                name="Lugia FC" if not s.query(Team).filter_by(country_id=country.id,name="Lugia FC").first() else f"CD Nueva {t.city or 'Johto'} {next_year}-{seq}"
                new=make_team(name,6,country);new.catalog_key=f"JHT-NEW-{next_year}-{seq:03d}"
                new.city="Escarlata" if name=="Lugia FC" else t.city
                new.club=Club(country_id=country.id,catalog_key=new.catalog_key,name=name,city=new.city,founded=int(next_year))
                new.founded=int(next_year);s.add(new);s.flush()
                for p in make_players(new,6):s.add(p)
                dest[new.id]=6;origin[new.id]=(6,{"id":new.id,"team":new,"played":0,"points":0,"gd":0,"gf":0,"position":0})
                affinity[new.id]=affinity[bad]
            else:
                candidates=[tid for tid,v in dest.items() if v==d+1 and promotion_allowed(origin[tid][1],d,dest)]
                if not candidates:raise ValueError("No hay sustituto elegible para descenso obligatorio de filial")
                best=min(candidates,key=lambda tid:(origin[tid][0]!=d+1,rank(tid)))
                dest[bad]=d+1;dest[best]=d
                marks[best]=[("up","Ascenso compensatorio por filial")]
    return dest

def develop(s,t,next_year,d):
    """One development pass at enrollment, not per simulation or on migration."""
    r=BY_KEY.get(t.catalog_key,{})
    if r.get("project") in PROJECTS:
        delta,cap=PROJECTS[r["project"]]
        for attr in ("attack","defense"):
            v=getattr(t,attr);setattr(t,attr,min(cap,v+delta) if v<cap else v)
        for player in t.players:
            if player.is_active and player.overall<cap:player.overall=min(cap,player.overall+delta/2)
    if t.city=="Malva":
        from models import PlayerLoan
        from sqlalchemy import or_
        if s.query(PlayerLoan.id).filter(PlayerLoan.status=="active",or_(PlayerLoan.lender_id==t.id,PlayerLoan.borrower_id==t.id)).first():return
        from seed_johto import make_players
        reserves=[p for p in t.players if p.is_active and not p.is_titular]
        if not reserves:return
        old=min(reserves,key=lambda p:(p.overall,p.id));old.is_active=False
        # Keep a balanced roster, historical player records, and introduce a young local prospect.
        candidate=next(p for p in make_players(Team(),d,region=t.country.code) if p.position==old.position)
        from player_names import generate_name
        candidate.first_name,candidate.last_name=generate_name(t.country.code,"M",used={(p.first_name,p.last_name) for p in t.players})
        candidate.team=t
        candidate.is_titular=False;candidate.dorsal=old.dorsal
        candidate.birth_date=datetime(int(next_year)-18,1,1)
        candidate.overall=min(90,max(candidate.overall,old.overall+2))
        s.add(candidate)
