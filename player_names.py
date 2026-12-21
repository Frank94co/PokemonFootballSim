"""Repertorios originales de nombres de futbolistas ficticios, sin dependencias externas.

Las regiones son nacionalidades del simulador; los repertorios son inspiración
lingüística, no datos demográficos ni un sistema de fichajes internacionales.
"""
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class NamePool:
    male: tuple[str, ...]
    female: tuple[str, ...]
    surnames: tuple[str, ...]


def pool(male, female, surnames):
    # El separador | permite nombres compuestos y apellidos con espacios.
    def parse(s):
        return tuple(dict.fromkeys(x.strip() for x in s.split("|") if x.strip()))
    return NamePool(parse(male), parse(female), parse(surnames))


JAPANESE = pool(
    """Akihiro|Akira|Aoi|Arata|Asahi|Atsushi|Daichi|Daiki|Daisuke|Eiji|Fumiya|Genki|Haru|Haruki|Haruto|Hayate|Hayato|Hideaki|Hikaru|Hiroaki|Hiroki|Hiromu|Hiroshi|Hiroto|Hiroyuki|Hiroya|Hisashi|Ibuki|Itsuki|Jun|Junpei|Kaito|Kakeru|Kazuki|Kazuma|Kazunari|Kazuto|Keigo|Keisuke|Kenta|Kentaro|Kento|Kiyoshi|Kohei|Koji|Koki|Kosuke|Kota|Kotaro|Makoto|Masaki|Masato|Masaya|Minato|Naoki|Naoya|Noboru|Ren|Riku|Rintaro|Ritsu|Ryota|Ryo|Ryohei|Ryusei|Satoru|Seiya|Shin|Shinji|Shogo|Shota|Shun|Shunsuke|Shuto|Soma|Sosuke|Taichi|Taiga|Taiki|Takeru|Takumi|Takuya|Tatsuya|Teppei|Tomoya|Toru|Tsubasa|Yamato|Yasuhito|Yohei|Yoshiaki|Yuki|Yuma|Yusuke|Yuta|Yuto|Yuya""",
    """Ai|Aika|Airi|Akane|Akari|Akiko|Ami|Aoi|Asuka|Aya|Ayaka|Ayane|Ayano|Chiharu|Chika|Chisato|Emi|Eri|Fuka|Hana|Haruka|Haruna|Hikari|Hina|Hinata|Honoka|Ichika|Izumi|Juri|Kaede|Kaho|Kana|Kanako|Kanon|Karen|Kasumi|Koharu|Kokona|Kotone|Mai|Maika|Maki|Mana|Manami|Mao|Mari|Marika|Mayu|Megumi|Mei|Michiru|Mika|Miku|Minami|Mio|Misaki|Mitsuki|Miyu|Mizuki|Moe|Momoka|Nanami|Nao|Natsuki|Natsumi|Nozomi|Rei|Rena|Rika|Riko|Rin|Rina|Rio|Saki|Sakura|Satomi|Saya|Sayaka|Sayuri|Shiori|Sora|Suzuka|Suzune|Tomoka|Tomomi|Wakana|Yui|Yuina|Yuka|Yukari|Yuki|Yume|Yuna|Yuri""",
    """Abe|Adachi|Aihara|Aizawa|Akita|Ando|Aoki|Arai|Arakawa|Asano|Baba|Chiba|Endo|Enomoto|Fujii|Fujimoto|Fujita|Fujiwara|Fukuda|Fukui|Fukushima|Furukawa|Goto|Hamada|Hara|Harada|Hasegawa|Hashimoto|Hattori|Hayashi|Higuchi|Hirano|Hirata|Honda|Hori|Hoshino|Iida|Ikeda|Imai|Inoue|Ishida|Ishii|Ishikawa|Ito|Iwasaki|Kaneko|Kato|Kawabata|Kawaguchi|Kawai|Kawamura|Kikuchi|Kimura|Kinoshita|Kishimoto|Kitagawa|Kitamura|Kobayashi|Kojima|Kondo|Koyama|Kubo|Kudo|Kumagai|Kurihara|Maeda|Maruyama|Masuda|Matsuda|Matsui|Matsumoto|Matsushita|Matsuura|Miyamoto|Miyazaki|Mizuno|Mori|Morita|Murakami|Murata|Nagata|Naito|Nakagawa|Nakajima|Nakamura|Nakano|Nakanishi|Nakata|Nishida|Nishimura|Noguchi|Nomura|Ogawa|Okada|Okamoto|Okazaki|Ono|Osawa|Ota|Saito|Sakai|Sakamoto|Sasaki|Sato|Shibata|Shimada|Shimizu|Sugawara|Sugimoto|Suzuki|Takahashi|Takeda|Takagi|Takano|Takeuchi|Tamura|Tanaka|Taniguchi|Tsuchiya|Uchida|Ueda|Ueno|Wada|Watanabe|Yamada|Yamaguchi|Yamamoto|Yamashita|Yamazaki|Yano|Yokoyama|Yoshida|Yoshikawa"""
)

