import tempfile,os,unittest,random
from pathlib import Path
from fastapi.testclient import TestClient
from models import *
from kanto import seed_kanto
from region_config import REGIONS as DOM_REGIONS
from alola import seed_alola
from fifp import *
from datetime import datetime
class TestFifp(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.tmp=tempfile.TemporaryDirectory();os.environ["FOOTBALL_DB_URL"]="sqlite:///"+str(Path(cls.tmp.name)/"all.db")
    import api
    cls.api=api;cls.client=TestClient(api.app)
    from seed_johto import seed_johto
    from seed_femenino import seed_femenino
    seed_johto(2025);seed_femenino(2025)
    with get_session(api.engine) as s:
        for c in DOM_REGIONS:
            print("Seed",c,flush=True);seed_kanto(s,2025,c)
        seed_alola(s,2025)
        # Controlled completed snapshot, real teams and memberships:
        # synthetic points/finals are test fixtures only, not saved in release.
        for comp in s.query(Competition):
            ss=s.query(Season).filter_by(competition_id=comp.id,name="2025").first()
            if not ss:continue
            if comp.type==CompetitionType.LEAGUE:
                present={x.team_id for x in ss.standings}
                for ts in ss.team_seasons:
                    if ts.team_id not in present:s.add(Standing(season=ss,team=ts.team))
                s.flush()
                for i,st in enumerate(sorted(ss.standings,key=lambda x:x.team_id)):
                    st.played=20;st.points=max(0,60-i%60);st.goals_for=st.points;st.goal_diff=st.points-20;st.position=i+1
                ss.is_finished=True
            elif comp.type==CompetitionType.CUP and not (comp.short_name or "").startswith("territorial:"):
                if comp.country.code=="ALO" and comp.short_name not in ("championship","cup","women:cup"):continue
                teams=[ts.team for ts in ss.team_seasons if ts.team.parent_team_id is None]
                if not teams:
                    teams=s.query(Team).filter_by(country_id=comp.country_id,gender=comp.gender).order_by(Team.id).limit(4).all()
                if len(teams)<2:continue
                existing=s.query(Match).filter_by(season_id=ss.id,round=MatchRound.FINAL).first()
                if existing:existing.home_score=2;existing.away_score=0;existing.status=MatchStatus.FINISHED
                else:s.add(Match(season=ss,home_team=teams[0],away_team=teams[1],round=MatchRound.FINAL,status=MatchStatus.FINISHED,home_score=2,away_score=0,scheduled_at=datetime(2025,12,1)))
                ss.is_finished=True
        s.commit();cls.before=s.query(Match).count()
 @classmethod
 def tearDownClass(cls):cls.api.engine.dispose();cls.tmp.cleanup()
 def test_1_clubs(self):
    for g in ("M","F"):
        status=self.client.get("/api/fifp/status",params={"gender":g,"year":2026}).json()
        self.assertTrue(status["ready"],status["regions"])
        body={"kind":"clubs","gender":g,"year":2026,"seed":88}
        r=self.client.post("/api/fifp/simulate",json=body);self.assertEqual(r.status_code,200,r.text[:2000]);data=r.json()
        self.assertEqual(sum(len(t["entrants"]) for t in data["tournaments"].values()),96 if g=="M" else 48)
        self.assertEqual(self.client.post("/api/fifp/simulate",json=body).json(),data)
        with get_session(self.api.engine) as s:
            for t in data["tournaments"].values():
                for x in t["entrants"]:self.assertIsNone(s.get(Team,x["id"]).parent_team_id)
            self.assertEqual(s.query(Match).count(),self.before)
        self.assertEqual(self.client.get("/api/fifp/edition/clubs/2026",params={"gender":g}).json(),data)
        self.assertEqual(self.client.post("/api/fifp/simulate",json={**body,"year":2028}).status_code,400)
 def test_2_national(self):
    for g in ("M","F"):
        for k in ("worldcup","nations"):
            r=self.client.post("/api/fifp/simulate",json={"kind":k,"gender":g,"year":2026})
            self.assertEqual(r.status_code,200,r.text[:2000]);t=next(iter(r.json()["tournaments"].values()))
            self.assertEqual(len(t["entrants"]),9)
            for d in t["entrants"]:
                self.assertEqual(len(d["squad"]),23);self.assertEqual(len({p["id"] for p in d["squad"]}),23)
                with get_session(self.api.engine) as s:
                    for p in d["squad"]:
                        player=s.get(Player,p["id"]);self.assertEqual(player.nationality,d["name"]);self.assertEqual(player.team.gender,g)
            self.assertEqual(len(t["matches"]),12 if k=="worldcup" else 18)
        self.assertEqual(self.client.post("/api/fifp/simulate",json={"kind":"nations","gender":g,"year":2028}).status_code,200)
        self.assertEqual(self.client.get("/api/fifp/honours",params={"gender":g}).status_code,200)
    self.assertIn('FIFP',self.client.get("/fifp").text)
 def test_3_no_changes(self):
    with get_session(self.api.engine) as s:self.assertEqual(s.query(Match).count(),self.before)
if __name__=="__main__":unittest.main()
