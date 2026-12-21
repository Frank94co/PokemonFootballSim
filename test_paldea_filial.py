"""Controlled scenario: female B forced beyond the last tier."""
import unittest
from unittest.mock import patch
from paldea import *
class PaldeaReserveTest(unittest.TestCase):
 def test_last_female(self):
    e=get_engine("sqlite:///:memory:");init_db(e)
    with get_session(e) as s:
        seed_kanto(s,2025,"PAL");ss=seasons(s,2025,"F","PAL")
        a=s.query(Team).filter_by(name="FC Leudal Femenino").one()
        b=s.query(Team).filter_by(name="FC Leudal B Femenino").one()
        def exchange(t,old,new):
            orig=s.query(TeamSeason).filter_by(season_id=ss[old].id,team_id=t.id).one()
            target=s.query(TeamSeason).join(Team).filter(TeamSeason.season_id==ss[new].id,Team.parent_team_id.is_(None),Team.city=="Leudal").first()
            if not target:target=s.query(TeamSeason).join(Team).filter(TeamSeason.season_id==ss[new].id,Team.parent_team_id.is_(None)).first()
            other=target.team
            x=s.query(Standing).filter_by(season_id=ss[old].id,team_id=t.id).one()
            y=s.query(Standing).filter_by(season_id=ss[new].id,team_id=other.id).one()
            orig.team,target.team=other,t;x.team,y.team=other,t;s.flush()
        exchange(a,1,4);exchange(b,2,5)
        for d in PALDEA.sizes["F"]:
            for table in standings_groups(s,ss[d]).values():
                for i,st in enumerate(table):st.points=100-i
            ss[d].is_finished=True
        s.query(Standing).filter_by(season_id=ss[4].id,team_id=a.id).one().points=0
        s.query(Standing).filter_by(season_id=ss[5].id,team_id=b.id).one().points=0
        for k in ("cup",KEY):ss[k].is_finished=True
        s.flush();ids=[p.id for p in b.players]
        with patch("paldea.playoff",side_effect=lambda *args:args[3][0]):
            changes=resolve_paldea(s,2025,"F")
        change=next(c for c in changes if c.get("type")=="dissolved" and c["team"]==b.name)
        new=s.query(Team).filter_by(name=change["replacement"]).one()
        self.assertFalse(b.is_active);self.assertIsNone(new.parent_team_id);self.assertEqual(new.city,b.city)
        self.assertTrue(all(s.get(Player,i).team_id is None for i in ids))
        nxt=seasons(s,2026,"F","PAL")
        self.assertTrue(any(ts.team_id==new.id for ts in league_members(s,nxt[5])))
        self.assertTrue(any(ts.team_id==new.id for ts in league_members(s,nxt["cup"])))
        self.assertTrue(any(ts.team_id==new.id for ts in league_members(s,nxt[KEY])))
    e.dispose()
if __name__=="__main__":unittest.main()
