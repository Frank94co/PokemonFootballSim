"""Catalogue generator: stable IDs, explicit agreed clubs, generated regional depth."""
import json,csv,random
from pathlib import Path
from collections import Counter
from region_config import TESELIA
rng=random.Random(514)
areas=dict(zip(TESELIA.territories,TESELIA.districts));cityarea={c:a for a,cs in areas.items() for c in cs}
rows=[];names={}
def add(name,city,d,g="M",parent=None,section=None,attack=None,defense=None,project=None,manual=True,group=None,predecessor=None):
    a=cityarea[city];i=TESELIA.territories.index(a);ng,cap=TESELIA.sizes[g][d]
    choices=[1] if ng==1 else [i//2+1] if ng==4 else list(range(i*(ng//8)+1,(i+1)*(ng//8)+1))
    counts=Counter(r["group"] for r in rows if r["gender"]==g and r["division"]==d)
    gr=group or min(choices,key=lambda j:counts[j])
    assert gr in choices and counts[gr]<cap,(name,d,g,gr)
    tid=f"TES-{g}-{sum(r['gender']==g for r in rows)+1:03d}"
    linked=names[parent or section] if (parent or section) else None
    cid=linked["institution_id"] if linked else f"TES-C-{len({r['institution_id'] for r in rows})+1:04d}"
    size="G" if (attack or 0)>=80 else "M" if d<=3 or (attack or 0)>=60 else rng.choice(["P","P","M","S"])
    r=dict(team_id=tid,name=name,city=city,division=d,group=gr,territory=a,size=size,gender=g,
     parent_team_name=parent,institution_name=linked["institution_name"] if linked else name,
     cup_eligible=not parent,origin="manual" if manual else "generated",project=project,
     parent_team_id=linked["team_id"] if parent else None,team_type="reserve" if parent else "first",
     section_type="women" if g=="F" else "men",institution_id=cid,initial_attack=attack,initial_defense=defense,
     stadium="Municipal de Hormigón" if name=="Real Hormigón CF" else None,
     daylight_only=city=="Ladrillo",predecessor=predecessor)
    assert name not in names,name
    rows.append(r);names[name]=r
def rated(d,data,g="M"):
    for line in data.strip().splitlines():
      n,c,r,*section=line.split("|");a=int(r);add(n,c,d,g,section=section[0] if section else None,attack=a,defense=max(25,a-2))
def series(d,data,g="M"):
    for line in data.strip().splitlines():
      n,c,*parent=line.split("|");add(n,c,d,g,parent=parent[0] if parent else None)
rated(1,"""Porcelana FC|Porcelana|95
Atlético Hydreigon|Porcelana|90
Deportivo Zoroark|Porcelana|87
Unión Porcelana|Porcelana|82
Sporting Volcarona|Porcelana|78
Mayólica Athletic|Mayólica|91
Deportivo Braviary|Mayólica|86
CD Krookodile|Mayólica|81
Racing Mayólica|Mayólica|76
Real Caolín|Caolín|89
Deportivo Haxorus|Caolín|87
Atlético Druddigon|Caolín|78
Unión Samurott|Marga|88
Marga Mariners FC|Marga|83
Deportivo Excadrill|Fayenza|80
Athletic Fayenza|Fayenza|75
CD Simisage|Gres|72
Sporting Stoutland|Esmalte|73
Atlético Scolipede|Hormigón|74
FC Engobe|Engobe|71""")
add("Real Hormigón CF","Hormigón",2,attack=77,defense=76,project="histórico_en_descenso")
add("Aero Club Archeops","Loza",2,attack=83,defense=80,project="ambicioso_ascenso")
series(2,"""Porcelana FC B|Porcelana|Porcelana FC
Deportivo Zweilous|Porcelana|Atlético Hydreigon
Atlético Bisharp|Porcelana
CD Victini|Porcelana
Universidad de Porcelana|Porcelana
Mayólica Athletic B|Mayólica|Mayólica Athletic
Deportivo Zebstrika|Mayólica
Unión Mayólica|Mayólica
Real Caolín B|Caolín|Real Caolín
Deportivo Fraxure|Caolín|Deportivo Haxorus
SD Serperior|Caolín
Unión Krokorok|Mayólica|CD Krookodile
Deportivo Conkeldurr|Fayenza
Atlético Ferrothorn|Fayenza
Sporting Carracosta|Marga
CD Unfezant|Loza
Unión Escavalier|Esmalte
Deportivo Darmanitan|Gres""")
add("Atlético Emboar","Engobe",3,attack=81,defense=76,project="ambicioso_ascenso")
add("Sporting Vidriera","Vidriera",3,attack=76,defense=77)
add("Atlético Chandelure","Terracota",4,attack=73,defense=71,project="ambicioso_ascenso")
add("CD Concordia","Fayenza",5,attack=53,defense=56,project="reinserción_social")
add("Unión Deportiva Nueva Teja","Teja",6,attack=49,defense=47,project="refundación",predecessor="Real Club Deportivo Teja")
series(3,"""Deportivo Zoroark B|Porcelana|Deportivo Zoroark
Unión Porcelana B|Porcelana|Unión Porcelana
Deportivo Braviary B|Mayólica|Deportivo Braviary
Racing Mayólica B|Mayólica|Racing Mayólica
Unión Samurott B|Marga|Unión Samurott
Deportivo Excadrill B|Fayenza|Deportivo Excadrill
Atlético Scolipede B|Hormigón|Atlético Scolipede
FC Engobe B|Engobe|FC Engobe
Universidad de Caolín|Caolín
Universidad de Loza|Loza""")
series(4,"""Aero Club Archeops B|Loza|Aero Club Archeops
Sporting Volcarona B|Porcelana|Sporting Volcarona
Atlético Druddigon B|Caolín|Atlético Druddigon
Marga Mariners B|Marga|Marga Mariners FC
Athletic Fayenza B|Fayenza|Athletic Fayenza
Real Hormigón B|Hormigón|Real Hormigón CF
Porcelana FC C|Porcelana|Porcelana FC B
Deportivo Deino|Porcelana|Deportivo Zweilous
Mayólica Athletic C|Mayólica|Mayólica Athletic B
Real Caolín C|Caolín|Real Caolín B
Deportivo Axew|Caolín|Deportivo Fraxure
Unión Sandile|Mayólica|Unión Krokorok
Sporting Puente Villa|Puente Villa
Deportivo Accelgor|Ambiguo
Sporting Tranquill|Lujoso
Unión del Valle|Eindoak
Atlético Eelektross|Pueblo Mayólica""")
series(5,"""Deportivo Zorua B|Porcelana|Deportivo Zoroark B
Deportivo Braviary C|Mayólica|Deportivo Braviary B
Unión Samurott C|Marga|Unión Samurott B
Deportivo Excadrill C|Fayenza|Deportivo Excadrill B
Deportivo Sawsbuck|Puente Villa
CD Escavalier de Astilbe|Astilbe
Deportivo Golurk|Eindoak
CD Gigalith|Tiropiedra""")
for n in ["UD Ladrillo","CD Cubchoo","Atlético Muralla"]:add(n,"Ladrillo",6,attack=28+rng.randrange(6),defense=28+rng.randrange(6))
series(6,"Unión del Puente|Puente Villa")
# fill males before sections so institutional IDs can be linked.
prefixes=["CD","Atlético","Unión","Sporting","Racing","Deportivo","Gimnástica","Cultural","Recreativo","AFC","FC","UD","AS","SD"]
themes=["Horizonte","Aurora","Estrella","Montaña","Amanecer","Esperanza","Victoria","Concordia","Cometa","Unión","Juventud","Sol","Luna","Alborada","Olímpico","Renacer","Trébol","Fénix","Bravura","Norte","Cordillera","Olimpia","Altavista","Centenario","Real","Central","Hércules","Granito","Mirador","Pioneros","Río","Valle","Águila","Halcones","Lago","Viento","Mar","Torre","Bosque"]
def fill(g):
 for d,(ng,cap) in TESELIA.sizes[g].items():
  for gr in range(1,ng+1):
   idx=[i for i in range(8) if (ng==1 or (i//2+1==gr if ng==4 else i*(ng//8)+1<=gr<=(i+1)*(ng//8)))]
   cities=[c for i in idx for c in list(areas.values())[i] if c!="Ladrillo"]
   while sum(r["gender"]==g and r["division"]==d and r["group"]==gr for r in rows)<cap:
    c=rng.choice(cities);n=f"{rng.choice(prefixes)} {rng.choice(themes)} de {c}"+(" Femenino" if g=="F" else "")
    if n in names:continue
    add(n,c,d,g,manual=False,group=gr)
fill("M")
rated(1,"""Mayólica Queens FC|Mayólica|95
Deportivo Lilligant|Fayenza|94
Atlético Mienshao|Mayólica|92
Unión Femenina de Fayenza|Fayenza|90
Mayólica Athletic Femenino|Mayólica|88|Mayólica Athletic
Sporting Cinccino|Fayenza|86
Deportivo Leavanny|Mayólica|85
Deportivo Excadrill Femenino|Fayenza|83|Deportivo Excadrill
Deportivo Meloetta|Porcelana|82
Porcelana Stars FC|Porcelana|81
Atlético Hydreigon Femenino|Porcelana|79|Atlético Hydreigon
CD Emolga|Mayólica|77
Real Caolín Femenino|Caolín|76|Real Caolín
Atlético Serperior|Caolín|75
Unión Samurott Femenino|Marga|74|Unión Samurott
Deportivo Audino|Gres|73
Sporting Scolipede Femenino|Hormigón|72
CD Swanna|Esmalte|71""","F")
add("Aero Club Archeops Femenino","Loza",2,"F",section="Aero Club Archeops",attack=85,defense=82,project="ambicioso_ascenso")
add("Porcelana FC Femenino","Porcelana",2,"F",section="Porcelana FC",attack=68,defense=66)
series(2,"""Mayólica Queens B|Mayólica|Mayólica Queens FC
Deportivo Petilil|Fayenza|Deportivo Lilligant
CD Mienfoo|Mayólica|Atlético Mienshao
Universidad de Mayólica|Mayólica
Universidad de Fayenza|Fayenza
Deportivo Minccino|Fayenza|Sporting Cinccino
Atlético Gothitelle|Porcelana
Deportivo Whimsicott|Porcelana
Sporting Roselia|Esmalte
Atlético Ducklett|Loza
Deportivo Frillish|Marga
SD Sawsbuck|Caolín
Atlético Zorua|Gres
Unión Vidriera Femenina|Vidriera""","F")
add("Universidad de Porcelana Femenino","Porcelana",2,"F",section="Universidad de Porcelana")
add("Real Hormigón Femenino","Hormigón",2,"F",section="Real Hormigón CF")
series(3,"""Unión Femenina de Fayenza B|Fayenza|Unión Femenina de Fayenza
Mayólica Athletic Femenino B|Mayólica|Mayólica Athletic Femenino
Deportivo Excadrill Femenino B|Fayenza|Deportivo Excadrill Femenino
Deportivo Leavanny B|Mayólica|Deportivo Leavanny
Deportivo Meloetta B|Porcelana|Deportivo Meloetta
Porcelana Stars B|Porcelana|Porcelana Stars FC
Atlético Hydreigon Femenino B|Porcelana|Atlético Hydreigon Femenino
Real Caolín Femenino B|Caolín|Real Caolín Femenino
Atlético Serperior B|Caolín|Atlético Serperior""","F")
series(4,"""Aero Club Archeops Femenino B|Loza|Aero Club Archeops Femenino
Unión Samurott Femenino B|Marga|Unión Samurott Femenino
CD Emolga B|Mayólica|CD Emolga
Deportivo Audino B|Gres|Deportivo Audino
CD Swanna B|Esmalte|CD Swanna
Mayólica Queens C|Mayólica|Mayólica Queens B
Deportivo Lilligant C|Fayenza|Deportivo Petilil
Atlético Mienshao C|Mayólica|CD Mienfoo""","F")
series(5,"""Mayólica Athletic Femenino C|Mayólica|Mayólica Athletic Femenino B
Unión Femenina de Fayenza C|Fayenza|Unión Femenina de Fayenza B
Deportivo Leavanny C|Mayólica|Deportivo Leavanny B
Deportivo Meloetta C|Porcelana|Deportivo Meloetta B
Porcelana Stars C|Porcelana|Porcelana Stars B""","F")
add("UD Ladrillo Femenino","Ladrillo",6,"F",section="UD Ladrillo",attack=29,defense=27)
add("CD Cubchoo Femenino","Ladrillo",6,"F",section="CD Cubchoo",attack=28,defense=26)
# 40 female first teams belong to M institutions; select other unique institutions.
male_clubs={r["institution_id"] for r in rows if r["gender"]=="M"}
def shared_count():return sum(r["gender"]=="F" and not r["parent_team_id"] and r["institution_id"] in male_clubs for r in rows)
used={r["institution_id"] for r in rows if r["gender"]=="F"}
for m in [r for r in rows if r["gender"]=="M" and not r["parent_team_id"]]:
 if shared_count()>=40:break
 if m["institution_id"] in used or m["city"]=="Ladrillo":continue
 d=max(3,m["division"]);ng,cap=TESELIA.sizes["F"][d];i=TESELIA.territories.index(m["territory"])
 possible=[i//2+1] if ng==4 else list(range(i*(ng//8)+1,(i+1)*(ng//8)+1))
 counts=Counter(r["group"] for r in rows if r["gender"]=="F" and r["division"]==d)
 if min(counts[x] for x in possible)>=cap:continue
 n=m["name"]+" Femenino"
 if n in names:continue
 add(n,m["city"],d,"F",section=m["name"]);used.add(m["institution_id"])
fill("F")
for g,divs in TESELIA.sizes.items():
 for d,(ng,cap) in divs.items():
  assert Counter(r["group"] for r in rows if r["gender"]==g and r["division"]==d)=={i:cap for i in range(1,ng+1)}
 for r in [x for x in rows if x["gender"]==g and x["parent_team_id"]]:
  p=names[r["parent_team_name"]];assert p["gender"]==g and p["division"]<r["division"] and p["institution_id"]==r["institution_id"]
 print(g,Counter("C" if names[r["parent_team_name"]]["parent_team_id"] else "B" for r in rows if r["gender"]==g and r["parent_team_id"]))
assert shared_count()==40
assert len(rows)==1540 and len({r["institution_id"] for r in rows})==1444
Path("catalogo_teselia.json").write_text(json.dumps({"region":"Teselia","teams":rows},ensure_ascii=False,indent=2),encoding="utf8")
with open("catalogo_teselia.csv","w",newline="",encoding="utf-8-sig") as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
