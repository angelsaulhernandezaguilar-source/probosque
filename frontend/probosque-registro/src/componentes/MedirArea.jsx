import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "./MapaPredio.css";
import { areaGeoJSON, textoHectareas } from "../utilidades/medicion";

// HU-2.3-01 · Mapa del dictamen técnico donde el área técnica dibuja un área (por ejemplo, la parte arbolada del
// predio) haciendo clic punto por punto. Django la mide con PostGIS (misma proyección que la superficie del
// polígono) y dice cuántas hectáreas tiene y cuántas caen dentro del predio.
//   poligono: GeoJSON del predio · medir(area) → promesa { hectareas, dentro_del_predio }
//   onUsar(hectareas): pasa la medida al campo "Superficie arbolada"
//   onArea(area): avisa el área dibujada (GeoJSON o null) para guardarla con el dictamen
const FONDOS = {
  satelite: L.tileLayer.bind(null, "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
    maxZoom: 19,
    attribution: "Imágenes &copy; Esri",
  }),
  calles: L.tileLayer.bind(null, "https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }),
};

export default function MedirArea({ poligono, alto = 360, medir, onUsar, onArea }) {
  const contenedor = useRef(null);
  const mapa = useRef(null);
  const capaFondo = useRef(null);
  const capaDibujo = useRef(null);
  const [fondo, setFondo] = useState("satelite"); // en satélite se distinguen los árboles
  const [puntos, setPuntos] = useState([]); // [{ lat, lng }]
  const [medida, setMedida] = useState(null);
  const [error, setError] = useState("");
  const [midiendo, setMidiendo] = useState(false);

  // 1) El mapa y el predio: se crean una sola vez por polígono
  useEffect(() => {
    if (!contenedor.current) return undefined;
    const m = L.map(contenedor.current, { scrollWheelZoom: false, doubleClickZoom: false }); // doble clic = 2 puntos
    if (poligono) {
      const predio = L.geoJSON(poligono, {
        style: { color: "#ffd54a", weight: 3, fillOpacity: 0.08 },
        interactive: false, // los clics pasan al mapa y agregan puntos
      }).addTo(m);
      m.fitBounds(predio.getBounds(), { padding: [24, 24] });
    } else {
      m.setView([19.35, -99.65], 9); // Estado de México
    }
    capaDibujo.current = L.layerGroup().addTo(m);
    m.on("click", (e) => setPuntos((antes) => [...antes, { lat: e.latlng.lat, lng: e.latlng.lng }]));
    mapa.current = m;
    return () => {
      m.remove();
      mapa.current = null;
      setPuntos([]);
    };
  }, [poligono]);

  // 2) Fondo: satélite o calles
  useEffect(() => {
    if (!mapa.current) return;
    capaFondo.current?.remove();
    capaFondo.current = FONDOS[fondo]().addTo(mapa.current);
    capaFondo.current.bringToBack();
  }, [fondo, poligono]);

  // 3) Lo dibujado: puntos y el área que forman
  useEffect(() => {
    const capa = capaDibujo.current;
    if (!capa) return;
    capa.clearLayers();
    const estilo = { color: "#4fc3f7", weight: 2 };
    if (puntos.length >= 3) L.polygon(puntos, { ...estilo, fillOpacity: 0.3 }).addTo(capa);
    else if (puntos.length === 2) L.polyline(puntos, estilo).addTo(capa);
    puntos.forEach((p) => L.circleMarker(p, { radius: 4, color: "#0277bd", fillOpacity: 1 }).addTo(capa));
  }, [puntos]);

  // 4) Medir: con 3 puntos o más se pregunta a Django (espera 300 ms por si sigue haciendo clic)
  useEffect(() => {
    const area = areaGeoJSON(puntos);
    onArea?.(area);
    setError("");
    if (!area) {
      setMedida(null);
      return undefined;
    }
    let vigente = true;
    setMidiendo(true);
    const espera = setTimeout(() => {
      medir(area)
        .then((r) => vigente && setMedida(r))
        .catch((e) => vigente && (setMedida(null), setError(e.message)))
        .finally(() => vigente && setMidiendo(false));
    }, 300);
    return () => {
      vigente = false;
      clearTimeout(espera);
    };
    // medir viene del almacén; solo importa cuando cambian los puntos
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [puntos]);

  const usable = medida && (poligono ? medida.dentro_del_predio : medida.hectareas);

  return (
    <div className="ma-medir">
      <div className="ma-barra">
        <div className="ma-fondos" role="group" aria-label="Fondo del mapa">
          {[["satelite", "Satélite"], ["calles", "Calles"]].map(([valor, texto]) => (
            <button key={valor} type="button" className="app-boton" aria-pressed={fondo === valor} onClick={() => setFondo(valor)}>
              {texto}
            </button>
          ))}
        </div>
        <div className="ma-fondos">
          <button type="button" className="app-boton" disabled={!puntos.length} onClick={() => setPuntos((p) => p.slice(0, -1))}>
            Deshacer punto
          </button>
          <button type="button" className="app-boton" disabled={!puntos.length} onClick={() => setPuntos([])}>
            Borrar área
          </button>
        </div>
      </div>

      <div
        ref={contenedor}
        className="mapa-predio ma-mapa"
        style={{ height: alto }}
        role="application"
        aria-label="Mapa del predio. Haz clic para marcar los puntos del área que quieres medir."
      />

      <div className="ma-resultado" aria-live="polite">
        {puntos.length < 3 ? (
          <p>
            Haz clic en el mapa para marcar las esquinas del área que quieres medir (por ejemplo, la parte arbolada).
            {puntos.length > 0 && ` Llevas ${puntos.length} punto(s); faltan ${3 - puntos.length} para formar un área.`}
          </p>
        ) : error ? (
          <p className="dt-error">{error}</p>
        ) : !medida ? (
          <p>Midiendo…</p>
        ) : (
          <>
            <dl className="ma-medidas">
              <div>
                <dt>Área dibujada</dt>
                <dd>{textoHectareas(medida.hectareas)}</dd>
              </div>
              {poligono && (
                <div>
                  <dt>Dentro del predio</dt>
                  <dd>{textoHectareas(medida.dentro_del_predio)}</dd>
                </div>
              )}
            </dl>
            {poligono && Number(medida.dentro_del_predio) < Number(medida.hectareas) && (
              <p className="ma-nota">Parte del área queda fuera del predio: solo cuenta la que está dentro.</p>
            )}
            {onUsar && (
              <button type="button" className="app-boton app-boton--primario" disabled={midiendo || !Number(usable)} onClick={() => onUsar(usable)}>
                Usar {textoHectareas(usable)} como superficie arbolada
              </button>
            )}
          </>
        )}
      </div>
    </div>
  );
}
