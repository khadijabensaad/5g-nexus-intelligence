import { useEffect, useMemo, useRef } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Html, Line, OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import { SLICE_COLOR, STATE_COLOR, fmt, gnbName } from "../lib/format";
import { HEX_R, HO_LIFETIME, WORLD, hexGrid, highlightSet, predictsHandover, tileShading } from "./model";

/*  Scène 3D du jumeau numérique (React Three Fiber).
    Choix de performance pour VirtualBox : matériaux Lambert/Standard simples, aucune ombre dynamique,
    sol en InstancedMesh, liens d'accès dans une seule géométrie, trafic en InstancedMesh, géométries partagées. */

const GEO = {
  hex: new THREE.CylinderGeometry(1, 1, 1, 6),
  embb: new THREE.SphereGeometry(0.17, 18, 12),
  urllc: new THREE.CapsuleGeometry(0.11, 0.2, 4, 10),
  mmtc: new THREE.BoxGeometry(0.24, 0.24, 0.24),
  pulse: new THREE.SphereGeometry(0.055, 8, 6),
  halo: new THREE.RingGeometry(0.3, 0.38, 40),
  pad: new THREE.CylinderGeometry(0.62, 0.7, 0.14, 6),
  mast: new THREE.CylinderGeometry(0.05, 0.11, 2.6, 10),
  panel: new THREE.BoxGeometry(0.07, 0.52, 0.2),
  beacon: new THREE.SphereGeometry(0.09, 14, 10),
  ring: new THREE.RingGeometry(0.82, 0.9, 56),
};
const UE_GEO = { eMBB: GEO.embb, URLLC: GEO.urllc, mMTC: GEO.mmtc };
const MAT = {};
const mat = (key, make) => MAT[key] || (MAT[key] = make());
const sliceMat = (s, dim) => mat(`ue-${s}-${dim}`, () => new THREE.MeshStandardMaterial({
  color: SLICE_COLOR[s] || "#64748B", roughness: 0.45, metalness: 0.05, transparent: dim, opacity: dim ? 0.22 : 1 }));
const BG = new THREE.Color("#EEF2F7");
const ANTENNA_H = 2.45;

function setCursor(v) { document.body.style.cursor = v; }
function clickable(onClick) {
  return {
    onClick: (e) => { e.stopPropagation(); onClick(); },
    onPointerOver: (e) => { e.stopPropagation(); setCursor("pointer"); },
    onPointerOut: () => setCursor("auto"),
  };
}

// ------------------------------------------------------------------ sol hexagonal
function HexGround({ tiles, shading }) {
  const ref = useRef();
  const first = useRef(true);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const color = useMemo(() => new THREE.Color(), []);
  useEffect(() => {
    const m = ref.current;
    if (!m) return;
    tiles.forEach(([x, z], i) => {
      const h = shading.heights[i];
      dummy.position.set(x, h / 2, z);
      dummy.scale.set(HEX_R * 0.93, h, HEX_R * 0.93);
      dummy.updateMatrix();
      m.setMatrixAt(i, dummy.matrix);
      color.setRGB(shading.colors[i * 3], shading.colors[i * 3 + 1], shading.colors[i * 3 + 2]);
      m.setColorAt(i, color);
    });
    m.instanceMatrix.needsUpdate = true;
    if (m.instanceColor) m.instanceColor.needsUpdate = true;
    if (first.current) { m.material.needsUpdate = true; first.current = false; }
  }, [tiles, shading, dummy, color]);
  return (
    <instancedMesh ref={ref} args={[GEO.hex, undefined, tiles.length]} raycast={() => null} frustumCulled={false}>
      <meshLambertMaterial />
    </instancedMesh>
  );
}

// ------------------------------------------------------------------ cœur 5G
function Core({ core, selected, onSelect, labels, cpu }) {
  const [x, , z] = core.pos;
  const hot = (cpu || 0) > 90;
  return (
    <group position={[x, 0, z]} {...clickable(() => onSelect({ kind: "core", id: core.id }))}>
      <mesh position={[0, 0.55, 0]}>
        <boxGeometry args={[1.8, 1.1, 1.1]} />
        <meshStandardMaterial color="#1B2B4B" roughness={0.55} />
      </mesh>
      {[-0.55, 0, 0.55].map((dx) => (
        <mesh key={dx} position={[dx, 0.58, 0.56]}>
          <boxGeometry args={[0.36, 0.8, 0.02]} />
          <meshStandardMaterial color={hot ? "#F3B9B9" : "#C9D6EE"} roughness={0.4} />
        </mesh>
      ))}
      <mesh position={[0, 1.13, 0]}>
        <boxGeometry args={[1.86, 0.06, 1.16]} />
        <meshStandardMaterial color={selected ? "#2456D8" : "#FFFFFF"} roughness={0.5} />
      </mesh>
      {labels && (
        <Html position={[0, 1.7, 0]} center zIndexRange={[3, 0]}>
          <div className="label3d"><b>{core.label || "5GC"}</b>{cpu != null && <span className="m">CPU {fmt(cpu, 0)} %</span>}</div>
        </Html>
      )}
    </group>
  );
}