AMERICAN = pool(
    """Aaron|Adam|Adrian|Aidan|Alex|Andrew|Anthony|Austin|Benjamin|Blake|Brandon|Bryce|Caleb|Cameron|Carson|Carter|Chase|Christian|Christopher|Cody|Cole|Colin|Connor|Daniel|Darius|David|Devin|Dominic|Dylan|Elijah|Eric|Ethan|Evan|Gabriel|Gavin|Grayson|Hunter|Isaac|Isaiah|Jack|Jackson|Jacob|Jalen|James|Jared|Jason|Jayden|Jeremy|Jesse|Jordan|Joseph|Joshua|Julian|Justin|Kai|Kayden|Kevin|Kyle|Landon|Leo|Liam|Logan|Lucas|Luke|Marcus|Mason|Matthew|Micah|Michael|Miles|Nathan|Nicholas|Noah|Oliver|Owen|Parker|Patrick|Preston|Reed|Ryan|Samuel|Sebastian|Sean|Spencer|Terrence|Thomas|Travis|Trevor|Tyler|Wesley|William|Wyatt|Xavier|Zachary""",
    """Abigail|Addison|Alexandra|Alexis|Alice|Allison|Alyssa|Amelia|Anna|Ashley|Aubrey|Audrey|Autumn|Ava|Avery|Bella|Brianna|Brooke|Cameron|Caroline|Charlotte|Chloe|Claire|Danielle|Delaney|Diana|Ella|Ellie|Elizabeth|Emily|Emma|Erin|Eva|Faith|Gabrielle|Gianna|Grace|Hailey|Hannah|Harper|Hazel|Isabella|Jade|Jasmine|Jenna|Jessica|Jordan|Julia|Kayla|Kennedy|Kelsey|Lauren|Leah|Lily|Lucy|Mackenzie|Madeline|Madison|Maya|Megan|Melanie|Mia|Morgan|Naomi|Natalie|Nicole|Nina|Nora|Olivia|Paige|Payton|Peyton|Quinn|Rachel|Reagan|Riley|Ruby|Samantha|Sarah|Savannah|Sienna|Skylar|Sofia|Sophia|Stella|Summer|Sydney|Taylor|Trinity|Vanessa|Victoria|Violet|Willow|Zoe""",
    """Adams|Allen|Anderson|Armstrong|Bailey|Baker|Barnes|Bell|Bennett|Bishop|Black|Brooks|Brown|Bryant|Butler|Campbell|Carter|Chapman|Clark|Cole|Coleman|Collins|Cook|Cooper|Cox|Crawford|Davis|Dawson|Dixon|Edwards|Ellis|Evans|Fisher|Fletcher|Foster|Freeman|Gibson|Graham|Grant|Gray|Green|Griffin|Hall|Hamilton|Harris|Hayes|Henderson|Hill|Howard|Hughes|Jackson|James|Jenkins|Johnson|Jones|Kelly|King|Knight|Lane|Lawrence|Lee|Lewis|Long|Marshall|Martin|Mason|Matthews|Miller|Mitchell|Moore|Morgan|Morris|Murphy|Nelson|Nguyen|O'Connor|O'Neill|Owens|Parker|Patel|Patterson|Perry|Peterson|Phillips|Porter|Price|Reed|Reynolds|Richards|Richardson|Roberts|Robinson|Rogers|Ross|Russell|Sanders|Scott|Simmons|Smith|Stewart|Sullivan|Taylor|Thomas|Thompson|Turner|Walker|Wallace|Ward|Washington|Watson|Weaver|White|Williams|Wilson|Wright|Young|Chen|Kim|Rivera|Reyes|Morales|Ortiz|Mendoza|Hernandez|Silva|Lopez"""
)

