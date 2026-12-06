import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Html, Line, OrbitControls, Stars } from "@react-three/drei";
import * as THREE from "three";
import { api } from "../services/api";
import { useLive } from "../services/live";
import { Badge, Card, fmt, SLICE_COLORS, STATE_COLORS, useAsync } from "../components/ui";

const S = 0.018;                 // mètres -> unités 3D
const CX = 325, CY = 275;        // centre de la zone
const toScene = (x, y, h = 0) => [((x ?? CX) - CX) * S, h, ((y ?? CY) - CY) * S];

// ------------------------------------------------------------------ objets 3D
function Core({ core, onSelect, selected }) {
  const ref = useRef();
  useFrame((_, dt) => { if (ref.current) { ref.current.rotation.y += dt * 0.6; ref.current.rotation.x += dt * 0.2; } });
  const [x, , z] = toScene(core.position[0], core.position[1]);
  return (
    <group position={[x, 0, z]} onClick={(e) => { e.stopPropagation(); onSelect({ kind: "core", id: core.id }); }}>
      <mesh position={[0, 0.25, 0]}>
        <cylinderGeometry args={[0.9, 1.1, 0.5, 6]} />
        <meshStandardMaterial color="#1e1b4b" emissive="#4c1d95" emissiveIntensity={0.6} metalness={0.6} roughness={0.3} />
      </mesh>
      <mesh ref={ref} position={[0, 1.3, 0]}>
        <octahedronGeometry args={[0.55]} />
        <meshStandardMaterial color="#a78bfa" emissive="#7c3aed" emissiveIntensity={selected ? 2.2 : 1.2} wireframe={false} />
      </mesh>
      <pointLight position={[0, 1.6, 0]} color="#a78bfa" intensity={6} distance={6} />
      <Html position={[0, 2.3, 0]} center><div className="tag3d">{core.label}</div></Html>
    </group>
  );
}

function Gnb({ g, onSelect, selected }) {
  const ring = useRef();
  const color = STATE_COLORS[g.state] || "#34d399";
  useFrame((_, dt) => { if (ring.current) ring.current.rotation.z += dt * (0.6 + 2.5 * Math.min(g.load, 1.5)); });
  const [x, , z] = toScene(g.x, g.y);
  return (
    <group position={[x, 0, z]} onClick={(e) => { e.stopPropagation(); onSelect({ kind: "gnb", id: g.id }); }}>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, 0]}>
        <circleGeometry args={[380 * S, 64]} />
        <meshBasicMaterial color={color} transparent opacity={0.06 + Math.min(g.load, 1) * 0.08} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, 0]}>
        <ringGeometry args={[380 * S - 0.05, 380 * S, 96]} />
        <meshBasicMaterial color={color} transparent opacity={0.35} />
      </mesh>
      <mesh position={[0, 1.1, 0]}>
        <cylinderGeometry args={[0.07, 0.16, 2.2, 8]} />
        <meshStandardMaterial color="#94a3b8" metalness={0.8} roughness={0.25} />
      </mesh>
      {[0, 1, 2].map((i) => (
        <mesh key={i} position={[Math.cos((i * 2 * Math.PI) / 3) * 0.18, 2.0, Math.sin((i * 2 * Math.PI) / 3) * 0.18]}
          rotation={[0, -(i * 2 * Math.PI) / 3, 0]}>
          <boxGeometry args={[0.06, 0.45, 0.16]} />
          <meshStandardMaterial color="#e2e8f0" />
        </mesh>
      ))}
      <mesh ref={ring} position={[0, 2.35, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[0.32, 0.035, 8, 48, Math.PI * 1.5]} />
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={selected ? 3 : 1.6} />
      </mesh>
      <pointLight position={[0, 2.4, 0]} color={color} intensity={3} distance={4} />
      <Html position={[0, 2.95, 0]} center>
        <div className="tag3d" style={{ borderColor: color }}>{g.id} · {Math.round(g.load * 100)}% · {g.n_ue} UE</div>
      </Html>
    </group>
  );
}

