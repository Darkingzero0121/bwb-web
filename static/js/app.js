// ─────────────────────────────────────────────
//  BWB Simulator — Frontend JS
// ─────────────────────────────────────────────

function crearCard(pid) {
  const card = document.createElement("div");
  card.className = "card idle";
  card.id = `card-${pid}`;
  card.innerHTML = `
    <div class="card-header">
      <span class="card-title">Proceso P${pid}</span>
      <span class="badge" id="badge-${pid}">IDLE</span>
    </div>
    <div class="card-info">
      <div><span class="dim">Tique #:</span> <span id="num-${pid}">—</span></div>
      <div><span class="dim">Color:</span> <span id="color-${pid}">—</span></div>
    </div>
    <div class="card-buttons">
      <button class="btn btn-blue" id="btn-req-${pid}">Pedir Tique</button>
      <button class="btn btn-pink" id="btn-ent-${pid}" disabled>Entrar CS</button>
      <button class="btn btn-green" id="btn-rel-${pid}" disabled>Salir CS</button>
    </div>
  `;
  return card;
}

function initCards() {
  const container = document.getElementById("cards-container");
  for (let pid = 0; pid < 3; pid++) {
    container.appendChild(crearCard(pid));
  }
  for (let pid = 0; pid < 3; pid++) {
    document.getElementById(`btn-req-${pid}`).onclick = () => accion("solicitar", pid);
    document.getElementById(`btn-ent-${pid}`).onclick = () => accion("entrar", pid);
    document.getElementById(`btn-rel-${pid}`).onclick = () => accion("liberar", pid);
  }
}

async function accion(tipo, pid) {
  try {
    const resp = await fetch(`/api/${tipo}/${pid}`, { method: "POST" });
    const data = await resp.json();
    agregarLog(data.mensaje, data.ok);
    renderEstado(data.estado);
  } catch (err) {
    agregarLog("Error de conexión con el servidor.", false);
  }
}

function renderEstado(estado) {
  const colorVal = document.getElementById("global-color");
  colorVal.textContent = estado.color_global.toUpperCase();
  colorVal.style.color = estado.color_global === "Black" ? "#94a3b8" : "#ffffff";

  let critico = null;

  estado.procesos.forEach((proc) => {
    const card = document.getElementById(`card-${proc.id}`);
    const badge = document.getElementById(`badge-${proc.id}`);
    const num = document.getElementById(`num-${proc.id}`);
    const color = document.getElementById(`color-${proc.id}`);

    badge.textContent = proc.status;
    num.textContent = proc.numero || "—";
    color.textContent = proc.color !== "Ninguno" ? proc.color : "—";

    card.classList.remove("idle", "waiting", "critical");
    if (proc.status === "IDLE") card.classList.add("idle");
    if (proc.status === "WAITING") card.classList.add("waiting");
    if (proc.status === "CRITICAL") { card.classList.add("critical"); critico = proc; }

    document.getElementById(`btn-req-${proc.id}`).disabled = proc.status !== "IDLE";
    document.getElementById(`btn-ent-${proc.id}`).disabled = proc.status !== "WAITING";
    document.getElementById(`btn-rel-${proc.id}`).disabled = proc.status !== "CRITICAL";
  });

  const csBox = document.getElementById("cs-box");
  const csText = document.getElementById("cs-text");
  if (critico) {
    csText.textContent = `⚡ P${critico.id} EJECUTANDO — Tique #${critico.numero} · Color: ${critico.color}`;
    csBox.classList.add("active");
  } else {
    csText.textContent = "Sección Vacía — Ningún proceso en ejecución crítica";
    csBox.classList.remove("active");
  }
}

function agregarLog(mensaje, ok) {
  const logBox = document.getElementById("log-box");
  const linea = document.createElement("div");
  const hora = new Date().toLocaleTimeString();
  linea.className = ok ? "log-ok" : "log-err";
  linea.textContent = `[${hora}] ${ok ? "✓" : "✗"}  ${mensaje}`;
  logBox.appendChild(linea);
  logBox.scrollTop = logBox.scrollHeight;
}

async function cargarEstadoInicial() {
  try {
    const resp = await fetch("/api/estado");
    const data = await resp.json();
    renderEstado(data);

    const dbStatus = document.getElementById("db-status");
    if (data.db_conectado) {
      dbStatus.textContent = "Base de datos: conectada ✓";
      dbStatus.style.color = "#39ff14";
    } else {
      dbStatus.textContent = "Base de datos: sin conexión (modo solo en memoria)";
      dbStatus.style.color = "#ffd400";
    }

    (data.eventos || []).forEach((ev) => agregarLog(ev.mensaje, ev.ok));
  } catch (err) {
    document.getElementById("db-status").textContent = "No se pudo contactar al servidor.";
  }
}

document.getElementById("btn-reset").onclick = async () => {
  const resp = await fetch("/api/reset", { method: "POST" });
  const data = await resp.json();
  agregarLog("Simulación reiniciada.", true);
  renderEstado(data.estado);
};

document.getElementById("btn-pdf").onclick = () => {
  window.location.href = "/api/exportar-pdf";
};

initCards();
cargarEstadoInicial();
