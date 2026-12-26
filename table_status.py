"""Read-only sporting status for the shared tables. No simulations or mutations."""
from collections import defaultdict
from models import Competition,CompetitionType,Season,TeamSeason,Team,Match,MatchRound,Country
from region_config import REGIONS
from match_center import stage
import fifp
from fifp_engine import qualify,qualification_slots,club_ranking,KEYS,LABELS

def marker(kind,label,provisional=False,detail=None):
    return {"kind":kind,"label":label,"provisional":provisional,"detail":detail or label}

def internationals(s,c,g,year):
    """Archived entrants are authoritative, even for dissolved/inactive historic teams."""
    edition=fifp.existing(s,"clubs",g,year+1)
    if edition is not None:
        return {t["id"]:marker(k.lower(),LABELS[k],False,t.get("qualification"))
                for k in KEYS[g] for t in edition["tournaments"][k]["entrants"]
                if t["region"]==c}, "archived"
    try:
        entry=fifp.domestic_region(s,c,g,year+1,provisional=True)
        # Same coefficients and title-holder redistribution as the actual draw.
        previous=fifp.records(s,"clubs",g,before=year+1)
        eligible={code:{"eligible":[]} for code in fifp.REGIONS}
        for tid,code in s.query(Team.id,Country.code).select_from(Team).join(Country,Team.country_id==Country.id).filter(
            Team.gender==g,Team.is_active.is_(True),Team.parent_team_id.is_(None)):
            if code in eligible:eligible[code]["eligible"].append({"id":tid})
        _,slots,holders=qualification_slots(g,year+1,eligible,previous)
        # If all domestic competitions are finished, the projection uses exact redistribution.
        all_entries,errors=fifp.domestic_all(s,g,year+1)
        if not errors:
            _,slots,holders=qualification_slots(g,year+1,all_entries,previous)
        q=qualify(g,slots,{c:entry},holders,club_ranking(previous),regions=[c],allow_short=True)
        return {t["id"]:marker(k.lower(),LABELS[k],True,t.get("qualification"))
                for k,ts in q.items() for t in ts}, "projected"
    except (ValueError,KeyError,AttributeError):
        return {}, "pending"

def nominal(c,g,d,groups):
    """Nominal sporting places, not a promise. Reserve eligibility, cross-group
    comparisons, regional balances and promotion playoffs can change destinations."""
    result=defaultdict(list)
    if c=="ALO" or (c=="JHT" and g=="F"):return result
    if c=="JHT":
        up,pu,down,pd={1:(0,0,2,0),2:(1,1,3,0),3:(1,1,1,1),4:(1,0,2,0),5:(2,0,3,0),6:(1,0,0,0)}[d]
    else:
        sizes=REGIONS[c].sizes[g];ng=sizes[d][0];last=max(sizes)
        up=pu=down=pd=0
        if d>1:
            up=2 if d==2 and (c in ("KNT","HON","KAL","TES") or c=="PAL" and g=="M" or c=="SIN" and g=="M" or c=="GAL") else 1
            if c=="GAL":
                up=2 if g=="F" and d==2 else 1 if g=="F" else {2:2,3:2,4:3,5:1}.get(d,1)
                pu=(6 if d-1 in (4,5) else 4) if g=="M" else 0
            elif c=="PAL":pu=4 if g=="M" or d==2 else 0
            elif c=="TES" and d==2:pu=4
            elif c in ("KNT","HON") and g=="M" and d==2:pu=4
            elif c=="KAL" and g=="M" and d==2:pu=3
            elif c in ("KNT","HON") and g=="M" and d==3:pu=1
            if c=="HON" and d==3 and g=="F":up=1
        if d<last:
            if c in ("KNT","HON"):
                req=([2,3,6,12,18] if c=="HON" else [2,2,5,10,20])[d-1] if g=="M" else ([2,3] if c=="HON" else [2,2])[d-1]
                down=req//ng
                if g=="M":pd=1 if d==1 or (c=="HON" and d==2) else 2 if c=="KNT" and d==2 else 0
            elif c=="GAL":
                direct=(2 if d==1 else 1) if g=="F" else {1:2,2:2,3:3,4:1}.get(d,1)
                down=(sizes[d+1][0]*(direct+(g=="M")))//ng
            elif c=="PAL":down=(3 if d==1 else 4) if g=="M" else 2
            elif c=="KAL":
                down=(2 if d==1 else sizes[d+1][0])//ng
                pd=int(d==1 and g=="M")
            elif c=="SIN":down=(4 if g=="M" else 2) if d==1 else sizes[d+1][0]//ng
            elif c=="TES":down=3 if d==1 else sizes[d+1][0]//ng
        # Kanto D3 and Hoenn D5 / Teselia F D5 have extra ranked relegations.
        # Selected from actual cross-group results; the pair-based routes use group IDs.
        def extra_down(a,b):
            if a and b and all(x.get("played",0) for x in (a,b)):
                x=min((a,b),key=lambda x:(x["points"],x["gd"],x["gf"],-x["id"]))
                result[x["id"]].append(marker("down","Zona de descenso compensatorio",True))
        if c=="KNT" and g=="M" and d==3 and len(groups)==2:
            a,b=list(groups.values());extra_down(a[-3],b[-3])
        if ((c=="HON" and g=="M") or (c=="TES" and g=="F")) and d==5:
            for n in range(1,len(groups)+1,2):
                if n in groups and n+1 in groups:extra_down(groups[n][-2],groups[n+1][-2])
        if c=="HON" and g=="M" and d==2:up=2
    for table in groups.values():
        eligible=[r["id"] for r in table if not (d==2 and r.get("reserve"))]
        for i,r in enumerate(table):
            rank=eligible.index(r["id"]) if r["id"] in eligible else len(table)
            if rank<up:result[r["id"]].append(marker("up","Zona de ascenso",True))
            elif rank<up+pu:result[r["id"]].append(marker("playoff","Zona de playoff de ascenso",True))
            if down and i>=len(table)-down:result[r["id"]].append(marker("down","Zona de descenso",True))
            elif pd and i>=len(table)-down-pd:result[r["id"]].append(marker("playoff_down","Zona de promoción / permanencia",True))
    return result

