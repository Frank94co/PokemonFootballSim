import unittest
from collections import Counter,defaultdict
from datetime import datetime
from models import *
from seed_johto import seed_johto
from johto_catalog import *
from johto_reform import capacity,plan,normalized,tables
from promotion_johto import JohtoPromotionEngine
from season_manager import SeasonManager
from simulator import StandingsEngine

class TestCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e=get_engine('sqlite://')
        cls.s=seed_johto(2025,engine=cls.e)
    @classmethod
    def tearDownClass(cls):
        cls.s.close();cls.e.dispose()
    def test_catalog_and_cup(self):
        s=self.s
        self.assertEqual(s.query(Team).count(),292)
        self.assertEqual(s.query(Club).count(),276)
        self.assertEqual(s.query(Team).filter(Team.parent_team_id.isnot(None)).count(),16)
        self.assertEqual(s.query(Team).filter_by(name="Petralba 39 CF II").one().parent_team.name,"Petralba 39 CF")
        self.assertEqual(s.query(TeamSeason).join(Season).join(Competition).join(Team).filter(
            Competition.type==CompetitionType.CUP,Team.parent_team_id.isnot(None)).count(),0)
        tr=s.query(Team).filter_by(name="CA Trigal").one()
        self.assertEqual(len(profile(s,tr)['rivalries']),3)
        self.assertTrue(apply_catalog(s))
        # An untouched draw can be repaired without replacing other entrants or matches.
        cup=s.query(Season).join(Competition).filter(Competition.type==CompetitionType.CUP).one()
        m=cup.matches[0];original=m.home_team
        child=s.query(Team).filter_by(name="Petralba 39 CF II").one()
        ts=s.query(TeamSeason).filter_by(season_id=cup.id,team_id=original.id).one()
        ts.team=child;m.home_team=child;s.flush()
        repair_unplayed_cup(s,2025)
        self.assertEqual(len(cup.matches),32);self.assertIsNone(m.home_team.parent_team_id)
        s.rollback()
    def test_forced_replacement(self):
        s=self.s
        child=s.query(Team).filter_by(name="Petralba 39 CF II").one();parent=child.parent_team
        origin={t.id:(6,dict(team=t,id=t.id,points=0,gd=0,gf=0,played=1,position=1)) for t in (child,parent)}
        dest={child.id:6,parent.id:6}
        settle_reserves(s,dest,origin,{child.id:.3,parent.id:.3},defaultdict(list),"2026")
        self.assertFalse(child.is_active);self.assertEqual(len(dest),2)
        new=s.query(Team).filter_by(name="Lugia FC").one()
        self.assertEqual(new.city,"Escarlata");self.assertEqual(dest[new.id],6)
        self.assertEqual(len(new.players),25)
        s.rollback()
    def test_development(self):
        s=self.s;t=s.query(Team).filter_by(name="Fauces CF").one();before=t.attack
        develop(s,t,"2026",5);self.assertGreater(t.attack,before)
        malva=s.query(Team).filter_by(name="CD Céfiro").one()
        n=sum(p.is_active for p in malva.players)
        develop(s,malva,"2026",1);s.flush()
        self.assertEqual(sum(p.is_active for p in malva.players),n)
        self.assertEqual(sum(p.birth_date==datetime(2008,1,1) for p in malva.players),1)
        s.rollback()
    def test_real_catalog_closure(self):
        s=self.s
        seasons=s.query(Season).join(Competition).filter(Competition.type==CompetitionType.LEAGUE,Season.name=="2025").all()
        for ss in seasons:
            for m in ss.matches:
                m.home_score=1;m.away_score=0;m.status=MatchStatus.FINISHED
            s.flush();StandingsEngine().recalculate(s,ss.id);ss.is_finished=True
        s.commit()
        report=JohtoPromotionEngine(s).resolve("2025","2026")
        self.assertEqual([len(report.next_rosters[d]) for d in range(1,7)],[12,12,22,30,60,156])
        rows=s.query(TeamSeason,Competition.division).select_from(TeamSeason).join(Season,TeamSeason.season_id==Season.id).join(Competition,Season.competition_id==Competition.id).filter(Competition.type==CompetitionType.LEAGUE,Season.name=="2026").all()
        dest={ts.team_id:d for ts,d in rows}
        self.assertEqual(len(dest),292)
        for ts,d in rows:
            if ts.team.parent_team_id:self.assertLess(dest[ts.team.parent_team_id],d)
        SeasonManager(s).generate_season_fixtures(2026)
        self.assertEqual(s.query(TeamSeason).join(Season).join(Competition).join(Team).filter(
            Competition.type==CompetitionType.CUP,Season.name=="2026",Team.parent_team_id.isnot(None)).count(),0)

class TestMigration(unittest.TestCase):
    def test_legacy_saved_course(self):
        from unittest.mock import patch
        e=get_engine('sqlite://')
        with patch('johto_catalog.apply_catalog',return_value=False):
            s=seed_johto(2025,engine=e)
        try:
            pair=s.query(Team).filter_by(name="Petralba 39 CF").order_by(Team.id).all()
            self.assertEqual(len(pair),2)
            mt=s.query(Match).filter(Match.matchday==1).first()
            mt.status=MatchStatus.FINISHED;mt.home_score=3;mt.away_score=2;s.commit()
            before=(mt.id,mt.home_team_id,mt.away_team_id,mt.home_score,mt.away_score,s.query(Player).count())
            self.assertTrue(apply_catalog(s));s.commit()
            self.assertEqual(before,(mt.id,mt.home_team_id,mt.away_team_id,mt.home_score,mt.away_score,s.query(Player).count()))
            self.assertEqual(pair[1].name,"Petralba 39 CF II")
            self.assertEqual(pair[1].parent_team_id,pair[0].id)
            repair_unplayed_cup(s,2025);s.commit()
            self.assertEqual(s.query(TeamSeason).join(Season).join(Competition).join(Team,Team.id==TeamSeason.team_id).filter(
                Competition.type==CompetitionType.CUP,Team.parent_team_id.isnot(None)).count(),0)
            self.assertTrue(apply_catalog(s));self.assertEqual(s.query(Club).count(),276)
        finally:s.close();e.dispose()
