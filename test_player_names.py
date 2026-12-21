import random
import sqlite3
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from models import Country, Team, Player, get_engine, get_session, init_db
from seed_johto import make_players
from seed_femenino import make_players_f
from player_names import *
from migrate_player_names import migrate


class RegionalNamesTest(unittest.TestCase):
    def test_all_regions_and_both_genders(self):
        for code, pool in POOLS.items():
            for gender, factory in (("M", lambda t: make_players(t, 1)), ("F", make_players_f)):
                with self.subTest(code=code, gender=gender):
                    t = Team(country=Country(code=code, name=REGION_NAMES[code]), gender=gender)
                    squad = factory(t)
                    self.assertEqual(len(squad), 25)
                    self.assertEqual(len({p.full_name for p in squad}), 25)
                    allowed = set(pool.male if gender == "M" else pool.female)
                    if code == "ALO":
                        allowed.update(AMERICAN.male if gender == "M" else AMERICAN.female)
                    for p in squad:
                        self.assertIn(p.first_name, allowed)
                        self.assertEqual(p.nationality, REGION_NAMES[code])
                        if code not in ("PAL", "ALO"):
                            self.assertIn(p.last_name, pool.surnames)

    def test_alola_mix_and_paldea_double(self):
        rng = random.Random(18)
        names = [generate_name("ALO", "F", rng=rng) for _ in range(5000)]
        share = sum(n[0] in HAWAIIAN.female for n in names) / len(names)
        self.assertTrue(.77 < share < .86, share)
        names = [generate_name("PAL", "M", rng=rng) for _ in range(2000)]
        single = sum(n[1] in SPANISH.surnames for n in names) / len(names)
        self.assertTrue(.60 < single < .70, single)
        self.assertIn("Élodie", FRENCH.female)
        self.assertIn("Iñaki", SPANISH.male)
        self.assertIn("O'Neill", BRITISH.surnames)

    def test_unknown_region_fails(self):
        with self.assertRaises(ValueError):
            generate_name("XYZ", "M")

    def test_voluntary_migration(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "save.db"
            engine = get_engine("sqlite:///" + str(path))
            init_db(engine)
            with get_session(engine) as s:
                a = Team(country=Country(code="JHT",name="Johto"),name="Example",gender="M")
                b = Team(country=Country(code="KAL",name="Kalos"),name="Example F",gender="F")
                p = Player(team=a,first_name="Felipe",last_name="Vargas",overall=79,nationality="Johto")
                q = Player(team=b,first_name="Catalina",last_name="Gómez",overall=81,nationality="Kalos")
                custom = Player(team=b,first_name="Élodie",last_name="Martin",nationality="Kalos")
                free = Player(first_name="Jhon",last_name="Perea",nationality="Galar",is_active=False)
                s.add_all([p,q,custom,free]);s.commit()
                ids = [x.id for x in (p,q,custom,free)]
            engine.dispose()
            self.assertEqual(migrate(path)[0], 3)
            with sqlite3.connect(path) as c:
                self.assertEqual(c.execute("SELECT first_name FROM players WHERE id=?", (ids[0],)).fetchone()[0], "Felipe")
            count, backup = migrate(path, True)
            self.assertEqual(count, 3)
            self.assertTrue(backup.exists())
            with sqlite3.connect(backup) as c:
                self.assertEqual(c.execute("SELECT first_name FROM players WHERE id=?", (ids[0],)).fetchone()[0], "Felipe")
            with sqlite3.connect(path) as c:
                p = c.execute("SELECT first_name,last_name,overall FROM players WHERE id=?", (ids[0],)).fetchone()
                self.assertIn(p[0], JAPANESE.male)
                self.assertEqual(p[2], 79)
                self.assertEqual(c.execute("SELECT first_name FROM players WHERE id=?", (ids[2],)).fetchone()[0], "Élodie")
                self.assertIn(c.execute("SELECT first_name FROM players WHERE id=?", (ids[3],)).fetchone()[0], BRITISH.male)
            self.assertEqual(migrate(path, True), (0,None))


if __name__ == "__main__":
    unittest.main()
