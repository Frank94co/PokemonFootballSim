"""Integration tests; run in a separate process from test_kanto."""
import os,tempfile,unittest,random
from collections import Counter
from pathlib import Path
from fastapi.testclient import TestClient
from models import *
from kanto import *
from region_config import HOENN

class HoennTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        os.environ["FOOTBALL_DB_URL"]="sqlite:///"+str(Path(cls.tmp.name)/"football.db")
        import api
        cls.api=api;cls.client=TestClient(api.app)
        r=cls.client.post("/api/hoenn/seed",json={"year":2025})
        assert r.status_code==200,r.text
    @classmethod
    def tearDownClass(cls):
        cls.api.engine.dispose();cls.tmp.cleanup()
    def test_1_seed_isolation(self):
        with get_session(self.api.engine) as s:
            self.assertEqual(s.query(Team).count(),558)
            self.assertEqual(s.query(Club).count(),538)
            self.assertEqual(s.query(Player).count(),13950)
            self.assertEqual(s.query(Match).count(),6294)
            for g,n in [("M",490),("F",54)]:
                ss=seasons(s,2025,g,"HON")
                self.assertEqual(len(league_members(s,ss["cup"])),n)
                self.assertTrue(all(ts.team.parent_team_id is None for ts in league_members(s,ss["cup"])))
                for d,(ng,cap) in HOENN.sizes[g].items():
                    self.assertEqual(Counter(ts.group_number for ts in league_members(s,ss[d])),{i:cap for i in range(1,ng+1)})
            t=s.query(Team).filter_by(name="Atlético Salamence",gender="M").one()
            self.assertEqual((t.attack,t.defense,t.city),(78,75,"Arrecípolis"))
            self.assertEqual(self.client.get(f"/api/kanto/team/{t.id}").status_code,404)
        self.assertFalse(self.client.get("/api/kanto/status").json()["seeded"])
        self.assertFalse(self.client.get("/api/status").json()["seeded"])
        self.assertEqual(self.client.get("/api/hoenn/status").json()["reserves"],14)
        self.assertIn("Hoenn",self.client.get("/hoenn").text)
        self.assertEqual(self.client.post("/api/hoenn/seed",json={"year":2025}).status_code,400)
    def test_2_women_cycle(self):
        r=self.client.post("/api/hoenn/simulate",json={"year":2025,"gender":"F"})
        self.assertEqual(r.status_code,200,r.text)
        self.assertIn("Simulación completada",self.client.get("/api/hoenn/status").json()["job"]["log"])
        cup=self.client.get("/api/hoenn/cup/2025?gender=F").json()
        self.assertEqual(sum(map(len,cup["rounds"].values())),53)
        self.assertEqual(self.client.post("/api/hoenn/supercup",json={"year":2026,"gender":"F"}).status_code,200)
        r=self.client.post("/api/hoenn/resolve",json={"year":2025,"gender":"F"})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(len(r.json()["movements"]),10)
    def test_3_men_cycle(self):
        random.seed(22025)
        r=self.client.post("/api/hoenn/simulate",json={"year":2025,"gender":"M"})
        self.assertEqual(r.status_code,200,r.text)
        self.assertIn("Simulación completada",self.client.get("/api/hoenn/status").json()["job"]["log"])
        cup=self.client.get("/api/hoenn/cup/2025").json()
        self.assertEqual(sum(map(len,cup["rounds"].values())),489)
        self.assertEqual(len(cup["rounds"]["Preliminar"]),202)
        self.assertEqual(len(cup["rounds"]["Ronda de 64"]),32)
        self.assertTrue(cup["rounds"]["Final"][0]["winner"])
        r=self.client.post("/api/hoenn/resolve",json={"year":2025,"gender":"M"})
        self.assertEqual(r.status_code,200,r.text)
        with get_session(self.api.engine) as s:
            old=seasons(s,2025,"M","HON")
            nxt=seasons(s,2026,"M","HON")
            roster={ts.team_id:d for d in HOENN.sizes["M"] for ts in league_members(s,nxt[d])}
            self.assertEqual(len(roster),504)
            for d,(ng,cap) in HOENN.sizes["M"].items():
                self.assertEqual(Counter(ts.group_number for ts in league_members(s,nxt[d])),{i:cap for i in range(1,ng+1)})
            for t in s.query(Team).filter(Team.parent_team_id.isnot(None),Team.is_active.is_(True)):
                self.assertLess(roster[t.parent_team_id],roster[t.id])
            groups=standings_groups(s,old[5])
            expected={table[-1].team_id for table in groups.values()}
            expected.update(max((groups[g][-2],groups[g+1][-2]),key=rankkey).team_id for g in range(1,13,2))
            self.assertEqual({ts.team_id for ts in league_members(s,old[5]) if roster.get(ts.team_id)==6},expected)
            self.assertEqual(s.query(Match).filter(Match.season_id==old[3].id,Match.notes=="Triangular de ascenso|neutral|").count(),3)
        self.assertEqual(self.client.post("/api/hoenn/supercup",json={"year":2026,"gender":"M"}).status_code,200)
        self.assertGreater(len(self.client.get("/api/hoenn/playoffs/2025").json()),0)
    def test_4_coexist(self):
        r=self.client.post("/api/kanto/seed",json={"year":2025})
        self.assertEqual(r.status_code,200,r.text)
        r=self.client.post("/api/seed",json={"year":2025,"reset":True})
        self.assertEqual(r.status_code,200,r.text)
        r=self.client.post("/api/seed_femenino",json={"year":2025})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.client.get("/api/status").json()["teams"],300)
        self.assertEqual(self.client.get("/api/kanto/status").json()["teams"],598)
        self.assertEqual(self.client.get("/api/hoenn/status").json()["teams"],558)

if __name__=="__main__":unittest.main()
