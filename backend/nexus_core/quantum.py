"""Atelier 22 – Optimisation quantique SIMULÉE de l'allocation des ressources entre slices.

Problème : répartir B blocs de ressources (PRB / bande passante) entre eMBB, URLLC, mMTC.
  variables  : k_s ∈ {0..2^bits-1} blocs pour chaque slice (encodage binaire)
  objectif   : maximiser Σ w_s (2 d_s k_s − k_s²)  (utilité concave, max quand k_s = d_s)
  contrainte : Σ k_s ≤ B   -> Σ k_s + z = B avec z variable d'écart binaire, pénalité P(...)²
Formulation QUBO :  E(x) = −Σ u_s(x) + P (Σ k_s + z − B)²   (à minimiser)

Solveurs comparés :
  * exhaustif classique (optimum exact, référence) ;
  * glouton ;
  * recuit simulé sur le QUBO ;
  * QAOA (p couches) simulé par vecteur d'état numpy + optimiseur COBYLA.
Aucune dépendance quantique requise : fonctionne hors-ligne sur la VM.
(Le notebook Kaggle propose en option la même chose avec Qiskit.)
"""
from __future__ import annotations

import itertools
import math
import time

import numpy as np
from scipy.optimize import minimize

SLICE_ORDER = ["eMBB", "URLLC", "mMTC"]


class SliceAllocationQUBO:
    def __init__(self, demand_blocks: dict, weights: dict, capacity_blocks: int = 6,
                 bits_per_slice: int = 2, penalty: float | None = None, block_mbps: float = 50.0):
        self.slices = SLICE_ORDER
        self.d = {s: float(demand_blocks.get(s, 0)) for s in self.slices}
        self.w = {s: float(weights.get(s, 1)) for s in self.slices}
        self.B = int(capacity_blocks)
        self.bits = bits_per_slice
        self.kmax = 2 ** bits_per_slice - 1
        self.slack_bits = max(1, math.ceil(math.log2(self.B + 1)))
        self.n = len(self.slices) * self.bits + self.slack_bits
        self.block_mbps = block_mbps
        max_u = sum(self.w[s] * self.d[s] ** 2 for s in self.slices)
        self.P = penalty if penalty is not None else 2.0 * max_u + 1.0
        self._all = None

    # x -> (k_s, z)
    def decode(self, x):
        x = np.asarray(x)
        k = {}
        for i, s in enumerate(self.slices):
            bits = x[i * self.bits:(i + 1) * self.bits]
            k[s] = int(sum(int(b) << j for j, b in enumerate(bits)))
        z_bits = x[len(self.slices) * self.bits:]
        z = int(sum(int(b) << j for j, b in enumerate(z_bits)))
        return k, z

    def utility(self, k):
        return sum(self.w[s] * (2 * self.d[s] * k[s] - k[s] ** 2) for s in self.slices)

    def energy(self, x):
        k, z = self.decode(x)
        return -self.utility(k) + self.P * (sum(k.values()) + z - self.B) ** 2

    def feasible(self, k):
        return sum(k.values()) <= self.B

    def all_energies(self):
        if self._all is None:
            # ordre : l'indice i de l'état correspond au bit j = qubit j (little endian)
            idx = np.arange(2 ** self.n)
            states = ((idx[:, None] >> np.arange(self.n)[None, :]) & 1)
            self._all = (states, np.array([self.energy(s) for s in states]))
        return self._all

    def qubo_matrix(self):
        """Matrice Q (triangulaire sup.) telle que E(x) = xᵀQx + const (pour export / rapport)."""
        n = self.n
        states, E = self.all_energies()
        const = E[0]
        Q = np.zeros((n, n))
        for i in range(n):
            e = np.zeros(n, int)
            e[i] = 1
            Q[i, i] = self.energy(e) - const
        for i in range(n):
            for j in range(i + 1, n):
                e = np.zeros(n, int)
                e[i] = e[j] = 1
                Q[i, j] = self.energy(e) - const - Q[i, i] - Q[j, j]
        return Q, float(const)

    def report(self, k, solver, elapsed, extra=None):
        thr, lat = {}, {}
        for s in self.slices:
            served = min(k[s], self.d[s])
            thr[s] = round(served * self.block_mbps, 2)
            ratio = k[s] / max(self.d[s], 1e-6)
            base = {"eMBB": 12, "URLLC": 3, "mMTC": 35}[s]
            lat[s] = round(base * (1 + 3 * max(0.0, 1 - ratio)), 2) if self.d[s] > 0 else base
        used = sum(k.values())
        out = {"solver": solver, "allocation_blocks": k,
               "allocation_mbps": {s: k[s] * self.block_mbps for s in self.slices},
               "utility": round(self.utility(k), 4), "feasible": self.feasible(k),
               "blocks_used": used, "capacity_blocks": self.B,
               "resource_utilization_pct": round(100 * used / self.B, 1),
               "throughput_served_mbps": thr, "estimated_latency_ms": lat,
               "time_ms": round(elapsed * 1000, 3)}
        if extra:
            out.update(extra)
        return out


