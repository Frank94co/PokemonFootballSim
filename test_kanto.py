"""Smoke/invariant tests. Run with python -m unittest -v test_kanto."""
import os,tempfile,unittest,random
from collections import Counter
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from models import *
from kanto import *
from simulator import LeagueRunner

class KantoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        os.environ["FOOTBALL_DB_URL"]="sqlite:///"+str(Path(cls.tmp.name)/"football.db")
        import api
        cls.api=api;cls.client=TestClient(api.app)
        r=cls.client.post("/api/kanto/seed",json={"year":2025})
        assert r.status_code==200,r.text
    @classmethod
    def tearDownClass(cls):
        cls.api.engine.dispose();cls.tmp.cleanup()
    def test_1_seed_and_isolation(self):
        with get_session(self.api.engine) as s:
            self.assertEqual(s.query(Team).count(),598)
            self.assertEqual(s.query(Club).count(),580)
            self.assertEqual(s.query(Player).count(),14950)
            self.assertEqual(len(league_members(s,seasons(s,2025,"M")["cup"])),542)
            self.assertEqual(len(league_members(s,seasons(s,2025,"F")["cup"])),44)
            self.assertEqual(s.query(Match).count(),7774)
        self.assertFalse(self.client.get("/api/status").json()["seeded"])
        self.assertEqual(self.client.post("/api/kanto/seed",json={"year":2025}).status_code,400)
        self.assertEqual(self.client.get("/kanto").status_code,200)
        self.assertEqual(self.client.get("/api/kanto/standings/2025/6").status_code,200)
        self.assertEqual(len(self.client.get("/api/kanto/standings/2025/6").json()["groups"]),20)
        r=self.client.post("/api/seed",json={"year":2025,"reset":True})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.client.get("/api/status").json()["teams"],292)
        self.assertEqual(self.client.get("/api/kanto/status").json()["teams"],598)
        self.assertEqual(self.client.post("/api/seed",json={"year":2025,"reset":True}).status_code,409)
        r=self.client.post("/api/seed_femenino",json={"year":2025})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.client.get("/api/status").json()["teams"],300)
        self.assertEqual(len(self.client.get("/api/standings/2025/1").json()["groups"][0]["standings"]),10)
    def test_2_real_women_cycle(self):
        r=self.client.post("/api/kanto/simulate",json={"year":2025,"gender":"F"})
        self.assertEqual(r.status_code,200,r.text)
        self.assertIn("Simulación completada",self.client.get("/api/kanto/status").json()["job"]["log"])
        r=self.client.get("/api/kanto/cup/2025?gender=F").json()
        self.assertEqual(sum(len(v) for v in r["rounds"].values()),43)
        self.assertTrue(r["finished"])
        r=self.client.post("/api/kanto/resolve",json={"year":2025,"gender":"F"})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(len(r.json()["movements"]),8)
        r=self.client.post("/api/kanto/supercup",json={"year":2026,"gender":"F"})
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(len(r.json()),1)
        self.assertEqual(self.client.post("/api/kanto/resolve",json={"year":2025,"gender":"F"}).status_code,400)
    def test_3_real_men_cycle(self):
        random.seed(22025)
        r=self.client.post("/api/kanto/simulate",json={"year":2025,"gender":"M"})
        self.assertEqual(r.status_code,200,r.text)
        self.assertIn("Simulación completada",self.client.get("/api/kanto/status").json()["job"]["log"])
        r=self.client.get("/api/kanto/cup/2025").json()
        self.assertEqual(sum(len(v) for v in r["rounds"].values()),541)
        self.assertTrue(r["finished"])
        self.assertEqual(len(r["rounds"]["Ronda de 64"]),32)
        self.assertTrue(r["rounds"]["Final"][0]["winner"])
        r=self.client.post("/api/kanto/resolve",json={"year":2025,"gender":"M"})
        self.assertEqual(r.status_code,200,r.text)
        with get_session(self.api.engine) as s:
            nxt=seasons(s,2026,"M")
            roster={ts.team_id:d for d in SIZES["M"] for ts in league_members(s,nxt[d])}
            self.assertEqual(len(roster),554)
            for d,(ng,size) in SIZES["M"].items():
                self.assertEqual(Counter(ts.group_number for ts in league_members(s,nxt[d])),{i:size for i in range(1,ng+1)})
            for t in s.query(Team).filter(Team.parent_team_id.isnot(None)):
                self.assertLess(roster[t.parent_team_id],roster[t.id])
        self.assertEqual(self.client.post("/api/kanto/supercup",json={"year":2026,"gender":"M"}).status_code,200)
if __name__=="__main__":unittest.main()
