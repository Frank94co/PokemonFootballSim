import unittest,tempfile,os,random
from pathlib import Path
from collections import Counter
from fastapi.testclient import TestClient
from kalos import *
class KalosTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.tmp=tempfile.TemporaryDirectory();os.environ["FOOTBALL_DB_URL"]="sqlite:///"+str(Path(cls.tmp.name)/"kal.db")
    import api;cls.api=api;cls.client=TestClient(api.app)
    r=cls.client.post("/api/kalos/seed",json={"year":2025});assert r.status_code==200,r.text
 @classmethod
 def tearDownClass(cls):cls.api.engine.dispose();cls.tmp.cleanup()
 def test_1_seed(self):
    with get_session(self.api.engine) as s:
        self.assertEqual(s.query(Team).count(),708)
        self.assertEqual(s.query(Club).filter_by(is_active=True).count(),669)
        self.assertEqual(s.query(Player).count(),17700)
        for g,count in [("M",578),("F",108)]:
            ss=seasons(s,2025,g,"KAL");self.assertEqual(len(league_members(s,ss["cup"])),count)
            self.assertTrue(all(ts.team.parent_team_id is None for ts in league_members(s,ss["cup"])))
            for d,(ng,cap) in KALOS.sizes[g].items():self.assertEqual(Counter(ts.group_number for ts in league_members(s,ss[d])),{i:cap for i in range(1,ng+1)})
            for i,key in enumerate(KEYS):
                for ts in league_members(s,ss[key]):
                    self.assertEqual(macro(ts.team),i);self.assertIsNone(ts.team.parent_team_id)
                    self.assertGreaterEqual(ts.group_number,4 if g=="M" else 3)
        t=s.query(Team).filter_by(name="SC Porygon d'Illumis").one()
        self.assertEqual(t.attack,47)
        self.assertEqual(self.client.get(f"/api/kalos/team/{t.id}").json()["owner"],"Naria")
        self.assertEqual(s.query(Club).filter_by(name="US Nouveau Cromlac'h").one().predecessor.name,"Racing Club de Cromlac'h")
    self.assertEqual(self.client.get("/kalos").status_code,200)
    self.assertIn("Copas territoriales",self.client.get("/kalos").text)
    self.assertEqual(self.client.get("/api/kalos/status").json()["reserves"],22)
    self.assertFalse(self.client.get("/api/sinnoh/status").json()["seeded"])
 def cycle(self,g):
    random.seed(2026 if g=="M" else 2027)
    r=self.client.post("/api/kalos/simulate",json={"year":2025,"gender":g});self.assertEqual(r.status_code,200,r.text)
    log=self.client.get("/api/kalos/status").json()["job"]["log"];self.assertIn("Simulación completada",log,log)
    cup=self.client.get("/api/kalos/cup/2025?gender="+g).json();self.assertEqual(sum(map(len,cup["rounds"].values())),cup["participants"]-1)
    self.assertEqual(len(cup["rounds"]["Ronda de "+("128" if g=="M" else "32")]),64 if g=="M" else 16)
    for c in self.client.get("/api/kalos/territorial/2025?gender="+g).json():
        self.assertTrue(c["finished"]);self.assertEqual(sum(map(len,c["rounds"].values())),c["participants"]-1)
    r=self.client.post("/api/kalos/resolve",json={"year":2025,"gender":g});self.assertEqual(r.status_code,200,r.text)
    r=self.client.post("/api/kalos/supercup",json={"year":2026,"gender":g});self.assertEqual(r.status_code,200,r.text);self.assertEqual(len(r.json()),1)
    with get_session(self.api.engine) as s:
        old=seasons(s,2025,g,"KAL");nxt=seasons(s,2026,g,"KAL")
        roster={ts.team_id:d for d in KALOS.sizes[g] for ts in league_members(s,nxt[d])}
        self.assertEqual(len(roster),594 if g=="M" else 114)
        for d,(ng,cap) in KALOS.sizes[g].items():
            self.assertEqual(Counter(ts.group_number for ts in league_members(s,nxt[d])),{i:cap for i in range(1,ng+1)})
        for i,d in roster.items():
            t=s.get(Team,i)
            if t.parent_team_id:self.assertLess(roster[t.parent_team_id],d)
        n=sum(roster[ts.team_id]==2 for ts in league_members(s,old[1]));self.assertIn(n,[2,3] if g=="M" else [2])
        po=s.query(Match).filter(Match.season_id.in_([old[1].id,old[2].id]),Match.round==MatchRound.PLAYOFF_ROUND).all();self.assertEqual(len(po),4 if g=="M" else 0)
        for m in s.query(Match).filter_by(season_id=old["cup"].id):
            if "Preliminar" in m.notes:self.assertEqual(macro(m.home_team),macro(m.away_team))
        self.assertEqual(len(league_members(s,nxt["supercopa"])),2)
 def test_2_women(self):self.cycle("F")
 def test_3_men(self):self.cycle("M")
 def test_4_coexistence(self):
    r=self.client.post("/api/kanto/seed",json={"year":2025});self.assertEqual(r.status_code,200,r.text)
    self.assertEqual(self.client.get("/api/kanto/status").json()["teams"],598)
    self.assertEqual(self.client.get("/api/kalos/status").json()["teams"],708)
if __name__=="__main__":unittest.main()
