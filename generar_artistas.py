#!/usr/bin/env python3
"""Genera una página estática por artista a partir de datos/artistas/<slug>.json.

Cada JSON se rellena a mano contra la WEB OFICIAL del artista (o de su promotora)
y lleva la fecha de la última revisión. Las fechas ya pasadas se quitan solas al
regenerar. Uso:  python3 generar_artistas.py
"""
import json, html, datetime, pathlib, re
from urllib.parse import quote, urlsplit


# Imagen genérica de la web para los datos estructurados de eventos (Google pide 16:9, 4:3 y 1:1).
IMAGENES_EVENTO = [f"https://proximosconciertos.es/img/proximos-conciertos-{r}.png" for r in ("16x9", "4x3", "1x1")]

RAIZ = pathlib.Path(__file__).parent
HOY = datetime.date.today()
MESES = ["enero","febrero","marzo","abril","mayo","junio","julio","agosto",
         "septiembre","octubre","noviembre","diciembre"]
DIAS = ["lunes","martes","miércoles","jueves","viernes","sábado","domingo"]
e = html.escape



def poner_afiliados(a):
    """Enlace de afiliado automático (Awin) para la venta en El Corte Inglés. Programa aprobado en diciembre de 2026.
    El enlace oficial del JSON no se toca: aquí solo se rellena «afiliado» al generar."""
    for f in a["fechas"]:
        url = f.get("entradas") or ""
        if not f.get("afiliado") and (urlsplit(url).hostname or "").endswith("elcorteingles.es"):
            f["afiliado"] = f"https://www.awin1.com/cread.php?awinmid=13034&awinaffid=3033279&clickref=pc-{a['slug']}&ued={quote(url, safe='')}"
    return a


def fecha_larga(d):
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month-1]} de {d.year}"


def fecha_corta(d):
    return f"{d.day} de {MESES[d.month-1]}"


def fin(f):
    """Último día de la fecha: el propio día, o el último del festival si va con «fecha_fin»."""
    return datetime.date.fromisoformat(f.get("fecha_fin") or f["fecha"])


def dias_corto(f):
    """«25 de marzo», o «25-27 de marzo» si es un festival de varios días."""
    d, h = datetime.date.fromisoformat(f["fecha"]), fin(f)
    if h == d:
        return fecha_corta(d)
    if h.month == d.month:
        return f"{d.day}-{h.day} de {MESES[d.month-1]}"
    return f"{fecha_corta(d)} al {fecha_corta(h)}"


def en_recinto(r):
    """«en el Movistar Arena», «en la Plaza de Toros…» o «en Muelle Live»."""
    if r == "Recinto por confirmar":
        return "en un recinto por confirmar"
    if re.match(r"(Movistar|Roig|Navarra|Buesa|Bizkaia|Gran Canaria) Arena|Coliseum|Palau|Palacio|Pabellón|Auditorio|Estadio|Teatro|Recinto|Parking|Espacio|Polideportivo|Riyadh|Bilbao Arena", r):
        return "en el " + r
    return ("en la " if re.match(r"Plaza|Campa ", r) else "en ") + r


def cuando(fs):
    """«el martes 26 de octubre de 2027, a las 20:30, en el Movistar Arena». Junta las fechas del mismo recinto y hora."""
    grupos = {}
    for f in fs:
        grupos.setdefault((f["recinto"], f.get("hora")), []).append("el " + fecha_larga(datetime.date.fromisoformat(f["fecha"])))
    return "; ".join(f"{lista_y(ds)}, {('a las ' + h + ', ') if h else ''}{en_recinto(r)}{'' if h else ' (hora por confirmar)' if len(grupos) > 1 else '. La hora está por confirmar'}"
                     for (r, h), ds in grupos.items())


def poner_horas(a):
    """Si la web del artista no da la hora pero el recinto ya la publica en su agenda (datos.js), se usa la del recinto."""
    ag = json.loads(re.sub(r"^.*?window\.AGENDA = |;\s*$", "", (RAIZ / "datos.js").read_text(encoding="utf-8"), flags=re.S))["eventos"]
    for f in a["fechas"]:
        if not f.get("fecha_fin"):
            hs = {ev["fecha"][11:16] for ev in ag if ev["fecha"][:10] == f["fecha"] and ev["recinto"] == f["recinto"]
                  and re.search(r"\b" + re.escape(a["artista"].lower()) + r"\b", ev["titulo"].lower()) and len(ev["fecha"]) > 10 and ev["fecha"][11:16] != "00:00"}
            if f.get("hora"):
                if hs and f["hora"] not in hs:
                    print(f"⚠ {a['artista']} {f['fecha']}: la ficha dice {f['hora']} y el {f['recinto']} {', '.join(sorted(hs))}. Comprobar")
                continue
            if len(hs) == 1:
                f["hora"] = hs.pop()
                print(f"  {a['artista']} {f['fecha']}: hora {f['hora']} según el {f['recinto']}")
    return a