def annotate(s,c,g,year,d,groups,finished,competition_key=None):
    """groups maps local group number to normalized rows with id, position, totals."""
    international,mode=internationals(s,c,g,year)
    next_rows=s.query(TeamSeason.team_id,Competition.division).select_from(TeamSeason).join(Season,TeamSeason.season_id==Season.id).join(Competition,Season.competition_id==Competition.id).filter(
        Competition.country.has(code=c),Competition.gender==g,Competition.type==CompetitionType.LEAGUE,
        Season.name==str(year+1)).all() if c!="ALO" else []
    dest=dict(next_rows);closed=bool(dest)
    ids={r["id"] for rows in groups.values() for r in rows}
    played=defaultdict(set)
    if c!="ALO" and d is not None:
        matches=s.query(Match).join(Season).join(Competition).filter(Competition.country.has(code=c),
            Competition.gender==g,Season.name==str(year),Match.round==MatchRound.PLAYOFF_ROUND).all()
        current={}
        if matches and c in ("KNT","HON","KAL"):
            current=dict(s.query(TeamSeason.team_id,Competition.division).select_from(TeamSeason)
                .join(Season,TeamSeason.season_id==Season.id).join(Competition,Season.competition_id==Competition.id)
                .filter(Competition.country.has(code=c),Competition.gender==g,Competition.type==CompetitionType.LEAGUE,Season.name==str(year)))
        for m in matches:
            label=stage(m)
            for tid,opp in ((m.home_team_id,m.away_team_id),(m.away_team_id,m.home_team_id)):
                if tid not in ids:continue
                protect=any(x in label.lower() for x in ("permanencia","penúltim","descenso")) or (opp in current and current[opp]>d)
                played[tid].add(("playoff_down" if protect else "playoff",label))
    places=nominal(c,g,d,groups) if not closed and not played and d is not None else {}
    if c=="JHT" and g=="M" and not closed and not played:
        from johto_reform import phase,tables,normalized,plan
        p=phase(s,year)
        if p is not None:
            try:
                all_groups={ss.competition.division:{n:[normalized(st) for st in rows] for n,rows in tables(s,ss).items()}
                    for ss in s.query(Season).join(Competition).filter(Competition.country.has(code=c),
                    Competition.gender==g,Competition.type==CompetitionType.LEAGUE,Season.name==str(year))}
                _,projected=plan(p,all_groups,lambda a,b,*args:a)
                places={tid:[marker(k,label,True) for k,label in ms if label!="Final de ascenso a Primera"] for tid,ms in projected.items()}
            except (ValueError,KeyError,IndexError):places={}
    if c=="JHT" and g=="F" and not closed:
        from johto_women import league_seasons
        divisions=league_seasons(s,year)
        for rows in groups.values():
            if d>1:
                for row in rows[:2]:places.setdefault(row["id"],[]).append(marker("up","Ascenso directo",True))
            if d+1 in divisions:
                for row in rows[-2:]:places.setdefault(row["id"],[]).append(marker("down","Descenso directo",True))
    for rows in groups.values():
        for r in rows:
            tid=r["id"];marks=[]
            if r["position"]==1:
                if finished:
                    title="Campeón insular" if c=="ALO" and (competition_key or "").startswith("league:") else "Campeón" if len(groups)==1 else "Campeón de grupo"
                    marks.append(marker("champion",title))
                elif r["played"]:marks.append(marker("champion","Líder",True))
            if tid in international:marks.append(international[tid])
            if closed:
                target=dest.get(tid)
                if target is not None and target<d:marks.append(marker("up",f"Ascenso a D{target}"))
                elif target is not None and target>d:marks.append(marker("down",f"Descenso a D{target}"))
                elif target is None and r.get("reserve"):
                    marks.append(marker("down","Filial sin plaza",False,"No inscrito en la temporada siguiente"))
            if tid in played:
                labels=sorted(played[tid])
                for kind,label in labels:
                    marks.append(marker(kind,label,False,"Playoff registrado: "+label))
            elif not closed:marks.extend(places.get(tid,[]))
            r["statuses"]=marks
    return {"international":mode,"edition":year+1,"closed":closed,"finished":finished}
