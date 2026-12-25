import json, random, unittest
from models import *
from match_lineups import choose, formation
from simulator import LeagueRunner, MatchSimulator
from match_center import detail
from fifp_details import technical

class LineupTests(unittest.TestCase):
    def setUp(self):
        self.engine=get_engine("sqlite://")
        init_db(self.engine)
        self.s=get_session(self.engine)
        c=Country(code="JHT",name="Johto")
        self.a=Team(name="CA Trigal",country=c)
        self.b=Team(name="Radio Trigal",country=c)
        season=Season(competition=Competition(country=c,name="Liga",division=1),name="2025")
        self.match=Match(season=season,home_team=self.a,away_team=self.b)
        for t in (self.a,self.b):
            for i,pos in enumerate(["GK"]*2+["DEF"]*8+["MID"]*8+["FWD"]*5):
                self.s.add(Player(team=t,first_name="Jugador",last_name=str(i),position=pos,
                                  dorsal=i+1,overall=80-i/2,is_titular=i<11))
        self.s.add(self.match);self.s.commit()
    def tearDown(self):
        self.s.close();self.engine.dispose()
    def test_archive_and_history(self):
        s=self.s;m=self.match
        self.assertIsNone(detail(m,s)["lineups"])
        LeagueRunner(s).simulate_match(m);s.commit()
        original=detail(m,s)["lineups"]
        for side in original:
            self.assertEqual(len(side["starters"]),11)
            self.assertEqual(len(side["bench"]),9)
            self.assertEqual(sum(map(int,side["formation"].split("-"))),10)
            self.assertEqual(len({p["id"] for p in side["starters"]+side["bench"]}),20)
        for ev in m.events:
            side=next(x for x in original if x["team_id"]==ev.team_id)
            if ev.type==EventType.SUBSTITUTION:
                self.assertIn(ev.player_id,[p["id"] for p in side["bench"]])
                self.assertIn(ev.player_out_id,[p["id"] for p in side["starters"]])
        first=original[0]["starters"][0]
        p=s.get(Player,first["id"]);p.dorsal=99;p.team=self.b;p.last_name="Changed"
        s.commit();s.expire_all()
        self.assertEqual(detail(m,s)["lineups"],original)
    def test_event_chronology(self):
        m=self.match
        for seed in range(40):
            random.seed(seed)
            result=MatchSimulator().simulate(m)
            original=json.loads(m.lineup_payload)
            active={side["team_id"]:{p["id"] for p in side["starters"]} for side in original}
            for ev in result.events:
                tid=ev["team_id"];pid=ev["player_id"]
                if ev["type"]==EventType.SUBSTITUTION:
                    self.assertIn(ev["player_out"],active[tid])
                    self.assertNotIn(pid,active[tid])
                    active[tid].remove(ev["player_out"]);active[tid].add(pid)
                elif ev["type"]==EventType.OWN_GOAL:
                    other=next(k for k in active if k!=tid)
                    self.assertIn(pid,active[other])
                else:
                    self.assertIn(pid,active[tid])
                    if ev["type"]==EventType.RED_CARD:active[tid].remove(pid)

    def test_direct_legacy_path_and_old_finished(self):
        m=self.match; self.assertIsNone(m.lineup_payload)
        result=MatchSimulator().simulate(m)
        m.home_score=result.home_score;m.away_score=result.away_score;m.status=MatchStatus.FINISHED
        self.s.commit();self.assertEqual(len(detail(m,self.s)["lineups"]),2)
        m.lineup_payload=None;self.s.commit()
        self.assertIsNone(detail(m,self.s)["lineups"])
    def test_international_shape_and_short_roster(self):
        squad=[dict(id=i,name=str(i),position=p,overall=70,number=i) for i,p in enumerate(["GK"]*2+["DEF"]*5+["MID"]*5+["FWD"]*4,1)]
        m={"home_score":2,"away_score":1}
        technical(m,{"id":"JHT","squad":squad},{"id":"KNT","squad":squad},random.Random(42))
        for line in m["technical"]["lineups"].values():
            self.assertEqual(len(line["starters"]),11)
            self.assertEqual(line["formation"],"4-4-2")
        xi,_=choose(squad[:3]);self.assertIsNone(formation(xi))
        self.assertEqual(choose([]),([],[]))
    def test_additive_migration(self):
        self.s.close()
        with self.engine.begin() as c:
            c.execute(text("ALTER TABLE matches DROP COLUMN lineup_payload"))
        init_db(self.engine)
        self.assertIn("lineup_payload",{c["name"] for c in inspect(self.engine).get_columns("matches")})
if __name__=="__main__":unittest.main()
