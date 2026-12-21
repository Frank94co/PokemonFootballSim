"""Catálogo Kalos: equipos acordados y profundidad territorial reproducible."""
import json,csv,random
from pathlib import Path
from collections import Counter
from region_config import KALOS
rng=random.Random(615)
FR=dict(zip(("Luminalia","Novarte","Boceto","Acuarela","Vánitas","Odisea","Relieve","Petroglifo","Calanthe","Salinas","Yantra","Témpera","Crómlech","Laguna","Romantis","Fresco","Fluxus","Fractal","Mosaico","Batik","Florida","Gloria"),
("Illumis","Neuvartault","Bourg Croquis","Quarellis","Fort-Vanitas","Village de l’Odyssée","Relifac-le-Haut","Roche-sur-Gliffe","Florenville","Balsamique","Yantreizh","Port Tempères","Cromlac'h","Lagonville","Romant-sous-Bois","La Frescale","Flusselles","Auffrac-les-Congères","Mozheim","Batisques","Fleurville","Laurier-Ville")))
ANIME={"Odisea":"Neuvartault–Illumis","Calanthe":"Relifac-le-Haut–Cromlac'h","Salinas":"Relifac-le-Haut–Cromlac'h","Laguna":"Yantreizh–Port Tempères","Florida":"Mozheim–Auffrac-les-Congères","Gloria":"Mozheim–Auffrac-les-Congères"}
areas=dict(zip(KALOS.territories,KALOS.districts))
cityarea={c:a for a,cs in areas.items() for c in cs};rows=[];names={}
def groups(i,ng):
    if ng==1:return [1]
    if ng==3:return [i//2+1]
    w=ng//6
    return list(range(i*w+1,(i+1)*w+1))
def add(name,city,d,g="M",parent=None,section=None,attack=None,defense=None,project=None,manual=True,group=None,predecessor=None,note=None,owner=None):
    a=cityarea[city];i=KALOS.territories.index(a);ng,cap=KALOS.sizes[g][d]
    opts=groups(i,ng);cnt=Counter(r["group"] for r in rows if r["gender"]==g and r["division"]==d)
    gr=group or min(opts,key=lambda j:cnt[j]);assert gr in opts and cnt[gr]<cap,(name,d,g,gr)
    linked=names[parent or section] if parent or section else None
    size="G" if (attack or 0)>=82 else "M" if d<=3 or (attack or 0)>=60 else rng.choice(["P","P","M","S"])
    if attack is None:attack=rng.randint({1:70,2:60,3:55,4:46,5:37,6:28}[d],{1:82,2:77,3:72,4:63,5:55,6:47}[d])
    r=dict(team_id=f"KAL-{g}-{sum(r['gender']==g for r in rows)+1:03}",name=name,city=city,city_fr=FR[city],division=d,group=gr,territory=a,size=size,gender=g,parent_team_name=parent,
    institution_name=linked["institution_name"] if linked else name,cup_eligible=not parent,origin="manual" if manual else "generated",project=project,parent_team_id=linked["team_id"] if parent else None,team_type="reserve" if parent else "first",section_type="women" if g=="F" else "men",institution_id=linked["institution_id"] if linked else f"KAL-C-{len({r['institution_id'] for r in rows})+1:04}",initial_attack=attack,initial_defense=defense if defense is not None else max(25,attack-2),stadium=f"Stade municipal de {FR[city]}",predecessor=predecessor,history=note,owner=owner,
    location_origin="anime" if city in ANIME else "games",territorial_cup_eligible=not parent and d>=(4 if g=="M" else 3))
    assert name not in names,name
    rows.append(r);names[name]=r
def rated(d,data,g="M"):
 for line in data.strip().splitlines():
    n,c,r,*link=line.split("|");kw={}
    if link:
        key,v=link[0].split(":",1);kw[key]=v
    add(n,c,d,g,attack=int(r),**kw)
rated(1,"""Étoile d'Illumis FC|Luminalia|95
Olympique de Batisques|Batik|90
AS Florges Romant-sous-Bois|Romantis|89
AS Greninja Illumis|Luminalia|87
Stade Aegislash Flusselles|Fluxus|86
Racing Talonflame Relifac|Relieve|83
Union Sportive de Yantreizh|Yantra|82
Racing Club d'Illumis|Luminalia|81
Stade Romant-sous-Bois|Romantis|80
Racing Goodra Romant-sous-Bois|Romantis|78
Sporting Noivern Flusselles|Fluxus|77
FC Batisques|Batik|76
Olympique de Port Tempères|Témpera|75
AS Hawlucha Yantreizh|Yantra|74
Union Illumis|Luminalia|73
Stade de Relifac-le-Haut|Relieve|72
AS Avalugg Auffrac|Fractal|71
FC Heliolisk Illumis|Luminalia|70""")
names["Étoile d'Illumis FC"]["history"]="Escisión histórica del Cercle Sportif d'Illumis; potencia masculina actual."
add("AS Delphox","Vánitas",2,attack=82,project="ambicioso_ascenso",note="Pequeña población con club profesional y cantera.")
add("JS Mozheim","Mosaico",2,attack=80,project="ambicioso_ascenso",note="Jeunesse Sportive; proyecto con capacidad económica.")
rated(2,"""Étoile d'Illumis II|Luminalia|78|parent:Étoile d'Illumis FC
Olympique de Batisques II|Batik|77|parent:Olympique de Batisques
Racing Club de Yantreizh|Yantra|76
AS Pyroar|Luminalia|75
Stade de La Frescale|Fresco|74
FC Pangoro|Romantis|73
US Port Tempères|Témpera|73
AS Dragalge|Relieve|72
AS Greninja II|Luminalia|72|parent:AS Greninja Illumis
FC Neuvartault|Novarte|71
Sporting Dedenne|Luminalia|70
Racing Club de Flusselles|Fluxus|69
US Auffrac|Fractal|68
FC Gogoat|Acuarela|67
AS Furfrou|Luminalia|66
Stade de Batisques|Batik|65""")
add("Olympique de Neuvartault","Novarte",3,attack=78,defense=76,project="ambicioso_ascenso",note="Histórico de Primera.")
add("Étoile Rouge d'Illumis","Luminalia",3,attack=74,note="Club obrero, propiedad de sus socios.")
add("Cercle Sportif d'Illumis","Luminalia",3,attack=77,note="Institución matriz del Étoile d'Illumis FC.")
add("Olympique de Laurier-Ville","Gloria",3,attack=72)
add("US Lucario de La Frescale","Fresco",4,attack=66,project="ambicioso_ascenso",note="Proyecto masculino y femenino integral.")
add("AS Delphox II","Vánitas",4,parent="AS Delphox",attack=60)
add("Racing Tyrantrum","Petroglifo",4,attack=54,defense=52)
add("AS Aurorus","Petroglifo",4,attack=51,defense=55)
add("Racing Rhyhorn de l'Odyssée","Odisea",4,attack=63)
add("Stade de Lagonville","Laguna",4,attack=59)
add("AS Braixen Fleurville","Florida",4,attack=62)
add("AS Floette Florenville","Calanthe",5,attack=48)
add("US Balsamique","Salinas",5)
add("Sporting de Fleurville","Florida",5)
add("AS Fletchinder","Gloria",5)
add("FC Carbink","Laguna",6)
add("US Nouveau Cromlac'h","Crómlech",6,attack=47,defense=48,project="refundación",predecessor="Racing Club de Cromlac'h")
add("SC Porygon d'Illumis","Luminalia",6,attack=47,defense=45,project="ambicioso_ascenso",note="Adquirido por Naria; objetivo inicial Ligue C; fuerza anterior 32/100.",owner="Naria")
for d,n,c,p in [(3,"AS Florges II","Romantis","AS Florges Romant-sous-Bois"),(3,"Stade Aegislash II","Fluxus","Stade Aegislash Flusselles"),(3,"Racing Talonflame II","Relieve","Racing Talonflame Relifac"),(3,"Racing Club d'Illumis II","Luminalia","Racing Club d'Illumis"),(4,"Étoile d'Illumis III","Luminalia","Étoile d'Illumis II"),(4,"Olympique de Batisques III","Batik","Olympique de Batisques II"),(4,"AS Greninja III","Luminalia","AS Greninja II"),(4,"US Yantreizh II","Yantra","Union Sportive de Yantreizh"),(4,"Olympique de Port Tempères II","Témpera","Olympique de Port Tempères"),(5,"AS Florges III","Romantis","AS Florges II"),(5,"Stade Aegislash III","Fluxus","Stade Aegislash II"),(5,"FC Batisques II","Batik","FC Batisques")]:
 add(n,c,d,parent=p)
prefix=["AS","US","FC","JS","RC","SC","AC","Stade","Racing","Sporting","Olympique","Union Sportive","Cercle Sportif","Étoile"]
theme=["Avenir","Espérance","Horizon","Victoire","Alliance","Athlétique","Azur","Élan","Jeunesse","Union","Étoile","Hirondelles","Forêt","Soleil","Lune","Montagne","Rivière","Vallée","Chêne","Lys","Flamme","Vent","Granit","Comète","Aurore","Phénix","Trèfle","Cèdre","Orage","Hibou","Lion","Renard","Lac","Roc","Colline","Centenaire","Mistral","Alouette","Dynamo","Émeraude","Rubis","Éclair","Goupil","Faucon","Roses","Chardon"]
def fill(g):
 for d,(ng,cap) in KALOS.sizes[g].items():
  for gr in range(1,ng+1):
   cities=[c for i,cs in enumerate(areas.values()) if gr in groups(i,ng) for c in cs]
   while sum(r["gender"]==g and r["division"]==d and r["group"]==gr for r in rows)<cap:
     c=rng.choice(cities);n=f"{rng.choice(prefix)} {rng.choice(theme)} {FR[c]}"+(" Féminines" if g=="F" else "")
     if n not in names:add(n,c,d,g,manual=False,group=gr)
fill("M")
rated(1,"""Olympique de Batisques Féminines|Batik|97|section:Olympique de Batisques
FC Sylveon|Batik|85
Étoile d'Illumis Féminines|Luminalia|83|section:Étoile d'Illumis FC
AS Florges Féminines|Romantis|82|section:AS Florges Romant-sous-Bois
AS Aromatisse|Romantis|80
Illumis Féminines|Luminalia|79
AS Meowstic|Luminalia|77
Olympique de Port Tempères Féminines|Témpera|76|section:Olympique de Port Tempères
Stade Aegislash Féminines|Fluxus|75|section:Stade Aegislash Flusselles
AS Vivillon|Relieve|73
US Yantreizh Féminines|Yantra|72|section:Union Sportive de Yantreizh
Stade Amaura|Fractal|70""","F")
rated(2,"""Olympique de Batisques Féminines II|Batik|83|parent:Olympique de Batisques Féminines
AS Aurorus Féminines|Petroglifo|74|section:AS Aurorus
Étoile d'Illumis Féminines II|Luminalia|73|parent:Étoile d'Illumis Féminines
AS Delphox Féminines|Vánitas|72|section:AS Delphox
JS Mozheim Féminines|Mosaico|71|section:JS Mozheim
FC Diancie|Romantis|70
Racing Talonflame Féminines|Relieve|69|section:Racing Talonflame Relifac
FC Neuvartault Féminines|Novarte|68|section:FC Neuvartault
AS Litleo|Luminalia|67
US La Frescale Féminines|Fresco|66|section:Stade de La Frescale
FC Quarellis Féminin|Acuarela|65
AS Swirlix|Romantis|64""","F")
names["AS Aurorus Féminines"]["initial_defense"]=73
for n,c,d,p,a in [("US Lucario de La Frescale Féminines","Fresco",3,"US Lucario de La Frescale",69),("AS Floette Florenville Féminines","Calanthe",3,"AS Floette Florenville",67),("AS Braixen Fleurville Féminines","Florida",3,"AS Braixen Fleurville",66),("Olympique de Laurier-Ville Féminines","Gloria",3,"Olympique de Laurier-Ville",68),("Stade de Lagonville Féminines","Laguna",4,"Stade de Lagonville",55)]:
 add(n,c,d,"F",section=p,attack=a)
for d,n,c,p in [(3,"FC Sylveon II","Batik","FC Sylveon"),(3,"AS Florges Féminines II","Romantis","AS Florges Féminines"),(4,"AS Delphox Féminines II","Vánitas","AS Delphox Féminines"),(4,"AS Aurorus Féminines II","Petroglifo","AS Aurorus Féminines")]:
 add(n,c,d,"F",parent=p)
fill("F")
for g,ds in KALOS.sizes.items():
 for d,(ng,cap) in ds.items():assert Counter(r["group"] for r in rows if r["gender"]==g and r["division"]==d)=={i:cap for i in range(1,ng+1)}
for r in rows:
 if r["parent_team_id"]:
    p=names[r["parent_team_name"]];assert p["gender"]==r["gender"] and p["division"]<r["division"] and p["institution_id"]==r["institution_id"]
    assert r["gender"]=="M" or not p["parent_team_id"]
assert len(rows)==708
print(Counter(r["gender"] for r in rows),len({r["institution_id"] for r in rows}),Counter(r["gender"] for r in rows if r["parent_team_id"]))
Path("catalogo_kalos.json").write_text(json.dumps({"region":"Kalos","locations":[dict(city=c,city_fr=f,district=cityarea[c],origin="anime" if c in ANIME else "games",relative_location=ANIME.get(c)) for c,f in FR.items()],"teams":rows},ensure_ascii=False,indent=2),encoding="utf8")
with open("catalogo_kalos.csv","w",newline="",encoding="utf-8-sig") as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
