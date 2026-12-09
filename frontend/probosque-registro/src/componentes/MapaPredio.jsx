import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "./MapaPredio.css";
import { DELEGACIONES_FORESTALES, colorDeDelegacion } from "../datos/delegacionesForestales";
import { textoHectareas } from "../utilidades/medicion";

// Dibuja el polígono del predio sobre un mapa (HU-1.3-01).
// "poligono" es el GeoJSON que regresa la API en Solicitud.poligono: Django lo leyó del KML o
// Shapefile que subió el solicitante, así que aquí se ve exactamente lo que quedó guardado en PostGIS.
// El fondo es OpenStreetMap; si no hay internet el polígono se dibuja igual, sin fondo.
// Con "mostrarDelegaciones" también pinta las 9 Delegaciones Regionales Forestales debajo del predio,
// cada una de su color, con su nombre al pasar el mouse y su oficina y municipios al hacer clic.
// Con "areaTrazada" (GeoJSON) pinta encima, en azul punteado, el área que marcó el área técnica al revisar la solicitud.
export default function MapaPredio({
  poligono,
  alto = 300,
  mostrarDelegaciones = false,
  delegacionResaltada = null,
  areaTrazada = null,
  areaTrazadaHa = null,
}) {
  const contenedor = useRef(null);

  useEffect(() => {
    if (!poligono || !contenedor.current) return undefined;
    const mapa = L.map(contenedor.current, { scrollWheelZoom: false }); // la rueda sigue moviendo la página
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(mapa);

    // Delegaciones primero, para que el predio quede encima de ellas
    if (mostrarDelegaciones) {
      L.geoJSON(DELEGACIONES_FORESTALES, {
        style: (f) => {
          const propia = f.properties.nombre === delegacionResaltada; // la delegación del predio se marca más
          return {
            color: colorDeDelegacion(f.properties.nombre),
            weight: propia ? 3 : 1.5,
            fillOpacity: propia ? 0.25 : 0.12,
          };
        },
        onEachFeature: (f, capa) => {
          const { nombre, direccion, telefono, municipios } = f.properties;
          capa.bindTooltip(`Delegación ${nombre}`, { sticky: true });
          // Los textos vienen de nuestro propio JSON, no del usuario, así que se pueden poner como HTML
          capa.bindPopup(
            `<strong>Delegación Regional Forestal ${nombre}</strong><br>${direccion}` +
              (telefono ? `<br>Tel. ${telefono}` : "") +
              `<br><br><strong>Municipios (${municipios.length}):</strong> ${municipios.join(", ")}`,
            { maxWidth: 320 }
          );
        },
      }).addTo(mapa);
    }

    const capa = L.geoJSON(poligono, {
      style: { color: "#1c4a37", weight: 3, fillColor: "#8fc49a", fillOpacity: 0.6 },
      interactive: false, // los clics pasan a la delegación que está debajo
    }).addTo(mapa);
    const limites = capa.getBounds();
    if (areaTrazada) {
      const trazada = L.geoJSON(areaTrazada, {
        style: { color: "#0277bd", weight: 2.5, dashArray: "6 4", fillColor: "#4fc3f7", fillOpacity: 0.35 },
        interactive: false,
      }).addTo(mapa);
      limites.extend(trazada.getBounds()); // por si una parte quedó fuera del predio
    }
    mapa.fitBounds(limites, { padding: [24, 24] });
    return () => mapa.remove(); // al cambiar de solicitud se destruye el mapa anterior
  }, [poligono, mostrarDelegaciones, delegacionResaltada, areaTrazada]);

  if (!poligono) {
    return <p className="mapa-vacio">Esta solicitud no tiene polígono georreferenciado.</p>;
  }
  return (
    <>
      <div
        ref={contenedor}
        className="mapa-predio"
        style={{ height: alto }}
        role="img"
        aria-label="Mapa con el polígono del predio"
      />
      {areaTrazada && (
        <ul className="mapa-leyenda" aria-label="Simbología del mapa">
          <li><span className="mapa-leyenda-color" style={{ background: "#8fc49a", border: "2px solid #1c4a37" }} />Tu predio</li>
          <li>
            <span className="mapa-leyenda-color" style={{ background: "#4fc3f7", border: "2px dashed #0277bd" }} />
            Área marcada por el Área Técnica al revisar la solicitud
            {areaTrazadaHa !== null && ` (${textoHectareas(areaTrazadaHa)})`}
          </li>
        </ul>
      )}
      {/* Leyenda fuera del mapa para no taparlo */}
      {mostrarDelegaciones && (
        <ul className="mapa-leyenda" aria-label="Delegaciones Regionales Forestales">
          {DELEGACIONES_FORESTALES.features.map(({ properties: { nombre } }) => (
            <li key={nombre} className={nombre === delegacionResaltada ? "mapa-leyenda--propia" : undefined}>
              <span className="mapa-leyenda-color" style={{ background: colorDeDelegacion(nombre) }} />
              {nombre}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
