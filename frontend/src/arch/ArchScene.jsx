import { useMemo, useRef } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Html, Line, OrbitControls, RoundedBox } from "@react-three/drei";
import * as THREE from "three";
import { PLANE_COLOR, STATUS } from "./model";
import { SLICE_COLOR } from "../lib/format";

/*  Explorateur d'architecture en 3D (React Three Fiber).
    Plan de contrôle surélevé (plateau violet), plan utilisateur au sol, plateforme à l'arrière.
    Géométries simples, aucune ombre dynamique, aucune police téléchargée : fonctionne hors ligne. */

const Y_MID = 0.24;
const TARGET = [1, 0.9, -0.8];   // constante : un tableau recréé à chaque rendu recentrerait la caméra
const GROUND = [
  { key: "users", x: -7, z: 0, w: 2.4, d: 7.2, c: "#EEF3FB" },
  { key: "ran", x: -3.6, z: 0, w: 2.6, d: 7.2, c: "#E8F6F8" },
  { key: "up", x: 2.6, z: 0.4, w: 6.4, d: 5.8, c: "#EAF0FD" },
  { key: "dn", x: 7.2, z: -0.6, w: 2.6, d: 5.4, c: "#F1F3F7" },
  { key: "extra", x: 1.0, z: -5, w: 14.8, d: 1.8, c: "#F4F5F8" },
];

function setCursor(v) { document.body.style.cursor = v; }

function NodeMesh({ n, selected, dim, onSelect }) {
  const st = STATUS[n.status] || STATUS.declared;
  const opacity = dim ? 0.18 : 1;
  const ev = {
    onClick: (e) => { e.stopPropagation(); onSelect(n.id); },
    onPointerOver: (e) => { e.stopPropagation(); setCursor("pointer"); },
    onPointerOut: () => setCursor("auto"),
  };
  const body = n.type === "ue" ? (
    <mesh {...ev} position={[0, 0.25, 0]}>
      <sphereGeometry args={[0.26, 24, 16]} />
      <meshStandardMaterial color={SLICE_COLOR[n.facts?.slice] || st.color} transparent opacity={opacity} roughness={0.4} />
    </mesh>
  ) : n.type === "gnb" ? (
    <group {...ev}>
      <mesh position={[0, 0.07, 0]}><cylinderGeometry args={[0.5, 0.56, 0.14, 6]} /><meshStandardMaterial color="#DDE3EC" transparent opacity={opacity} /></mesh>
      <mesh position={[0, 0.9, 0]}><cylinderGeometry args={[0.05, 0.1, 1.6, 10]} /><meshStandardMaterial color="#39465E" transparent opacity={opacity} /></mesh>
      <mesh position={[0, 1.6, 0]}><sphereGeometry args={[0.1, 12, 10]} /><meshStandardMaterial color={st.color} emissive={st.color} emissiveIntensity={0.4} transparent opacity={opacity} /></mesh>
    </group>
  ) : n.type === "dn" ? (
    <mesh {...ev} position={[0, 0.45, 0]}>
      <icosahedronGeometry args={[0.5, 1]} />
      <meshStandardMaterial color="#DCE6F7" flatShading transparent opacity={opacity} />
    </mesh>
  ) : (
    <group {...ev}>
      <RoundedBox args={[1.32, 0.42, 0.86]} radius={0.1} smoothness={3} position={[0, Y_MID, 0]}>
        <meshStandardMaterial color={selected ? "#EAF0FD" : "#FFFFFF"} roughness={0.55} transparent opacity={st.dash ? opacity * 0.55 : opacity} />
      </RoundedBox>
      <mesh position={[0, Y_MID * 2 + 0.012, 0.3]}>
        <boxGeometry args={[1.12, 0.02, 0.12]} />
        <meshBasicMaterial color={st.color} transparent opacity={opacity} />
      </mesh>
    </group>
  );
  const top = n.type === "gnb" ? 1.95 : n.type === "ue" ? 0.7 : n.type === "dn" ? 1.1 : 0.78;
  return (
    <group position={n.pos3}>
      {body}
      {selected && (
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, 0]}>
          <ringGeometry args={[0.85, 0.95, 48]} /><meshBasicMaterial color="#2456D8" />
        </mesh>
      )}
      {!dim && (
        <Html position={[0, top, 0]} center zIndexRange={[4, 0]}>
          <div className={`label3d ${st.dash ? "ghost" : ""}`}><b>{n.label}</b>{n.facts?.ip && <span className="m">{n.facts.ip}</span>}</div>
        </Html>
      )}
    </group>
  );
}