def lista_y(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]


def textos(a, fechas, ciudades):
    """Texto que se escribe solo con los datos ya verificados: resumen de la gira, cómo llegar y fechas pasadas.
    No se añade nada que no esté en el JSON del artista o en la guía del recinto."""
    n, s = len(fechas), ""
    pasadas = sorted((f for f in a["fechas"] if fin(f) < HOY), key=lambda f: f["fecha"], reverse=True)
    if n:
        p, u = fechas[0], fechas[-1]
        dp = datetime.date.fromisoformat(p["fecha"])
        agot = [f for f in fechas if f.get("estado") == "agotado"]
        s += f"<h2>La gira de {e(a['artista'])} en España</h2><p>"
        if n == 1:
            s += f"{e(a['artista'])} tiene anunciado un concierto en España. Es en {e(p['ciudad'])}, {e(cuando([p]))}."
        else:
            s += (f"Hay {n} fechas anunciadas en {len(ciudades)} {'ciudades' if len(ciudades) > 1 else 'ciudad'}. "
                  f"La primera es en {e(p['ciudad'])}, el {fecha_larga(dp)}, y la última en {e(u['ciudad'])}, "
                  f"el {fecha_larga(datetime.date.fromisoformat(u['fecha']))}.")
        s += "</p>"
        if agot:
            s += ("<p>Según la última revisión, " + "ya no quedan entradas para "
                  + e(lista_y([f"{f['ciudad']} ({dias_corto(f)})" for f in agot])) + ".</p>")
    guias = ""
    for g in sorted((RAIZ / "datos" / "recintos").glob("*.json")):
        rec = json.loads(g.read_text(encoding="utf-8"))
        aqui = [f for f in fechas if f["recinto"] == rec["nombre"]]
        if aqui:
            guias += (f"<h3>{e(rec['nombre'])}, en {e(rec['ciudad'])}</h3><p>{e(lista_y([dias_corto(f) for f in aqui]).capitalize())}. "
                      f"{e(rec['resumen'])} Tienes los accesos, el parking y lo que no se puede llevar en la "
                      f"<a href=\"../recintos/{rec['slug']}.html\">guía del {e(rec['nombre'])}</a>.</p>")
    if guias:
        s += "<h2>Cómo llegar al concierto</h2>" + guias
    if pasadas:
        s += (f"<h2>Fechas que ya han pasado</h2><p>Estos conciertos de {e(a['artista'])} en España ya no están a la venta.</p><ul class=\"resumen\">"
              + "".join(f"<li>{fecha_larga(datetime.date.fromisoformat(f['fecha'])).capitalize()}: {e(f['recinto'])}, {e(f['ciudad'])}</li>" for f in pasadas) + "</ul>")
    return s


def otras_giras(slug):
    ls = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((RAIZ / "datos" / "artistas").glob("*.json"))]
    return ('<h2>Otras giras por España</h2><ul class="resumen">' + "".join(
        f"<li><a href=\"{o['slug']}.html\">Conciertos de {e(o['artista'])}</a></li>" for o in ls if o["slug"] != slug) + "</ul>")


