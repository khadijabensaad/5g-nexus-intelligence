import Twin from "../twin/Twin";
import { useRouter } from "../lib/router";

export default function TwinPage() {
  const { query } = useRouter();
  const sel = query.get("select");
  const initial = sel ? { kind: sel.startsWith("gnb") ? "gnb" : "ue", id: sel } : null;
  return <Twin initialSelect={initial} />;
}
