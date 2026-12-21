import unittest,tempfile,os,random
from pathlib import Path
from fastapi.testclient import TestClient
from paldea import *
from collections import Counter

class PaldeaTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.tmp=tempfile.TemporaryDirectory();os.environ["FOOTBALL_DB_URL"]="sqlite:///"+str(Path(cls.tmp.name)/"paldea.db")
    import api;cls.api=api;cls.client=TestClient(api.app)
    r=cls.client.post("/api/paldea/seed",json={"year":2025});assert r.status_code==200,r.text
 @classmethod
 def tearDownClass(cls):cls.api.engine.dispose();cls.tmp.cleanup()
 def test_1_seed(self):
    with get_session(self.api.engine) as s:
        self.assertEqual(s.query(Team).count(),692);self.assertEqual(s.query(Player).count(),17300)
        self.assertEqual(s.query(Team).filter(Team.parent_team_id.isnot(None)).count(),25)
        for g in ("M","F"):
            ss=seasons(s,2025,g,"PAL")
            for d,(ng,cap) in PALDEA.sizes[g].items():
                self.assertEqual(len(ss[d].matches),ng*cap*(cap-1))
                self.assertEqual(sorted(map(len,standings_groups(s,ss[d]).values())),[cap]*ng)
                self.assertEqual(ss[d].start_date.year,2025);self.assertEqual(ss[d].end_date.year,2026)
            for k in ("cup",KEY):
                self.assertTrue(all(x.team.parent_team_id is None for x in league_members(s,ss[k])))
        t=s.query(Team).filter_by(name="Real CD Meseta C").one()
        self.assertEqual(t.parent_team.name,"Real CD Meseta B")
        self.assertEqual(t.parent_team.club_id,t.club_id)
        self.assertEqual(s.query(Team).filter_by(name="FC Leudal Femenino").one().attack,99)
        self.assertFalse(s.query(Team).filter(Team.name.like("%Honradez%")).count())
    self.assertIn("Copa Federación",self.client.get("/paldea").text)
    self.assertEqual(self.client.get("/api/paldea/status").json()["teams"],692)
    self.assertEqual(self.client.post("/api/paldea/resolve",json={"year":2025}).status_code,400)
 def cycle(self,g):
    random.seed(2025)
    r=self.client.post("/api/paldea/simulate",json={"year":2025,"gender":g});self.assertEqual(r.status_code,200,r.text)
    logs=self.client.get("/api/paldea/status").json()["job"]["log"];self.assertEqual(logs[-1],"Simulación completada",logs)
    with get_session(self.api.engine) as s:
        ss=seasons(s,2025,g,"PAL")
        for k in ("cup",KEY):
            expected=len(league_members(s,ss[k]))-1+(2 if k=="cup" and g=="M" else 0)
            self.assertEqual(len(ss[k].matches),expected)
            self.assertEqual(len([m for m in ss[k].matches if m.round==MatchRound.FINAL]),1)
        dates=[(tid,m.scheduled_at.date()) for v in ss.values() for m in v.matches for tid in (m.home_team_id,m.away_team_id)]
        self.assertEqual(len(set(dates)),len(dates))
        self.assertEqual(len([m for m in ss["cup"].matches if m.round==MatchRound.ROUND_OF_64]),32)
        self.assertEqual(len([m for m in ss[KEY].matches if m.round==MatchRound.ROUND_OF_32]),16)
    r=self.client.post("/api/paldea/resolve",json={"year":2025,"gender":g});self.assertEqual(r.status_code,200,r.text)
    up=Counter(m["to"] for m in r.json()["movements"] if m["to"] is not None and m["from"] is not None and m["to"]<m["from"])
    for d,n in enumerate([3,4,8,16,32] if g=="M" else [2,2,4,8],1):self.assertGreaterEqual(up[d],n)
    with get_session(self.api.engine) as s:
        ss=seasons(s,2026,g,"PAL")
        ranks={ts.team_id:d for d in PALDEA.sizes[g] for ts in league_members(s,ss[d])}
        for d,(ng,cap) in PALDEA.sizes[g].items():
            self.assertEqual(sorted(map(len,standings_groups(s,ss[d]).values())),[cap]*ng)
            for ts in league_members(s,ss[d]):
                if ts.team.parent_team_id:self.assertLess(ranks[ts.team.parent_team_id],d)
    r=self.client.post("/api/paldea/supercup",json={"year":2026,"gender":g});self.assertEqual(r.status_code,200,r.text);self.assertEqual(len(r.json()),3)
    with get_session(self.api.engine) as s:
        sc=seasons(s,2026,g,"PAL")["supercopa"]
        self.assertEqual(len(league_members(s,sc)),4)
        self.assertTrue(all(m.scheduled_at.year==2027 and m.scheduled_at.month==1 for m in sc.matches))
    self.assertEqual(self.client.post("/api/paldea/resolve",json={"year":2025,"gender":g}).status_code,400)
 def test_2_femenina(self):self.cycle("F")
 def test_3_masculina(self):self.cycle("M")
 def test_4_coexist(self):
    r=self.client.post("/api/alola/seed",json={"year":2025});self.assertEqual(r.status_code,200,r.text)
    self.assertEqual(self.client.get("/api/alola/status").json()["teams"],28)
    self.assertEqual(self.client.get("/api/paldea/status").json()["teams"],692)
if __name__=="__main__":unittest.main()