# ------------------------------------------------------------------ classiques
def solve_exhaustive(p: SliceAllocationQUBO):
    t = time.perf_counter()
    best, bk = -np.inf, None
    n_eval = 0
    for ks in itertools.product(range(p.kmax + 1), repeat=len(p.slices)):
        k = dict(zip(p.slices, ks))
        n_eval += 1
        if p.feasible(k):
            u = p.utility(k)
            if u > best:
                best, bk = u, k
    return p.report(bk, "classical_exhaustive", time.perf_counter() - t, {"evaluations": n_eval})


def solve_greedy(p: SliceAllocationQUBO):
    t = time.perf_counter()
    k = {s: 0 for s in p.slices}
    for _ in range(p.B):
        gains = {s: p.w[s] * (2 * p.d[s] * (k[s] + 1) - (k[s] + 1) ** 2) - p.w[s] * (2 * p.d[s] * k[s] - k[s] ** 2)
                 for s in p.slices if k[s] < p.kmax}
        if not gains:
            break
        s = max(gains, key=gains.get)
        if gains[s] <= 0:
            break
        k[s] += 1
    return p.report(k, "classical_greedy", time.perf_counter() - t)


def solve_simulated_annealing(p: SliceAllocationQUBO, iters=4000, seed=0):
    t = time.perf_counter()
    rng = np.random.default_rng(seed)
    x = rng.integers(0, 2, p.n)
    e = p.energy(x)
    best_x, best_e = x.copy(), e
    T0 = max(abs(e), 1.0)
    for i in range(iters):
        T = T0 * (1 - i / iters) + 1e-3
        j = rng.integers(p.n)
        x[j] ^= 1
        e2 = p.energy(x)
        if e2 <= e or rng.random() < math.exp(-(e2 - e) / T):
            e = e2
            if e < best_e:
                best_x, best_e = x.copy(), e
        else:
            x[j] ^= 1
    k, _ = p.decode(best_x)
    return p.report(k, "simulated_annealing_qubo", time.perf_counter() - t, {"qubo_energy": float(best_e)})


# ------------------------------------------------------------------ QAOA
def _apply_mixer(psi, beta, n):
    c, s = math.cos(beta), -1j * math.sin(beta)
    psi = psi.reshape([2] * n)
    for q in range(n):
        ax = n - 1 - q
        a = np.take(psi, 0, axis=ax)
        b = np.take(psi, 1, axis=ax)
        psi = np.stack([c * a + s * b, s * a + c * b], axis=ax)
    return psi.reshape(-1)


def qaoa_state(params, Cn, n, p_layers):
    psi = np.full(2 ** n, 1 / math.sqrt(2 ** n), dtype=complex)
    for l in range(p_layers):
        g, b = params[l], params[p_layers + l]
        psi = psi * np.exp(-1j * g * Cn)
        psi = _apply_mixer(psi, b, n)
    return psi


