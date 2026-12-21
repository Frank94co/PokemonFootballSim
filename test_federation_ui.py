"""Integration checks for the shared navigation and independent palettes."""
import os, tempfile, unittest
from pathlib import Path
from html.parser import HTMLParser
from ui_theme import FEDERATIONS

class Inspect(HTMLParser):
    def __init__(self,html):
        super().__init__(); self.body={}; self.headers=0; self.current=[]; self.switch=[]; self.options=[];self.css=[]; self.in_switch=False; self.feed(html)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="body":self.body=a
        if tag=="header" and a.get("class")=="fed-header":self.headers+=1
        if tag=="a" and a.get("aria-current")=="page":self.current.append(a["href"])
        if tag=="select" and a.get("aria-label")=="Cambiar de federación":self.in_switch=True
        if tag=="option" and self.in_switch:
            self.options.append(a["value"])
            if "selected" in a:self.switch.append(a["value"])
        if tag=="link" and a.get("rel")=="stylesheet":self.css.append(a["href"])
    def handle_endtag(self,tag):
        if tag=="select":self.in_switch=False

class FederationUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        os.environ["FOOTBALL_DB_URL"]="sqlite:///"+str(Path(cls.tmp.name)/"ui.db")
        import api
        from fastapi.testclient import TestClient
        cls.client=TestClient(api.app);cls.api=api
    @classmethod
    def tearDownClass(cls):
        cls.api.engine.dispose();cls.tmp.cleanup()
    def test_all_routes_share_header_and_style(self):
        styles=set()
        expected=[r[1] for r in FEDERATIONS.values()]
        for key,row in FEDERATIONS.items():
            with self.subTest(region=key):
                response=self.client.get(row[1]);self.assertEqual(response.status_code,200)
                h=Inspect(response.text)
                self.assertEqual(h.body["data-federation"],key)
                self.assertIn(row[4],h.body["style"])
                self.assertIn(row[6],h.body["style"])
                self.assertEqual(h.headers,1)
                self.assertEqual(h.current,[row[1]])
                self.assertEqual(h.switch,[row[1]])
                self.assertEqual(h.options,expected)
                self.assertTrue(any(url.split("?",1)[0]=="/assets/federation.css" for url in h.css))
                self.assertNotIn("FEDERATION_HEADER",response.text)
                styles.add(h.body["style"])
        self.assertEqual(len(styles),10)
    def test_ui_assets_and_johto_controls(self):
        r=self.client.get("/assets/federation.css")
        self.assertEqual(r.status_code,200)
        self.assertIn("mc-hero",r.text)
        self.assertIn("@media(max-width:700px)",r.text)
        johto=self.client.get("/").text
        for id in ["johto-gender","johto-year","johto-division","main-nav"]:
            self.assertIn(id,johto)
        self.assertNotIn("fonts.googleapis.com",johto)
        stats=self.client.get("/api/status").json()
        self.assertEqual([stats["teams_m"],stats["teams_f"],stats["reserves_m"]],[0,0,0])
    def test_text_contrast(self):
        def luminance(h):
            vals=[int(h[i:i+2],16)/255 for i in (1,3,5)]
            return sum(w*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for x,w in zip(vals,[.2126,.7152,.0722]))
        for row in FEDERATIONS.values():
            for color in (row[4],row[7]):
                self.assertGreaterEqual(1.05/(luminance(color)+.05),4.5)

if __name__=="__main__":unittest.main()
