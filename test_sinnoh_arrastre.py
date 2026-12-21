"""Controlled scenario: all four D1 demotions are western; no cross-Coronet transfers."""
import unittest
from sinnoh import *
from unittest.mock import patch
from collections import Counter
class ArrastreTests(unittest.TestCase):
 def test_four_west(self):
    e=get_engine("sqlite:///:memory:");init_db(e)
    with get_session(e) as s:
        seed_kanto(s,2025,"SIN")
        ss=seasons(s,2025,"M","SIN")
        side={ts.team_id:ts.side for ts in league_members(s,ss[1])}
        # Force four independent western clubs to occupy bottom of Primera, while
        # keeping the rest of the ladder orderly and avoiding a forced B descent.
        relegated=[st for st in standings_groups(s,ss[1])[1] if side[st.team_id]=="W" and st.team.name in ["Unión Deportiva Jubileo","Athletic Vetusta","Deportivo Roserade","CD Minero de Pirita"]]
        self.assertEqual(len(relegated),4)
        for d in SINNOH.sizes["M"]:
            for table in standings_groups(s,ss[d]).values():
                for i,st in enumerate(table):
                    st.points=100-i;st.played=34 if d==1 else 30 if d<=3 else 22
            ss[d].is_finished=True
        for st in relegated:st.points=0
        ss["cup"].is_finished=True;s.flush()
        old={ts.team_id:(d,ts.side) for d in SINNOH.sizes["M"] for ts in league_members(s,ss[d])}
        resolve(s,2025,"M","SIN")
        nxt=seasons(s,2026,"M","SIN")
        roster={ts.team_id:(d,ts.side) for d in SINNOH.sizes["M"] for ts in league_members(s,nxt[d])}
        for d,w,east in [(1,4,0),(2,4,0),(3,6,2),(4,10,6),(5,18,14)]:
            c=Counter(v for i,(dv,v) in old.items() if dv==d and roster.get(i,(None,None))[0]==d+1)
            self.assertEqual((c["W"],c["E"]),(w,east),d)
        self.assertEqual(Counter(ts.side for ts in league_members(s,nxt[6])),{"W":194,"E":190})
        self.assertTrue(all(v==old[i][1] for i,(d,v) in roster.items()))
        group=Counter(ts.group_number for ts in league_members(s,nxt[6]))
        self.assertEqual(set(group.values()),{11,12,13})
        ms=s.query(Match).filter_by(season_id=nxt[6].id).all()
        self.assertEqual(len(ms),sum(n*(n-1) for n in group.values()))
        self.assertEqual(len({(m.home_team_id,m.away_team_id) for m in ms}),len(ms))
    e.dispose()
if __name__=="__main__":unittest.main()