// ------------------------------------------------------------------ gNodeB
function Gnb({ g, selected, dimmed, onSelect, labels }) {
  const ringRef = useRef();
  const color = STATE_COLOR[g.state] || STATE_COLOR.normal;
  useFrame(({ clock }) => {
    if (!ringRef.current) return;
    const k = g.state === "anomaly" ? 1 + 0.08 * Math.sin(clock.elapsedTime * 5) : 1;
    ringRef.current.scale.setScalar((selected ? 1.15 : 1) * k);
  });
  return (
    <group position={[g.pos[0], 0, g.pos[2]]} {...clickable(() => onSelect({ kind: "gnb", id: g.id }))}>
      <mesh geometry={GEO.pad} position={[0, 0.2, 0]}>
        <meshStandardMaterial color="#FFFFFF" roughness={0.6} transparent={dimmed} opacity={dimmed ? 0.5 : 1} />
      </mesh>
      <mesh ref={ringRef} geometry={GEO.ring} position={[0, 0.29, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <meshBasicMaterial color={color} side={THREE.DoubleSide} />
      </mesh>
      <mesh geometry={GEO.mast} position={[0, 1.55, 0]}>
        <meshStandardMaterial color="#DCE2EA" roughness={0.35} metalness={0.2} />
      </mesh>
      {[0, 1, 2].map((i) => {
        const a = (i * 2 * Math.PI) / 3;
        return (
          <mesh key={i} geometry={GEO.panel} position={[Math.cos(a) * 0.17, ANTENNA_H, Math.sin(a) * 0.17]} rotation={[0, -a, 0]}>
            <meshStandardMaterial color="#F8FAFC" roughness={0.5} />
          </mesh>
        );
      })}
      <mesh geometry={GEO.beacon} position={[0, 2.92, 0]}>
        <meshBasicMaterial color={color} />
      </mesh>
      {labels && (
        <Html position={[0, 3.35, 0]} center zIndexRange={[3, 0]}>
          <div className="label3d"><b>{gnbName(g.id)}</b><span className="m">{Math.round((g.load || 0) * 100)} % · {g.n_ue} UE</span></div>
        </Html>
      )}
    </group>
  );
}

// ------------------------------------------------------------------ terminaux (UE)
function Ue({ u, selected, dimmed, posMap, onSelect }) {
  const ref = useRef();
  const halo = useRef();
  const flash = useRef(0);
  const target = useMemo(() => new THREE.Vector3(...u.pos), [u.pos[0], u.pos[2]]); // eslint-disable-line
  const prevGnb = useRef(u.gnb);
  useEffect(() => {
    if (prevGnb.current && prevGnb.current !== u.gnb) flash.current = 1;
    prevGnb.current = u.gnb;
  }, [u.gnb]);
  useFrame(({ clock }, dt) => {
    const g = ref.current;
    if (!g) return;
    g.position.lerp(target, Math.min(1, dt * 2.4));          // mobilité fluide entre deux mesures (1 s)
    posMap.current[u.id] = g.position;
    if (halo.current) {
      if (u.alert) {
        const s = 1 + 0.25 * (0.5 + 0.5 * Math.sin(clock.elapsedTime * 6));
        halo.current.scale.setScalar(s);
        halo.current.material.opacity = 0.9;
      } else if (flash.current > 0) {                          // impulsion de handover
        flash.current = Math.max(0, flash.current - dt * 0.9);
        halo.current.scale.setScalar(1 + (1 - flash.current) * 2.2);
        halo.current.material.opacity = flash.current * 0.9;
      } else {
        halo.current.material.opacity = selected ? 0.9 : 0;
        halo.current.scale.setScalar(1);
      }
    }
  });
  // position initiale uniquement : ensuite la mobilité est interpolée dans useFrame
  // (passer u.pos en prop « position » téléporterait l'UE à chaque mesure)
  const init = useMemo(() => u.pos, []); // eslint-disable-line react-hooks/exhaustive-deps
  const haloColor = u.alert === "critical" ? "#D23B3B" : u.alert ? "#D97C06" : selected ? "#0F1B33" : "#2456D8";
  return (
    <group ref={ref} position={init} {...clickable(() => onSelect({ kind: "ue", id: u.id }))}>
      <mesh geometry={UE_GEO[u.slice] || GEO.embb} material={sliceMat(u.slice, dimmed)} />
      <mesh ref={halo} geometry={GEO.halo} rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.18, 0]}>
        <meshBasicMaterial color={haloColor} transparent opacity={0} side={THREE.DoubleSide} depthWrite={false} />
      </mesh>
      {selected && (
        <Html position={[0, 0.55, 0]} center zIndexRange={[3, 0]}>
          <div className="label3d"><b>{u.id}</b><span className="m">{fmt(u.latency)} ms</span></div>
        </Html>
      )}
    </group>
  );
}

