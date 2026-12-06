/*  Réseau Hyperledger Fabric déployé (test-network) : deux organisations, un orderer, un canal.
    Couleurs = état réel des conteneurs lu par le backend (docker ps). `flow` anime une transaction. */
const COLOR = { running: ["#E6F5EE", "#12925A"], stopped: ["#FCEBEB", "#D23B3B"], absent: ["#FFFFFF", "#CFD6E0"], unknown: ["#FFFFFF", "#CFD6E0"] };
const reduce = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

function Box({ x, y, w, h, title, sub, state = "unknown", dashed }) {
  const [fill, stroke] = COLOR[state] || COLOR.unknown;
  return (
    <g>
      <rect x={x - w / 2} y={y - h / 2} width={w} height={h} rx="9" fill={fill} stroke={stroke} strokeWidth="1.5"
        strokeDasharray={dashed || state === "absent" || state === "unknown" ? "4 4" : "0"} />
      <text x={x} y={sub ? y - 2 : y + 4} textAnchor="middle" fontSize="12.5" fontWeight="600" fill="#0F1B33">{title}</text>
      {sub && <text x={x} y={y + 14} textAnchor="middle" fontSize="10.5" fill="#6A768B">{sub}</text>}
    </g>
  );
}

function Pulse({ d, color = "#2456D8", dur = 1.1, begin = 0 }) {
  if (reduce) return null;
  return (
    <circle r="4.5" fill={color}>
      <animateMotion dur={`${dur}s`} begin={`${begin}s`} repeatCount="indefinite" path={d} />
    </circle>
  );
}

export default function FabricMap({ status, flow }) {
  const comp = Object.fromEntries((status?.components || []).map((c) => [c.id, c.state]));
  const cc = (status?.chaincode_containers || []).some((c) => c.running);
  const online = status?.available;
  return (
    <svg viewBox="0 0 640 330" className="fabric-map" role="img" aria-label="Réseau Hyperledger Fabric">
      <rect x="16" y="150" width="608" height="58" rx="12" fill={online ? "#EAF0FD" : "#F1F3F7"} stroke={online ? "#2456D8" : "#CFD6E0"} strokeDasharray={online ? "0" : "5 5"} />
      <text x="30" y="169" fontSize="11.5" fontWeight="600" fill={online ? "#2456D8" : "#98A2B3"}>Canal {status?.channel || "nexuschannel"}</text>
      <text x="610" y="169" textAnchor="end" fontSize="10.5" fill="#6A768B">{status?.channel_height != null ? `${status.channel_height} blocs` : "hauteur inconnue"}</text>

      <rect x="24" y="226" width="250" height="88" rx="12" fill="none" stroke="#CFD6E0" />
      <text x="38" y="244" fontSize="11.5" fontWeight="600" fill="#39465E">Org1MSP</text>
      <rect x="366" y="226" width="250" height="88" rx="12" fill="none" stroke="#CFD6E0" />
      <text x="380" y="244" fontSize="11.5" fontWeight="600" fill="#39465E">Org2MSP</text>
      <rect x="196" y="16" width="248" height="96" rx="12" fill="none" stroke="#CFD6E0" />
      <text x="210" y="34" fontSize="11.5" fontWeight="600" fill="#39465E">OrdererMSP</text>

      <g stroke="#CFD6E0" strokeWidth="1.4" fill="none">
        <path d="M110 268 V180 H320 V86" /><path d="M530 268 V180 H320" />
      </g>

      <Box x={316} y={68} w={150} h={44} title="orderer" sub="Raft · :7050" state={comp.orderer} />
      <Box x={418} y={68} w={40} h={30} title="CA" state={comp.ca_orderer} />
      <Box x={110} y={278} w={150} h={44} title="peer0.org1" sub=":7051" state={comp["peer0.org1"]} />
      <Box x={228} y={278} w={64} h={32} title="CA" state={comp.ca_org1} />
      <Box x={530} y={278} w={150} h={44} title="peer0.org2" sub=":9051" state={comp["peer0.org2"]} />
      <Box x={412} y={278} w={64} h={32} title="CA" state={comp.ca_org2} />
      {[110, 530].map((x) => (
        <g key={x}>
          <rect x={x + 44} y={250} width="34" height="16" rx="5" fill={cc ? "#2456D8" : "#F1F3F7"} stroke={cc ? "#2456D8" : "#CFD6E0"} />
          <text x={x + 61} y={262} textAnchor="middle" fontSize="9.5" fontWeight="600" fill={cc ? "#fff" : "#98A2B3"}>CC</text>
        </g>
      ))}

      {flow === "endorse" && <><Pulse d="M320 186 H110 V256" /><Pulse d="M320 186 H530 V256" /></>}
      {flow === "order" && <Pulse d="M320 186 V92" color="#7357E8" />}
      {flow === "commit" && <><Pulse d="M320 92 V180 H110 V256" color="#12925A" dur={1.3} /><Pulse d="M320 92 V180 H530 V256" color="#12925A" dur={1.3} /></>}
      {flow === "query" && <><Pulse d="M110 256 V186 H320" color="#0B9BB0" /><Pulse d="M530 256 V186 H320" color="#0B9BB0" /></>}

      <g>
        <rect x="262" y="162" width="116" height="36" rx="18" fill="#0F1B33" />
        <text x="320" y="184" textAnchor="middle" fontSize="11.5" fontWeight="600" fill="#fff">Backend 5G Nexus</text>
      </g>
    </svg>
  );
}