HAWAIIAN = pool(
    """Ahe|Akamu|Akoni|Alaka'i|Alapai|Alekana|Analu|Hale|Hau'oli|Ikaika|Iokepa|Ka'eo|Ka'imi|Kaipo|Kaimana|Kainoa|Kale|Kalani|Kaleo|Kama|Kamaka|Kamalani|Kamalei|Kanaloa|Kanoa|Kawai|Keahi|Keaka|Keanu|Keao|Keikilani|Kekoa|Keola|Keoni|Koa|Kona|Lono|Makoa|Makana|Maleko|Mano|Nakoa|Noa|Pono|Waiola""",
    """Ailana|Alana|Anela|Ani|Halia|Hau'oli|Hi'ilani|Hina|Ho'olana|Iolana|Kahealani|Kaila|Kailani|Kaimana|Ka'iulani|Kala|Kalani|Kalea|Kalena|Kamala|Kamalani|Kapua|Kau'i|Kawena|Keala|Kealani|Kealoha|Kehaulani|Keilani|Kiana|Kiele|Kielelani|Kili|Lani|Lehua|Leilani|Lokelani|Luana|Mahina|Maile|Makana|Malie|Malia|Mele|Melia|Moana|Nalani|Nani|Noelani|Pualani|U'ilani|Waiola""",
    """Ahuna|Aiona|Akana|Alama|Alapa|Alo|Haili|Hakuole|Hanohano|Ho'opi'i|Kahaialii|Kahale|Kahalewai|Kahanu|Kahapea|Kahawai|Kahele|Kahoano|Kaholokula|Kahua|Kai|Kahele|Kahelemauna|Kaili|Kalama|Kalani|Kalaukoa|Kaleikini|Kalua|Kamaka|Kamau|Kamealoha|Kanaka'ole|Kane|Kaneakua|Kaohu|Kapahu|Kapono|Kapu|Kauahi|Kaua|Kauhi|Kauwe|Kawaakoa|Kawamoto|Kea|Keahi|Keala|Kealoha|Keanu|Keawe|Kekahuna|Kekoa|Keli'i|Keli'ikoa|Keli'ipio|Kila|Koa|Kuamoo|Kukahiko|Lanai|Lau|Leong|Mahoe|Makua|Mahi|Mahi'ai|Makanani|Mau|Nae'ole|Nakamura|Namaka|Naparaha|Nohara|Pa'ahana|Pacheco|Pahia|Palakiko|Pali|Pang|Pio|Santos|Silva|Wong|Yamashiro"""
)

