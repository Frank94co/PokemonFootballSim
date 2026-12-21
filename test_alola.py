import unittest,tempfile,os,random
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fastapi.testclient import TestClient
from alola import *

class AlolaTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.tmp=tempfile.TemporaryDirectory();os.environ["FOOTBALL_DB_URL"]="sqlite:///"+str(Path(cls.tmp.name)/"alo.db")
    import api;cls.api=api;cls.client=TestClient(api.app)
    r=cls.client.post("/api/alola/seed",json={"year":2025});assert r.status_code==200,r.text
 @classmethod
 def tearDownClass(cls):cls.api.engine.dispose();cls.tmp.cleanup()
 def test_1_seed(self):
    with get_session(self.api.engine) as s:
        self.assertEqual(s.query(Team).count(),28)
        self.assertEqual(s.query(Club).count(),24)
        self.assertEqual(s.query(Player).count(),700)
        self.assertEqual(s.query(Competition).count(),12)
        self.assertEqual(s.query(Match).count(),172)
        self.assertEqual(s.query(Team).filter(Team.parent_team_id.isnot(None)).count(),0)
        ss=alola_seasons(s,2025)
        self.assertEqual(len(ss),10)
        for lk,ck,size in zip(LEAGUES,CUPS,SIZES):
            self.assertEqual(len(league_members(s,ss[lk])),size)
            self.assertEqual(len(league_members(s,ss[ck])),size)
        self.assertEqual(len(league_members(s,ss["championship"])),0)
        self.assertEqual(len(league_members(s,ss["women:league"])),6)
        self.assertEqual(s.query(Team).filter_by(name="Poni Seafarers FC").one().territory,"Akala")
        self.assertTrue(all(t.stadium!=VENUE for t in s.query(Team)))
    self.assertEqual(self.client.get("/alola").status_code,200)
    self.assertIn("Clasificación / cuadro",self.client.get("/alola").text)
    self.assertEqual(self.client.post("/api/alola/resolve",json={"year":2025}).status_code,400)
    self.assertFalse(self.client.get("/api/kalos/status").json()["seeded"])
 def check_year(self,y,prior=False):
    random.seed(y)
    r=self.client.post("/api/alola/simulate",json={"year":y});self.assertEqual(r.status_code,200,r.text)
    dto=self.client.get(f"/api/alola/season/{y}").json();self.assertTrue(dto["finished"])
    with get_session(self.api.engine) as s:
        ss=alola_seasons(s,y);prev=alola_seasons(s,y-1)
        self.assertEqual(sum(len(v.matches) for v in ss.values()),204 if prior else 202)
        for lk,ck,size in zip(LEAGUES,CUPS,SIZES):
            self.assertEqual(len(ss[lk].matches),size*(size-1));self.assertEqual(len(ss[ck].matches),size-1)
            self.assertEqual(sum(st.played for st in standings_groups(s,ss[lk])[1]),2*size*(size-1))
        for k in ("championship","cup"):
            p=[x.team_id for x in league_members(s,ss[k])]
            self.assertEqual(len(set(p)),4)
            expected=qualifier_list(s,ss,prev,k,y);self.assertEqual(set(p),{t.id for t in expected})
            self.assertEqual(len(ss[k].matches),3)
            self.assertTrue(all("|neutral|" in m.notes and VENUE in m.notes for m in ss[k].matches))
        self.assertEqual(len(ss["women:cup"].matches),5)
        self.assertIn(VENUE,next(m.notes for m in ss["women:cup"].matches if m.round==MatchRound.FINAL))
        if prior:
            for k in ("supercup","women:supercup"):
                self.assertEqual(len(ss[k].matches),1)
                self.assertIn(VENUE,ss[k].matches[0].notes)
            a,b=finalists(s,prev["championship"]);c,_=finalists(s,prev["cup"])
            self.assertEqual({m.team_id for m in league_members(s,ss["supercup"])},{a.id,c.id if a.id!=c.id else b.id})
        # No duplicate fixture dates for any club.
        games=[(t.id,m.scheduled_at.date()) for v in ss.values() for m in v.matches for t in (m.home_team,m.away_team)]
        self.assertEqual(len(games),len(set(games)))
        before=s.query(Match).count()
    self.assertEqual(self.client.post("/api/alola/simulate",json={"year":y}).status_code,200)
    with get_session(self.api.engine) as s:self.assertEqual(s.query(Match).count(),before)
    return dto
 def test_2_first_year(self):
    d=self.check_year(2025);self.assertEqual(d["inaugural_extra_association"],ISLANDS[2025%3])
    r=self.client.post("/api/alola/resolve",json={"year":2025});self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()["movements"],[])
    with get_session(self.api.engine) as s:
        a=alola_seasons(s,2025);b=alola_seasons(s,2026)
        for k in (*LEAGUES,"women:league"):self.assertEqual({m.team_id for m in league_members(s,a[k])},{m.team_id for m in league_members(s,b[k])})
    self.assertEqual(self.client.post("/api/alola/resolve",json={"year":2025}).status_code,400)
 def test_3_defending_champion(self):
    self.check_year(2026,True)
    self.assertEqual(self.client.post("/api/alola/resolve",json={"year":2026}).status_code,200)
 def test_4_qualification_edge_cases(self):
    def t(i):return SimpleNamespace(id=i)
    pairs=[(t(1),t(2)),(t(3),t(4)),(t(5),t(6))]
    ss={k:k for k in (*LEAGUES,*CUPS)};prev={"championship":"old","cup":"old"}
    for kind in ("championship","cup"):
        for defending,expected in [(3,4),(9,9)]:
            def standings(s,k):return {1:[SimpleNamespace(team=t) for t in pairs[LEAGUES.index(k)]]}
            def finals(s,k):return (t(defending),t(10)) if k=="old" else pairs[CUPS.index(k)]
            with patch("alola.standings_groups",side_effect=standings),patch("alola.finalists",side_effect=finals):
                self.assertEqual([x.id for x in qualifier_list(None,ss,prev,kind,2026)],[1,3,5,expected])
 def test_5_coexistence(self):
    r=self.client.post("/api/kanto/seed",json={"year":2025});self.assertEqual(r.status_code,200,r.text)
    self.assertEqual(self.client.get("/api/kanto/status").json()["teams"],598)
    self.assertEqual(self.client.get("/api/alola/status").json()["teams"],28)
if __name__=="__main__":unittest.main()
