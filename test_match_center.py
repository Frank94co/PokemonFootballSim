import os,tempfile,unittest
from datetime import datetime
from pathlib import Path
from models import *

def populate(engine):
    with get_session(engine) as s:
        p=Country(code="PAL",name="Paldea");j=Country(code="JHT",name="Johto")
        a=Team(country=p,name="SD Capsakid de Meseta",stadium="Estadio Municipal")
        b=Team(country=p,name="SD Barrio Sur de Hozkailu")
        c=Team(country=j,name="Johto A");d=Team(country=j,name="Johto B")
        comp=Competition(country=p,name="Segunda Federación",division=4,gender="M")
        cup=Competition(country=p,name="Copa de Paldea",type=CompetitionType.CUP,gender="M")
        jc=Competition(country=j,name="Primera División",division=1,gender="M")
        fs=Competition(country=p,name="Primera femenina",division=1,gender="F")
        se=Season(competition=comp,name="2025",is_finished=True)
        ce=Season(competition=cup,name="2025",is_finished=True)
        js=Season(competition=jc,name="2025",is_finished=True)
        fse=Season(competition=fs,name="2025",is_finished=True)
        later=Season(competition=comp,name="2026")
        first=Match(season=se,home_team=a,away_team=b,notes="Ascenso grupo 1 semifinal 1 (ida)",round=MatchRound.PLAYOFF_ROUND,status=MatchStatus.FINISHED,home_score=2,away_score=0,scheduled_at=datetime(2026,6,1,19))
        second=Match(season=se,home_team=b,away_team=a,notes="Ascenso grupo 1 semifinal 1 (vuelta)|global 2-2|pen|3-4|",round=MatchRound.PLAYOFF_ROUND,status=MatchStatus.FINISHED,home_score=2,away_score=0,scheduled_at=datetime(2026,6,8,19),first_leg=first,is_second_leg=True)
        regular=Match(season=ce,home_team=a,away_team=b,notes="20261118|Preliminar 4",round=MatchRound.REGULAR,status=MatchStatus.FINISHED,home_score=2,away_score=0,scheduled_at=datetime(2026,11,18,19))
        jk1=Match(season=js,home_team=c,away_team=d,notes="playoff_prom_2nd_1st",round=MatchRound.PLAYOFF_ROUND,status=MatchStatus.FINISHED,home_score=1,away_score=0)
        jk2=Match(season=js,home_team=d,away_team=c,notes="playoff_prom_2nd_1st_vuelta",round=MatchRound.PLAYOFF_ROUND,status=MatchStatus.FINISHED,home_score=1,away_score=0,first_leg=jk1,is_second_leg=True)
        pa=Player(team=a,first_name="Felipe",last_name="Vargas",dorsal=9)
        po=Player(team=a,first_name="Nelson",last_name="Herrera",dorsal=11)
        pb=Player(team=b,first_name="Teófilo",last_name="Muriel",dorsal=5)
        s.add_all([first, second,regular,jk1,jk2, fse,later,pa,po,pb]);s.flush()
        for minute,typ,player,team,out in [(29,EventType.YELLOW_CARD,pb,b,None),(49,EventType.SUBSTITUTION,pa,a,po),(62,EventType.GOAL,pa,a,None),(68,EventType.GOAL,pa,a,None)]:
            s.add(MatchEvent(match=regular,minute=minute,type=typ,player=player,team_id=team.id,player_out=out))
        s.commit()
        return first.id,second.id,regular.id,jk1.id

class MatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();os.environ["FOOTBALL_DB_URL"]="sqlite:///"+str(Path(cls.tmp.name)/"fixture.db")
        import api
        from fastapi.testclient import TestClient
        cls.api=api;cls.ids=populate(api.engine);cls.client=TestClient(api.app)
    @classmethod
    def tearDownClass(cls):
        cls.api.engine.dispose();cls.tmp.cleanup()
    def test_card(self):
        m=self.client.get(f"/api/paldea/match/{self.ids[2]}").json()
        self.assertEqual(m["stage"],"Preliminar 4")
        self.assertEqual(m["events"][1]["player_out"],"Nelson Herrera")
        self.assertEqual(m["events"][0]["is_home"],False)
        self.assertEqual(m["competition"],"Copa de Paldea")
        self.assertEqual(self.client.get(f"/api/galar/match/{self.ids[2]}").status_code,404)
    def test_aggregate(self):
        r=self.client.get("/api/paldea/playoff-ties/2025").json()
        self.assertEqual(len(r),1);t=r[0]
        self.assertEqual(len(t["matches"]),2)
        self.assertEqual(t["aggregate"]["home"],2)
        self.assertEqual(t["winner"],"SD Capsakid de Meseta")
        self.assertEqual(t["reason"],"Penaltis")
        self.assertEqual(self.client.get(f"/api/paldea/match/{self.ids[0]}").json()["other_leg_id"],self.ids[1])
        self.assertEqual(self.client.get("/api/paldea/playoff-ties/2026").json(),[])
        self.assertEqual(self.client.get("/api/paldea/playoff-ties/2025?gender=F").json(),[])
    def test_johto(self):
        r=self.client.get("/api/playoff-ties/2025").json()
        self.assertEqual(r[0]["winner"],"Johto B")
        self.assertEqual(r[0]["reason"],"Ventaja reglamentaria")
        self.assertIn("Playoffs",self.client.get("/").text)
    def test_assets(self):
        for page in ["paldea","kanto","hoenn","sinnoh","teselia","kalos","galar","alola"]:
            self.assertIn("/assets/match-center.js",self.client.get("/"+page).text)
        for name in ["match-center.js","match-center.css"]:
            self.assertEqual(self.client.get("/assets/"+name).status_code,200)

if __name__=="__main__":unittest.main()