FRENCH = pool(
    """Adrien|Alexandre|Alexis|Antoine|Arthur|Augustin|Axel|Baptiste|Benjamin|Camille|Clément|Corentin|Damien|Dorian|Édouard|Éliott|Émile|Enzo|Esteban|Étienne|Fabien|Félix|Flavien|Florian|Gabin|Gabriel|Gaël|Gaspard|Guillaume|Hugo|Jérémy|Jules|Julien|Kylian|Léo|Léon|Loïc|Louis|Loup|Lucas|Maël|Malo|Mathéo|Mathieu|Mathis|Maxence|Maxime|Mickaël|Nathan|Nicolas|Noé|Nolan|Olivier|Paul|Pierre|Quentin|Raphaël|Rémi|Romain|Samuel|Sébastien|Simon|Théo|Thomas|Timéo|Tom|Tristan|Valentin|Victor|Vincent|Yann|Yanis|Yohan|Yves|Amine|Ilyes|Karim|Mehdi|Nassim|Rayan|Sofiane|Yacine""",
    """Adèle|Agathe|Alice|Alicia|Amandine|Anaïs|Andréa|Angèle|Anna|Apolline|Aurore|Axelle|Camille|Célia|Céline|Charlotte|Chloé|Clara|Clémence|Coline|Constance|Éléa|Élise|Élodie|Éloïse|Émilie|Emma|Estelle|Eva|Flavie|Gabrielle|Hélène|Inès|Iris|Jade|Jeanne|Julie|Juliette|Justine|Lana|Laura|Léa|Léna|Léonie|Lila|Lilou|Lina|Lisa|Lola|Lou|Louane|Louise|Lucie|Maëlle|Manon|Margaux|Margot|Marie|Mathilde|Mélanie|Mélina|Morgane|Nina|Noémie|Océane|Pauline|Romane|Rose|Salomé|Sarah|Solène|Sophie|Thaïs|Valentine|Victoire|Yasmine|Amel|Aya|Farah|Imane|Nour|Samira|Soraya|Zohra""",
    """André|Arnaud|Aubert|Aubry|Barbier|Benoît|Berger|Bernard|Bertrand|Blanc|Blanchard|Bonnet|Boucher|Boulanger|Bourgeois|Boyer|Brun|Caron|Charpentier|Chevalier|Clément|Collin|Colin|Cordier|Cousin|David|Delattre|Delcourt|Delmas|Denis|Deschamps|Descamps|Dufour|Dumas|Dumont|Dupont|Dupuis|Durand|Duval|Fabre|Faure|Fernandez|Fleury|Fontaine|Fournier|Garnier|Gaudin|Gauthier|Gérard|Girard|Giraud|Gonzalez|Guérin|Guillaume|Henry|Hubert|Jacquet|Joly|Lacroix|Lambert|Laurent|Le Bihan|Le Gall|Le Goff|Le Roux|Lefebvre|Leclerc|Lemaire|Leroy|Legrand|Lopez|Marchand|Maréchal|Marin|Martin|Martinez|Masson|Mathieu|Mercier|Meunier|Michel|Moreau|Morel|Morin|Moulin|Nguyen|Noël|Perrin|Perrot|Petit|Picard|Pierre|Poirier|Renard|Renaud|Richard|Robert|Roche|Roger|Rolland|Rousseau|Roussel|Roux|Roy|Schmitt|Simon|Tessier|Thomas|Vidal|Vincent|Diallo|Diop|Benali|Benhamou|Bensaïd|Boukari|Traoré|Laïbi|Haddad"""
)