def pagina(a):
    fechas = [f for f in a["fechas"] if fin(f) >= HOY]
    fechas.sort(key=lambda f: f["fecha"])
    rev = datetime.date.fromisoformat(a["revisado"])
    anios = sorted({f["fecha"][:4] for f in fechas})
    if not anios:   # gira terminada: se busca por el año que acaba de pasar y por el siguiente
        anios = sorted({f["fecha"][:4] for f in a["fechas"]} | {str(HOY.year + (HOY.month == 12))})[-2:]
    anio_txt = " y ".join(anios)
    ciudades = []
    for f in fechas:
        if f["ciudad"] not in ciudades:
            ciudades.append(f["ciudad"])
    n = len(fechas)

    titulo = f"Conciertos de {a['artista']} {anio_txt}: fechas y entradas"
    desc = (f"Todas las fechas de {a['artista']} en España: {n} conciertos del {a['gira']} en "
            f"{', '.join(ciudades[:-1])} y {ciudades[-1]}, con hora, recinto y enlace a la venta oficial."
            if n else a.get("sin_fechas") or f"{a['artista']} no tiene ahora mismo conciertos con entradas a la venta en España.")

    filas, por_ciudad = [], {}
    for f in fechas:
        d = datetime.date.fromisoformat(f["fecha"])
        por_ciudad.setdefault(f["ciudad"], []).append(dias_corto(f))
        rango = fin(f) != d
        hora = f.get("hora", "")
        estado = f.get("estado", "")
        destino = f.get("entradas") or f.get("ficha") or a["fuente"]
        etiqueta = {"agotado": f"Agotado (a {rev.day}/{rev.month})", "ultimas": "Últimas entradas"}.get(estado, "")
        boton = "Ver en la web oficial ↗" if estado == "agotado" or not f.get("entradas") else "Entradas oficiales ↗"
        gira_f = f" · {e(f['gira'])}" if f.get("gira") else ""
        filas.append(f"""<li class="row{' soldout' if estado == 'agotado' else ''}">
  <div class="cal"><b>{f"{d.day}-{fin(f).day}" if rango and fin(f).month == d.month else d.day}</b><small>{MESES[d.month-1][:3]}</small></div>
  <div class="info">
    <strong>{e(f['ciudad'])}{f' <em class="tag-{estado}">{etiqueta}</em>' if etiqueta else ''}</strong>
    <span>{e(f['recinto'])} · {(f"Festival del {dias_corto(f)} de {d.year} · día de {e(a['artista'])} por confirmar" if rango else fecha_larga(d).capitalize() + " · " + (e(hora) + ' h' if hora else 'hora por confirmar'))}{gira_f}</span>
  </div>
  <a class="btn" href="{e(f.get('afiliado') or destino)}" target="_blank" rel="noopener {'sponsored' if f.get('afiliado') else 'nofollow'}">{boton}</a>
</li>""")

    resumen = "".join(
        f"<li><b>{e(c)}</b>: {', '.join(ds)}</li>" for c, ds in por_ciudad.items())

    eventos_ld = [{
        "@type": "MusicEvent",
        "name": (f"{a['artista']} en {f['recinto']}" if f.get("fecha_fin")
                 else f"{a['artista']} · {a['gira']} en {f['ciudad']}"),
        "startDate": f"{f['fecha']}T{f['hora']}:00" if f.get("hora") else f["fecha"],
        **({"endDate": f["fecha_fin"]} if f.get("fecha_fin") else {}),
        **({"endDate": f["fecha_fin"]} if f.get("fecha_fin") else {}),
        "description": (f"{a['artista']} en {f['recinto']} ({f['ciudad']}), festival del {dias_corto(f)} de {f['fecha'][:4]}; "
                        f"el día de su actuación está por confirmar. Fechas verificadas en la {a['fuente_nombre']}."
                        if f.get("fecha_fin") else
                        f"Concierto de {a['artista']} ({a['gira']}) en {f['recinto']}, {f['ciudad']}, "
                        f"el {fecha_larga(datetime.date.fromisoformat(f['fecha']))}. Fecha verificada en la {a['fuente_nombre']}."),
        "image": IMAGENES_EVENTO,
        "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "location": {"@type": "Place", "name": f["recinto"],
                     "address": {"@type": "PostalAddress", "addressLocality": f["ciudad"], "addressCountry": "ES"}},
        "performer": {"@type": a.get("tipo", "Person"), "name": a["artista"]},
        "offers": {"@type": "Offer", "url": f.get("entradas") or f.get("ficha") or a["fuente"], "priceCurrency": "EUR",
                   "availability": "https://schema.org/SoldOut" if f.get("estado") == "agotado" else "https://schema.org/InStock"},
    } for f in fechas]
    faq = [
        (f"¿Cuándo actúa {a['artista']} en España?",
         (a.get("sin_fechas") or "Ahora mismo no hay conciertos anunciados.") if not n else
         f"Hay {n} {'fecha anunciada' if n == 1 else 'fechas anunciadas'} en España: " + "; ".join(
             f"{c}, {', '.join(ds)}" for c, ds in por_ciudad.items()) + "."),
        (f"¿Dónde se compran las entradas de {a['artista']}?",
         f"En los enlaces de venta que publica la {a['fuente_nombre']}. {'Cada fecha de esta página enlaza directamente a esa venta. ' if n else ''}"
         f"Desconfía de reventas con precios por encima del oficial."),
        (f"¿Hay conciertos de {a['artista']} en 2027?", a.get("nota_2027", "")),
    ]
    for c in ciudades[:8]:   # «concierto de X en Madrid»: así se busca
        fs = [f for f in fechas if f["ciudad"] == c and not f.get("fecha_fin")]
        if fs:
            faq.append((f"¿Cuándo es el concierto de {a['artista']} en {c}?" if len(fs) == 1 else f"¿Cuándo son los conciertos de {a['artista']} en {c}?",
                        f"{'Es' if len(fs) == 1 else 'Son'} {cuando(fs)}."
                        + (" Las entradas están agotadas según la última revisión." if all(f.get("estado") == "agotado" for f in fs) else "")))
    faq = [(q, r) for q, r in faq if r]
    # Sin fechas por delante no se enseñan ceros ni una lista vacía: se dice lo que hay.
    entradilla = ("Todas las fechas de la gira en España, con el recinto, la hora y el enlace a la venta oficial de cada concierto."
                  if n else e(a.get("sin_fechas") or "Ahora mismo no hay conciertos anunciados en España."))
    datos_hero = f"""<div class="facts">
      <div><b>{n}</b><span>conciertos</span></div>
      <div><b>{len(ciudades)}</b><span>ciudades</span></div>
      <div><b>{fecha_corta(datetime.date.fromisoformat(fechas[-1]['fecha']))}</b><span>último concierto</span></div>
    </div>""" if n else ""
    ld = {"@context": "https://schema.org", "@graph": eventos_ld + [{
        "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in faq]}]}

    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<!-- Google Analytics 4 con Consent Mode v2: todo denegado hasta que el visitante
     acepte en el aviso de /cookies.js. TIENE QUE IR ANTES de gtag.js. -->
<script>
window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}
gtag('consent','default',{{ad_storage:'denied',analytics_storage:'denied',ad_user_data:'denied',ad_personalization:'denied',wait_for_update:500}});
gtag('js',new Date());gtag('config','G-07V0S0P0MH');
</script>
<script async src="https://www.googletagmanager.com/gtag/js?id=G-07V0S0P0MH"></script>
<script src="/cookies.js" defer></script>
<title>{e(titulo)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="https://proximosconciertos.es/artistas/{a['slug']}.html">
<meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="https://proximosconciertos.es/artistas/{a['slug']}.html">
<meta property="og:type" content="website">
<meta property="og:image" content="https://proximosconciertos.es/img/proximos-conciertos-16x9.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;600;800&family=Archivo+Narrow:wght@700&display=swap" rel="stylesheet">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>
:root{{--bg:#f6f4ef;--surface:#fff;--ink:#15131a;--muted:#6b6672;--line:#e3dfd6;--accent:#e4352b;--chip:#ece8df}}
@media (prefers-color-scheme: dark){{:root:not([data-theme="light"]){{--bg:#111014;--surface:#1b1a20;--ink:#f2f0f5;--muted:#a19ca8;--line:#2c2a33;--accent:#ff4d42;--chip:#26242c}}}}
:root[data-theme="dark"]{{--bg:#111014;--surface:#1b1a20;--ink:#f2f0f5;--muted:#a19ca8;--line:#2c2a33;--accent:#ff4d42;--chip:#26242c}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Archivo,system-ui,sans-serif}}
a{{color:inherit}}
.wrap{{max-width:860px;margin:0 auto;padding:0 16px}}
header.top{{border-bottom:1px solid var(--line)}}
header.top .wrap{{display:flex;align-items:center;height:60px;gap:12px}}
.logo{{font:800 22px/1 Archivo,sans-serif;letter-spacing:-.02em;text-decoration:none;display:flex;align-items:center;gap:8px}}
.logo i{{width:12px;height:12px;border-radius:50%;background:var(--accent)}}
.crumbs{{font-size:14px;color:var(--muted);margin:20px 0 0}}
.hero{{margin:16px 0 8px;border-radius:18px;padding:28px 24px;color:#fff;background:{arte(a['artista'])};position:relative;overflow:hidden}}
.hero::after{{content:"";position:absolute;inset:0;background:repeating-linear-gradient(115deg,rgba(255,255,255,.06) 0 2px,transparent 2px 14px)}}
.hero *{{position:relative;z-index:1}}
.hero .tag{{font:600 13px Archivo,sans-serif;text-transform:uppercase;letter-spacing:.06em;opacity:.85}}
h1{{font:800 clamp(30px,5.5vw,52px)/1.02 Archivo,sans-serif;letter-spacing:-.03em;margin:6px 0 10px}}
.hero p{{margin:0;max-width:56ch;opacity:.95}}
.facts{{display:flex;gap:28px;flex-wrap:wrap;margin:18px 0 0}}
.facts b{{display:block;font:800 30px/1 Archivo,sans-serif}}
.facts span{{font-size:13px;opacity:.85}}
.rev{{font-size:14px;color:var(--muted);margin:14px 0 28px}}
h2{{font:800 24px/1.2 Archivo,sans-serif;letter-spacing:-.02em;margin:36px 0 14px}}
ul.dates{{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:10px}}
.row{{display:flex;align-items:center;gap:14px;background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:12px 14px}}
.cal{{flex:none;width:56px;text-align:center;background:var(--chip);border-radius:10px;padding:8px 0;line-height:1}}
.cal b{{display:block;font:800 22px Archivo,sans-serif}}
.cal small{{font:600 12px Archivo,sans-serif;text-transform:uppercase}}
.info{{flex:1;min-width:0;display:flex;flex-direction:column}}
.info strong{{font-size:17px}}
.info span{{font-size:14px;color:var(--muted)}}
.row em{{font-style:normal;font:600 11px Archivo,sans-serif;text-transform:uppercase;letter-spacing:.04em;padding:3px 7px;border-radius:6px;margin-left:6px;vertical-align:2px;background:var(--ink);color:var(--bg)}}
.row em.tag-ultimas{{background:var(--accent);color:#fff}}
.row.soldout .btn{{background:var(--muted)}}
.btn{{flex:none;display:inline-flex;align-items:center;border-radius:999px;padding:10px 16px;font:600 14px Archivo,sans-serif;text-decoration:none;background:var(--accent);color:#fff;white-space:nowrap}}
ul.resumen{{padding-left:20px}}
h3{{font:700 18px/1.3 Archivo,sans-serif;margin:18px 0 6px}}
details{{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:0 0 10px}}
summary{{font-weight:600;cursor:pointer}}
details p{{margin:10px 0 0;color:var(--muted)}}
.aviso{{background:var(--chip);border-radius:12px;padding:14px 16px;font-size:14px;margin:28px 0 0}}
footer{{margin-top:56px;border-top:1px solid var(--line);padding:24px 0 40px;color:var(--muted);font-size:14px}}
@media (max-width:560px){{.row{{flex-wrap:wrap}}.btn{{width:100%;justify-content:center}}}}
</style>
</head>
<body>
<header class="top"><div class="wrap"><a class="logo" href="../index.html"><i aria-hidden="true"></i>Próximos Conciertos</a></div></header>
<main class="wrap">
  <p class="crumbs"><a href="../index.html">Agenda</a> › Artistas › {e(a['artista'])}</p>
  <section class="hero">
    <div class="tag">{e(a['gira'])}</div>
    <h1>Conciertos de {e(a['artista'])} {anio_txt}</h1>
    <p>{entradilla}</p>
    {datos_hero}
  </section>
  <p class="rev">Revisado el {rev.day} de {MESES[rev.month-1]} de {rev.year} contra la <a href="{e(a['fuente'])}" rel="noopener">{e(a['fuente_nombre'])}</a>.</p>

  <h2>Fechas y entradas</h2>
  <ul class="dates">
{chr(10).join(filas) if filas else '<li>Ahora mismo no hay entradas a la venta. En cuanto se publiquen, las pondremos aquí.</li>'}
  </ul>

{f'<h2>Resumen por ciudad</h2><ul class="resumen">{resumen}</ul>' if n else ''}
  {textos(a, fechas, ciudades)}

  <h2>Preguntas frecuentes</h2>
  {''.join(f'<details><summary>{e(q)}</summary><p>{e(r)}</p></details>' for q, r in faq)}

  <p class="aviso">Próximos Conciertos no vende entradas. Los botones llevan a la venta que enlaza la propia {e(a['fuente_nombre'])}. Las fechas y los horarios pueden cambiar: confírmalos allí antes de comprar.{' Algunos botones son enlaces de afiliado: si compras a través de ellos, Próximos Conciertos puede recibir una comisión, sin que a ti te cueste más.' if any(f.get('afiliado') for f in a['fechas']) else ''}</p>
  {otras_giras(a['slug'])}
</main>
<footer><div class="wrap">Próximos Conciertos · Agenda de conciertos en España. Datos de fuentes oficiales, revisados a mano. · <a href="../contacto.html">Contacto</a> · <a href="../aviso-legal.html">Aviso legal</a> · <a href="../privacidad.html">Privacidad</a> · <a href="../cookies.html">Cookies</a></div></footer>
</body>
</html>
"""


def arte(nombre):
    """El mismo degradado que las tarjetas de la agenda (hash de index.html)."""
    h = 0
    for c in nombre.lower():
        h = (h * 31 + ord(c)) & 0xFFFFFFFF
    if h >= 2**31:
        h -= 2**32
    h = abs(h)
    a1 = h % 360
    a2 = (a1 + 40 + (h >> 8) % 80) % 360
    return f"linear-gradient({(h >> 4) % 180}deg,hsl({a1} 70% 42%),hsl({a2} 75% 30%))"


if __name__ == "__main__":
    indice = {}
    for p in sorted((RAIZ / "datos" / "artistas").glob("*.json")):
        a = poner_horas(poner_afiliados(json.loads(p.read_text(encoding="utf-8"))))
        dias = (HOY - datetime.date.fromisoformat(a["revisado"])).days
        if dias > 7:
            print(f"⚠ {a['artista']}: revisado hace {dias} días; toca repasarlo contra {a['fuente']}")
        (RAIZ / "artistas" / f"{a['slug']}.html").write_text(pagina(a), encoding="utf-8")
        indice[a["artista"].lower()] = f"artistas/{a['slug']}.html"
        print(f"{a['artista']}: {sum(1 for f in a['fechas'] if fin(f) >= HOY)} fechas")
    # enlaces estáticos en la portada (Google no sigue los que pinta el JavaScript)
    import re as _re
    nombres = {}
    for p in sorted((RAIZ / "datos" / "artistas").glob("*.json")):
        a = poner_afiliados(json.loads(p.read_text(encoding="utf-8")))
        nombres[a["artista"]] = a["slug"]
    bloque = ('<!--ARTISTAS--><section class="giras"><h2>Giras completas por España</h2><ul>'
              + "".join(f'<li><a href="artistas/{s}.html">Conciertos de {e(n)}</a></li>' for n, s in nombres.items())
              + "</ul></section><!--/ARTISTAS-->")
    idx = RAIZ / "index.html"
    portada = _re.sub(r"<!--ARTISTAS-->.*?<!--/ARTISTAS-->", lambda m: bloque, idx.read_text(encoding="utf-8"), flags=_re.S)
    # La agenda escrita en el propio HTML. El JavaScript la sustituye al cargar por las tarjetas con filtros.
    ag = json.loads(_re.sub(r"^.*?window\.AGENDA = |;\s*$", "", (RAIZ / "datos.js").read_text(encoding="utf-8"), flags=_re.S))
    meses = {}
    for ev in ag["eventos"]:
        if ev["fecha"][:10] >= HOY.isoformat():
            meses.setdefault(ev["fecha"][:7], []).append(ev)
    est = ""
    for k, evs in meses.items():
        est += f'<section><div class="month"><h2>{MESES[int(k[5:]) - 1]} {k[:4]}</h2><span>{len(evs)} concierto{"s" if len(evs) > 1 else ""}</span></div><ul>'
        for ev in evs:
            d = datetime.date.fromisoformat(ev["fecha"][:10])
            t = " ".join(ev["titulo"].split())
            pag = next((u for nom, u in indice.items() if re.search(r"\b" + re.escape(nom) + r"\b", t.lower())), None)
            est += (f'<li>{e(fecha_larga(d).capitalize())}{", " + ev["fecha"][11:16] + " h" if len(ev["fecha"]) > 10 else ""}: '
                    f'<a href="{e(pag or ev["info"] or ev["entradas"] or "#")}">{e(t)}</a>, {e(ev["recinto"])} ({e(ev["ciudad"])})'
                    f'{". Agotado" if ev["agotado"] else ""}</li>')
        est += "</ul></section>"
    portada = _re.sub(r'<div id="lista">.*?</div><!--/AGENDA-->|<div id="lista"></div>', lambda m: f'<div id="lista">{est}</div><!--/AGENDA-->', portada, flags=_re.S)
    idx.write_text(portada, encoding="utf-8")
    (RAIZ / "artistas" / "indice.js").write_text(
        "window.ARTISTAS = " + json.dumps(indice, ensure_ascii=False) + ";\n", encoding="utf-8")
