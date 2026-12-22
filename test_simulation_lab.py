import json, os, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
from simulation_lab import execute, validate, csv_text

class SimulationLabTests(unittest.TestCase):
    def test_limits(self):
        with self.assertRaises(ValueError):validate("ALL",3,1,2026,web=True)
        with self.assertRaises(ValueError):validate("ALO",10,3,2026,web=True)
        self.assertEqual(validate("JHT",50,1,2026)["seasons"],50)
    def test_isolated_two_seasons(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            main=root/"main.db"
            main.write_bytes(b"do-not-touch")
            with patch.dict(os.environ,{"FOOTBALL_DB_URL":"sqlite:///"+str(main)}):
                report=execute(validate("ALO",2,1,2026),root/"result",timeout=120)
            self.assertEqual(report["status"],"completed",str(report))
            self.assertEqual(main.read_bytes(),b"do-not-touch")
            self.assertEqual([x["year"] for x in report["runs"][0]["seasons"]],[2025,2026])
            for season in report["runs"][0]["seasons"]:
                self.assertEqual({r["gender"] for r in season["categories"]},{"M","F"})
                self.assertEqual(sum(season["checks"].values()),0)
                self.assertTrue(season["champions"])
            self.assertIn("cash_median",csv_text(report))
            self.assertFalse(list((root/"result").glob("*.sqlite")))
    def test_route_and_validation(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from laboratory_api import router_laboratory
        app=FastAPI();app.include_router(router_laboratory())
        client=TestClient(app)
        self.assertEqual(client.get("/fifp/laboratorio").status_code,200)
        self.assertEqual(client.post("/api/laboratory",json={"region":"ALL","seasons":50}).status_code,422)
        self.assertEqual(client.get("/api/laboratory/no-token").status_code,404)
        with patch.dict(os.environ,{"FIFP_LAB_ENABLED":"0"}):
            self.assertEqual(client.post("/api/laboratory",json={}).status_code,503)

if __name__=="__main__":unittest.main()
