"""Read-only presentation of domestic matches and historical promotion ties."""
import re
import json
from models import MatchReceipt, Match, MatchRound, MatchStatus, Season, Competition, CompetitionType, TeamSeason
ROUND_NAMES={"round_of_128":"Ronda de 128","round_of_64":"Ronda de 64","round_of_32":"Ronda de 32","round_of_16":"Octavos de final","quarterfinal":"Cuartos de final","semifinal":"Semifinal","final":"Final","regular":"Partido","playoff_round":"Promoción"}
JOHTO_LABELS={"pen_div3":"Permanencia en Tercera","sub_div3_pro":"Promoción de subcampeones de Tercera","prom_2nd_1st":"Promoción a Primera"}

def stage(m):
    notes=(m.notes or "").split("|")
    pieces=[x for x in notes if x]
    # Domestic generators store either a two-digit round index or YYYYMMDD before the label.
    if len(pieces)>1 and re.fullmatch(r"\d{2}|\d{8}",pieces[0]):pieces=pieces[1:]
    raw=pieces[0] if pieces else ""
    if m.matchday is not None:return f"Jornada {m.matchday}"
    if raw.startswith("playoff_"):
        key=raw.removeprefix("playoff_").removesuffix("_vuelta")
        return JOHTO_LABELS.get(key,key if key.startswith(("Semifinal","Final","Playoff")) else "Promoción")
    if raw=="Supercopa" and len(pieces)>1:return "Supercopa · "+pieces[1]
    if raw and not re.match(r"^(copa_|grupo_|div\d|neutral$)",raw,re.I):
        return re.sub(r" \((ida|vuelta)\)$","",raw)
    return ROUND_NAMES.get(m.round.value if m.round else "regular","Partido")

def league_categories(session,season):
    """Resolve division from membership in the exact cup season, not current club data."""
    comp=season.competition
    rows=(session.query(TeamSeason.team_id,Competition.division,Competition.name)
          .join(Season,TeamSeason.season_id==Season.id)
          .join(Competition,Season.competition_id==Competition.id)
          .filter(Season.name==season.name,Competition.country_id==comp.country_id,
                  Competition.gender==comp.gender,Competition.type==CompetitionType.LEAGUE)
          .order_by(Competition.division,Competition.id).all())
    result={}
    for team_id,div,name in rows:
        # Generic domestic names are shortened, named leagues (Galar, Paldea, Alola)
        # keep their actual title.
        label=re.sub(r"^Liga .+ — (División \d+)$",r"\1",name)
        result.setdefault(team_id,{"division":div,"category":label})
    return result

def category_fields(m,categories):
    result={}
    for side,tid in (("home",m.home_team_id),("away",m.away_team_id)):
        entry=categories.get(tid,{})
        result[side+"_division"]=entry.get("division")
        result[side+"_category"]=entry.get("category")
    return result

def penalty_data(m):
    if "|pen|" not in (m.notes or ""):return None
    p=m.notes.split("|pen|",1)[1].split("|")
    score=re.fullmatch(r"(\d+)-(\d+)",p[0])
    if not score:return None
    return {"home_score":int(score[1]),"away_score":int(score[2]),"home_seq":p[1] if len(p)>1 and re.fullmatch("[GF]+",p[1]) else "","away_seq":p[2] if len(p)>2 and re.fullmatch("[GF]+",p[2]) else ""}

def finished(m):return m.status==MatchStatus.FINISHED and m.home_score is not None and m.away_score is not None

def base(m):
    return {"id":m.id,"home":m.home_team.name,"away":m.away_team.name,"home_id":m.home_team_id,"away_id":m.away_team_id,
      "home_score":m.home_score,"away_score":m.away_score,"status":m.status.value,"date":m.scheduled_at.isoformat() if m.scheduled_at else None,
      "matchday":m.matchday,"stage":stage(m),"round":m.round.value if m.round else None,"competition":m.season.competition.name,"division":m.season.competition.division,
      "season":m.season.name,"notes":m.notes,"is_second_leg":bool(m.is_second_leg),"first_leg_match_id":m.first_leg_match_id,
      "penalties":penalty_data(m)}