function Ue({ u, posMap, onSelect, selected }) {
  const ref = useRef();
  const halo = useRef();
  const target = useMemo(() => new THREE.Vector3(...toScene(u.x, u.y, 0.25)), [u.x, u.y]);
  const flash = useRef(0);
  useEffect(() => { if (u.handover) flash.current = 1.0; }, [u.handover, u.gnb]);
  useFrame((_, dt) => {
    if (!ref.current) return;
    ref.current.position.lerp(target, Math.min(1, dt * 2.2));
    posMap.current[u.id] = ref.current.position;
    if (halo.current) {
      flash.current = Math.max(0, flash.current - dt * 0.8);
      const s = 1 + (1 - flash.current) * 2.5;
      halo.current.scale.set(s, s, s);
      halo.current.material.opacity = flash.current * 0.8;
    }
  });
  const anomalous = u.anomaly && !["none", "unknown", null].includes(u.anomaly);
  const color = anomalous ? "#f43f5e" : SLICE_COLORS[u.slice] || "#e2e8f0";
  const init = useMemo(() => toScene(u.x, u.y, 0.25), []); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <group ref={ref} position={init} onClick={(e) => { e.stopPropagation(); onSelect({ kind: "ue", id: u.id }); }}>
      <mesh>
        {u.slice === "mMTC" ? <boxGeometry args={[0.16, 0.16, 0.16]} /> : u.slice === "URLLC" ? <coneGeometry args={[0.12, 0.26, 12]} /> : <sphereGeometry args={[0.11, 16, 16]} />}
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={selected ? 2.5 : anomalous ? 1.8 : 0.7} />
      </mesh>
      <mesh ref={halo} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[0.16, 0.22, 32]} />
        <meshBasicMaterial color="#ffffff" transparent opacity={0} />
      </mesh>
      {selected && <Html position={[0, 0.45, 0]} center><div className="tag3d">{u.id}</div></Html>}
    </group>
  );
}

// Liens UE -> gNB mis à jour à chaque frame (une seule géométrie)
function UeLinks({ ues, gnbPos, posMap }) {
  const geo = useMemo(() => new THREE.BufferGeometry(), []);
  const n = ues.length;
  useEffect(() => {
    geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(Math.max(n, 1) * 6), 3));
    geo.setAttribute("color", new THREE.BufferAttribute(new Float32Array(Math.max(n, 1) * 6), 3));
  }, [geo, n]);
  useFrame(() => {
    const p = geo.attributes.position, c = geo.attributes.color;
    if (!p || p.count < n * 2) return;
    ues.forEach((u, i) => {
      const a = posMap.current[u.id];
      const b = gnbPos[u.gnb];
      if (!a || !b) return;
      p.setXYZ(2 * i, a.x, a.y, a.z);
      p.setXYZ(2 * i + 1, b[0], 2.2, b[2]);
      const col = new THREE.Color(u.anomaly && !["none", "unknown"].includes(u.anomaly) ? "#f43f5e" : SLICE_COLORS[u.slice] || "#94a3b8");
      c.setXYZ(2 * i, col.r, col.g, col.b);
      c.setXYZ(2 * i + 1, col.r * 0.3, col.g * 0.3, col.b * 0.3);
    });
    p.needsUpdate = true;
    c.needsUpdate = true;
  });
  return (
    <lineSegments geometry={geo}>
      <lineBasicMaterial vertexColors transparent opacity={0.55} />
    </lineSegments>
  );
}

function Backhaul({ from, to, color }) {
  const pulse = useRef();
  const a = useMemo(() => new THREE.Vector3(from[0], 2.2, from[2]), [from]);
  const b = useMemo(() => new THREE.Vector3(to[0], 1.3, to[2]), [to]);
  useFrame(({ clock }) => {
    if (pulse.current) pulse.current.position.lerpVectors(a, b, (clock.elapsedTime * 0.5) % 1);
  });
  return (
    <group>
      <Line points={[a, b]} color={color} lineWidth={1.5} dashed dashSize={0.25} gapSize={0.15} transparent opacity={0.7} />
      <mesh ref={pulse}>
        <sphereGeometry args={[0.06, 8, 8]} />
        <meshBasicMaterial color="#e9d5ff" />
      </mesh>
    </group>
  );
}

function Scene({ snap, selected, onSelect }) {
  const posMap = useRef({});
  const gnbPos = useMemo(() => Object.fromEntries((snap.gnbs || []).map((g) => [g.id, toScene(g.x, g.y)])), [snap.gnbs]);
  const corePos = toScene(snap.core.position[0], snap.core.position[1]);
  return (
    <>
      <color attach="background" args={["#040814"]} />
      <fog attach="fog" args={["#040814", 22, 48]} />
      <ambientLight intensity={0.35} />
      <directionalLight position={[8, 14, 6]} intensity={0.9} />
      <Stars radius={60} depth={30} count={1500} factor={3} fade />
      <gridHelper args={[34, 34, "#1e3a5f", "#0e1d3a"]} />
      <Core core={snap.core} onSelect={onSelect} selected={selected?.kind === "core"} />
      {(snap.gnbs || []).map((g) => (
        <group key={g.id}>
          <Gnb g={g} onSelect={onSelect} selected={selected?.id === g.id} />
          <Backhaul from={gnbPos[g.id]} to={corePos} color={STATE_COLORS[g.state]} />
        </group>
      ))}
      {(snap.ues || []).map((u) => (
        <Ue key={u.id} u={u} posMap={posMap} onSelect={onSelect} selected={selected?.id === u.id} />
      ))}
      <UeLinks ues={snap.ues || []} gnbPos={gnbPos} posMap={posMap} />
      <OrbitControls enableDamping dampingFactor={0.08} maxPolarAngle={Math.PI / 2.15} minDistance={5} maxDistance={40} />
    </>
  );
}

