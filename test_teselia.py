import unittest,tempfile,os,random
from pathlib import Path
from collections import Counter
from fastapi.testclient import TestClient
from teselia import *
class TeseliaTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.tmp=tempfile.TemporaryDirectory();os.environ["FOOTBALL_DB_URL"]="sqlite:///"+str(Path(cls.tmp.name)/"tes.db")
    import api;cls.api=api;cls.client=TestClient(api.app)
    r=cls.client.post("/api/teselia/seed",json={"year":2025});assert r.status_code==200,r.text
 @classmethod
 def tearDownClass(cls):cls.api.engine.dispose();cls.tmp.cleanup()
 def test_1_seed(self):
    with get_session(self.api.engine) as s:
        self.assertEqual(s.query(Team).count(),1540)
        self.assertEqual(s.query(Club).filter_by(is_active=True).count(),1444)
        self.assertEqual(s.query(Club).filter_by(is_active=False).count(),1)
        self.assertEqual(s.query(Player).count(),38500)
        self.assertEqual(s.query(Match).count(),19156)
        for g,expected in [("M",850),("F",634)]:
            ss=seasons(s,2025,g,"TES");self.assertEqual(len(league_members(s,ss["cup"])),expected)
            self.assertTrue(all(ts.team.parent_team_id is None for ts in league_members(s,ss["cup"])))
            for d,(ng,cap) in TESELIA.sizes[g].items():self.assertEqual(Counter(ts.group_number for ts in league_members(s,ss[d])),{i:cap for i in range(1,ng+1)})
        old=s.query(Club).filter_by(name="Real Club Deportivo Teja").one();new=s.query(Club).filter_by(name="Unión Deportiva Nueva Teja").one()
        self.assertEqual(new.predecessor.id,old.id);self.assertEqual(old.last_division,2)
        self.assertTrue(all(m.scheduled_at.hour==13 for m in s.query(Match).filter((Match.home_team.has(city="Ladrillo"))|(Match.away_team.has(city="Ladrillo")))))
    self.assertEqual(self.client.get("/teselia").status_code,200)
    self.assertEqual(self.client.get("/api/teselia/status").json()["reserves"],56)
    self.assertFalse(self.client.get("/api/sinnoh/status").json()["seeded"])
 def cycle(self,g):
    random.seed(2026 if g=="M" else 2027)
    r=self.client.post("/api/teselia/simulate",json={"year":2025,"gender":g});self.assertEqual(r.status_code,200,r.text)
    self.assertIn("Simulación completada",self.client.get("/api/teselia/status").json()["job"]["log"])
    cup=self.client.get("/api/teselia/cup/2025?gender="+g).json();self.assertEqual(sum(map(len,cup["rounds"].values())),849 if g=="M" else 633);self.assertEqual(len(cup["rounds"]["Ronda de 128"]),64)
    r=self.client.post("/api/teselia/resolve",json={"year":2025,"gender":g});self.assertEqual(r.status_code,200,r.text)
    r=self.client.post("/api/teselia/supercup",json={"year":2026,"gender":g});self.assertEqual(r.status_code,200,r.text);self.assertEqual(len(r.json()),3)
    with get_session(self.api.engine) as s:
        old=seasons(s,2025,g,"TES");nxt=seasons(s,2026,g,"TES")
        roster={ts.team_id:d for d in TESELIA.sizes[g] for ts in league_members(s,nxt[d])}
        self.assertEqual(len(roster),880 if g=="M" else 660)
        for d,(ng,cap) in TESELIA.sizes[g].items():
            self.assertEqual(Counter(ts.group_number for ts in league_members(s,nxt[d])),{i:cap for i in range(1,ng+1)})
        for i,d in roster.items():
            t=s.get(Team,i)
            if t.parent_team_id:self.assertLess(roster[t.parent_team_id],d)
        self.assertEqual(len([ts for ts in league_members(s,old[1]) if roster[ts.team_id]==2]),3)
        self.assertEqual(len([ts for ts in league_members(s,old[2]) if roster[ts.team_id]==1]),3)
        if g=="F":
            groups=standings_groups(s,old[5]);expected={table[-1].team_id for table in groups.values()}
            expected.update(max((groups[x][-2],groups[x+1][-2]),key=rankkey).team_id for x in range(1,17,2))
            self.assertEqual({ts.team_id for ts in league_members(s,old[5]) if roster.get(ts.team_id)==6},expected)
        po=s.query(Match).filter_by(season_id=old[2].id,round=MatchRound.PLAYOFF_ROUND).all()
        self.assertEqual(len(po),5);self.assertEqual(sum("neutral" in m.notes for m in po),1)
        self.assertTrue(all(m.scheduled_at.hour==13 for m in s.query(Match).filter((Match.home_team.has(city="Ladrillo"))|(Match.away_team.has(city="Ladrillo")))))
        self.assertEqual(len(league_members(s,nxt["supercopa"])),4)
 def test_2_women(self):self.cycle("F")
 def test_3_men(self):self.cycle("M")
 def test_4_coexistence(self):
    for slug,count in [("kanto",598),("hoenn",558),("sinnoh",864)]:
        r=self.client.post(f"/api/{slug}/seed",json={"year":2025});self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.client.get(f"/api/{slug}/status").json()["teams"],count)
    r=self.client.post("/api/seed",json={"year":2025,"reset":True});self.assertEqual(r.status_code,200,r.text)
    r=self.client.post("/api/seed_femenino",json={"year":2025});self.assertEqual(r.status_code,200,r.text)
    self.assertEqual(self.client.get("/api/status").json()["teams"],300)
    self.assertEqual(self.client.get("/api/teselia/status").json()["teams"],1540)
    with get_session(self.api.engine) as s:
        m=seasons(s,2026,"M","TES")["supercopa"];f=seasons(s,2026,"F","TES")["supercopa"]
        self.assertEqual({x.scheduled_at.date() for x in m.matches},{x.scheduled_at.date() for x in f.matches})
        self.assertEqual({x.notes.split("|")[2] for x in m.matches},{x.notes.split("|")[2] for x in f.matches})
if __name__=="__main__":unittest.main()
