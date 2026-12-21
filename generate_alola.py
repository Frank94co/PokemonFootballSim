"""Catálogo inicial acordado para la federación insular de Alola."""
import csv,json
from pathlib import Path
rows=[];names={}
def add(g,league,name,city,island,a,section=None,note=None):
    parent=names.get(section)
    r=dict(team_id=f"ALO-{g}-{sum(x['gender']==g for x in rows)+1:02}",name=name,gender=g,city=city,island=island,association=league,
        institution_id=parent["institution_id"] if parent else f"ALO-C-{len({x['institution_id'] for x in rows})+1:02}",
        institution_name=parent["institution_name"] if parent else name,section_type="women" if g=="F" else "men",
        team_type="first",cup_eligible=True,initial_attack=a,initial_defense=max(25,a-2),size="M" if a>=76 else "P",
        stadium=f"Campo municipal de {city}" if city not in ("Paraíso Æther","Avenida Royale") else f"Campo deportivo de {city}",
        history=note)
    rows.append(r);names[name]=r
for league,data in {
"Melemele":"""Hau'oli United FC|Hau'oli|86
Raichu SC|Hau'oli|82
Hau'oli Mariners|Hau'oli|76
Melemele Rovers|Hau'oli|71
Oricorio FC|Hau'oli|65
Hau'oli Athletic|Hau'oli|60
Lilii Kahunas FC|Lilii|57
Crabrawler SC|Lilii|48""",
"Akala":"""Kantai Sporting Club|Kantai|85
Konikoni FC|Konikoni|79
Lycanroc Athletic|Kantai|77
Tsareena SC|Kantai|72
Royal Avenue FC|Avenida Royale|69
Ohana Mudsdale FC|Ohana|62
Poni Seafarers FC|Aldea Marina|52
Æther FC|Paraíso Æther|70""",
"Ula-Ula":"""Malíe City FC|Malíe|84
Malíe Ninetales SC|Malíe|80
Ula-Ula Red Eagles|Malíe|73
Komala FC|Malíe|64
Malíe Rovers|Malíe|59
Po Town United|Po|45"""}.items():
    for line in data.splitlines():
        n,c,a=line.split("|")
        island={"Aldea Marina":"Poni","Paraíso Æther":"Paraíso Æther"}.get(c,league)
        note={"Poni Seafarers FC":"Único representante de Poni; adscrito a Akala.","Æther FC":"Club institucional adscrito a Akala; no utiliza Manalo como estadio propio.","Po Town United":"Proyecto de recuperación social tras el Equipo Skull."}.get(n)
        add("M",league,n,c,island,int(a),note=note)
for line in """Primarina FC|Hau'oli|Melemele|85
Kantai Sporting Women|Kantai|Akala|81|Kantai Sporting Club
Tsareena SC Women|Kantai|Akala|78|Tsareena SC
Malíe Ninetales Women|Malíe|Ula-Ula|76|Malíe Ninetales SC
Hau'oli United Women|Hau'oli|Melemele|71|Hau'oli United FC
Lurantis SC|Malíe|Ula-Ula|65""".splitlines():
    n,c,island,a,*p=line.split("|");add("F",island,n,c,island,int(a),section=p[0] if p else None)
assert len(rows)==28 and len({r['institution_id'] for r in rows})==24
Path("catalogo_alola.json").write_text(json.dumps({"region":"Alola","teams":rows},ensure_ascii=False,indent=2),encoding="utf8")
with open("catalogo_alola.csv","w",newline="",encoding="utf-8-sig") as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