// ------------------------------------------------------------------ panneaux
function Details({ snap, selected }) {
  if (!selected) return <div className="small muted">Cliquez sur une antenne, un terminal ou le cœur 5G.</div>;
  if (selected.kind === "core") {
    return (
      <div className="grid" style={{ gap: 6 }}>
        <b>{snap.core.label}</b>
        <div className="small muted">Fonctions : {snap.core.nfs?.join(", ")}</div>
        <div className="row between"><span className="muted">CPU</span><b>{fmt(snap.cpu_pct)} %</b></div>
        <div className="row between"><span className="muted">Mémoire</span><b>{fmt(snap.mem_pct)} %</b></div>
        <div className="row between"><span className="muted">Hôte</span><span>{snap.core.host}</span></div>
      </div>
    );
  }
  if (selected.kind === "gnb") {
    const g = snap.gnbs.find((x) => x.id === selected.id);
    if (!g) return null;
    return (
      <div className="grid" style={{ gap: 6 }}>
        <div className="row between"><b>{g.label}</b><Badge color={g.state === "normal" ? "green" : g.state === "congestion" ? "orange" : "red"} dot>{g.state}</Badge></div>
        <div className="row between"><span className="muted">Charge</span><b>{fmt(g.load * 100, 0)} %</b></div>
        <div className="row between"><span className="muted">UE attachés</span><b>{g.n_ue}</b></div>
        <div className="row between"><span className="muted">Capacité</span><b>{g.capacity_mbps} Mbps</b></div>
        <div className="row between"><span className="muted">Latence moy.</span><b>{fmt(g.avg_latency)} ms</b></div>
      </div>
    );
  }
  const u = snap.ues.find((x) => x.id === selected.id);
  if (!u) return <div className="small muted">UE plus présent dans le snapshot.</div>;
  return (
    <div className="grid" style={{ gap: 6 }}>
      <div className="row between"><b>{u.id}</b><span className={`slice-${u.slice}`}>{u.slice}</span></div>
      <div className="row between"><span className="muted">gNB serveur</span><b>{u.gnb}</b></div>
      <div className="row between"><span className="muted">RSRP / SINR</span><b>{fmt(u.rsrp)} dBm / {fmt(u.sinr)} dB</b></div>
      <div className="row between"><span className="muted">Vitesse</span><b>{fmt(u.speed)} m/s</b></div>
      <div className="row between"><span className="muted">Latence</span><b>{fmt(u.latency)} ms</b></div>
      <div className="row between"><span className="muted">Débit</span><b>{fmt(u.throughput, 2)} Mbps</b></div>
      <div className="row between"><span className="muted">Pertes</span><b>{fmt(u.loss, 2)} %</b></div>
      <div className="row between"><span className="muted">P(handover ≤ 5 s)</span><b>{u.ho_prob == null ? "—" : fmt(u.ho_prob * 100, 0) + " %"}</b></div>
      {u.anomaly && !["none", "unknown"].includes(u.anomaly) && <Badge color="red" dot>{u.anomaly}</Badge>}
    </div>
  );
}

