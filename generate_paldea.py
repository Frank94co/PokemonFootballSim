"""Catálogo original de Paldea: equipos acordados y base territorial reproducible."""
import csv,json,random
from pathlib import Path
from collections import Counter
from region_config import PALDEA
R=random.Random(184)
rows=[];names={}
cities={c:i for i,cs in enumerate(PALDEA.districts) for c in cs}
def pref(i,ng):
    if ng<=8:return [i//(8//ng)+1]
    return list(range(i*(ng//8)+1,(i+1)*(ng//8)+1))
def add(n,city,d,g="M",attack=None,parent=None,section=None,history=None,project=None,predecessor=None,manual=True,district=None,group=None):
    linked=names[parent or section] if parent or section else None
    i=district if district is not None else (PALDEA.territories.index(linked["territory"]) if linked else cities[city])
    ng,cap=PALDEA.sizes[g][d];choices=pref(i,ng)
    cnt=Counter(r["group"] for r in rows if r["gender"]==g and r["division"]==d)
    gr=group or min(choices,key=lambda j:cnt[j])
    assert gr in choices and cnt[gr]<cap,(n,d,g,gr)
    base=({1:70,2:65,3:56,4:46,5:36,6:26} if g=="M" else {1:62,2:58,3:45,4:35,5:25})[d]
    if attack is None:attack=R.randint(base,base+12)
    r=dict(team_id=f"PAL-{g}-{1+sum(x['gender']==g for x in rows):04}",name=n,city=city,division=d,group=gr,territory=PALDEA.territories[i],size="G" if attack>=85 else "M" if attack>=65 else "P",gender=g,parent_team_name=parent,institution_name=linked["institution_name"] if linked else n,cup_eligible=not parent,origin="manual" if manual else "generated",project=project,parent_team_id=linked["team_id"] if parent else None,team_type="reserve" if parent else "first",section_type="women" if g=="F" else "men",institution_id=linked["institution_id"] if linked else f"PAL-C-{len({x['institution_id'] for x in rows})+1:04}",initial_attack=attack,initial_defense=max(20,attack-2),stadium=f"Estadio municipal de {city}" if d>=3 else f"Estadio {n}",history=history,predecessor=predecessor,federation_cup_eligible=not parent and 3<=d<=5,local_recruitment=n.startswith("Athletic Club Hozkailu"))
    assert n not in names,n
    rows.append(r);names[n]=r
def series(d,lines,g="M"):
    for l in lines.strip().splitlines():
        n,c,a,*link=l.split("|");kw={}
        if link:
            key,v=link[0].split(":",1);kw[key]=v
        add(n,c,d,g,int(a),**kw)
series(1,"""Real CD Meseta|Meseta|99
FC Leudal|Leudal|96
Atlético de Meseta|Meseta|93
UD Armarouge|Meseta|89
Real Sporting de Cántara|Cántara|87
Deportivo Mesturense|Mestura|85
Clube Desportivo Marinada|Marinada|84
Athletic Club Hozkailu|Hozkailu|82
Real Unión de Leudal|Leudal|81
CD Ceruledge|Alforno|80
SD Tinkaton|Meseta|79
CD Kilowattrel|Leudal|78
UD Palafin|Marinada|77
CD Scovillain|Pirotín|76
Atlético de Altamía|Altamía|75
SD Garganacl|Veta|74
CD Quaquaval|Cántara|73
UD Mabosstiff|Mestura|72
CD Dachsbun|Ataifor|71
Real Club Deportivo de Veta|Veta|70""")
notes={"Real CD Meseta":"La mayor institución futbolística del mundo Pokémon; récord de títulos y cantera de élite.",
"FC Leudal":"Histórico en auge. Corrupción deportiva e institucional durante décadas e influencia indebida en designaciones arbitrales. Narrativa antimesetaria de supuesta influencia del Meseta sin fundamento; gran parte de la masa social prioriza superar a su rival. Sin sanciones predeterminadas.",
"Athletic Club Hozkailu":"Tercer grande histórico, en decadencia; propiedad de socios y política de jugadores locales o formados en la comarca, incluso ante un descenso.",
"Real Unión de Leudal":"Club histórico independiente con afición fiel; no es una escisión del FC Leudal.",
"Atlético de Meseta":"Rival histórico capitalino que disputa títulos.","UD Armarouge":"Proyecto capitalino aspirante a títulos.",
"Real Sporting de Cántara":"Histórico campeón paldeano.","Deportivo Mesturense":"Histórico campeón paldeano.","Clube Desportivo Marinada":"Histórico campeón portuario.","SD Tinkaton":"Cantera y gran tradición femenina."}
for n,v in notes.items():names[n]["history"]=v
series(2,"""CD Baxcalibur|Hozkailu|80
Unión Deportiva Alforno|Alforno|78
Real CD Meseta B|Meseta|77|parent:Real CD Meseta
FC Leudal B|Leudal|76|parent:FC Leudal
Sporting de Cántara B|Cántara|75|parent:Real Sporting de Cántara
CD Kingambit|Meseta|75
Atlético de Meseta B|Meseta|74|parent:Atlético de Meseta
CD Meowscarada|Altamía|74
GD Marinadense|Marinada|73
Athletic Club Hozkailu B|Hozkailu|73|parent:Athletic Club Hozkailu
CD Glimmora|Veta|72
UD Bellibolt|Leudal|72
Cultural de Mestura|Mestura|71
CD Arboliva|Pirotín|70
CD Lokix|Pirotín|69
SD Farigiraf|Cántara|69
UD Armarouge B|Meseta|68|parent:UD Armarouge
CD Clodsire|Cántara|67
CD Ataifor|Ataifor|67
CD Espathra|Alforno|66
Atlético Cahíz|Cahíz|65
UD Cyclizar|Meseta|64""")
for n,h,p in [("CD Baxcalibur","Histórico de Primera, llegó a competir internacionalmente.","regreso"),("CD Kingambit","Aspira a convertirse en cuarto grande de Meseta.","ambicioso_ascenso"),("Unión Deportiva Alforno","Busca el derbi de Primera con Ceruledge.","ascenso"),("Atlético Cahíz","Recién ascendido, de reducida masa social.","permanencia"),("GD Marinadense","Histórico rival portuario.",None)]:
    names[n].update(history=h,project=p)
add("Real CD Meseta C","Meseta",3,attack=68,parent="Real CD Meseta B")
add("CD Koraidon","Meseta",3,attack=77,project="ambicioso_ascenso",history="Proyecto joven aspirante al profesionalismo; rival del Miraidon.")
add("CD Miraidon","Leudal",3,attack=76,project="ambicioso_ascenso",history="Proyecto de tecnología, análisis y captación; rival del Koraidon.")
add("Atlético de Veta","Veta",4,attack=64,history="Club obrero y minero de socios; antiguo Segunda.")
add("CD Frigibax","Hozkailu",4,attack=59,history="Formación local sin regla absoluta.")
add("CD Pawmot","Leudal",5,attack=54,history="Club independiente fundado por trabajadores del sector eléctrico; no es una escisión.")
add("CD Cahíz 1924","Cahíz",6,attack=46,predecessor="CD Cahíz",history="Refundación de un club centenario desaparecido por deudas; llegó a Segunda.")
series(1,"""FC Leudal Femenino|Leudal|99|section:FC Leudal
Real CD Meseta Femenino|Meseta|83|section:Real CD Meseta
Atlético de Meseta Femenino|Meseta|81|section:Atlético de Meseta
SD Tinkaton Femenino|Meseta|80|section:SD Tinkaton
Real Sporting de Cántara Femenino|Cántara|78|section:Real Sporting de Cántara
Athletic Club Hozkailu Femenino|Hozkailu|76|section:Athletic Club Hozkailu
Deportivo Mesturense Femenino|Mestura|75|section:Deportivo Mesturense
Clube Desportivo Marinada Femenino|Marinada|73|section:Clube Desportivo Marinada
Meowscarada FC Femenino|Altamía|72|section:CD Meowscarada
Real Unión de Leudal Femenino|Leudal|71|section:Real Unión de Leudal
CD Espathra Femenino|Alforno|70|section:CD Espathra
UD Armarouge Femenino|Meseta|69|section:UD Armarouge
Club Femenino Floragato|Pirotín|68
CD Bellibolt Femenino|Leudal|67|section:UD Bellibolt
Palafin CF Femenino|Marinada|66|section:UD Palafin
CD Femenino Sprigatito|Ataifor|65""","F")
names["FC Leudal Femenino"]["history"]="Hegemonía deportiva genuina, títulos frecuentes e imponente superioridad incluso frente a Real Meseta; no se presume corrupción en su sección."
names["Real CD Meseta Femenino"]["history"]="Sección ambiciosa en crecimiento, todavía distante del Leudal."
series(2,"""FC Leudal B Femenino|Leudal|84|parent:FC Leudal Femenino
Real CD Meseta B Femenino|Meseta|76|parent:Real CD Meseta Femenino
CD Ceruledge Femenino|Alforno|74|section:CD Ceruledge
Atlético de Meseta B Femenino|Meseta|72|parent:Atlético de Meseta Femenino
CF Hatterene|Meseta|71
CD Quaquaval Femenino|Cántara|70|section:CD Quaquaval
SD Tinkaton B Femenino|Meseta|69|parent:SD Tinkaton Femenino
CD Glimmora Femenino|Veta|68|section:CD Glimmora
Athletic Club Hozkailu B Femenino|Hozkailu|67|parent:Athletic Club Hozkailu Femenino
CD Arboliva Femenino|Pirotín|66|section:CD Arboliva
CF Lilligant|Altamía|65
Cultural de Mestura Femenino|Mestura|64|section:Cultural de Mestura
GD Marinadense Femenino|Marinada|63|section:GD Marinadense
CF Fidough|Cahíz|61""","F")
add("CF Sylveon","Cántara",3,"F",attack=65,history="Histórico femenino que busca recuperar su categoría.",project="regreso")
add("CF Gardevoir","Meseta",3,"F",attack=63,history="Proyecto femenino independiente.")
add("Atlético de Altamía Femenino","Altamía",4,"F",attack=52,section="Atlético de Altamía",project="ascenso")
add("CF Froslass","Hozkailu",4,"F",attack=55,history="Formación local.")
add("CF Smoliv","Pirotín",5,"F",attack=43)
# A small curated set of deeper reserves, including C only below B.
for n,p,d in [("FC Leudal C","FC Leudal B",4),("Atlético de Meseta C","Atlético de Meseta B",4),("Athletic Club Hozkailu C","Athletic Club Hozkailu B",4),("UD Armarouge C","UD Armarouge B",4),("Deportivo Mesturense B","Deportivo Mesturense",3),("Clube Desportivo Marinada B","Clube Desportivo Marinada",3),("SD Tinkaton B","SD Tinkaton",4),("CD Ceruledge B","CD Ceruledge",3),("CD Kilowattrel B","CD Kilowattrel",4)]:
    add(n,names[p]["city"],d,parent=p)
for n,p,d in [("Real Sporting de Cántara B Femenino","Real Sporting de Cántara Femenino",3),("UD Armarouge B Femenino","UD Armarouge Femenino",3),("Deportivo Mesturense B Femenino","Deportivo Mesturense Femenino",4),("Clube Desportivo Marinada B Femenino","Clube Desportivo Marinada Femenino",4)]:
    add(n,names[p]["city"],d,"F",parent=p)
# The two Meseta districts share city boundaries; select explicitly.
prefix=["CD","UD","SD","Atlético","Sporting","Recreativo","Club Deportivo","Unión Deportiva","Clube Desportivo","Racing","Cultural"]
labels=["Aurora","Horizonte","Estrella","Victoria","Olimpia","Unión","Juventud","Deportivo","Imperial","Alameda","Baluarte","Centenario","Cantera","Valle","Real","Campus","Barrio Norte","Barrio Sur","Barrio Este","Barrio Oeste","Central","Ferroviario","Industrial","Mercantil","Marítimo","Popular","Obrero","Olímpico","Universitario","Sanctuario","Amanecer","Fénix","Sierra","Olivar","Ribera","Puerta","Cumbre","Pincel","Albor","Pradera","Senda","Turia","Estadio","Atlántico","Mediterráneo","Grafaiai","Bombirdier","Klawf","Nacli","Naclstack","Fidough","Wiglett","Wugtrio","Veluza","Dondozo","Tatsugiri","Finizen","Flamigo","Cyclizar","Cetoddle","Cetitan","Toedscool","Toedscruel","Shroodle","Pawmi","Pawmo","Tadbulb","Charcadet","Capsakid","Rellor","Rabsca","Varoom","Revavroom","Orthworm","Bramblin","Brambleghast","Greavard","Houndstone","Gimmighoul","Gholdengo","Tandemaus","Maushold","Squawkabilly","Iron Treads","Iron Hands","Scream Tail"]
for g,ds in PALDEA.sizes.items():
    for d,(ng,cap) in ds.items():
        for gr in range(1,ng+1):
            allowed=[i for i in range(8) if gr in pref(i,ng)]
            while sum(x["gender"]==g and x["division"]==d and x["group"]==gr for x in rows)<cap:
                i=R.choice(allowed);c=R.choice(PALDEA.districts[i]);n=f"{R.choice(prefix)} {R.choice(labels)} de {c}"+(" Femenino" if g=="F" else "")
                if n not in names:add(n,c,d,g,manual=False,district=i,group=gr)
assert len(rows)==692
for g,ds in PALDEA.sizes.items():
    for d,(ng,cap) in ds.items():assert Counter(x["group"] for x in rows if x["gender"]==g and x["division"]==d)=={i:cap for i in range(1,ng+1)}
for r in rows:
    if r["parent_team_name"]:
        p=names[r["parent_team_name"]];assert p["division"]<r["division"] and p["gender"]==r["gender"]
Path("catalogo_paldea.json").write_text(json.dumps({"region":"Paldea","locations":[dict(city=c,districts=[PALDEA.territories[i] for i,cs in enumerate(PALDEA.districts) if c in cs]) for c in cities],"teams":rows},ensure_ascii=False,indent=2),encoding="utf8")
with open("catalogo_paldea.csv","w",encoding="utf-8-sig",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print(Counter(r["gender"] for r in rows),len({r["institution_id"] for r in rows}),sum(bool(r["parent_team_id"]) for r in rows))
