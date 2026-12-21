import unittest
from kalos import *
class KalosReserveTest(unittest.TestCase):
 def test_last_female_level(self):
    e=get_engine("sqlite:///:memory:");init_db(e)
    with get_session(e) as s:
        seed_kanto(s,2025,"KAL");ss=seasons(s,2025,"F","KAL")
        a=s.query(Team).filter_by(name="AS Delphox Féminines").one()
        b=s.query(Team).filter_by(name="AS Delphox Féminines II").one()
        # Move first team from B into C; keep its reserve in D.
        t=s.query(TeamSeason).filter_by(season_id=ss[2].id,team_id=a.id).one()
        other=s.query(TeamSeason).join(Team).filter(TeamSeason.season_id==ss[3].id,Team.parent_team_id.is_(None),Team.city=="Vánitas").first()
        if not other:other=s.query(TeamSeason).join(Team).filter(TeamSeason.season_id==ss[3].id,Team.parent_team_id.is_(None),Team.territory=="Meridional").first()
        if not other:other=s.query(TeamSeason).join(Team).filter(TeamSeason.season_id==ss[3].id,Team.parent_team_id.is_(None),TeamSeason.group_number==1).first()
        x=s.query(Standing).filter_by(season_id=ss[2].id,team_id=a.id).one()
        y=s.query(Standing).filter_by(season_id=ss[3].id,team_id=other.team_id).one()
        displaced=other.team;t.team,other.team=displaced,a;x.team,y.team=displaced,a;s.flush()
        for d in KALOS.sizes["F"]:
            for table in standings_groups(s,ss[d]).values():
                for i,st in enumerate(table):st.points=100-i
            ss[d].is_finished=True
        s.query(Standing).filter_by(season_id=ss[3].id,team_id=a.id).one().points=0
        s.query(Standing).filter_by(season_id=ss[4].id,team_id=b.id).one().points=0
        for key in ("cup",*KEYS):ss[key].is_finished=True
        s.flush();oldplayers=[p.id for p in b.players]
        r=resolve_kalos(s,2025,"F")
        gone=next(x for x in r if x.get("type")=="dissolved" and x["team"]==b.name)
        self.assertFalse(b.is_active)
        new=s.query(Team).filter_by(name=gone["replacement"]).one()
        self.assertEqual(new.city,b.city);self.assertIsNone(new.parent_team_id)
        self.assertTrue(all(s.get(Player,i).team_id is None for i in oldplayers))
        nxt=seasons(s,2026,"F","KAL")
        self.assertTrue(any(ts.team_id==new.id for ts in league_members(s,nxt[4])))
        self.assertTrue(any(ts.team_id==new.id for ts in league_members(s,nxt["cup"])))
        self.assertTrue(any(ts.team_id==new.id for ts in league_members(s,nxt[KEYS[macro(new)]])))
    e.dispose()
if __name__=="__main__":unittest.main()
