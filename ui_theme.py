"""Shared, server-rendered chrome for all ten federations (no external assets)."""
from html import escape

# Primary and secondary are editorial interpretations of the paired games.
# Dark header and foreground primary are contrast-safe on white.
FEDERATIONS = {
    "JHT": ("Johto", "/", "Oro y Plata", "JO", "#76520b", "#d3ac4d", "#aebacb", "#3d2c0d"),
    "KNT": ("Kanto", "/kanto", "Rojo y Azul", "KA", "#a12732", "#dc4750", "#356bb7", "#641e2a"),
    "HON": ("Hoenn", "/hoenn", "Rubí y Zafiro", "HO", "#92234d", "#bd3866", "#3261ad", "#48204a"),
    "SIN": ("Sinnoh", "/sinnoh", "Diamante y Perla", "SI", "#35618b", "#81b8dc", "#e2a8cc", "#303f70"),
    "TES": ("Teselia", "/teselia", "Negro y Blanco", "TE", "#333944", "#5e6570", "#f1f2f4", "#161b24"),
    "KAL": ("Kalos", "/kalos", "X e Y", "KL", "#214990", "#4274c8", "#d74257", "#1c2f61"),
    "ALO": ("Alola", "/alola", "Sol y Luna", "AL", "#a64b0b", "#f7aa36", "#6055ad", "#4c306e"),
    "GAL": ("Galar", "/galar", "Espada y Escudo", "GA", "#006a85", "#18b9d7", "#d93462", "#16415c"),
    "PAL": ("Paldea", "/paldea", "Escarlata y Púrpura", "PA", "#a83a35", "#e55c49", "#8452bd", "#46256b"),
    "FIFP": ("FIFP", "/fifp", "Internacional", "FI", "#17528e", "#488fcd", "#ffffff", "#102e55"),
}

def chrome(region):
    name, path, inspiration, initials, primary, bright, secondary, deep = FEDERATIONS[region]
    full = "Federación Internacional de Fútbol Pokémon" if region == "FIFP" else f"Federación de Fútbol de {name}"
    links = "".join(
        f'<a href="{p}"' + (' aria-current="page"' if k==region else '') +
        f'><span class="fed-dot" style="--dot:{b}"></span>{escape(n)}</a>'
        for k,(n,p,_,_,_,b,_,_) in FEDERATIONS.items()
    )
    options = "".join(
        f'<option value="{p}"' + (' selected' if k==region else '') +
        f'>{escape(n)}</option>' for k,(n,p,*_) in FEDERATIONS.items()
    )
    return f'''<header class="fed-header">
      <div class="fed-top">
        <a class="fed-brand" href="{path}" aria-label="{escape(full)}">
          <span class="fed-mark" aria-hidden="true"><span>{initials}</span></span>
          <span><span class="fed-name">{escape(name)}</span><span class="fed-full">{escape(full)}</span></span>
        </a>
        <label class="fed-switch">Federación <select aria-label="Cambiar de federación" onchange="window.location.assign(this.value)">{options}</select></label>
      </div>
      <nav class="fed-links" aria-label="Federaciones">{links}<a href="/gestion?region={region if region != "FIFP" else ""}">Gestión de clubes</a></nav>
    </header>'''

def themed_page(html, region):
    name,path,inspiration,initials,primary,bright,secondary,deep=FEDERATIONS[region]
    css=f"--brand:{primary};--brand-bright:{bright};--brand-secondary:{secondary};--brand-deep:{deep}"
    return html.replace("FEDERATION_HEADER",chrome(region)).replace('<body>',f'<body data-federation="{region}" style="{css}">',1)