// ------------------------------------------------------------------ liens d'accès UE -> gNB (une géométrie)
function AccessLinks({ ues, gnbPos, posMap, hl }) {
  const obj = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    const m = new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.85 });
    const l = new THREE.LineSegments(geo, m);
    l.frustumCulled = false;
    l.raycast = () => null;
    return l;
  }, []);
  const n = ues.length;
  useEffect(() => {
    obj.geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array(Math.max(n, 1) * 6), 3));
    obj.geometry.setAttribute("color", new THREE.BufferAttribute(new Float32Array(Math.max(n, 1) * 6), 3));
    obj.geometry.setDrawRange(0, n * 2);
  }, [obj, n]);
  const col = useMemo(() => new THREE.Color(), []);
  useFrame(() => {
    const p = obj.geometry.attributes.position, c = obj.geometry.attributes.color;
    if (!p || p.count < n * 2) return;
    ues.forEach((u, i) => {
      const a = posMap.current[u.id] || { x: u.pos[0], y: u.pos[1], z: u.pos[2] };
      const b = gnbPos[u.gnb];
      if (!b) { p.setXYZ(2 * i, 0, -50, 0); p.setXYZ(2 * i + 1, 0, -50, 0); return; }
      p.setXYZ(2 * i, a.x, a.y, a.z);
      p.setXYZ(2 * i + 1, b[0], ANTENNA_H, b[2]);
      col.set(u.alert ? (u.alert === "critical" ? "#D23B3B" : "#D97C06") : SLICE_COLOR[u.slice] || "#64748B");
      const faded = hl && !hl.ues.has(u.id);
      if (faded) col.lerp(BG, 0.85);
      c.setXYZ(2 * i, col.r, col.g, col.b);
      col.lerp(BG, 0.55);
      c.setXYZ(2 * i + 1, col.r, col.g, col.b);
    });
    p.needsUpdate = true;
    c.needsUpdate = true;
  });
  return <primitive object={obj} />;
}

// ------------------------------------------------------------------ trafic : impulsions gNB -> UE
function Traffic({ ues, gnbPos, posMap }) {
  const ref = useRef();
  const phase = useRef({});
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const n = Math.max(ues.length, 1);
  const colored = useRef(null);
  const sliceKey = ues.map((u) => u.slice[0]).join("");
  useEffect(() => {
    const m = ref.current;
    if (!m) return;
    const c = new THREE.Color();
    ues.forEach((u, i) => { c.set(SLICE_COLOR[u.slice] || "#64748B"); m.setColorAt(i, c); });
    if (m.instanceColor) m.instanceColor.needsUpdate = true;
    if (colored.current !== m) { m.material.needsUpdate = true; colored.current = m; }   // une seule recompilation
  }, [sliceKey, n]); // eslint-disable-line react-hooks/exhaustive-deps
  useFrame((_, dt) => {
    const m = ref.current;
    if (!m) return;
    ues.forEach((u, i) => {
      const a = posMap.current[u.id];
      const b = gnbPos[u.gnb];
      if (!a || !b) { dummy.scale.setScalar(0); dummy.updateMatrix(); m.setMatrixAt(i, dummy.matrix); return; }
      const speed = 0.35 + Math.min((u.throughput || 0) / 40, 1.4);
      const ph = ((phase.current[u.id] ?? (i * 0.137) % 1) + dt * speed) % 1;
      phase.current[u.id] = ph;
      dummy.position.set(b[0] + (a.x - b[0]) * ph, ANTENNA_H + (a.y - ANTENNA_H) * ph, b[2] + (a.z - b[2]) * ph);
      dummy.scale.setScalar(u.throughput > 0.05 ? 1 : 0);
      dummy.updateMatrix();
      m.setMatrixAt(i, dummy.matrix);
    });
    m.instanceMatrix.needsUpdate = true;
  });
  return (
    <instancedMesh key={n} ref={ref} args={[GEO.pulse, undefined, n]} raycast={() => null} frustumCulled={false}>
      <meshBasicMaterial />
    </instancedMesh>
  );
}