BRITISH = pool(
    """Aaron|Adam|Alasdair|Alex|Alfie|Archie|Arthur|Ben|Benjamin|Brodie|Callum|Cameron|Charlie|Connor|Daniel|Dylan|Edward|Elliot|Ewan|Finlay|Finn|Fraser|Freddie|George|Harry|Harvey|Hector|Henry|Hugh|Iain|Isaac|Jack|Jacob|Jake|James|Jamie|Joe|Joseph|Joshua|Jude|Kieran|Kyle|Lachlan|Leo|Lewis|Liam|Logan|Louis|Luke|Mason|Matthew|Max|Michael|Morgan|Nathan|Niall|Noah|Oliver|Oscar|Owen|Patrick|Rhys|Rory|Rowan|Ryan|Samuel|Sean|Sebastian|Stanley|Theo|Thomas|Toby|Tom|Tyler|William|Zachary|Ali|Arjun|Bilal|Haris|Hamza|Ibrahim|Isa|Jamal|Omar|Rehan|Zain""",
    """Abbie|Abigail|Alice|Amelia|Anna|Aoife|Arabella|Ashleigh|Ava|Bethan|Bethany|Caitlin|Cara|Cerys|Charlotte|Chloe|Daisy|Darcey|Eleanor|Eilidh|Ellie|Elsie|Emily|Emma|Erin|Eva|Eve|Evie|Ffion|Florence|Freya|Georgia|Grace|Hannah|Harriet|Holly|Imogen|Isla|Jessica|Katie|Keira|Laura|Lily|Lois|Lucy|Mabel|Maisie|Megan|Millie|Molly|Niamh|Orla|Olivia|Phoebe|Poppy|Rachel|Robyn|Rosie|Ruby|Saoirse|Scarlett|Sian|Sofia|Sophie|Tegan|Thea|Violet|Zara|Aisha|Amara|Anaya|Anika|Fatima|Hana|Jaya|Mariam|Maryam|Maya|Priya|Sana|Yasmin""",
    """Adams|Allen|Anderson|Armstrong|Atkinson|Barker|Barrett|Baxter|Bell|Bennett|Black|Booth|Boyle|Bradley|Brown|Bruce|Burns|Campbell|Carter|Chapman|Clarke|Cole|Collins|Cook|Cooper|Crawford|Davies|Dawson|Doherty|Donaldson|Douglas|Doyle|Duncan|Edwards|Ellis|Evans|Ferguson|Finlayson|Fisher|Fleming|Fletcher|Foster|Fraser|Gallagher|Gibson|Gordon|Graham|Grant|Gray|Green|Griffiths|Hamilton|Harding|Harris|Harrison|Hart|Henderson|Higgins|Hill|Hodgson|Howell|Hughes|Hunter|Jackson|James|Jenkins|Johnston|Jones|Kelly|Kerr|King|Lewis|Lloyd|MacDonald|MacGregor|MacKenzie|MacLeod|Martin|McBride|McCarthy|McDonald|McIntosh|McKay|McKenzie|McLean|McMillan|Miller|Mitchell|Moore|Morgan|Morris|Murray|O'Brien|O'Neill|Owen|Parker|Parry|Paterson|Phillips|Powell|Price|Rees|Reid|Richards|Robertson|Robinson|Rogers|Ross|Russell|Scott|Shaw|Simpson|Smith|Stewart|Sutherland|Taylor|Thomas|Thompson|Turner|Walker|Wallace|Walsh|Watson|White|Williams|Wilson|Wood|Wright|Young|Ahmed|Ali|Begum|Iqbal|Khan|Mehta|Patel|Rahman|Shah|Singh|Hussain"""
)

