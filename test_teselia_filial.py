"""Controlled scenario: a female reserve relegates its C out of Sexta."""
import unittest
from unittest.mock import patch
from teselia import *
class FemaleReserveTest(unittest.TestCase):
 def test_female_forced_disappearance(self):
    e=get_engine("sqlite:///:memory:");init_db(e)
    with get_session(e) as s:
        seed_kanto(s,2025,"TES");ss=seasons(s,2025,"F","TES")
        b=s.query(Team).filter_by(name="Mayólica Queens B").one();c=s.query(Team).filter_by(name="Mayólica Queens C").one()
        def exchange(t,a,d):
            orig=s.query(TeamSeason).filter_by(season_id=ss[a].id,team_id=t.id).one()
            target=s.query(TeamSeason).join(Team).filter(TeamSeason.season_id==ss[d].id,Team.parent_team_id.is_(None),Team.city=="Mayólica").first()
            other=target.team
            m=s.query(Standing).filter_by(season_id=ss[a].id,team_id=t.id).one()
            n=s.query(Standing).filter_by(season_id=ss[d].id,team_id=other.id).one()
            orig.team,target.team=other,t;m.team,n.team=other,t;s.flush()
        exchange(b,2,5);exchange(c,4,6)
        for d in TESELIA.sizes["F"]:
            for table in standings_groups(s,ss[d]).values():
                for i,st in enumerate(table):st.points=100-i
            ss[d].is_finished=True
        s.query(Standing).filter_by(season_id=ss[5].id,team_id=b.id).one().points=0
        s.query(Standing).filter_by(season_id=ss[6].id,team_id=c.id).one().points=0
        ss["cup"].is_finished=True;s.flush()
        oldid=c.id;oldplayers=[p.id for p in c.players]
        with patch("teselia.play_two",side_effect=lambda *a:a[3]),patch("teselia.knockout",side_effect=lambda *a:a[3]):
            r=resolve(s,2025,"F","TES")
        gone=next(x for x in r if x.get("type")=="dissolved" and x["team"]==c.name)
        self.assertFalse(s.get(Team,oldid).is_active)
        new=s.query(Team).filter_by(name=gone["replacement"],gender="F").one()
        self.assertEqual(new.city,c.city);self.assertIsNone(new.parent_team_id)
        self.assertEqual(len(new.players),25)
        self.assertTrue(all(s.get(Player,i).team_id is None for i in oldplayers))
        nxt=seasons(s,2026,"F","TES")
        self.assertTrue(any(ts.team_id==new.id for ts in league_members(s,nxt["cup"])))
        self.assertEqual(sum(len(league_members(s,nxt[d])) for d in TESELIA.sizes["F"]),660)
    e.dispose()
if __name__=="__main__":unittest.main()