// ------------------------------------------------------------------ backhaul gNB -> cœur
function Backhaul({ from, to, load, dimmed }) {
  const pulse = useRef();
  const curve = useMemo(() => {
    const a = new THREE.Vector3(from[0], ANTENNA_H + 0.4, from[2]);
    const b = new THREE.Vector3(to[0], 1.2, to[2]);
    const mid = a.clone().lerp(b, 0.5);
    mid.y += 2.2;
    return new THREE.QuadraticBezierCurve3(a, mid, b);
  }, [from[0], from[2], to[0], to[2]]); // eslint-disable-line
  const pts = useMemo(() => curve.getPoints(32), [curve]);
  useFrame(({ clock }) => {
    if (pulse.current) pulse.current.position.copy(curve.getPoint((clock.elapsedTime * (0.25 + Math.min(load || 0, 1.5) * 0.4)) % 1));
  });
  return (
    <group>
      <Line points={pts} color="#2456D8" lineWidth={1.6} transparent opacity={dimmed ? 0.15 : 0.55} dashed dashSize={0.3} gapSize={0.18} />
      <mesh ref={pulse} geometry={GEO.beacon}>
        <meshBasicMaterial color="#2456D8" />
      </mesh>
    </group>
  );
}

// ------------------------------------------------------------------ handover : arc animé ancien -> nouveau gNB
function HandoverArc({ from, to, start }) {
  const dot = useRef();
  const lineRef = useRef();
  const curve = useMemo(() => {
    const a = new THREE.Vector3(from[0], ANTENNA_H, from[2]);
    const b = new THREE.Vector3(to[0], ANTENNA_H, to[2]);
    const mid = a.clone().lerp(b, 0.5);
    mid.y += 3.2;
    return new THREE.QuadraticBezierCurve3(a, mid, b);
  }, [from, to]);
  const pts = useMemo(() => curve.getPoints(40), [curve]);
  useFrame(() => {
    const t = Math.min(1, (performance.now() - start) / (HO_LIFETIME * 0.7));
    if (dot.current) dot.current.position.copy(curve.getPoint(t));
    const fade = Math.max(0, 1 - Math.max(0, performance.now() - start - HO_LIFETIME * 0.6) / (HO_LIFETIME * 0.4));
    if (lineRef.current?.material) lineRef.current.material.opacity = 0.9 * fade;
  });
  return (
    <group>
      <Line ref={lineRef} points={pts} color="#7357E8" lineWidth={2.4} transparent />
      <mesh ref={dot} geometry={GEO.beacon} scale={1.3}>
        <meshBasicMaterial color="#7357E8" />
      </mesh>
    </group>
  );
}

// ------------------------------------------------------------------ caméra : recentrage doux
function CameraRig({ resetKey, focus }) {
  const { camera, controls } = useThree();
  const anim = useRef(null);
  const home = useMemo(() => new THREE.Vector3(WORLD * 0.52, WORLD * 0.62, WORLD * 0.78), []);
  useEffect(() => { anim.current = { pos: home.clone(), target: new THREE.Vector3(0, 0, 0) }; }, [resetKey, home]);
  useEffect(() => {
    if (!focus) return;
    const t = new THREE.Vector3(focus[0], 0, focus[2]);
    anim.current = { pos: t.clone().add(new THREE.Vector3(WORLD * 0.28, WORLD * 0.34, WORLD * 0.42)), target: t };
  }, [focus]);
  useFrame((_, dt) => {
    const a = anim.current;
    if (!a || !controls) return;
    const k = Math.min(1, dt * 4);
    camera.position.lerp(a.pos, k);
    controls.target.lerp(a.target, k);
    controls.update();
    if (camera.position.distanceTo(a.pos) < 0.05 && controls.target.distanceTo(a.target) < 0.05) anim.current = null;
  });
  return null;
}

