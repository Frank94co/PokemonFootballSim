"""Configuraciones de las federaciones que comparten el motor multirregional."""
from dataclasses import dataclass
@dataclass(frozen=True)
class Federation:
    code:str
    name:str
    slug:str
    sizes:dict
    territories:tuple
    districts:tuple
    regional_width:int

KANTO=Federation("KNT","Kanto","kanto",
    {"M":{1:(1,16),2:(1,16),3:(2,16),4:(5,14),5:(10,14),6:(20,14)},"F":{1:(1,12),2:(1,12),3:(2,10)}},
    ("Occidental","Azulonesa","Azafranesa","Nororiental","Meridional e Insular"),
    (("Paleta","Terracota"),("Verde",),("Verde","Champiñón"),("Plateada","Sable","Mora"),
     ("Azulona",),("Azulona",),("Azulona",),("Azulona","HopHopHop"),
     ("Azafrán",),("Azafrán",),("Azafrán","Pueblo Plata"),("Azafrán",),
     ("Celeste",),("Celeste","Rifure"),("Celeste",),("Lavanda",),
     ("Carmín",),("Fucsia","Grisácea"),("Isla Canela","Neón","Roca","Oscura"),("Prima","Secunda","Tera","Quarta","Inta","Exta","Sétima")),4)
HOENN=Federation("HON","Hoenn","hoenn",
    {"M":{1:(1,18),2:(1,18),3:(3,12),4:(6,12),5:(12,12),6:(18,12)},"F":{1:(1,12),2:(1,12),3:(3,10)}},
    ("Occidental","Septentrional","Central","Meridional","Oriental","Insular"),
    (("Férrica",),("Rinshin",),("Petalia","Petalia del Norte"),
     ("Pardal",),("Lavacalda",),("Pardal","Lavacalda"),
     ("Malvalona",),("Malvalona",),("Verdegal","Pie de la Colina"),
     ("Portual",),("Portual","Azuliza"),("Villa Raíz","Escaso"),
     ("Arborada",),("Calagua",),("Volley","Calagua"),
     ("Algaria",),("Arrecípolis","Purika","Riyado"),("Oromar","Colosalia")),3)
SINNOH=Federation("SIN","Sinnoh","sinnoh",
    {"M":{1:(1,18),2:(2,16),3:(4,16),4:(8,12),5:(16,12),6:(32,12)},"F":{1:(1,14),2:(2,12),3:(4,10)}},
    ("Jubileense","Canalense","Vetustense","Septentrional e Insular","Corazonense","Rocavelense","Praderense","Marinense"),
    (("Jubileo","Álamos"),("Canal","Hojaverde","Arena"),("Vetusta","Pirita","Aromaflor"),
     ("Puntaneva","Chocovine","Refugio","Nenúfar","Estación Verde","Zona Combate","Zona Sobrevivir","Zona Descanso"),
     ("Corazón","Majolica","Cueva Esmeralda"),("Rocavelo","Sosiego","Caelestis"),("Pradera",),("Marina","Amanecer","Camelia")),4)
TESELIA=Federation("TES","Teselia","teselia",
    {"M":{1:(1,20),2:(1,20),3:(4,14),4:(8,14),5:(16,14),6:(32,14)},
     "F":{1:(1,18),2:(1,18),3:(4,12),4:(8,12),5:(16,12),6:(24,12)}},
    ("Suroccidental","Fayencense","Porcelanense","Mayolicense","Gresense","Arcillense","Caolinense","Costera oriental"),
    (("Engobe","Hormigón","Ocre"),("Fayenza","Loza","Teja","Ambiguo","Astilbe"),
     ("Porcelana","Eindoak"),("Mayólica","Pueblo Mayólica","Biscuit"),
     ("Gres","Esmalte","Lujoso"),("Arcilla","Terracota"),
     ("Caolín","Ladrillo","Vidriera","Puente Villa","Tiropiedra"),("Marga","Arenisca","Chamota","Ciudad Negra")),4)
REGIONS={f.code:f for f in (KANTO,HOENN,SINNOH,TESELIA)}
KALOS=Federation("KAL","Kalos","kalos",
    {"M":{1:(1,18),2:(1,18),3:(3,14),4:(6,14),5:(12,12),6:(24,12)},
     "F":{1:(1,12),2:(1,12),3:(3,10),4:(6,10)}},
    ("Luminaliense","Meridional","Costera occidental","Costera septentrional","Nororiental","Oriental y suroriental"),
    (("Luminalia",),("Novarte","Boceto","Acuarela","Vánitas","Odisea"),
     ("Relieve","Petroglifo","Calanthe","Salinas"),("Yantra","Témpera","Crómlech","Laguna"),
     ("Romantis","Fresco"),("Fluxus","Fractal","Mosaico","Batik","Florida","Gloria")),4)
REGIONS[KALOS.code]=KALOS
GALAR=Federation("GAL","Galar","galar",
    {"M":{1:(1,20),2:(1,24),3:(1,24),4:(1,24),5:(1,24),6:(2,22),7:(4,22),8:(8,20),9:(16,18),10:(32,16)},
     "F":{1:(1,12),2:(1,12),3:(2,12),4:(4,12),5:(8,12),6:(16,12)}},
    ("Wyndon","Northeast","Hammerlocke","Northwest","Motostoke","Turffield","Hulbury","Southern"),
    (("Puntera",),("Auriga","Crampón","Isla de la Armadura"),("Artejo",),("Ladera","Plié"),
     ("Pistón",),("Hoyuelo",),("Amura",),("Par","Yarda","Villa Helada")),4)
REGIONS[GALAR.code]=GALAR
PALDEA=Federation("PAL","Paldea","paldea",
    {"M":{1:(1,20),2:(1,22),3:(2,18),4:(4,16),5:(8,16),6:(16,14)},
     "F":{1:(1,16),2:(1,14),3:(2,12),4:(4,12),5:(8,12)}},
    ("Meseta Norte","Meseta Sur","Suroccidental","Cantarense","Occidental","Septentrional","Nororiental","Suroriental"),
    (("Meseta",),("Meseta","Ataifor","Cahíz"),("Alforno","Pirotín"),("Cántara",),("Marinada","Mestura"),("Hozkailu",),("Leudal","Veta"),("Altamía",)),4)
REGIONS[PALDEA.code]=PALDEA
