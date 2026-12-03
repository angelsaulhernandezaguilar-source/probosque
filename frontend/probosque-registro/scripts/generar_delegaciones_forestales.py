# Genera src/datos/delegacionesForestales.json: el contorno de las 9 Delegaciones Regionales Forestales.
# Los municipios de cada delegación se leen de src/datos/municipios.js (tabla de las RO), así el mapa
# y el formulario usan siempre la misma tabla. Cada contorno se arma uniendo los límites municipales
# del INEGI (se quitan los bordes que comparten dos municipios de la misma delegación) y se simplifica.
# Uso (desde frontend/probosque-registro):
#   python3 scripts/generar_delegaciones_forestales.py Mexico.json
# Mexico.json = municipios del Edomex, de https://github.com/PhantomInsights/mexico-geojson (2022/states).
# Solo se vuelve a correr si cambia la tabla de municipios; el JSON generado va en el repo.
import json, re, sys, unicodedata
from collections import defaultdict

# Dirección y teléfono: tabla "OFICINA / DIRECCIÓN / MUNICIPIOS QUE ATIENDE" de las RO 2026 (num. 8.1.3)
OFICINAS = {
    "Toluca": ("Rancho Guadalupe s/n, Conjunto SEDAGRO, C.P. 52140, Metepec, Méx.", "722 878 9907"),
    "Naucalpan": ("Av. de la Santa Cruz s/n, Parque Naucalli, Col. Boulevares, C.P. 53140, Naucalpan de Juárez, Méx.", "722 878 9908"),
    "Texcoco": ("Emiliano Zapata s/n, Col. Barrio Santa Úrsula, C.P. 56190, Texcoco, Méx.", "722 878 9909"),
    "Tejupilco": ("Patriotismo s/n, Col. Independencia, Zacatepec, C.P. 51412, Tejupilco, Méx.", "722 878 9910"),
    "Atlacomulco": ("Circuito Vial Jorge Jiménez Cantú s/n, Col. Las Fuentes, Atlacomulco, Méx.", "722 878 9911"),
    "Coatepec Harinas": ("Km 1 Carr. Coatepec Harinas–Ixtapan de la Sal, Primera de San Miguel, C.P. 51700, Coatepec Harinas, Méx.", "722 878 9912"),
    "Valle de Bravo": ("Blvd. Juan Herrera y Piña s/n, Centro de Servicios Administrativos, Edif. E, Int. 101, Col. El Calvario, C.P. 51200, Valle de Bravo, Méx.", "722 878 9913"),
    "Amecameca": ("Plaza de la Constitución s/n, Col. Centro, C.P. 56900, Amecameca, Méx.", "722 878 9914"),
    "Jilotepec": ("Av. Guerrero esq. Justo Sierra, Unidad Campesina José Martínez, Col. El Deni, C.P. 54240, Jilotepec, Méx.", ""),
}
# Nombres cortos de las RO → nombre oficial del INEGI
ALIAS = {"acambay": "acambay de ruiz castaneda", "valle de chalco": "valle de chalco solidaridad"}

norm = lambda s: unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower().strip()

# Lee el objeto MUNICIPIOS_POR_DELEGACION de municipios.js
js = open("src/datos/municipios.js", encoding="utf-8").read()
bloque = js.split("MUNICIPIOS_POR_DELEGACION = {", 1)[1].split("\n};", 1)[0]
DELEGACIONES = [
    (m.group(1), re.findall(r'"([^"]+)"', m.group(2)))
    for m in re.finditer(r'^\s*"?([^":\n]+?)"?:\s*\[(.*?)\]', bloque, re.S | re.M)
]

data = json.load(open(sys.argv[1], encoding="utf-8"))
municipios_inegi = {norm(f["properties"]["NOMGEO"]): f for f in data["features"]}
Q = 1e4  # cuantiza a ~11 m para que los bordes compartidos coincidan exactamente


def anillos(geom):
    poligonos = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    for p in poligonos:
        yield from p


def douglas_peucker(pts, tol):
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True; pila = [(0, len(pts) - 1)]
    while pila:
        a, b = pila.pop(); ax, ay = pts[a]; bx, by = pts[b]; dx, dy = bx - ax, by - ay
        L = (dx * dx + dy * dy) ** 0.5 or 1; mejor, idx = 0, None
        for i in range(a + 1, b):
            d = abs(dy * (pts[i][0] - ax) - dx * (pts[i][1] - ay)) / L
            if d > mejor: mejor, idx = d, i
        if idx is not None and mejor > tol:
            keep[idx] = True; pila += [(a, idx), (idx, b)]
    return [p for p, k in zip(pts, keep) if k]


def area(r):
    return sum(r[i][0] * r[i + 1][1] - r[i + 1][0] * r[i][1] for i in range(len(r) - 1)) / 2


def dentro(pt, r):
    x, y = pt; c = False
    for (x1, y1), (x2, y2) in zip(r, r[1:]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c


salida, usados = [], set()
for nombre, municipios in DELEGACIONES:
    bordes = defaultdict(int)
    for m in municipios:
        clave = ALIAS.get(norm(m), norm(m))
        if clave not in municipios_inegi: sys.exit(f"No está en el INEGI: {m}")
        usados.add(clave)
        for r in anillos(municipios_inegi[clave]["geometry"]):
            pts = [(round(x * Q), round(y * Q)) for x, y in r]
            for a, b in zip(pts, pts[1:]):
                if a == b: continue
                if bordes[(b, a)] > 0: bordes[(b, a)] -= 1  # borde compartido: se cancela
                else: bordes[(a, b)] += 1
    siguiente = defaultdict(list)
    for (a, b), n in bordes.items(): siguiente[a] += [b] * n
    contornos = []
    while any(siguiente.values()):  # encadena los bordes sueltos en anillos cerrados
        inicio = next(k for k, v in siguiente.items() if v); anillo = [inicio]; actual = inicio
        while True:
            actual = siguiente[actual].pop(); anillo.append(actual)
            if actual == inicio: break
        mitad = len(anillo) // 2  # un anillo cerrado se simplifica en dos mitades
        s = douglas_peucker(anillo[:mitad + 1], 0.0015 * Q)[:-1] + douglas_peucker(anillo[mitad:], 0.0015 * Q)
        if len(s) >= 4: contornos.append(s)
    # Un anillo es hueco si queda dentro de otro; si no, es un contorno exterior
    contornos.sort(key=lambda r: -abs(area(r)))
    grupos = []
    for r in contornos:
        padre = next((g for g in grupos if dentro(r[0], g[0])), None)
        if padre: padre.append(r)
        else: grupos.append([r])
    direccion, telefono = OFICINAS[nombre]
    salida.append({
        "type": "Feature",
        "properties": {"nombre": nombre, "direccion": direccion, "telefono": telefono, "municipios": municipios},
        "geometry": {"type": "MultiPolygon", "coordinates": [[[[x / Q, y / Q] for x, y in r] for r in g] for g in grupos]},
    })
    print(f"{nombre}: {len(municipios)} municipios, {len(grupos)} polígono(s)")

print("Municipios sin delegación:", sorted(set(municipios_inegi) - usados) or "ninguno")
json.dump({"type": "FeatureCollection", "features": salida},
          open("src/datos/delegacionesForestales.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