function Scene({ scene, tiles, shading, selection, onSelect, layers, sliceFilter, handovers, resetKey, focus, lowPower, cpu }) {
  const posMap = useRef({});
  const hl = useMemo(() => highlightSet(scene, selection), [scene, selection]);
  const gnbPos = useMemo(() => Object.fromEntries(scene.gnbs.map((g) => [g.id, g.pos])), [scene.gnbs]);
  const ues = useMemo(() => scene.ues.filter((u) => sliceFilter.has(u.slice)), [scene.ues, sliceFilter]);
  const predicted = ues.filter(predictsHandover);
  return (
    <>
      <color attach="background" args={["#F4F6F9"]} />
      <fog attach="fog" args={["#F4F6F9", WORLD * 1.6, WORLD * 3.2]} />
      <hemisphereLight args={["#FFFFFF", "#D5DCE6", 1.05]} />
      <directionalLight position={[10, 18, 8]} intensity={0.9} />
      <HexGround key={tiles.length} tiles={tiles} shading={shading} />
      <Core core={scene.core} selected={selection?.kind === "core"} onSelect={onSelect} labels={layers.labels} cpu={cpu} />
      {scene.gnbs.map((g) => (
        <group key={g.id}>
          <Gnb g={g} selected={selection?.id === g.id} dimmed={!!hl && !hl.gnbs.has(g.id)} onSelect={onSelect} labels={layers.labels} />
          <Backhaul from={g.pos} to={scene.core.pos} load={g.load} dimmed={!!hl && !hl.gnbs.has(g.id)} />
        </group>
      ))}
      {ues.map((u) => (
        <Ue key={u.id} u={u} selected={selection?.id === u.id} dimmed={!!hl && !hl.ues.has(u.id)} posMap={posMap} onSelect={onSelect} />
      ))}
      {layers.links && <AccessLinks ues={ues} gnbPos={gnbPos} posMap={posMap} hl={hl} />}
      {layers.traffic && !lowPower && <Traffic ues={ues} gnbPos={gnbPos} posMap={posMap} />}
      {layers.links && predicted.map((u) => gnbPos[u.ho_target] && (
        <Line key={`p-${u.id}`} points={[u.pos, [gnbPos[u.ho_target][0], ANTENNA_H, gnbPos[u.ho_target][2]]]}
          color="#D97C06" lineWidth={1.4} dashed dashSize={0.18} gapSize={0.14} transparent opacity={hl && !hl.ues.has(u.id) ? 0.12 : 0.85} />
      ))}
      {handovers.map((h) => gnbPos[h.from] && gnbPos[h.to] && (
        <HandoverArc key={h.key} from={gnbPos[h.from]} to={gnbPos[h.to]} start={h.start} />
      ))}
      {/* pas de prop « target » : elle réinitialiserait la caméra à chaque mesure */}
      <OrbitControls makeDefault enableDamping dampingFactor={0.08} maxPolarAngle={Math.PI / 2.25} minDistance={6}
        maxDistance={WORLD * 2.2} />
      <CameraRig resetKey={resetKey} focus={focus} />
    </>
  );
}

export default function TwinScene({ scene, proj, selection, onSelect, layers, sliceFilter, handovers, resetKey, focus, onLowPower, lowPower, cpu }) {
  const tiles = useMemo(() => hexGrid(proj.width, proj.depth), [proj.width, proj.depth]);
  const selGnb = selection?.kind === "gnb" ? selection.id : null;
  const shadingKey = scene.gnbs.map((g) => `${g.id}:${g.state}:${Math.round((g.load || 0) * 20)}`).join("|") + selGnb;
  const shading = useMemo(() => tileShading(tiles, scene.gnbs, proj.coverage, selGnb), [tiles, shadingKey]); // eslint-disable-line
  return (
    <Canvas
      camera={{ position: [WORLD * 0.52, WORLD * 0.62, WORLD * 0.78], fov: 32, near: 0.1, far: 400 }}
      dpr={lowPower ? 1 : [1, 1.75]}
      gl={{ antialias: true, powerPreference: "high-performance" }}
      onPointerMissed={() => onSelect(null)}
      onCreated={({ gl }) => {
        // rendu logiciel (VM sans accélération 3D) : on allège automatiquement
        try {
          const ctx = gl.getContext();
          const ext = ctx.getExtension("WEBGL_debug_renderer_info");
          const r = ext ? String(ctx.getParameter(ext.UNMASKED_RENDERER_WEBGL)) : "";
          if (/llvmpipe|swiftshader|software|softpipe/i.test(r)) onLowPower?.(r);
        } catch { /* information indisponible */ }
      }}
    >
      <Scene scene={scene} tiles={tiles} shading={shading} selection={selection} onSelect={onSelect} layers={layers}
        sliceFilter={sliceFilter} handovers={handovers} resetKey={resetKey} focus={focus} lowPower={lowPower} cpu={cpu} />
    </Canvas>
  );
}
