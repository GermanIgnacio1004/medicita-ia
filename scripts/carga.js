// Prueba de carga con k6: simula visitantes en el panel a través de NGINX.
// Uso (PowerShell, desde la carpeta del proyecto):
//   docker run --rm --network medicita-ia_net_public -v "${PWD}/scripts:/scripts" grafana/k6 run /scripts/carga.js
// Si el panel tiene clave (PANEL_PASSWORD en .env), agrega:  -e PANEL_USER=profesor -e PANEL_PASSWORD=la_clave
import http from "k6/http";
import encoding from "k6/encoding";
import { check, sleep } from "k6";

export const options = {
  stages: [
    { duration: "20s", target: 20 },   // sube a 20 usuarios
    { duration: "40s", target: 100 },  // sube a 100 usuarios
    { duration: "20s", target: 0 },    // baja
  ],
  thresholds: {
    http_req_failed: ["rate<0.01"],     // menos de 1 % de errores
    http_req_duration: ["p(95)<800"],   // el 95 % responde en menos de 800 ms
  },
};

const cabeceras = {};
if (__ENV.PANEL_PASSWORD) {
  const usuario = __ENV.PANEL_USER || "profesor";
  cabeceras["Authorization"] = "Basic " + encoding.b64encode(usuario + ":" + __ENV.PANEL_PASSWORD);
}

export default function () {
  const res = http.get("http://nginx/", { headers: cabeceras });
  check(res, { "estado 200": (r) => r.status === 200 });
  sleep(1);
}
