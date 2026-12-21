"""Regresión determinista: descenso del B a Sexta obliga a desaparecer al C."""
import unittest
from unittest.mock import patch
from collections import Counter
from models import *
from kanto import *

class ReserveWithdrawalTest(unittest.TestCase):
    def test_forced_withdrawal_and_replacement(self):
        engine=get_engine("sqlite:///:memory:");init_db(engine)
        with get_session(engine) as s:
            seed_kanto(s,2025)
            ss=seasons(s,2025,"M")
            old=s.query(Team).filter_by(name="UD Volcán de Canela C",gender="M").one()
            parent=old.parent_team
            # Set up a legal Division 5 B / Division 6 C situation. Swap one B and
            # one independent team between divisions 4 and 5, as if earlier years had passed.
            ts4=s.query(TeamSeason).filter_by(season_id=ss[4].id,team_id=parent.id).one()
            ts5=s.query(TeamSeason).join(Team).filter(TeamSeason.season_id==ss[5].id,TeamSeason.group_number==10,Team.parent_team_id.is_(None)).first()
            other=ts5.team
            st4=s.query(Standing).filter_by(season_id=ss[4].id,team_id=parent.id).one()
            st5=s.query(Standing).filter_by(season_id=ss[5].id,team_id=other.id).one()
            ts4.team,ts5.team=other,parent;st4.team,st5.team=other,parent
            s.flush()
            # Table values, not a full simulated season, isolate the administrative rule.
            for d in SIZES["M"]:
                for table in standings_groups(s,ss[d]).values():
                    for i,st in enumerate(table): st.points=100-i*3
                ss[d].is_finished=True
            st5.points=0
            old_st=s.query(Standing).filter_by(season_id=ss[6].id,team_id=old.id).one()
            old_st.points=0
            ss["cup"].is_finished=True
            original_id=old.id;original_city=old.city;original_territory=old.territory
            player_ids=[p.id for p in old.players]
            historic_match=s.query(Match).filter(Match.season_id==ss[6].id,Match.home_team_id==old.id).first()
            player=old.players[0];event=MatchEvent(match=historic_match,team_id=old.id,player_id=player.id,type=EventType.GOAL,minute=15)
            s.add(event);s.commit();event_id=event.id
            with patch("kanto.play_two",side_effect=lambda session,runner,season,high,low,label,day:high):
                moves=resolve(s,2025,"M")
            gone=[m for m in moves if m.get("type")=="dissolved"]
            self.assertEqual(len(gone),1)
            self.assertEqual(gone[0]["team"],old.name)
            nxt=seasons(s,2026,"M")
            roster={ts.team_id:d for d in SIZES["M"] for ts in league_members(s,nxt[d])}
            self.assertEqual(len(roster),554);self.assertNotIn(original_id,roster)
            self.assertEqual(roster[parent.id],6)
            self.assertFalse(s.get(Team,original_id).is_active)
            self.assertTrue(all(s.get(Player,pid).team_id is None for pid in player_ids))
            self.assertEqual(s.get(MatchEvent,event_id).team_id,original_id)
            self.assertEqual(s.get(MatchEvent,event_id).player_id,player.id)
            new=s.query(Team).filter_by(name=gone[0]["replacement"],gender="M").one()
            self.assertEqual((new.city,new.territory),(original_city,original_territory))
            self.assertIsNone(new.parent_team_id);self.assertEqual(new.club.name,new.name)
            self.assertEqual(len(new.players),25);self.assertEqual(roster[new.id],6)
            self.assertEqual(s.query(Team).filter_by(gender="M",is_active=True).count(),554)
            self.assertEqual(Counter(ts.group_number for ts in league_members(s,nxt[6])),{i:14 for i in range(1,21)})
            self.assertEqual(len(league_members(s,nxt["cup"])),543)
            self.assertEqual(len(league_members(s,ss["cup"])),542)
            simulate_cup(s,2026,"M")
            self.assertEqual(s.query(Match).filter_by(season_id=nxt["cup"].id).count(),542)
            self.assertEqual(len(league_members(s,seasons(s,2025,"F")[1])),12)
            print("Filial disuelto:",old.name,"| sustituto:",new.name,"| participantes Copa 2026:",len(league_members(s,nxt["cup"])))
        engine.dispose()

if __name__=="__main__":unittest.main()