function ScenarioPanel({ source }) {
  const [cfg, setCfg] = useState({ n_ue: 24, load_factor: 1, speed_factor: 1 });
  const [res, setRes] = useState(null);
  const [cmp, setCmp] = useState(null);
  const a = useAsync();
  useEffect(() => { api.get("/api/settings").then((s) => s.live_config && setCfg(s.live_config)).catch(() => {}); }, []);
  const set = (k) => (e) => setCfg({ ...cfg, [k]: Number(e.target.value) });
  return (
    <>
      <Card title="Mode scénario (live)">
        {source !== "synthetic_demo" && <div className="notice small" style={{ marginBottom: 8 }}>En mode Real 5G, ces réglages ne modifient que le jumeau (grandeurs radio).</div>}
        <label className="field">UE : {cfg.n_ue}<input type="range" min="3" max="80" value={cfg.n_ue} onChange={set("n_ue")} /></label>
        <label className="field">Charge × {cfg.load_factor}<input type="range" min="0.3" max="3" step="0.1" value={cfg.load_factor} onChange={set("load_factor")} /></label>
        <label className="field">Vitesse × {cfg.speed_factor}<input type="range" min="0" max="4" step="0.1" value={cfg.speed_factor} onChange={set("speed_factor")} /></label>
        <div className="row mt">
          <button className="btn primary" disabled={a.busy} onClick={() => a.run(() => api.post("/api/digital-twin/live-config", cfg))}>Appliquer au jumeau</button>
        </div>
        <div className="small muted mt">Injecter une anomalie :</div>
        <div className="row" style={{ marginTop: 6 }}>
          {["ddos_flood", "latency_spike", "signal_drop", "upf_overload", "packet_loss_burst"].map((k) => (
            <button key={k} className="btn sm danger" onClick={() => a.run(() => api.post("/api/digital-twin/inject", { kind: k, duration: 40, n_ue: 3 }))}>{k}</button>
          ))}
        </div>
      </Card>
      <Card title="What-if (simulation hors ligne)">
        <button className="btn" disabled={a.busy} onClick={() => a.run(async () => setRes(await api.post("/api/digital-twin/simulate", { ...cfg, steps: 180 })))}>
          Simuler 3 min avec ces paramètres
        </button>
        {res && (
          <table className="tbl mt">
            <thead><tr><th>Slice</th><th>Lat.</th><th>p95</th><th>Débit</th><th>SLA ✗</th></tr></thead>
            <tbody>{Object.entries(res.kpis).map(([s, k]) => (
              <tr key={s}><td className={`slice-${s}`}>{s}</td><td>{fmt(k.latency_mean_ms)}</td><td>{fmt(k.latency_p95_ms)}</td><td>{fmt(k.throughput_mbps, 0)}</td><td>{fmt(k.sla_violation_pct)}%</td></tr>
            ))}</tbody>
          </table>
        )}
        {res && <div className="small muted mt">{res.handovers} handovers · succès {fmt((res.handover_success_rate || 0) * 100, 0)} %</div>}
      </Card>
      <Card title="Jumeau ↔ Open5GS/UERANSIM">
        <button className="btn ghost" onClick={() => a.run(async () => setCmp(await api.get("/api/digital-twin/compare-real")))}>Comparer au réseau réel</button>
        {cmp && !cmp.available && <div className="small muted mt">{cmp.message}</div>}
        {cmp?.available && (
          <table className="tbl mt">
            <thead><tr><th>Slice</th><th>Lat. réel</th><th>Lat. jumeau</th><th>Écart</th></tr></thead>
            <tbody>{cmp.comparison.map((r) => (
              <tr key={r.slice}><td>{r.slice}</td><td>{fmt(r.real_latency_ms)}</td><td>{fmt(r.twin_latency_ms)}</td><td>{fmt(r.err_latency_ms_pct)} %</td></tr>
            ))}</tbody>
          </table>
        )}
        {a.error && <div className="notice mt">{a.error}</div>}
      </Card>
    </>
  );
}

export default function DigitalTwin() {
  const { snap } = useLive();
  const [selected, setSelected] = useState(null);
  const ho = (snap?.ues || []).filter((u) => u.handover).length;
  const anomalies = (snap?.ues || []).filter((u) => u.anomaly && !["none", "unknown"].includes(u.anomaly)).length;
  const lat = snap?.ues?.length ? snap.ues.reduce((s, u) => s + (u.latency || 0), 0) / snap.ues.length : null;
  return (
    <div className="twin-wrap">
      <div className="twin-canvas">
        <div className="twin-top">
          <div className="card small">UE <b>{snap?.ues?.length ?? 0}</b></div>
          <div className="card small">Latence moy. <b>{fmt(lat)} ms</b></div>
          <div className="card small">CPU cœur <b>{fmt(snap?.cpu_pct)} %</b></div>
          <div className="card small">Handovers (tick) <b>{ho}</b></div>
          <div className="card small" style={{ color: anomalies ? "#f43f5e" : undefined }}>UE anormaux <b>{anomalies}</b></div>
        </div>
        {snap?.core ? (
          <Canvas camera={{ position: [0, 13, 17], fov: 50 }} dpr={[1, 1.75]} onPointerMissed={() => setSelected(null)}>
            <Scene snap={snap} selected={selected} onSelect={setSelected} />
          </Canvas>
        ) : <div className="empty">En attente du flux temps réel…</div>}
        <div className="twin-legend">
          {Object.entries(SLICE_COLORS).map(([s, c]) => <Badge key={s} color="muted"><span className="dot" style={{ color: c }} />{s}</Badge>)}
          {Object.entries(STATE_COLORS).map(([s, c]) => <Badge key={s} color="muted"><span className="dot" style={{ color: c }} />gNB {s}</Badge>)}
        </div>
      </div>
      <div className="twin-side">
        <Card title="Détails">{snap && <Details snap={snap} selected={selected} />}</Card>
        <ScenarioPanel source={snap?.source} />
      </div>
    </div>
  );
}
