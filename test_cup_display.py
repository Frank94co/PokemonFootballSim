"""Regression: archived round labels, historical division and cup finals."""
import os,tempfile,unittest
from datetime import datetime
from pathlib import Path
from models import *

class CupDisplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        os.environ["FOOTBALL_DB_URL"]="sqlite:///"+str(Path(cls.tmp.name)/"cup.db")
        import api
        from fastapi.testclient import TestClient
        cls.api=api;cls.client=TestClient(api.app)
        with get_session(api.engine) as s:
            gal=Country(code="GAL",name="Galar");jht=Country(code="JHT",name="Johto")
            a=Team(country=gal,name="Club Premier");b=Team(country=gal,name="Club County")
            c=Team(country=jht,name="Club Johto A");d=Team(country=jht,name="Club Johto B")
            premier=Competition(country=gal,name="Galar Premier League",division=1,gender="M")
            county=Competition(country=gal,name="County First Leagues",division=10,gender="M")
            facup=Competition(country=gal,name="Galar FA Cup",type=CompetitionType.CUP,gender="M")
            extra=Competition(country=gal,name="Galar FA Trophy",short_name="territorial:fat",type=CompetitionType.CUP,gender="M")
            jc=Competition(country=jht,name="Primera División",division=1,gender="M")
            jd=Competition(country=jht,name="Segunda División",division=2,gender="M")
            jcup=Competition(country=jht,name="Copa Johto",type=CompetitionType.CUP,gender="M")
            lp=Season(competition=premier,name="2025");lc=Season(competition=county,name="2025")
            future=Season(competition=premier,name="2026")
            cup=Season(competition=facup,name="2025",is_finished=True)
            trophy=Season(competition=extra,name="2025",is_finished=True)
            js=Season(competition=jc,name="2025");jt=Season(competition=jd,name="2025");jcs=Season(competition=jcup,name="2025",is_finished=True)
            s.add_all([TeamSeason(season=lp,team=a),TeamSeason(season=lc,team=b),TeamSeason(season=future,team=b),TeamSeason(season=cup,team=a),TeamSeason(season=cup,team=b),TeamSeason(season=js,team=c),TeamSeason(season=jt,team=d)])
            cls.labels=[f"Preliminar {i}" for i in range(1,7)]+["Primera ronda (80)","Segunda ronda (40)","Tercera ronda (64)","Ronda de 32","Octavos","Cuartos","Semifinales","Final"]
            for i,label in enumerate(cls.labels):
                last=i==len(cls.labels)-1
                m=Match(season=cup,home_team=a,away_team=b,round=MatchRound.FINAL if last else MatchRound.REGULAR,notes=f"{i:02}|{label}"+("|Sede: Estadio de Puntera|neutral||pen|3-4|" if last else ""),status=MatchStatus.FINISHED,home_score=1,away_score=1 if last else 0,scheduled_at=datetime(2025,1,1))
                s.add(m);s.flush()
                if last:cls.final_id=m.id
            s.add(Match(season=trophy,home_team=b,away_team=a,round=MatchRound.FINAL,notes="03|Final",status=MatchStatus.FINISHED,home_score=2,away_score=0))
            s.add(Match(season=jcs,home_team=c,away_team=d,round=MatchRound.FINAL,notes="copa_final",status=MatchStatus.FINISHED,home_score=2,away_score=0))
            s.commit()
    @classmethod
    def tearDownClass(cls):
        cls.api.engine.dispose();cls.tmp.cleanup()
    def test_galar_rounds(self):
        r=self.client.get("/api/galar/cup/2025");self.assertEqual(r.status_code,200,r.text);d=r.json()
        self.assertEqual(d["name"],"Galar FA Cup")
        self.assertEqual([x["label"] for x in d["stages"]],self.labels)
        self.assertEqual(sum(x["is_final"] for x in d["stages"]),1)
        self.assertEqual(d["stages"][-1]["matches"][0]["id"],self.final_id)
        self.assertEqual(d["champion"],"Club County")
        self.assertEqual(list(d["rounds"]),self.labels)
    def test_archived_categories(self):
        m=self.client.get("/api/galar/cup/2025").json()["rounds"]["Final"][0]
        self.assertEqual((m["home_category"],m["away_category"]),("Galar Premier League","County First Leagues"))
        self.assertEqual((m["home_division"],m["away_division"]),(1,10))
        detail=self.client.get(f"/api/galar/match/{self.final_id}").json()
        self.assertEqual(detail["away_category"],m["away_category"]);self.assertEqual(detail["stage"],"Final")
        self.assertEqual(detail["tie_winner"],"Club County")
    def test_johto(self):
        d=self.client.get("/api/copa/2025").json()
        m=d["rounds"][-1]["matches"][0];self.assertEqual(m["away_category"],"Segunda División")
    def test_fifp_ui(self):
        h=self.client.get("/fifp").text
        self.assertIn("country[map[id]?.region]",h)
        self.assertIn("teamButton(m.home)",h)
        self.assertIn("teamButton(m.away)",h)

if __name__=="__main__":unittest.main()
