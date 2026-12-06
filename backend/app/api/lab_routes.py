"""Routes v3 : Fabric (A21), Security Center (A27), Architecture 5G, Déploiement / Edge, Integration Lab (A28)."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from ..config import settings
from ..state import get_hub

lab_router = APIRouter(prefix="/api")


def _guard(token: Optional[str]):
    if settings.ingest_token and token != f"Bearer {settings.ingest_token}":
        raise HTTPException(401, "token d'ingestion invalide")


# ------------------------------------------------------------------ A21 Fabric
@lab_router.get("/blockchain/fabric/status")
def fabric_status(refresh: bool = False):
    h = get_hub()
    s = h.fabric.status(force=refresh)
    return {**s, "anchoring": h.ledger.fabric is not None, "mode": h.ledger.mode,
            "anchors": h.ledger.status()["anchors"]}


@lab_router.post("/blockchain/fabric/proof")
def fabric_proof():
    return get_hub().fabric.proof()


@lab_router.get("/blockchain/fabric/proofs")
def fabric_proofs(limit: int = 10):
    return get_hub().fabric.proofs(limit)


@lab_router.post("/blockchain/fabric/flush")
def fabric_flush():
    h = get_hub()
    if not h.ledger.fabric:
        raise HTTPException(409, "ancrage Fabric désactivé (NEXUS_BLOCKCHAIN_MODE=local)")
    return h.ledger.fabric.flush_once()


@lab_router.get("/blockchain/events/{event_id}/history")
def fabric_history(event_id: str):
    return get_hub().fabric.history(event_id)


class DemoEventIn(BaseModel):
    kind: str = Field("registration", pattern="^(registration|pdu_session|handover|slice_change|config_change)$")


@lab_router.post("/blockchain/demo-event")
def bc_demo_event(body: DemoEventIn):
    """Crée un événement 5G de démonstration (étiqueté) pour dérouler le pipeline de preuve."""
    h = get_hub()
    snap = h.last_snapshot or {}
    ue = (snap.get("ues") or [{}])[0]
    payload = {"ue_id": ue.get("id"), "gnb_id": ue.get("gnb"), "slice": ue.get("slice"), "kind": body.kind,
               "origin": "démonstration (jumeau)" if h.source != "real_5g" else "réseau réel"}
    etype = {"registration": "ue_registration", "pdu_session": "pdu_session", "handover": "handover",
             "slice_change": "slice_change", "config_change": "config_change"}[body.kind]
    eid = h.ledger.record(etype, payload, "demo-ui")
    return {"event_id": eid, "event_type": etype, "payload": payload}


# ------------------------------------------------------------------ A27 sécurité
@lab_router.get("/security/dashboard")
def sec_dashboard():
    return get_hub().security.dashboard()


@lab_router.get("/security/scenarios")
def sec_scenarios():
    return get_hub().security.scenarios()


class RunIn(BaseModel):
    scenario: str = Field(..., pattern="^(dos|spoofing|intrusion)$")
    intensity: float = Field(1.0, ge=0.3, le=2.0)
    mirror_live: bool = True
    from_base: bool = True


@lab_router.post("/security/runs")
def sec_run(body: RunIn):
    return get_hub().security.start_run(body.scenario, body.intensity, body.mirror_live, body.from_base)


class MitigateIn(BaseModel):
    accept: list[int] = []
    operator: str = "opérateur"


@lab_router.post("/security/runs/{run_id}/mitigate")
def sec_mitigate(run_id: str, body: MitigateIn):
    r = get_hub().security.mitigate(run_id, body.accept, body.operator)
    if not r.get("ok"):
        raise HTTPException(410, "; ".join(r.get("errors", [])))
    return r


@lab_router.get("/security/rules")
def sec_rules():
    s = get_hub().security
    return {**s.active(), "versions": s.versions()}


class RuleIn(BaseModel):
    action: str
    proto: str = "any"
    src: str = "any"
    dst: str = "any"
    dport: Optional[int] = None
    limit_pps: Optional[int] = None
    comment: str = ""
    position: Optional[int] = None


@lab_router.post("/security/rules")
def sec_add_rule(body: RuleIn):
    d = body.model_dump() if hasattr(body, "model_dump") else body.dict()
    if d.get("position") is None:
        d.pop("position")
    r = get_hub().security.add_rule(d)
    if not r["ok"]:
        raise HTTPException(422, "; ".join(r["errors"]))
    return r


class RulePatch(BaseModel):
    enabled: Optional[bool] = None
    action: Optional[str] = None
    limit_pps: Optional[int] = None
    comment: Optional[str] = None
    move: Optional[int] = None
    delete: bool = False


@lab_router.patch("/security/rules/{rule_id}")
def sec_patch_rule(rule_id: str, body: RulePatch):
    d = body.model_dump() if hasattr(body, "model_dump") else body.dict()
    patch = {k: v for k, v in d.items() if v is not None and not (k == "delete" and not v)}
    r = get_hub().security.update_rule(rule_id, patch)
    if not r["ok"]:
        raise HTTPException(422, "; ".join(r["errors"]))
    return r


class AclPatch(BaseModel):
    anti_spoofing: Optional[bool] = None
    unknown_imsi: Optional[str] = None
    registration_limit_per_min: Optional[int] = None
    subscriber: Optional[dict[str, Any]] = None
    slice_flow: Optional[dict[str, Any]] = None


@lab_router.patch("/security/acl")
def sec_acl(body: AclPatch):
    d = body.model_dump() if hasattr(body, "model_dump") else body.dict()
    patch = {k: v for k, v in d.items() if v is not None}
    if "registration_limit_per_min" in d and d["registration_limit_per_min"] == 0:
        patch["registration_limit_per_min"] = None
    r = get_hub().security.update_acl(patch)
    if not r["ok"]:
        raise HTTPException(422, "; ".join(r["errors"]))
    return r


class VersionIn(BaseModel):
    version: int


@lab_router.post("/security/rollback")
def sec_rollback(body: VersionIn):
    r = get_hub().security.rollback(body.version)
    if not r["ok"]:
        raise HTTPException(404, "; ".join(r["errors"]))
    return r


@lab_router.post("/security/reset")
def sec_reset():
    return get_hub().security.reset_base()


class PacketIn(BaseModel):
    src: str
    dst: str
    proto: str = "udp"
    dport: Optional[int] = None
    imsi: Optional[str] = None
    session_ip: Optional[str] = None
    slice: Optional[str] = None


@lab_router.post("/security/test-packet")
def sec_test(body: PacketIn):
    d = body.model_dump() if hasattr(body, "model_dump") else body.dict()
    return get_hub().security.test_packet({k: v for k, v in d.items() if v not in (None, "")})


@lab_router.get("/security/nftables", response_class=PlainTextResponse)
def sec_nft():
    return get_hub().security.nftables()


@lab_router.get("/security/logs")
def sec_logs(limit: int = 150, origin: Optional[str] = None, run_id: Optional[str] = None):
    return get_hub().security.logs(limit, origin, run_id)


@lab_router.get("/security/mitigations")
def sec_mitigations(limit: int = 30):
    return get_hub().security.mitigations(limit)


class RealCompareIn(BaseModel):
    before: list[str]
    after: list[str]


@lab_router.post("/security/real-compare")
def sec_real_compare(body: RealCompareIn):
    return get_hub().security.real_compare(body.before, body.after)


# ------------------------------------------------------------------ Architecture 5G
@lab_router.get("/architecture")
def arch_view():
    return get_hub().architecture.view()


@lab_router.get("/architecture/nodes/{node_id}/logs")
def arch_logs(node_id: str):
    return get_hub().architecture.node_logs(node_id)


@lab_router.get("/architecture/ue-path")
def arch_path(ue: str):
    return get_hub().architecture.ue_path(ue)


@lab_router.post("/ingest/inventory")
def ingest_inventory(body: dict[str, Any], authorization: Optional[str] = Header(None)):
    _guard(authorization)
    return get_hub().architecture.ingest_inventory(body)


@lab_router.get("/architecture/inventory")
def arch_inventory():
    return get_hub().architecture.inventory()


# ------------------------------------------------------------------ Déploiement / Edge
@lab_router.get("/infra/docker")
def infra_docker():
    return get_hub().infra.docker()


@lab_router.get("/infra/docker/{name}/logs")
def infra_logs(name: str, tail: int = 40):
    return get_hub().infra.logs(name, tail)


@lab_router.get("/infra/plan")
def infra_plan():
    return get_hub().infra.plan()


@lab_router.get("/infra/edge")
def infra_edge(wan_ms: float = 18.0, proc_ms: float = 6.0, capacity_rps: float = 400.0):
    i = get_hub().infra
    return {"measured": i.edge_measured(), "model": i.edge_model(wan_ms=wan_ms, proc_ms=proc_ms,
                                                                   capacity_rps=capacity_rps)}


# ------------------------------------------------------------------ A28 Integration Lab
class IntIn(BaseModel):
    scenario: str = Field("dos", pattern="^(dos|spoofing|intrusion)$")


@lab_router.post("/integration/runs")
def int_start(body: IntIn):
    return get_hub().integration.start(body.scenario)


@lab_router.get("/integration/runs/latest")
def int_latest():
    return get_hub().integration.latest()


@lab_router.get("/integration/runs/{run_id}")
def int_get(run_id: str):
    r = get_hub().integration.get(run_id)
    if not r:
        raise HTTPException(404, "exécution inconnue")
    return r


class ConfirmIn(BaseModel):
    accept: bool = True


@lab_router.post("/integration/runs/{run_id}/confirm")
def int_confirm(run_id: str, body: ConfirmIn):
    return get_hub().integration.confirm(run_id, body.accept)