function FlowArc({ a, b }) {
  const ref = useRef();
  const curve = useMemo(() => {
    const p1 = new THREE.Vector3(a[0], a[1] + 0.4, a[2]);
    const p2 = new THREE.Vector3(b[0], b[1] + 0.4, b[2]);
    const mid = p1.clone().add(p2).multiplyScalar(0.5);
    mid.y += 1.2 + p1.distanceTo(p2) * 0.12;
    return new THREE.QuadraticBezierCurve3(p1, mid, p2);
  }, [a, b]);
  const pts = useMemo(() => curve.getPoints(40), [curve]);
  useFrame(({ clock }) => {
    if (ref.current) ref.current.position.copy(curve.getPoint((clock.getElapsedTime() % 1.3) / 1.3));
  });
  return (
    <group>
      <Line points={pts} color="#2456D8" lineWidth={2.5} dashed dashSize={0.25} gapSize={0.15} />
      <mesh ref={ref}><sphereGeometry args={[0.13, 16, 12]} /><meshBasicMaterial color="#2456D8" /></mesh>
    </group>
  );
}

function Scene({ data, hl, hidden, selected, onSelect, step, resolve }) {
  const byId = useMemo(() => Object.fromEntries(data.nodes.map((n) => [n.id, n])), [data.nodes]);
  const vis = (n) => n && !hidden.has(n.layer);
  const mid = (n) => [n.pos3[0], n.pos3[1] + Y_MID, n.pos3[2]];
  const sbi = data.sbi.map((id) => byId[id]).filter(vis);
  const from = step && byId[resolve(step.from)], to = step && byId[resolve(step.to)];
  return (
    <>
      <color attach="background" args={["#F6F8FB"]} />
      <ambientLight intensity={0.75} />
      <directionalLight position={[6, 12, 8]} intensity={0.9} />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0.5, -0.01, -0.6]} onClick={() => onSelect(null)}>
        <planeGeometry args={[26, 16]} /><meshStandardMaterial color="#F3F5F8" />
      </mesh>
      {GROUND.filter((g) => !hidden.has(g.key)).map((g) => (
        <mesh key={g.key} rotation={[-Math.PI / 2, 0, 0]} position={[g.x, 0.003, g.z]}>
          <planeGeometry args={[g.w, g.d]} /><meshBasicMaterial color={g.c} />
        </mesh>
      ))}
      {!hidden.has("cp") && (
        <>
          <mesh position={[3.3, 2.56, -0.85]}>
            <boxGeometry args={[9.6, 0.06, 5.4]} />
            <meshStandardMaterial color="#EFEBFE" transparent opacity={0.6} />
          </mesh>
          <Line points={[[-0.9, 2.62, 0], [7.5, 2.62, 0]]} color="#7357E8" lineWidth={3} transparent opacity={hl && !sbi.some((n) => hl.has(n.id)) ? 0.2 : 1} />
          {sbi.map((n) => <Line key={n.id} points={[[n.pos3[0], 2.62, n.pos3[2] > 0 ? 0.43 : -0.43], [n.pos3[0], 2.62, 0]]} color="#B9AAF5" lineWidth={1.5} />)}
        </>
      )}
      {data.edges.map((e) => {
        const a = byId[e.from], b = byId[e.to];
        if (!vis(a) || !vis(b)) return null;
        const on = hl && hl.has(e.from) && hl.has(e.to);
        return <Line key={e.id} points={[mid(a), mid(b)]} color={on ? PLANE_COLOR[e.plane] : "#C3CCDA"} lineWidth={on ? 2.6 : 1.4}
          dashed={e.plane === "edge" || e.plane === "extra"} dashSize={0.2} gapSize={0.15} transparent opacity={hl && !on ? 0.15 : 1} />;
      })}
      {data.nodes.filter(vis).map((n) => (
        <NodeMesh key={n.id} n={n} selected={selected === n.id} dim={hl && !hl.has(n.id)} onSelect={onSelect} />
      ))}
      {from && to && vis(from) && vis(to) && <FlowArc a={from.pos3} b={to.pos3} />}
      <OrbitControls makeDefault enableDamping dampingFactor={0.08} target={TARGET}
        maxPolarAngle={Math.PI / 2.15} minDistance={6} maxDistance={32} />
    </>
  );
}

export default function ArchScene({ onLowPower, lowPower, ...props }) {
  return (
    <Canvas camera={{ position: [-3.5, 10.5, 13.5], fov: 38, near: 0.1, far: 200 }} dpr={lowPower ? 1 : [1, 1.75]}
      gl={{ antialias: true }} onPointerMissed={() => props.onSelect(null)}
      onCreated={({ gl }) => {
        try {
          const ctx = gl.getContext();
          const ext = ctx.getExtension("WEBGL_debug_renderer_info");
          const r = ext ? String(ctx.getParameter(ext.UNMASKED_RENDERER_WEBGL)) : "";
          if (/llvmpipe|swiftshader|software|softpipe/i.test(r)) onLowPower?.(r);
        } catch { /* information indisponible */ }
      }}>
      <Scene {...props} />
    </Canvas>
  );
}
