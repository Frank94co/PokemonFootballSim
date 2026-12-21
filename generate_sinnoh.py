"""Deterministic initial catalogue (all football institutions are fictional)."""
import json,csv,random
from pathlib import Path
from collections import Counter
from region_config import SINNOH
rng=random.Random(413)
areas=dict(zip(SINNOH.territories,SINNOH.districts))
cityarea={c:a for a,cs in areas.items() for c in cs}
def side(city):return "W" if list(areas).index(cityarea[city])<4 else "E"
rows=[];names={}
def add(name,city,d,g="M",parent=None,section=None,size="M",attack=None,defense=None,project=None,manual=True):
    a=cityarea[city];i=list(areas).index(a);s=side(city)
    ng,cap=SINNOH.sizes[g][d]
    choices=[1] if d==1 else list(range(i*ng//8+1,(i+1)*ng//8+1)) if ng>=8 else [i*ng//8+1]
    counts=Counter(r["group"] for r in rows if r["gender"]==g and r["division"]==d)
    group=min(choices,key=lambda j:counts[j])
    assert counts[group]<cap,(name,d,g,group)
    tid=f"SIN-{g}-{sum(r['gender']==g for r in rows)+1:03d}"
    linked=names[parent or section] if (parent or section) else None
    cid=linked["institution_id"] if linked else f"SIN-C-{len({r['institution_id'] for r in rows})+1:03d}"
    r=dict(team_id=tid,name=name,city=city,division=d,group=group,territory=a,side=s,size=size,gender=g,
       parent_team_name=parent,institution_name=linked["institution_name"] if linked else name,
       cup_eligible=not parent,origin="manual" if manual else "generated",project=project,
       parent_team_id=linked["team_id"] if parent else None,team_type=("reserve" if parent else "first"),
       section_type="women" if g=="F" else "men",institution_id=cid,initial_attack=attack,initial_defense=defense,
       stadium="Municipal de la Ventisca" if name=="CD Abomasnow de Puntaneva" else None,
       surface="artificial" if city=="Puntaneva" else "natural")
    assert name not in names,name
    rows.append(r);names[name]=r
def series(d,data,g="M"):
    for line in data.strip().splitlines():
        n,c,*rest=line.split("|");add(n,c,d,g,**(dict(parent=rest[0]) if rest else {}))
for name,city,r in [
("Club Atlético Jubileo","Jubileo",92),("Deportivo Luxray","Jubileo",87),("Unión Deportiva Jubileo","Jubileo",78),
("Real Canal","Canal",83),("Sporting Empoleon","Canal",78),("Athletic Vetusta","Vetusta",79),("Deportivo Roserade","Vetusta",73),("CD Minero de Pirita","Pirita",70),
("Real Corazón","Corazón",92),("Atlético Lucario","Corazón",89),("Sociedad Deportiva Corazón","Corazón",76),("Racing Corazón","Corazón",74),
("Deportivo Garchomp","Rocavelo",85),("Unión Rocavelo","Rocavelo",74),("Atlético Electivire","Marina",81),("FC Marina","Marina",73),
("Deportivo Croagunk","Pradera",70),("CD Abomasnow de Puntaneva","Puntaneva",72)]:
    add(name,city,1,size="G" if r>=79 else "M",attack=r,defense=max(65,r-2))
series(2,"""FC Jubileo|Jubileo
Real Unión Jubileo|Jubileo
CD Luxio|Jubileo|Deportivo Luxray
Atlético Canal|Canal
Sporting Prinplup|Canal|Sporting Empoleon
Unión Vetusta|Vetusta
CD Torterra|Vetusta
Racing Pirita|Pirita
UD Rampardos|Pirita
Deportivo Aromaflor|Aromaflor
FC Hojaverde|Hojaverde
Atlético Arena|Arena
Real Álamos|Álamos
CD Darkrai|Álamos
Unión Glaceon|Puntaneva
Atlético Phione|Chocovine
SD Blissey|Corazón
Real Corazón B|Corazón|Real Corazón
CD Togekiss|Corazón
Gimnástica Corazón|Corazón
Atlético Gallade|Corazón
Sporting Rocavelo|Rocavelo
Deportivo Gabite|Rocavelo|Deportivo Garchomp
CD Weavile|Rocavelo
Real Marina|Marina
Unión Magnezone|Marina
Deportivo Floatzel|Pradera
Atlético Pradera|Pradera
CD Sosiego|Sosiego
Real Caelestis|Caelestis
UD Majolica|Majolica
Atlético Amanecer|Amanecer""")
add("Atlético Infernape","Pirita",3,size="G",attack=79,defense=74,project="ambicioso_ascenso")
add("Sporting Staraptor","Sosiego",3,size="G",attack=77,defense=76,project="ambicioso_ascenso")
series(3,"""CD Froslass|Puntaneva
Unión Mismagius|Corazón
CF Dialga|Álamos
CA Jubileo B|Jubileo|Club Atlético Jubileo
Atlético Lucario B|Corazón|Atlético Lucario
Atlético Electabuzz|Marina|Atlético Electivire
Real Canal B|Canal|Real Canal""")
series(4,"""Deportivo Palkia|Álamos
Atlético Hippowdon|Rocavelo
SD Chansey|Corazón|SD Blissey
Deportivo Vespiquen|Aromaflor
CD Shinx|Jubileo|CD Luxio
Sporting Piplup|Canal|Sporting Prinplup
Deportivo Gible|Rocavelo|Deportivo Gabite
Real Corazón C|Corazón|Real Corazón B""")
series(5,"""CD Shaymin|Aromaflor
Unión Snover|Refugio
Deportivo Finneon|Canal
Sporting Manaphy|Chocovine
Atlético Elekid|Marina|Atlético Electabuzz""")
series(6,"SD Happiny|Corazón|SD Chansey")
for n,c,p in [
("Deportivo Gardevoir","Corazón",None),("Real Corazón Femenino","Corazón","Real Corazón"),
("Sporting Lopunny","Corazón",None),("CD Froslass Femenino","Puntaneva","CD Froslass"),
("CA Jubileo Femenino","Jubileo","Club Atlético Jubileo"),("Atlético Pachirisu","Jubileo",None),
("Unión Sinnohana","Jubileo",None),("Real Canal Femenino","Canal","Real Canal"),("Deportivo Lumineon","Canal",None),
("Atlético Leafeon","Vetusta",None),("Deportivo Garchomp Femenino","Rocavelo","Deportivo Garchomp"),
("Sporting Mismagius","Rocavelo",None),("Atlético Glaceon","Marina",None),("Deportivo Cherrim","Aromaflor",None)]:
    add(n,c,1,"F",section=p,size="G" if n in ("Deportivo Gardevoir","Sporting Lopunny","Atlético Pachirisu","CD Froslass Femenino") else "M")
prefixes=["CD","Atlético","Unión","Sporting","Racing","Deportivo","Gimnástica","Cultural","Recreativo","AFC","FC","UD","AS","SD"]
themes=["Horizonte","Aurora","Estrella","Montaña","Amanecer","Esperanza","Victoria","Concordia","Cometa","Unión","Juventud","Sol","Luna","Alborada","Olímpico","Renacer","Trébol","Fénix","Bravura","Norte","Cordillera","Olimpia","Altavista","Centenario","Real","Central","Hércules","Granito","Mirador","Pioneros","Río","Valle","Águila","Halcones","Lago","Viento","Mar","Torre","Bosque"]
for g,divs in SINNOH.sizes.items():
 for d,(ng,cap) in divs.items():
  for group in range(1,ng+1):
   # choose cities from the relevant area; initial groups below D3 stay close to home.
   indexes=[i for i in range(8) if (i*ng//8+1==group if ng<8 else i*ng//8+1<=group<=(i+1)*ng//8)]
   if d==1: indexes=list(range(8))
   cities=[c for i in indexes for c in list(areas.values())[i]]
   while sum(r["gender"]==g and r["division"]==d and r["group"]==group for r in rows)<cap:
    c=rng.choice(cities)
    n=f"{rng.choice(prefixes)} {rng.choice(themes)} de {c}"+(" Femenino" if g=="F" else "")
    if n in names:continue
    # add() balances among subgroups. Force this group by setting chosen group after generic assignment.
    # pick cities compatible with group, then override (counts in sibling groups cannot exceed cap).
    a=cityarea[c];counts=Counter(r["group"] for r in rows if r["gender"]==g and r["division"]==d)
    add(n,c,d,g,size=rng.choice(["P","P","M","S"] if d>=4 else ["M","S"]),manual=False)
    rows[-1]["group"]=group
assert len(rows)==864
assert len({r["institution_id"] for r in rows})==864-sum(bool(r["parent_team_id"]) for r in rows)-5
for g,divs in SINNOH.sizes.items():
 for d,(ng,cap) in divs.items():
  assert Counter(r["group"] for r in rows if r["gender"]==g and r["division"]==d)=={i:cap for i in range(1,ng+1)}
for r in rows:
 if r["parent_team_id"]:assert names[r["parent_team_name"]]["division"]<r["division"]
Path("catalogo_sinnoh.json").write_text(json.dumps({"region":"Sinnoh","teams":rows},ensure_ascii=False,indent=2),encoding="utf8")
with open("catalogo_sinnoh.csv","w",newline="",encoding="utf-8-sig") as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print(len(rows),len({r["institution_id"] for r in rows}),sum(bool(r["parent_team_id"]) for r in rows))
