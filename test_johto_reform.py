import unittest
from collections import Counter
from datetime import datetime
from unittest.mock import patch
from models import *
from johto_reform import *
from season_manager import SeasonManager
from simulator import StandingsEngine,LeagueRunner
from promotion_johto import JohtoPromotionEngine,PlayoffSummary
from fifp_engine import qualification_slots,qualify,club_ranking,KEYS
from test_fifp_engine import TestEngine
class ReformTest(unittest.TestCase):
    def test_all_closures(self):
        engine=get_engine("sqlite://");init_db(engine)
        with get_session(engine) as s:
            country=Country(code="JHT",name="Johto");s.add(country)
            for d in range(1,7):
                c=Competition(country=country,gender="M",type=CompetitionType.LEAGUE,name=str(d),division=d)
                ss=Season(competition=c,name="2025",start_date=datetime(2025,1,18),end_date=datetime(2025,12,14))
                s.add(ss)
                for g,n in enumerate(capacity(0,d),1):
                    for i in range(n):
                        s.add(TeamSeason(season=ss,group_number=g,team=Team(country=country,name=f"{d}-{g}-{i}")))
            s.commit();ensure(s)
            def mock_playoff(session,sim,a,b,ss,date,label,advantage="a"):
                return PlayoffSummary(label,a.name,b.name,1,0,a.name,[]),a
            for p in range(6):
                year=2025+p
                SeasonManager(s).generate_season_fixtures(year)
                seasons=s.query(Season).filter_by(name=str(year)).all()
                members=[]
                for ss in seasons:
                    d=ss.competition.division
                    members.extend(t.team_id for t in ss.team_seasons)
                    self.assertEqual([len(x) for x in group_members(s,ss).values()],capacity(p,d))
                    for m in ss.matches:
                        m.status=MatchStatus.FINISHED;m.home_score=1;m.away_score=0
                    s.flush();StandingsEngine().recalculate(s,ss.id)
                    if split_info(s,ss):
                        self.assertTrue(ensure_split(s,ss))
                        self.assertFalse(ensure_split(s,ss))
                        byid={t.team_id:t.side for t in ss.team_seasons}
                        matches=[m for m in ss.matches if m.matchday>33]
                        self.assertEqual(len(matches),30*len(capacity(p,d)))
                        self.assertTrue(all(byid[m.home_team_id]==byid[m.away_team_id] for m in matches))
                        for m in matches:m.status=MatchStatus.FINISHED;m.home_score=0;m.away_score=1
                        s.flush();StandingsEngine().recalculate(s,ss.id)
                        enforce_positions(s,ss)
                        self.assertTrue(all(st.played==38 for st in ss.standings))
                        self.assertTrue(all([byid[t.team_id] for t in rows]==["A"]*6+["B"]*6 for rows in tables(s,ss).values()))
                        homes=Counter(m.home_team_id for m in ss.matches)
                        self.assertTrue(all(17<=v<=21 for v in homes.values()))
                    ss.is_finished=True
                self.assertEqual(len(set(members)),292);self.assertEqual(len(members),292);s.commit()
                with patch("promotion_johto._playoff",side_effect=mock_playoff):
                    report=JohtoPromotionEngine(s).resolve(str(year),str(year+1))
                    self.assertEqual(tuple(len(report.next_rosters[d]) for d in range(1,7)),COUNTS[min(p+1,5)])
                    with self.assertRaises(ValueError):JohtoPromotionEngine(s).resolve(str(year),str(year+1))
            self.assertEqual(s.query(Team).count(),292)
        engine.dispose()
    def test_migration_start(self):
        engine=get_engine("sqlite://");init_db(engine)
        with get_session(engine) as s:
            c=Country(code="JHT",name="Johto")
            co=Competition(country=c,name="Primera",division=1,gender="M",type=CompetitionType.LEAGUE)
            ss=Season(competition=co,name="2027");a=Team(country=c,name="A");b=Team(country=c,name="B")
            s.add_all([ss,a,b]);s.flush()
            s.add(Match(season=ss,home_team=a,away_team=b,status=MatchStatus.FINISHED,matchday=1,
                        scheduled_at=datetime(2027,1,18),home_score=2,away_score=1));s.commit()
            self.assertEqual(ensure(s).start_year,2028)
            self.assertIsNone(phase(s,2027));self.assertEqual(phase(s,2028),0)
            with self.assertRaises(ValueError):reschedule(s,2027)
            self.assertEqual(reschedule(s,2029)["start_year"],2029)
            self.assertEqual(s.query(Match).one().home_score,2)
        engine.dispose()
    def test_cap(self):
        data=TestEngine().domestic("M",2026)
        data["JHT"]["ranked"]=data["JHT"]["ranked"][:10]
        data["JHT"]["league_cap"]=6
        _,slots,holders=qualification_slots("M",2026,data,[])
        q=qualify("M",slots,data,holders,club_ranking([]))
        self.assertEqual([len(q[k]) for k in KEYS["M"]],[32]*3)
        j=[t for v in q.values() for t in v if t["region"]=="JHT"]
        self.assertEqual(sum(t["qualification"]=="Clasificación liguera" for t in j),6)
        self.assertEqual(len(j),7)
