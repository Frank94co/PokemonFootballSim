import unittest,tempfile,os,random
from pathlib import Path
from fastapi.testclient import TestClient
from galar import *
from collections import Counter

class GalarTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.tmp=tempfile.TemporaryDirectory();os.environ["FOOTBALL_DB_URL"]="sqlite:///"+str(Path(cls.tmp.name)/"galar.db")
    import api;cls.api=api;cls.client=TestClient(api.app)
    r=cls.client.post("/api/galar/seed",json={"year":2025});assert r.status_code==200,r.text
 @classmethod
 def tearDownClass(cls):cls.api.engine.dispose();cls.tmp.cleanup()
 def test_1_seed(self):
    with get_session(self.api.engine) as s:
        self.assertEqual(s.query(Team).count(),1592)
        self.assertEqual(s.query(Player).count(),39800)
        self.assertEqual(s.query(Team).filter(Team.parent_team_id.isnot(None)).count(),0)
        for g,counts in [("M",[1208,92,48,316,800]),("F",[384,24])]:
            ss=seasons(s,2025,g,"GAL")
            self.assertEqual([len(league_members(s,ss[k])) for k in ("cup",*EXTRAS[g])],counts)
            for d,(ng,cap) in GALAR.sizes[g].items():
                self.assertEqual(len(ss[d].matches),ng*cap*(cap-1))
                self.assertEqual(sorted(map(len,standings_groups(s,ss[d]).values())),[cap]*ng)
    self.assertIn("Galar",self.client.get("/galar").text)
    self.assertEqual(self.client.get("/api/galar/status").json()["teams"],1592)
    self.assertEqual(self.client.post("/api/galar/resolve",json={"year":2025}).status_code,400)
 def cycle(self,g):
    random.seed(2025)
    r=self.client.post("/api/galar/simulate",json={"year":2025,"gender":g});self.assertEqual(r.status_code,200,r.text)
    logs=self.client.get("/api/galar/status").json()["job"]["log"]
    self.assertEqual(logs[-1],"Simulación completada",logs)
    with get_session(self.api.engine) as s:
        ss=seasons(s,2025,g,"GAL")
        for k in ("cup",*EXTRAS[g]):
            self.assertEqual(len(ss[k].matches),len(league_members(s,ss[k]))-1)
            self.assertEqual(len([m for m in ss[k].matches if m.round==MatchRound.FINAL and VENUE in m.notes]),1)
        dates=[(tid,m.scheduled_at.date()) for v in ss.values() for m in v.matches for tid in (m.home_team_id,m.away_team_id)]
        self.assertEqual(len(set(dates)),len(dates))
        if g=="M":
            rounds=Counter(m.notes.split("|")[1] for m in ss["cup"].matches)
            self.assertEqual([rounds[x] for x in ("Primera ronda (80)","Segunda ronda (40)","Tercera ronda (64)")],[40,20,32])
    r=self.client.post("/api/galar/resolve",json={"year":2025,"gender":g});self.assertEqual(r.status_code,200,r.text)
    up=Counter(m["to"] for m in r.json()["movements"] if m["to"]<m["from"])
    self.assertEqual(list(sorted(up.items())),list(enumerate([3,3,4,2,4,8,16,32,64] if g=="M" else [2,2,4,8,16],1)))
    with get_session(self.api.engine) as s:
        ss=seasons(s,2026,g,"GAL")
        for d,(ng,cap) in GALAR.sizes[g].items():
            self.assertEqual(sorted(map(len,standings_groups(s,ss[d]).values())),[cap]*ng)
    r=self.client.post("/api/galar/supercup",json={"year":2026,"gender":g});self.assertEqual(r.status_code,200,r.text);self.assertEqual(len(r.json()),1)
    p=self.client.get("/api/galar/playoffs/2025",params={"gender":g}).json();self.assertEqual(len(p),210 if g=="M" else 0)
 def test_2_female(self):self.cycle("F")
 def test_3_male(self):self.cycle("M")
 def test_4_coexist(self):
    r=self.client.post("/api/alola/seed",json={"year":2025});self.assertEqual(r.status_code,200,r.text)
    self.assertEqual(self.client.get("/api/alola/status").json()["teams"],28)
    self.assertEqual(self.client.get("/api/galar/status").json()["teams"],1592)
if __name__=="__main__":unittest.main()
