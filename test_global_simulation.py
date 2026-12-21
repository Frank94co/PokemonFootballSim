import os,tempfile,unittest
from pathlib import Path
from threading import Lock
from unittest.mock import patch
from fastapi import BackgroundTasks
from models import get_engine,init_db,get_session,Country,Match,MatchStatus,Season,FifpEdition
import global_simulation as gs

class GlobalTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.engine=get_engine("sqlite:///"+str(Path(self.tmp.name)/"test.db"))
        init_db(self.engine)
        self.lock=Lock()
        self.job=gs.GlobalJob(self.engine,None,self.lock)

    def tearDown(self):
        self.engine.dispose()
        self.tmp.cleanup()

    def test_order_and_rerun(self):
        calls=[]
        with patch.object(gs,"initialize",side_effect=lambda e,c,y:calls.append(("seed",c))), \
             patch.object(gs,"domestic",side_effect=lambda e,j,c,g,y,r:calls.append(("domestic",c,g))), \
             patch.object(gs.fifp,"run",side_effect=lambda s,k,g,y,seed:calls.append(("fifp",k,g,y))), \
             patch.object(gs,"close_course",side_effect=lambda e,c,g,y:calls.append(("close",c,g))):
            bg=BackgroundTasks()
            state=self.job.start(2025,42,bg)
            self.assertTrue(state["running"])
            self.assertEqual(state["total"],51)
            with self.assertRaises(ValueError):self.job.start(2025,42,BackgroundTasks())
            bg.tasks[0].func(*bg.tasks[0].args)
        self.assertEqual([x[0] for x in calls],["seed"]*9+["domestic"]*17+["fifp"]*6+["close"]*17)
        self.assertEqual(self.job.snapshot()["done"],51)
        self.assertEqual(self.job.snapshot()["status"],"completed")
        self.assertFalse(self.lock.locked())

    def test_error_unlock(self):
        with patch.object(gs,"initialize",side_effect=ValueError("prueba")):
            bg=BackgroundTasks()
            self.job.start(2025,42,bg)
            bg.tasks[0].func(*bg.tasks[0].args)
        self.assertEqual(self.job.snapshot()["status"],"error")
        self.assertEqual(self.job.snapshot()["error"],"prueba")
        self.assertFalse(self.lock.locked())

    def test_periodicity(self):
        import json
        with get_session(self.engine) as s:
            for g in gs.GENDERS:
                for k in ("clubs","worldcup","nations"):
                    s.add(FifpEdition(kind=k,gender=g,year=2026,payload=json.dumps({"year":2026})))
            s.commit()
            self.assertEqual(gs.international_plan(s,2027),[("clubs","M"),("clubs","F")])
            self.assertEqual(gs.international_plan(s,2026),[])
            with self.assertRaises(ValueError):gs.international_plan(s,2028)

    def test_alola_real_resume(self):
        gs.initialize(self.engine,"ALO",2025)
        gs.domestic(self.engine,None,"ALO","M",2025,lambda _:None)
        with get_session(self.engine) as s:
            first=s.query(Match).count()
            self.assertTrue(first>0)
        gs.domestic(self.engine,None,"ALO","M",2025,lambda _:None)
        with get_session(self.engine) as s:self.assertEqual(s.query(Match).count(),first)
        gs.close_course(self.engine,"ALO","M",2025)
        with get_session(self.engine) as s:second=s.query(Match).count()
        gs.close_course(self.engine,"ALO","M",2025)
        with get_session(self.engine) as s:self.assertEqual(s.query(Match).count(),second)

if __name__=="__main__":unittest.main()