def solve_qaoa(p: SliceAllocationQUBO, p_layers=2, restarts=4, shots=2048, seed=1, maxiter=200):
    t = time.perf_counter()
    if p.n > 16:
        raise ValueError("Trop de qubits pour la simulation par vecteur d'état (max 16).")
    states, E = p.all_energies()
    # normalisation du coût pour un paysage γ raisonnable
    Cn = (E - E.min()) / max(E.max() - E.min(), 1e-9)
    rng = np.random.default_rng(seed)
    history, best = [], None

    def f(params):
        psi = qaoa_state(params, Cn, p.n, p_layers)
        val = float(np.real(np.sum(np.abs(psi) ** 2 * Cn)))
        history.append(val)
        return val

    for r in range(restarts):
        x0 = np.concatenate([rng.uniform(0, 2 * math.pi, p_layers), rng.uniform(0, math.pi, p_layers)])
        res = minimize(f, x0, method="COBYLA", options={"maxiter": maxiter})
        if best is None or res.fun < best.fun:
            best = res
    psi = qaoa_state(best.x, Cn, p.n, p_layers)
    probs = np.abs(psi) ** 2
    probs /= probs.sum()
    samples = rng.choice(len(probs), size=shots, p=probs)
    # meilleure solution FAISABLE parmi les échantillons mesurés
    uniq, counts = np.unique(samples, return_counts=True)
    cand = sorted(zip(uniq, counts), key=lambda x: E[x[0]])
    chosen = None
    for idx, cnt in cand:
        k, _ = p.decode(states[idx])
        if p.feasible(k):
            chosen = (idx, cnt)
            break
    if chosen is None:
        chosen = cand[0]
    k, _ = p.decode(states[chosen[0]])
    opt_idx = int(np.argmin(E))
    rep = p.report(k, f"qaoa_simulated_p{p_layers}", time.perf_counter() - t, {
        "n_qubits": p.n, "layers": p_layers, "shots": shots, "restarts": restarts,
        "optimal_state_probability": round(float(probs[opt_idx]), 4),
        "chosen_state_frequency": round(chosen[1] / shots, 4),
        "expected_normalized_cost": round(float(best.fun), 4),
        "approximation_ratio": round(float(1 - best.fun), 4),
        "convergence": [round(v, 5) for v in history[:: max(1, len(history) // 120)]],
        "optimizer_evaluations": len(history),
    })
    return rep


def compare_solvers(demand_mbps: dict, capacity_mbps: float = 300.0, weights=None, block_mbps=50.0,
                    bits_per_slice=2, p_layers=2, seed=1):
    weights = weights or {"eMBB": 2.0, "URLLC": 3.0, "mMTC": 1.0}
    B = int(capacity_mbps // block_mbps)
    d_blocks = {s: min(round(demand_mbps.get(s, 0) / block_mbps, 2), 2 ** bits_per_slice - 1) for s in SLICE_ORDER}
    prob = SliceAllocationQUBO(d_blocks, weights, B, bits_per_slice, block_mbps=block_mbps)
    res = [solve_exhaustive(prob), solve_greedy(prob), solve_simulated_annealing(prob, seed=seed),
           solve_qaoa(prob, p_layers=p_layers, seed=seed)]
    opt = res[0]["utility"]
    for r in res:
        r["gap_to_optimum_pct"] = round(100 * (opt - r["utility"]) / max(abs(opt), 1e-9), 2)
    Q, c = prob.qubo_matrix()
    return {"problem": {"demand_mbps": demand_mbps, "demand_blocks": d_blocks, "capacity_blocks": B,
                        "block_mbps": block_mbps, "weights": weights, "n_qubits": prob.n,
                        "penalty": prob.P, "qubo_matrix": Q.round(3).tolist(), "qubo_constant": c},
            "results": res,
            "note": "QAOA simulé classiquement (vecteur d'état). Sur un problème aussi petit, le solveur "
                    "classique exact est plus rapide : la comparaison est volontairement honnête."}
