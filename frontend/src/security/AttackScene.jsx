import { useMemo } from "react";
import { SLICE_COLOR } from "../lib/format";

/*  Scène du laboratoire de sécurité (SVG, aucune dépendance 3D : fonctionne sur la VM).
    Les paquets sont animés en SMIL (animateMotion) : le navigateur les anime sans re-rendu React.
    Toutes les valeurs affichées viennent de la simulation du backend (point courant). */

const W = 760, H = 300;
const P = {
  ue: [[64, 66], [64, 112], [64, 158], [64, 204]],
  att: [64, 258],
  gnb: [214, 162],
  shield: [318, 162],
  acl: [318, 70],
  upf: [452, 162],
  amf: [452, 62],
  udm: [600, 62],
  dn: [664, 162],
};
const reduce = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
const path = (...pts) => "M" + pts.map((p) => p.join(" ")).join(" L");

function Packets({ d, n = 2, dur = 2.4, r = 3.2, color, fadeEnd = false, delay = 0 }) {
  if (reduce) return null;
  return Array.from({ length: n }, (_, i) => (
    <circle key={i} r={r} fill={color} opacity="0">
      <animateMotion dur={`${dur}s`} repeatCount="indefinite" begin={`${-((i * dur) / n) - delay}s`} path={d} />
      <animate attributeName="opacity" dur={`${dur}s`} repeatCount="indefinite" begin={`${-((i * dur) / n) - delay}s`}
        values={fadeEnd ? "0;1;1;0" : "0;1;1;0.9"} keyTimes={fadeEnd ? "0;0.08;0.82;1" : "0;0.06;0.94;1"} />
    </circle>
  ));
}

function Node({ x, y, w = 96, h = 46, label, sub, tone = "idle", dim }) {
  const fill = { idle: "#FFFFFF", ok: "#E6F5EE", warn: "#FDF2E3", crit: "#FCEBEB", focus: "#EAF0FD" }[tone];
  const stroke = { idle: "#CFD6E0", ok: "#12925A", warn: "#D97C06", crit: "#D23B3B", focus: "#2456D8" }[tone];
  return (
    <g opacity={dim ? 0.35 : 1} style={{ transition: "opacity .3s" }}>
      <rect x={x - w / 2} y={y - h / 2} width={w} height={h} rx="10" fill={fill} stroke={stroke} strokeWidth={tone === "idle" ? 1 : 1.6}
        style={{ transition: "fill .35s, stroke .35s" }} />
      <text x={x} y={sub ? y - 3 : y + 4} textAnchor="middle" fontSize="13" fontWeight="600" fill="#0F1B33">{label}</text>
      {sub && <text x={x} y={y + 13} textAnchor="middle" fontSize="11" fill="#6A768B">{sub}</text>}
    </g>
  );
}

function Tower({ x, y }) {
  return (
    <g stroke="#39465E" strokeWidth="1.6" fill="none" strokeLinecap="round">
      <path d={`M${x} ${y - 4}v34M${x - 9} ${y + 30}h18M${x} ${y - 4}l-7 34M${x} ${y - 4}l7 34`} />
      <path d={`M${x - 12} ${y - 14}a17 17 0 0 1 24 0M${x - 18} ${y - 21}a26 26 0 0 1 36 0`} stroke="#2456D8" />
      <circle cx={x} cy={y - 4} r="3" fill="#2456D8" stroke="none" />
    </g>
  );
}

function Shield({ x, y, active, label }) {
  return (
    <g style={{ transition: "opacity .4s" }} opacity={active ? 1 : 0.28}>
      {active && !reduce && (
        <circle cx={x} cy={y} r="26" fill="none" stroke="#12925A" strokeWidth="1.5" opacity="0.5">
          <animate attributeName="r" values="22;32" dur="1.8s" repeatCount="indefinite" />
          <animate attributeName="opacity" values="0.55;0" dur="1.8s" repeatCount="indefinite" />
        </circle>
      )}
      <path d={`M${x} ${y - 20}l15 6v11c0 9-6.5 16-15 19-8.5-3-15-10-15-19v-11z`}
        fill={active ? "#E6F5EE" : "#FFFFFF"} stroke={active ? "#12925A" : "#98A2B3"} strokeWidth="1.6" />
      {active && <path d={`M${x - 6} ${y - 1}l4.5 4.5 8-9`} fill="none" stroke="#12925A" strokeWidth="2" strokeLinecap="round" />}
      <text x={x} y={y + 34} textAnchor="middle" fontSize="11" fontWeight="600" fill={active ? "#12925A" : "#98A2B3"}>{label}</text>
    </g>
  );
}

