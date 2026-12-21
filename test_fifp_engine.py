import unittest,random
from fifp_engine import *
class TestEngine(unittest.TestCase):
 def domestic(self,g,year):
    data={}
    for i,c in enumerate(REGIONS):
        ts=[dict(id=(i+1)*100+j,name=f"{c}-{g}-{j}",region=c,attack=92-j,defense=90-j) for j in range(18)]
        data[c]={"ranked":ts,"cup":ts[14],"eligible":ts,"season":str(year-1)}
    return data
 def test_club_two_seasons(self):
    for g in ("M","F"):
        a=simulate_clubs(g,2026,self.domestic(g,2026),[],123)
        b=simulate_clubs(g,2027,self.domestic(g,2027),[a],124)
        self.assertEqual(a,simulate_clubs(g,2026,self.domestic(g,2026),[],123))
        self.assertEqual(len(b["tournaments"]["SC"]["matches"]),1)
        for p in (a,b):
            seen=set()
            for k in KEYS[g]:
                t=p["tournaments"][k];n=32 if g=="M" else 24
                ids={x["id"] for x in t["entrants"]};self.assertEqual(len(ids),n);self.assertFalse(ids&seen);seen|=ids
                self.assertEqual(len(t["matches"]),125 if g=="M" else 101)
                self.assertEqual(len(t["groups"]),n//4)
                byid={x["id"]:x for x in t["entrants"]}
                for group in t["groups"].values():self.assertEqual(len({byid[i]["region"] for i in group}),4)
                r16=[m for m in t["matches"] if m["stage"]=="Octavos" and m["leg"]==1];self.assertEqual(len(r16),8)
                groupof={x:k for k,ts in t["groups"].items() for x in ts}
                self.assertTrue(all(groupof[m["home"]]!=groupof[m["away"]] for m in r16))
            self.assertEqual(len(seen),96 if g=="M" else 48)
        for k in ("CL","IL"):
            self.assertIn(a["tournaments"][k]["champion"],[x["id"] for x in b["tournaments"]["CL"]["entrants"]])
        if g=="M":self.assertIn(a["tournaments"]["CO"]["champion"],[x["id"] for x in b["tournaments"]["IL"]["entrants"]])
        self.assertTrue(all(x in b["contribution"] for x in REGIONS))
 def test_nations_world(self):
    for g in ("M","F"):
        teams=[dict(id=c,region=c,name=REGIONS[c],attack=90-i,defense=89-i) for i,c in enumerate([c for l in NATIONS[g] for c in l])]
        w=simulate_worldcup(g,2026,teams,7);t=w["tournaments"]["WC"]
        self.assertEqual(len(t["matches"]),12);self.assertIn(t["champion"],REGIONS)
        self.assertEqual(len(t["groups"]),3)
        n=simulate_nations(g,2026,teams,None,12);t=n["tournaments"]["NL"]
        self.assertEqual(len(t["matches"]),18)
        self.assertEqual(n["next_leagues"][0][2],t["tables"]["B"][0]["id"])
        n2=simulate_nations(g,2028,teams,n,13)
        self.assertEqual(list(n2["tournaments"]["NL"]["groups"].values()),n["next_leagues"])
if __name__=="__main__":unittest.main()
