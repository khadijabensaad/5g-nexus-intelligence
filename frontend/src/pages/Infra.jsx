import { useState } from "react";
import { api, qs } from "../lib/api";
import { usePoll } from "../lib/live";
import { Learn, Tech } from "../lib/mode";
import { Button, Empty, More, Panel, Stats } from "../components/ui";
import { Icon } from "../components/Icon";
import { Term } from "../components/Glossary";
import { LineChart } from "../components/charts";
import { fmt, time } from "../lib/format";

const GROUP = { fabric: "Hyperledger Fabric", nexus: "5G Nexus", edge: "Edge", "5g": "Réseau 5G", autre: "Autres" };

export default function Infra() {
  const { data: plan } = usePoll(() => api.get("/api/infra/plan"), 0);
  const { data: dk } = usePoll(() => api.get("/api/infra/docker"), 15000);
  const [p, setP] = useState({ wan_ms: 18, proc_ms: 6, capacity_rps: 400 });
  const { data: edge } = usePoll(() => api.get("/api/infra/edge" + qs(p)), 0, [p.wan_ms, p.proc_ms, p.capacity_rps]);
  const [logs, setLogs] = useState(null);
  const m = edge?.measured, model = edge?.model;
  const running = (dk?.containers || []).filter((c) => c.state === "running").length;

  return (
    <div className="stack">
      <Panel title="Du cloud à l'antenne" sub="Où s'exécute chaque traitement">
        <TopoChain measured={m} docker={dk} />
        <Learn><p className="small muted" style={{ margin: "10px 0 0" }}>Plus le traitement est proche de l'antenne (Edge), moins les données voyagent : la réponse arrive plus vite et le lien vers le cloud est moins chargé.</p></Learn>
      </Panel>

      <div className="split wide-l">
        <Panel title={<span><Term k="edge_rtt">Edge ou central ?</Term></span>}
          sub={m?.edge ? `Mesuré par le collecteur · ${m.edge.n} mesures` : "Pas encore de mesure réelle : modèle simulé ci-dessous"}>
          {m?.edge && m?.central && (
            <>
              <Stats items={[
                { label: "Edge (VM2)", value: fmt(m.edge.mean), unit: "ms", foot: `p95 ${fmt(m.edge.p95)} ms` },
                { label: "Central", value: fmt(m.central.mean), unit: "ms", foot: `p95 ${fmt(m.central.p95)} ms` },
                { label: "Gain mesuré", value: fmt(100 * (1 - m.edge.mean / m.central.mean), 0), unit: "%", tone: "ok", foot: `dernière mesure ${time(m.last)}` },
              ]} />
              <LineChart data={m.series.map((r, i) => ({ ...r, i }))} x="i" height={170} unit="ms" formatX={() => ""}
                series={[{ key: "central", label: "Central", color: "#7357E8" }, { key: "edge", label: "Edge", color: "#0B9BB0" }]} />
            </>
          )}
          {model && (
            <div style={{ marginTop: m?.edge ? 18 : 0 }}>
              <div className="row between" style={{ marginBottom: 8 }}>
                <b className="small">Temps de réponse selon la charge</b><span className="tag warn">modèle simulé</span>
              </div>
              <LineChart data={model.points} x="rate" height={210} unit="ms" formatX={(v) => `${v}/s`}
                series={[{ key: "central_ms", label: "Traitement central", color: "#7357E8" }, { key: "edge_ms", label: "Traitement Edge", color: "#0B9BB0" }]} />
              <div className="edge-sum">
                <div><span className="xs muted">À {model.summary.rate} requêtes/s</span><b className="num">{fmt(model.summary.central_ms)} → {fmt(model.summary.edge_ms)} ms</b></div>
                <div><span className="xs muted">Gain</span><b className="num" style={{ color: "var(--ok)" }}>−{fmt(model.summary.gain_pct, 0)} %</b></div>
                <div><span className="xs muted">Trafic évité vers le cloud</span><b className="num">{fmt(model.summary.wan_saved_mbps, 0)} Mbit/s</b></div>
              </div>
              <More label="Hypothèses du modèle">
                <div className="sliders">
                  <label>Latence WAN vers le cloud <b>{p.wan_ms} ms</b><input type="range" min="5" max="60" value={p.wan_ms} onChange={(e) => setP({ ...p, wan_ms: Number(e.target.value) })} /></label>
                  <label>Traitement <b>{p.proc_ms} ms</b><input type="range" min="1" max="30" value={p.proc_ms} onChange={(e) => setP({ ...p, proc_ms: Number(e.target.value) })} /></label>
                  <label>Capacité du serveur <b>{p.capacity_rps} req/s</b><input type="range" min="100" max="1000" step="50" value={p.capacity_rps} onChange={(e) => setP({ ...p, capacity_rps: Number(e.target.value) })} /></label>
                </div>
                <div className="xs muted">Réseau aller-retour + attente M/M/1 + traitement. Radio {model.params.radio_ms} ms, backhaul {model.params.backhaul_ms} ms, requête {model.params.req_kb} ko.</div>
              </More>
            </div>
          )}
        </Panel>

        <Panel title="Conteneurs Docker" sub={dk?.available ? `${running} en marche sur ${dk.containers.length} · machine du backend` : "Inventaire réel via `docker ps`"} flush>
          {!dk ? null : !dk.available ? (
            <Empty title="Docker non joignable">{dk.reason}
              <pre className="code" style={{ textAlign: "left", marginTop: 10 }}>docker compose up -d --build{"\n"}docker compose -f deploy/edge/compose.edge.yml up -d</pre></Empty>
          ) : (
            <div className="scroll" style={{ maxHeight: 460 }}>
              <table className="table">
                <thead><tr><th>Conteneur</th><th>État</th><th>CPU</th><th>Mémoire</th><th /></tr></thead>
                <tbody>{dk.containers.map((c) => (
                  <tr key={c.name}>
                    <td><b className="small">{c.name}</b><div className="xs muted">{GROUP[c.group]} · {c.image}</div>
                      <Tech>{c.ports && <div className="mono xs muted">{c.ports}</div>}</Tech></td>
                    <td><span className={`tag ${c.state === "running" ? "ok" : "neutral"}`}>{c.state}</span></td>
                    <td className="num small">{c.cpu || "—"}</td><td className="num small">{c.mem_pct || "—"}</td>
                    <td className="r"><Button size="sm" variant="ghost" onClick={async () => setLogs({ name: c.name, ...(await api.get(`/api/infra/docker/${encodeURIComponent(c.name)}/logs`)) })}>Logs</Button></td>
                  </tr>))}</tbody>
              </table>
              <Tech><div className="xs muted" style={{ padding: "10px 16px" }}>{dk.images.length} images · {dk.networks.length} réseaux · {dk.volumes.length} volumes</div></Tech>
            </div>
          )}
          {logs && (
            <div style={{ padding: 16, borderTop: "1px solid var(--line)" }}>
              <div className="row between"><b className="small">{logs.name}</b><button className="btn sm icon ghost" aria-label="Fermer" onClick={() => setLogs(null)}><Icon name="x" size={14} /></button></div>
              <pre className="code" style={{ maxHeight: 220 }}>{(logs.lines || []).join("\n") || "aucune ligne"}</pre>
            </div>
          )}
        </Panel>
      </div>

      <Panel title="Plan de déploiement" sub="Application 5G Nexus et réseau 5G sont déployés séparément" flush>
        <table className="table">
          <thead><tr><th>Composant</th><th>Où</th><th>Comment</th><th>Conteneur ?</th><th>Pourquoi</th><th>Responsable</th></tr></thead>
          <tbody>{(plan || []).map((r) => (
            <tr key={r.component}><td><b className="small">{r.component}</b></td><td className="small">{r.where}</td><td className="small">{r.how}</td>
              <td className="small">{r.container}</td><td className="small muted">{r.why}</td><td className="small">{r.owner}</td></tr>))}</tbody>
        </table>
      </Panel>
    </div>
  );
}