export default function AttackScene({ scenario, point, phase, detected, protectedNow, ueSlices = ["eMBB", "URLLC", "eMBB", "mMTC"] }) {
  const util = point?.upf_util ?? 0.3;
  const attack = phase === "attack" || phase === "mitigated";
  const upfTone = util > 1 ? "crit" : util > 0.8 ? "warn" : attack ? "ok" : "idle";
  const cpu = point?.cpu_pct ?? 0;
  const amfTone = scenario === "intrusion" && attack ? (protectedNow ? "ok" : cpu > 60 ? "warn" : "focus") : "idle";

  const legit = useMemo(() => P.ue.map((p) => path(p, P.gnb, P.shield, P.upf, P.dn)), []);
  const attPath = protectedNow ? path(P.att, P.gnb, [P.shield[0] - 18, P.shield[1]]) : path(P.att, P.gnb, P.shield, P.upf);
  const spoofOut = protectedNow ? path(P.att, P.gnb, [P.shield[0] - 18, P.shield[1]]) : path(P.att, P.gnb, P.shield, P.upf, P.dn);
  const reflect = path(P.dn, P.upf, P.shield, P.gnb, P.ue[2]);
  const rogue = protectedNow ? path(P.att, P.gnb, [P.acl[0] - 18, P.acl[1] + 6]) : path(P.att, P.gnb, P.acl, P.amf, P.udm);
  const flood = scenario === "dos" ? Math.round(6 + 10 * Math.min(1.5, (point?.suspicious_offered || 0) / 300)) : 6;

  return (
    <svg className="attack-scene" viewBox={`0 0 ${W} ${H}`} role="img"
      aria-label={`Laboratoire : ${scenario}, phase ${phase}`}>
      <defs>
        <pattern id="lab-grid" width="24" height="24" patternUnits="userSpaceOnUse">
          <path d="M24 0H0V24" fill="none" stroke="#EEF1F5" strokeWidth="1" />
        </pattern>
      </defs>
      <rect width={W} height={H} fill="url(#lab-grid)" rx="10" />
      {/* zones */}
      <text x="20" y="22" fontSize="12" fill="#98A2B3" fontWeight="600">Terminaux</text>
      <text x="196" y="22" fontSize="12" fill="#98A2B3" fontWeight="600">Accès radio</text>
      <text x="400" y="22" fontSize="12" fill="#98A2B3" fontWeight="600">Cœur 5G · VM1</text>
      <text x="636" y="22" fontSize="12" fill="#98A2B3" fontWeight="600">Internet</text>

      {/* liens */}
      <g stroke="#CFD6E0" strokeWidth="1.4" fill="none">
        {P.ue.map((p, i) => <path key={i} d={path(p, P.gnb)} />)}
        <path d={path(P.att, P.gnb)} stroke={attack ? "#F0B4B4" : "#CFD6E0"} strokeDasharray={attack ? "0" : "4 4"} />
        <path d={path(P.gnb, P.shield, P.upf, P.dn)} strokeWidth="2" />
        <path d={path(P.gnb, P.acl, P.amf, P.udm)} strokeDasharray="3 4" />
        <path d={path(P.amf, P.upf)} strokeDasharray="3 4" opacity="0.6" />
      </g>
      <g fontSize="10.5" fill="#6A768B" fontWeight="600">
        <text x="380" y="154">N3</text><text x="545" y="154">N6</text><text x="262" y="104">N2</text>
        <text x="514" y="54">SBI</text>
      </g>

      {/* paquets */}
      {legit.map((d, i) => (
        <Packets key={`l${i}`} d={d} n={2} dur={2.6} color={SLICE_COLOR[ueSlices[i]] || "#2456D8"} delay={i * 0.3} />
      ))}
      {attack && scenario === "dos" && <Packets key={`dos-${protectedNow}`} d={attPath} n={flood} dur={1.4} r={2.6} color="#D23B3B" fadeEnd={protectedNow} />}
      {attack && scenario === "spoofing" && <Packets key={`sp-${protectedNow}`} d={spoofOut} n={6} dur={1.9} r={3} color="#D23B3B" fadeEnd={protectedNow} />}
      {attack && scenario === "spoofing" && !protectedNow && <Packets key="refl" d={reflect} n={7} dur={2.1} r={3.4} color="#D97C06" />}
      {attack && scenario === "intrusion" && <Packets key={`in-${protectedNow}`} d={rogue} n={5} dur={2.2} r={3} color="#D23B3B" fadeEnd={protectedNow} />}

      {/* terminaux */}
      {P.ue.map(([x, y], i) => {
        const victim = scenario === "spoofing" && i === 2 && attack && !protectedNow;
        return (
          <g key={i}>
            {victim && <circle cx={x} cy={y} r="15" fill="none" stroke="#D97C06" strokeWidth="1.5" strokeDasharray="3 3" />}
            <circle cx={x} cy={y} r="9" fill="#fff" stroke={SLICE_COLOR[ueSlices[i]] || "#2456D8"} strokeWidth="2.2" />
            <text x={x + 16} y={y + 4} fontSize="11" fill={victim ? "#D97C06" : "#6A768B"}>{victim ? "victime" : `ue-00${i + 1}`}</text>
          </g>
        );
      })}
      <g>
        <circle cx={P.att[0]} cy={P.att[1]} r="10" fill={attack ? "#FCEBEB" : "#fff"} stroke={attack ? "#D23B3B" : "#98A2B3"} strokeWidth="2.2" />
        <text x={P.att[0]} y={P.att[1] + 4} textAnchor="middle" fontSize="11" fontWeight="700" fill={attack ? "#D23B3B" : "#98A2B3"}>
          {scenario === "intrusion" ? "?" : "!"}
        </text>
        <text x={P.att[0] + 17} y={P.att[1] + 4} fontSize="11" fill={attack ? "#D23B3B" : "#98A2B3"}>
          {scenario === "dos" ? "3 UE de test" : scenario === "spoofing" ? "ue-010 (usurpe)" : "IMSI inconnu"}
        </text>
        {detected && !reduce && (
          <circle cx={P.att[0]} cy={P.att[1]} r="14" fill="none" stroke="#D23B3B" strokeWidth="1.5">
            <animate attributeName="r" values="12;24" dur="1.4s" repeatCount="indefinite" />
            <animate attributeName="opacity" values="0.8;0" dur="1.4s" repeatCount="indefinite" />
          </circle>
        )}
      </g>

      <Tower x={P.gnb[0]} y={P.gnb[1] - 12} />
      <text x={P.gnb[0]} y={P.gnb[1] + 36} textAnchor="middle" fontSize="12" fontWeight="600" fill="#0F1B33">gNB</text>

      {scenario === "intrusion"
        ? <Shield x={P.acl[0]} y={P.acl[1]} active={protectedNow} label="ACL abonnés" />
        : <Shield x={P.shield[0]} y={P.shield[1]} active={protectedNow} label={scenario === "spoofing" ? "Anti-usurpation" : "Firewall"} />}

      <Node x={P.amf[0]} y={P.amf[1]} w={84} h={40} label="AMF" tone={amfTone} dim={scenario !== "intrusion"} />
      <Node x={P.udm[0]} y={P.udm[1]} w={104} h={40} label="AUSF · UDM" tone={amfTone === "warn" ? "warn" : "idle"} dim={scenario !== "intrusion"} />
      <Node x={P.upf[0]} y={P.upf[1]} w={104} h={52} label="UPF" sub={`charge ${Math.round(util * 100)} %`} tone={upfTone} />
      {/* jauge CPU de la VM du cœur */}
      <g transform={`translate(${P.upf[0] + 66}, ${P.upf[1] + 40})`}>
        <rect x="0" y="0" width="56" height="6" rx="3" fill="#EEF1F5" />
        <rect x="0" y="0" width={Math.min(56, (56 * cpu) / 100)} height="6" rx="3" fill={cpu > 90 ? "#D23B3B" : cpu > 70 ? "#D97C06" : "#12925A"}
          style={{ transition: "width .3s" }} />
        <text x="0" y="-5" fontSize="10.5" fill="#6A768B">CPU {Math.round(cpu)} %</text>
      </g>

      <g transform={`translate(${P.dn[0]}, ${P.dn[1]})`}>
        <path d="M-34 10a14 14 0 0 1 2-27 20 20 0 0 1 36-6 15 15 0 0 1 28 12 11 11 0 0 1-4 21z" fill="#fff" stroke="#CFD6E0" strokeWidth="1.4" />
        <text x="0" y="4" textAnchor="middle" fontSize="12" fontWeight="600" fill="#0F1B33">DN</text>
        <text x="0" y="34" textAnchor="middle" fontSize="11" fill="#6A768B">serveurs</text>
      </g>
    </svg>
  );
}