def tie_result(legs):
    first=legs[0]; last=legs[-1]
    if not all(finished(m) for m in legs):return None,None,None
    totals={first.home_team_id:0,first.away_team_id:0}
    for m in legs:
        totals[m.home_team_id]+=m.home_score;totals[m.away_team_id]+=m.away_score
    h,a=totals[first.home_team_id],totals[first.away_team_id]
    pen=penalty_data(last)
    winner_id=None; reason=None
    if h!=a:winner_id=first.home_team_id if h>a else first.away_team_id;reason="Global" if len(legs)>1 else "Resultado"
    elif pen and pen["home_score"]!=pen["away_score"]:
        winner_id=last.home_team_id if pen["home_score"]>pen["away_score"] else last.away_team_id;reason="Penaltis"
    elif len(legs)>1 and first.season.competition.country.code=="JHT" and first.round==MatchRound.PLAYOFF_ROUND:
        winner_id=last.home_team_id;reason="Ventaja reglamentaria"
    name=first.home_team.name if winner_id==first.home_team_id else first.away_team.name if winner_id==first.away_team_id else None
    return {"home":h,"away":a,"home_id":first.home_team_id,"away_id":first.away_team_id},name,reason

def detail(m,session):
    d=base(m)
    if m.season.competition.country.code=="JHT":
        from johto_catalog import rivalry
        d["rivalry"]=rivalry(m.home_team,m.away_team)
    d.update(category_fields(m,league_categories(session,m.season)))
    first=m.first_leg if m.first_leg_match_id else m
    second=m if m.first_leg_match_id else session.query(Match).filter_by(first_leg_match_id=m.id).first()
    legs=[first,second] if second else [first]
    agg,w,reason=tie_result(legs)
    if len(legs)==2:
        d.update(aggregate=agg,winner=w,tie_winner=w,tie_reason=reason,leg="Vuelta" if m.first_leg_match_id else "Ida",other_leg_id=first.id if m.first_leg_match_id else second.id)
    elif (m.round!=MatchRound.REGULAR or m.season.competition.type!=CompetitionType.LEAGUE) and "Triangular" not in stage(m):
        d.update(winner=w,tie_winner=w,tie_reason=reason)
    stadium=next((x.removeprefix("Sede:").strip() for x in (m.notes or "").split("|") if x.startswith("Sede:")),None)
    d["venue"]=stadium or ("Sede neutral" if "|neutral|" in (m.notes or "") else getattr(m.home_team,"stadium",None))
    receipt=session.get(MatchReceipt,m.id)
    if receipt:
        d["attendance"]=receipt.attendance;d["capacity"]=receipt.capacity;d["ticket_price"]=receipt.ticket_price
    d["lineups"]=json.loads(m.lineup_payload) if m.lineup_payload and m.status==MatchStatus.FINISHED else None
    players={p["id"]:p for side in (d["lineups"] or []) for p in side["starters"]+side["bench"]}
    def historic(p, pid, key):
        if pid in players:return players[pid].get(key)
        return (p.full_name if key=="name" else p.dorsal) if p else None
    d["events"]=[{"minute":e.minute,"type":e.type.value,"team_id":e.team_id,"is_home":e.team_id==m.home_team_id,
      "player":historic(e.player,e.player_id,"name"),"player_out":historic(e.player_out,e.player_out_id,"name"),
      "player_dorsal":historic(e.player,e.player_id,"number"),"player_out_dorsal":historic(e.player_out,e.player_out_id,"number"),
      "extra_time":bool(e.extra_time)} for e in sorted(m.events,key=lambda e:(e.minute or 0,e.id))]
    return d

def playoff_report(session,region,year,gender):
    ms=session.query(Match).join(Season).join(Competition).filter(Competition.country.has(code=region),
      Season.name==str(year),Competition.gender==gender,Match.round==MatchRound.PLAYOFF_ROUND).order_by(Competition.division,Match.scheduled_at,Match.id).all()
    children={m.first_leg_match_id:m for m in ms if m.first_leg_match_id}
    result=[]; ids={m.id for m in ms}
    for m in ms:
        if m.first_leg_match_id in ids:continue
        legs=[m,children[m.id]] if m.id in children else [m]
        aggregate,w,reason=tie_result(legs)
        triangular="Triangular" in stage(m)
        result.append({"stage":stage(m),"division":m.season.competition.division,"matches":[base(x) for x in legs],
          "aggregate":aggregate if len(legs)>1 else None,"winner":None if triangular else w,"reason":None if triangular else reason})
    return result