function TopoChain({ measured, docker }) {
  const edgeOk = !!measured?.edge;
  const nodes = [
    { t: "Cloud central", s: "service distant", st: measured?.central ? "verified" : "illustrative", ic: "server" },
    { t: "Cœur 5G", s: "VM1 · Open5GS", st: "declared", ic: "core" },
    { t: "Nœud Edge", s: edgeOk ? "VM2 · mesuré" : "VM2 · non déployé", st: edgeOk ? "verified" : "illustrative", ic: "cube" },
    { t: "gNB", s: "VM2 · UERANSIM", st: "declared", ic: "tower" },
    { t: "UE", s: "uesimtun0", st: "declared", ic: "device" },
  ];
  const col = { verified: "var(--ok)", declared: "var(--primary)", illustrative: "var(--faint)" };
  return (
    <div className="topo-chain">
      {nodes.map((n, i) => (
        <div key={n.t} className="row" style={{ gap: 0, flex: i < nodes.length - 1 ? 1 : "0 0 auto" }}>
          <div className={`tc-node ${n.st}`}>
            <Icon name={n.ic} size={18} color={col[n.st]} />
            <b>{n.t}</b><span>{n.s}</span>
          </div>
          {i < nodes.length - 1 && <div className="tc-link"><span>{["WAN", "N6 / N3", "local", "radio"][i]}</span></div>}
        </div>
      ))}
      {docker && <span className="xs muted tc-foot">{docker.available ? "Docker répond sur la machine du backend" : "Docker non joignable sur la machine du backend"}</span>}
    </div>
  );
}
