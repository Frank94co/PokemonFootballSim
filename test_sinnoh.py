"""Real integration plus territorial/odd-size regression tests."""
import os,tempfile,unittest,random
from pathlib import Path
from collections import Counter
from fastapi.testclient import TestClient
from sinnoh import *
from season_manager import _round_robin

class SinnohTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.tmp=tempfile.TemporaryDirectory();os.environ["FOOTBALL_DB_URL"]="sqlite:///"+str(Path(cls.tmp.name)/"test.db")
    import api
    cls.api=api;cls.c=TestClient(api.app)
    r=cls.c.post("/api/sinnoh/seed",json={"year":2025});assert r.status_code==200,r.text
 @classmethod
 def tearDownClass(cls):
    cls.api.engine.dispose();cls.tmp.cleanup()
 def test_1_catalog(self):
    with get_session(self.api.engine) as s:
        self.assertEqual(s.query(Team).count(),864);self.assertEqual(s.query(Club).count(),844)
        self.assertEqual(s.query(Player).count(),21600);self.assertEqual(s.query(Match).count(),9944)
        t=s.query(Team).filter_by(name="SD Happiny").one();self.assertEqual(t.parent_team.name,"SD Chansey");self.assertEqual(t.parent_team.parent_team.name,"SD Blissey");self.assertEqual(t.club.id,t.parent_team.parent_team.club.id)
        for g,expected in [("M",771),("F",78)]:
            ss=seasons(s,2025,g,"SIN");self.assertEqual(len(league_members(s,ss["cup"])),expected)
            for d,(ng,cap) in SINNOH.sizes[g].items():
                m=league_members(s,ss[d]);self.assertEqual(Counter(ts.group_number for ts in m),{i:cap for i in range(1,ng+1)})
                self.assertTrue(all(ts.side==group_side(ts.group_number,ng) for ts in m) if d>1 else True)
    self.assertFalse(self.c.get("/api/kanto/status").json()["seeded"]);self.assertFalse(self.c.get("/api/hoenn/status").json()["seeded"])
    self.assertIn("Sinnoh",self.c.get("/sinnoh").text)
 def cycle(self,g,move_side):
    random.seed(2026 if g=="M" else 2027)
    r=self.c.post("/api/sinnoh/simulate",json={"year":2025,"gender":g});self.assertEqual(r.status_code,200,r.text)
    self.assertIn("Simulación completada",self.c.get("/api/sinnoh/status").json()["job"]["log"])
    cup=self.c.get("/api/sinnoh/cup/2025?gender="+g).json();self.assertEqual(sum(map(len,cup["rounds"].values())),(770 if g=="M" else 77))
    if g=="M":self.assertEqual(len(cup["rounds"]["Ronda de 128"]),64)
    r=self.c.post("/api/sinnoh/resolve",json={"year":2025,"gender":g,"puntaneva_side":move_side});self.assertEqual(r.status_code,200,r.text)
    r=self.c.post("/api/sinnoh/supercup",json={"year":2026,"gender":g});self.assertEqual(r.status_code,200,r.text);self.assertEqual(len(r.json()),3)
    with get_session(self.api.engine) as s:
        old=seasons(s,2025,g,"SIN");nxt=seasons(s,2026,g,"SIN")
        roster={ts.team_id:(d,ts) for d in SINNOH.sizes[g] for ts in league_members(s,nxt[d])}
        self.assertEqual(len(roster),786 if g=="M" else 78)
        for d,(ng,cap) in SINNOH.sizes[g].items():
            members=league_members(s,nxt[d]);counts=Counter(ts.group_number for ts in members)
            self.assertTrue(all(ts.side==group_side(ts.group_number,ng) for ts in members) if d>1 else True)
            if d!=max(SINNOH.sizes[g]):self.assertEqual(counts,{i:cap for i in range(1,ng+1)})
            else:
                fixtures=s.query(Match).filter_by(season_id=nxt[d].id).all()
                self.assertEqual(len(fixtures),sum(n*(n-1) for n in counts.values()))
                self.assertFalse(any(m.home_team_id==m.away_team_id for m in fixtures))
            for ts in members:
                if ts.team.city=="Puntaneva":self.assertEqual(ts.side,move_side)
                if ts.team.parent_team_id:self.assertLess(roster[ts.team.parent_team_id][0],d)
        self.assertEqual(len([ts for ts in league_members(s,old[1]) if roster[ts.team_id][0]==2]),4 if g=="M" else 2)
        sc=league_members(s,nxt["supercopa"]);self.assertEqual(len(sc),4)
        champ=standings_groups(s,old[1])[1][0];sides={ts.team_id:ts.side for ts in league_members(s,old[1])}
        self.assertTrue(any(sides.get(ts.team_id) not in (None,sides[champ.team_id]) for ts in sc))
        self.assertEqual(s.query(Match).filter(Match.season_id==nxt["supercopa"].id,Match.round==MatchRound.FINAL).count(),1)
 def test_2_female(self):self.cycle("F","E")
 def test_3_male(self):self.cycle("M","E")
 def test_4_coexist(self):
    for region in ["kanto","hoenn"]:
        r=self.c.post("/api/"+region+"/seed",json={"year":2025});self.assertEqual(r.status_code,200,r.text)
    r=self.c.post("/api/seed",json={"year":2025,"reset":True});self.assertEqual(r.status_code,200,r.text)
    r=self.c.post("/api/seed_femenino",json={"year":2025});self.assertEqual(r.status_code,200,r.text)
    self.assertEqual(self.c.get("/api/status").json()["teams"],300)
    self.assertEqual(self.c.get("/api/kanto/status").json()["teams"],598)
    self.assertEqual(self.c.get("/api/hoenn/status").json()["teams"],558)
    self.assertEqual(self.c.get("/api/sinnoh/status").json()["teams"],864)

if __name__=="__main__":unittest.main()