SPANISH = pool(
    """Adrià|Adrián|Aitor|Álex|Alejandro|Alonso|Álvaro|Ander|Andrés|Ángel|Antonio|Arnau|Asier|Biel|Borja|Bruno|Carlos|César|Cristian|Daniel|David|Diego|Eduardo|Eloy|Enrique|Eric|Ferran|Fernando|Fran|Francisco|Gabriel|Gerard|Gonzalo|Guillermo|Héctor|Hugo|Iago|Iker|Iñaki|Íñigo|Isaac|Ismael|Iván|Jaime|Javier|Joel|Jon|Jordi|Jorge|José|Josep|Juan|Julen|Leo|Lucas|Luis|Manel|Marc|Marcos|Mario|Martí|Martín|Mateo|Mikel|Miguel|Nicolás|Oriol|Óscar|Pablo|Pau|Pedro|Pol|Rafael|Raúl|Rodrigo|Rubén|Santi|Sergio|Unai|Víctor|Xabier|Xavi|Xoán|Xurxo|Yeray|Youssef|Álvar|Aarón|Joseba|Peio|Carles|Guillem""",
    """Aina|Ainhoa|Aitana|Alba|Alejandra|Amaia|Amaya|Ana|Andrea|Anna|Ane|Ariane|Ariadna|Beatriz|Berta|Candela|Carlota|Carmen|Carla|Celia|Clara|Claudia|Cristina|Daniela|Elena|Elisa|Elsa|Emma|Esther|Eva|Gabriela|Helena|Icíar|Idoia|Inés|Irene|Irati|Isa|Isabel|Itziar|Jana|Jimena|Laia|Lara|Laura|Leire|Leyre|Lidia|Lola|Lucía|Luna|Maialen|Maitane|Malen|Mar|Mara|María|Marina|Marta|Martina|Mencía|Mireia|Naiara|Nerea|Noa|Noelia|Nora|Núria|Oihana|Olivia|Paula|Pilar|Raquel|Rocío|Sara|Silvia|Sofía|Teresa|Uxue|Valentina|Valeria|Vega|Vera|Victoria|Xiana|Aroa|Neus|Estel|Mariona|Mercè|Sabela|Yasmina|Salma""",
    """Agirre|Aguilar|Alarcón|Alba|Alonso|Álvarez|Amat|Andrés|Aranda|Ares|Arias|Arribas|Arroyo|Artola|Azcárate|Barbero|Blanco|Boix|Bravo|Cabrera|Calvo|Cano|Carmona|Carrasco|Carreras|Casado|Casas|Castelló|Castillo|Castro|Cervera|Cid|Cortés|Costa|Crespo|Cuesta|Delgado|Díaz|Domínguez|Durán|Echeverría|Elizalde|Escudero|Esteban|Esteve|Fernández|Ferrer|Flores|Franco|Fuentes|Gallardo|García|Garrido|Gil|Giménez|Gómez|González|Gutiérrez|Hernández|Herrero|Hidalgo|Ibáñez|Iglesias|Iriarte|Jiménez|Lago|León|Llorente|López|Lozano|Luna|Marín|Márquez|Martín|Martínez|Medina|Méndez|Molina|Montero|Mora|Morales|Moreno|Muñoz|Nadal|Navarro|Nieto|Noguera|Ochoa|Olaizola|Ortega|Ortiz|Otero|Pascual|Pastor|Peña|Pérez|Piqué|Prat|Prieto|Puig|Ramírez|Ramos|Rey|Ribas|Ríos|Rivas|Robles|Roca|Rodríguez|Román|Romero|Ros|Rubio|Ruiz|Sáez|Sala|Salas|Sánchez|Santamaría|Santos|Sanz|Serra|Serrano|Soler|Soto|Suárez|Tejada|Torres|Ugarte|Uribe|Varela|Vázquez|Vega|Velasco|Vicente|Vidal|Vila|Villanueva|Zabala|Zamora|Zubizarreta|Lasa|Aranburu|Fàbregas|Pujol|Riera|Font|Estévez|Núñez|Fariña|Bermúdez|Carballo|de la Fuente|de la Cruz|del Río|de Miguel"""
)

REGION_NAMES = {
    "KNT": "Kanto", "JHT": "Johto", "HON": "Hoenn", "SIN": "Sinnoh",
    "TES": "Teselia", "ALO": "Alola", "KAL": "Kalos", "GAL": "Galar", "PAL": "Paldea",
}
POOLS = {
    **dict.fromkeys(("KNT", "JHT", "HON", "SIN"), JAPANESE),
    "TES": AMERICAN, "ALO": HAWAIIAN, "KAL": FRENCH,
    "GAL": BRITISH, "PAL": SPANISH,
}
ALOLA_HAWAIIAN_SHARE = 0.80
PALDEA_DOUBLE_SURNAME_SHARE = 0.35


def generate_name(region, gender, *, rng=None, used=None):
    """Devuelve (nombre, apellidos); permite RNG inyectado y evitar homónimos
    dentro de la plantilla. Los homónimos entre clubes sí son normales.
    """
    rng = random if rng is None else rng
    if region not in POOLS:
        raise ValueError(f"Región sin repertorio de nombres: {region}")
    if gender not in ("M", "F"):
        raise ValueError(f"Rama desconocida: {gender}")
    used = set() if used is None else used
    for _ in range(1000):
        p = POOLS[region]
        if region == "ALO" and rng.random() >= ALOLA_HAWAIIAN_SHARE:
            p = AMERICAN
        first = rng.choice(p.male if gender == "M" else p.female)
        last = rng.choice(p.surnames)
        if region == "PAL" and rng.random() < PALDEA_DOUBLE_SURNAME_SHARE:
            second = rng.choice(p.surnames)
            if second != last:
                last += " " + second
        pair = (first, last)
        if pair not in used:
            return pair
    raise RuntimeError("No se pudo generar un nombre distinto en la plantilla")
