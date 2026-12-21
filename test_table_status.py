"""Standings markers must never modify a simulation or misstate archived cup slots."""
import unittest, tempfile, os, json
from pathlib import Path
from datetime import datetime
from models import *
from table_status import nominal, annotate
from fifp_engine import KEYS

def rows(n,offset=0):
    return [{"id":offset+i,"position":i,"points":n-i,"played":10,"gd":n-i,"gf":n-i}
            for i in range(1,n+1)]

class Marks(unittest.TestCase):
    def test_rules(self):
        for c,g,d,n,expected in [
            ('JHT','M',1,10,(0,0,2,0)), ('JHT','F',1,8,(0,0,0,0)),
            ('KNT','M',1,16,(0,0,2,1)),('HON','M',2,18,(2,4,3,1)),
            ('SIN','M',1,18,(0,0,4,0)),('TES','M',2,20,(2,4,4,0)),
            ('KAL','M',2,18,(2,3,3,0)),('GAL','M',2,24,(2,4,3,0)),
            ('PAL','F',2,14,(1,4,2,0)),('PAL','M',1,20,(0,0,3,0))]:
            marks=nominal(c,g,d,{1:rows(n)})
            kinds=[b["kind"] for badges in marks.values() for b in badges]
            self.assertEqual(tuple(kinds.count(k) for k in ("up","playoff","down","playoff_down")),expected,(c,g,d))
            self.assertTrue(all(b["provisional"] for bs in marks.values() for b in bs))
        self.assertEqual(nominal("ALO","M",1,{1:rows(8)}),{})

    def test_archived_and_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine=get_engine("sqlite:///"+str(Path(tmp)/"test.db"));init_db(engine)
            with get_session(engine) as s:
                c=Country(code="KNT",name="Kanto")
                a,b=Competition(country=c,division=1,name="D1",gender="M"),Competition(country=c,division=2,name="D2",gender="M")
                sa,sb=Season(competition=a,name="2025",is_finished=True),Season(competition=b,name="2026")
                t1,t2=Team(country=c,name="Campeón"),Team(country=c,name="Retador")
                s.add_all([sa,sb,t1,t2]);s.flush()
                s.add_all([TeamSeason(season=sa,team=t1),TeamSeason(season=sa,team=t2),TeamSeason(season=sb,team=t2)])
                s.add(Match(season=sa,home_team=t1,away_team=t2,round=MatchRound.PLAYOFF_ROUND,
                            status=MatchStatus.FINISHED,home_score=1,away_score=0,scheduled_at=datetime(2025,11,1),notes="Promoción Primera/Segunda"))
                tournaments={k:{"entrants":[]} for k in KEYS['M']}
                tournaments["CL"]["entrants"].append({"id":t1.id,"region":"KNT","qualification":"Clasificación liguera"})
                s.add(FifpEdition(kind="clubs",gender="M",year=2026,payload=json.dumps({"tournaments":tournaments})))
                s.commit()
                data={1:[{"id":t1.id,"position":1,"played":10},{"id":t2.id,"position":2,"played":10}]}
                meta=annotate(s,"KNT","M",2025,1,data,True)
                self.assertEqual(meta["international"],"archived")
                self.assertTrue(meta["closed"])
                self.assertEqual({x["kind"] for x in data[1][0]["statuses"]},{"champion","cl","playoff"})
                self.assertIn("down",{x["kind"] for x in data[1][1]["statuses"]})
                self.assertTrue(all(not x["provisional"] for r in data[1] for x in r["statuses"]))
            engine.dispose()

if __name__=="__main__":unittest.main()
