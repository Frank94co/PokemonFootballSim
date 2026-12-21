"""Galar: plantilla de clubes acordados, profundidad territorial determinista."""
import csv,json,random
from pathlib import Path
from collections import Counter
from region_config import GALAR
R=random.Random(177)
EN={"Puntera":"Wyndon","Auriga":"Circhester","Crampón":"Spikemuth","Isla de la Armadura":"Isle of Armor","Artejo":"Hammerlocke","Ladera":"Stow-on-Side","Plié":"Ballonlea","Pistón":"Motostoke","Hoyuelo":"Turffield","Amura":"Hulbury","Par":"Wedgehurst","Yarda":"Postwick","Villa Helada":"Freezington"}
DIST={city:i for i,cs in enumerate(GALAR.districts) for city in cs}
rows=[];names={}
def prefs(i,ng):
 if ng<=8:return [i//(8//ng)+1]
 w=ng//8;return list(range(i*w+1,(i+1)*w+1))
def add(n,city,d,g="M",attack=None,section=None,project=None,history=None,manual=True,group=None,surface=None):
    ng,cap=GALAR.sizes[g][d];p=prefs(DIST[city],ng)
    count=Counter(r["group"] for r in rows if r["gender"]==g and r["division"]==d)
    gr=group or min(p,key=lambda x:count[x]);assert gr in p and count[gr]<cap,(n,city,d,g,gr)
    linked=names[section] if section else None
    basem={1:72,2:65,3:57,4:50,5:45,6:39,7:34,8:29,9:24,10:19}
    basef={1:72,2:63,3:52,4:43,5:34,6:25}
    if attack is None:attack=R.randint((basem if g=="M" else basef)[d],(basem if g=="M" else basef)[d]+13)
    r=dict(team_id=f"GAL-{g}-{sum(x['gender']==g for x in rows)+1:04}",name=n,city=city,city_en=EN[city],division=d,group=gr,territory=GALAR.territories[DIST[city]],size="G" if attack>=85 else "M" if attack>=65 else "P",gender=g,parent_team_name=None,institution_name=linked["institution_name"] if linked else n,cup_eligible=True,origin="manual" if manual else "generated",project=project,parent_team_id=None,team_type="first",section_type="women" if g=="F" else "men",institution_id=linked["institution_id"] if linked else f"GAL-C-{len({r['institution_id'] for r in rows})+1:04}",initial_attack=attack,initial_defense=max(19,attack-2),stadium=f"{EN[city]} Community Ground" if d>=5 else f"{n} Stadium",history=history,surface=surface or "Césped natural")
    assert n not in names,n;rows.append(r);names[n]=r
def series(d,lines,g="M"):
 for line in lines.strip().splitlines():
    n,c,*a=line.split("|");add(n,c,d,g,attack=int(a[0]) if a else None,section=a[1] if len(a)>1 else None)
series(1,"""Dragapult City FC|Pistón|96
Corviknight United FC|Puntera|95
Hulbury United FC|Amura|92
Motostoke Railway FC|Pistón|90
Drednaw Athletic FC|Amura|88
Wyndon Rangers FC|Puntera|87
Sirfetch'd Albion FC|Artejo|85
Wyndon Albion FC|Puntera|83
Rillaboom Athletic FC|Pistón|82
Circhester City FC|Auriga|81
Hammerlocke County FC|Artejo|80
Inteleon Rovers FC|Amura|79
Coalossal Wanderers FC|Pistón|77
Wyndon Palace FC|Puntera|77
Perrserker Rovers FC|Artejo|75
Centiskorch Athletic FC|Pistón|74
Frosmoth FC|Auriga|73
Hulbury Mariners FC|Amura|72
Stow-on-Side Town FC|Ladera|71
Turffield United FC|Hoyuelo|70""")
for n,history in {"Dragapult City FC":"Investigación financiera abierta; títulos vigentes, sin sanción presupuesta.","Coalossal Wanderers FC":"Gigante minero en crisis institucional; lucha por la permanencia.","Corviknight United FC":"Récord histórico de FA Cup y aspirante al título.","Wyndon Albion FC":"Antiguos años dorados masculinos; sección femenina dominante.","Hulbury United FC":"Gigante histórico portuario."}.items():names[n]["history"]=history
series(2,"""Hammerlocke United FC|Artejo|81
Copperajah Athletic FC|Artejo|80
Motostoke Albion FC|Pistón|79
Hulbury Town FC|Amura|78
Wyndon Wednesday FC|Puntera|78
Circhester County FC|Auriga|77
Grimmsnarl United FC|Plié|77
Wyndon Wanderers FC|Puntera|76
Motostoke Engineers FC|Pistón|76
Grapploct Athletic FC|Amura|75
Hammerlocke Rangers FC|Artejo|75
Falinks Athletic FC|Ladera|73
Spikemuth Town FC|Crampón|72
Boltund Rovers FC|Puntera|72
Wedgehurst Town FC|Par|71
Sandaconda FC|Ladera|71
Dubwool Athletic FC|Hoyuelo|70
Circhester Wanderers FC|Auriga|70
Indeedee United FC|Puntera|69
Hulbury Dockers FC|Amura|68
Duraludon County FC|Artejo|68
Carkol Athletic FC|Pistón|67
Appletun Rovers FC|Par|66
Ballonlea Town FC|Plié|65""")
names["Falinks Athletic FC"].update(project="permanencia",history="Ascendió de National League a Championship en pocos años; lucha por mantenerse.")
series(3,"""Circhester Rovers FC|Auriga|79
Toxtricity Athletic FC|Crampón|64
Galarian Weezing FC|Pistón|70
Galar Rapidash FC|Par|66
Wyndon Borough FC|Puntera
Corvisquire FC|Puntera
Cufant Athletic|Artejo
Hammerlocke Victoria FC|Artejo
Motostoke Ironworks FC|Pistón
Sizzlipede FC|Pistón
Hulbury Harbour FC|Amura
Arrokuda Rovers|Amura
Ballonlea Wanderers|Plié
Impidimp Athletic|Plié
Spikemuth Albion|Crampón
Wedgehurst Rangers|Par
Flapple Athletic|Par
Turffield Rovers|Hoyuelo
Eldegoss FC|Hoyuelo
Circhester Athletic|Auriga
Snom United|Auriga
Wyndon Metropolitan FC|Puntera
Dubwool Rangers|Hoyuelo
Runerigus FC|Ladera""")
names["Circhester Rovers FC"].update(project="regreso",history="Excampeón de Premier; tras fallecer su propietario cayó a League One.")
series(4,"""Wooloo Town FC|Yarda|60
Obstagoon Rovers FC|Crampón|58
Stow-on-Side Athletic|Ladera
Wedgehurst Athletic|Par
Wyndon Corinthians|Puntera
Rookidee FC|Puntera
Silicobra Rovers|Ladera
Hammerlocke Sporting|Artejo
Motostoke Colliery FC|Pistón
Chewtle Athletic|Amura
Hulbury Fishermen FC|Amura
Barraskewda FC|Amura
Ballonlea Forest FC|Plié
Morgrem Rovers|Plié
Spikemuth Rangers|Crampón
Postwick Wanderers|Yarda|60
Applin Town|Par
Turffield Victoria|Hoyuelo
Gossifleur Athletic|Hoyuelo
Snorunt Rovers|Auriga
Cramorant Wanderers|Amura
Wyndon North End|Puntera
Falinks Borough|Ladera
Stonjourner Athletic|Ladera""")
series(5,"""Motostoke Old Boys|Pistón|69
Wyndon Academicals|Puntera|67
Copperajah Rangers|Artejo|66
Hulbury Dockyard FC|Amura|65
Perrserker Athletic|Artejo|64
Postwick United|Yarda|63
Ballonlea Albion|Plié|61
Circhester Thistle|Auriga|59
Morpeko FC|Crampón|51""")
add("Freezington Highlanders FC","Villa Helada",6,attack=61,surface="Césped artificial",history="Representante histórico de las Nieves de la Corona.")
add("Motostoke People's FC","Pistón",7,attack=59,project="ascenso",history="Escisión de aficionados del Coalossal Wanderers por protesta contra la propiedad. Propiedad de socios; un socio, un voto.")
add("Kubfu Athletic FC","Isla de la Armadura",9,attack=43)
add("Armor Islanders FC","Isla de la Armadura",10,attack=32)
add("Freezington Rovers FC","Villa Helada",10,attack=31,surface="Césped artificial")
prefix=["FC","AFC","SC","AC","Sporting","Racing","Athletic"]
theme=["Albion","United","City","Town","County","Rovers","Wanderers","Rangers","Athletic","Victoria","Corinthians","Old Boys","Olympic","Forest","Harriers","Hearts","Thistle","Railway","Miners","Dockers","Vale","Park","Phoenix","Eagles","Heath","Swifts","Juniors","Celtic","Borough","Vale Athletic","Ramblers","Union","Wolves","Falcons","Robins","Lions","Comets","Stars","Wings","Oak","West End","East End","North End","South End","Phoenix Athletic","Crown","Wanderers Athletic","Stags","Crown United","Ravens","Roses"]
pok=["Greedent","Skwovet","Yamper","Dottler","Blipbug","Rookidee","Nickit","Thievul","Sinistea","Polteageist","Hatenna","Hattrem","Clobbopus","Pincurchin","Indeedee","Stonjourner","Eiscue","Dracozolt","Arctozolt","Dracovish","Arctovish","Dreepy","Drakloak","Toxel","Milcery","Cursola","Mr Rime","Duraludon","Orbeetle","Raboot","Sobble","Grookey","Corvisquire","Rolycoly","Carkol","Sizzlipede","Copperajah","Cufant","Zigzagoon","Linoone","Silicobra","Sandaconda","Wooloo","Dubwool","Toxtricity","Hattrem","Applin","Flapple","Appletun","Eldegoss","Gossifleur","Cramorant"]
def fill(g):
 for d,(ng,cap) in GALAR.sizes[g].items():
  for gr in range(1,ng+1):
    cities=[c for c,i in DIST.items() if gr in prefs(i,ng) and c not in ("Isla de la Armadura","Villa Helada")]
    while sum(r["gender"]==g and r["division"]==d and r["group"]==gr for r in rows)<cap:
      c=R.choice(cities);label=R.choice(theme+pok);local=R.choice([EN[c],EN[c]+" "+R.choice(["North","South","East","West","Central"]),"AFC "+EN[c],EN[c]+" "+R.choice(["Community","District","Heath","Park"])]);n=f"{local} {label} FC"+(" Women" if g=="F" else "")
      if n in names:continue
      add(n,c,d,g,manual=False,group=gr)
fill("M")
series(1,"""Wyndon Albion Women|Puntera|97|Wyndon Albion FC
Corviknight United Women|Puntera|93|Corviknight United FC
Dragapult City Women|Pistón|92|Dragapult City FC
Coalossal Wanderers Women|Pistón|89|Coalossal Wanderers FC
Wyndon Queens FC|Puntera|85
Wyndon Rangers Women|Puntera|83|Wyndon Rangers FC
Alcremie Ladies FC|Puntera|82
Hulbury United Women|Amura|80|Hulbury United FC
Motostoke Railway Women|Pistón|78|Motostoke Railway FC
Wyndon Palace Women|Puntera|76|Wyndon Palace FC
Sirfetch'd Albion Women|Artejo|74|Sirfetch'd Albion FC
Frosmoth Ladies FC|Auriga|72""","F")
series(2,"""Drednaw Athletic Women|Amura|75|Drednaw Athletic FC
Hammerlocke County Women|Artejo|74|Hammerlocke County FC
Hatterene Ladies FC|Plié|73
Circhester City Women|Auriga|72|Circhester City FC
Inteleon Rovers Women|Amura|71|Inteleon Rovers FC
Rillaboom Athletic Women|Pistón|70|Rillaboom Athletic FC
Indeedee Ladies FC|Puntera|69
Galar Rapidash Ladies FC|Puntera|68
Perrserker Rovers Women|Artejo|67|Perrserker Rovers FC
Spikemuth Town Women|Crampón|65|Spikemuth Town FC
Turffield United Women|Hoyuelo|63|Turffield United FC
Wooloo Ladies FC|Par|60""","F")
names["Hatterene Ladies FC"]["project"]="ascenso"
fill("F")
assert len(rows)==1592
for g,ds in GALAR.sizes.items():
 for d,(ng,cap) in ds.items():
  assert Counter(r["group"] for r in rows if r["gender"]==g and r["division"]==d)=={i:cap for i in range(1,ng+1)}
assert all(r["parent_team_id"] is None for r in rows)
Path("catalogo_galar.json").write_text(json.dumps({"region":"Galar","locations":[dict(city=c,city_en=n,district=GALAR.territories[DIST[c]]) for c,n in EN.items()],"teams":rows},ensure_ascii=False,indent=2),encoding="utf8")
with open("catalogo_galar.csv","w",newline="",encoding="utf-8-sig") as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print(Counter(r["gender"] for r in rows),len({r["institution_id"] for r in rows}))
