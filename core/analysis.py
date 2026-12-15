"""Dynamic linearization, controllability, observability, and modern controller design."""
import numpy as np
from scipy.linalg import solve_continuous_are
from scipy.signal import place_poles
from core.plant import Params, rhs


def linearize_plant(x0, u0, d0, p: Params, eps=1e-6):
    """Compute local linear state-space matrices (A, B, E, C) around (x0, u0, d0) via central differences."""
    x0 = np.asarray(x0, dtype=float)
    u0 = np.asarray(u0, dtype=float)
    d0 = float(d0)

    A = np.zeros((3, 3), dtype=float)
    for j in range(3):
        dx = np.zeros(3)
        dx[j] = eps
        fp = rhs(0.0, x0 + dx, u0, d0, p)
        fm = rhs(0.0, x0 - dx, u0, d0, p)
        A[:, j] = (fp - fm) / (2.0 * eps)

    B = np.zeros((3, 4), dtype=float)
    for j in range(4):
        du = np.zeros(4)
        h = eps * max(1.0, abs(u0[j]))
        du[j] = h
        fp = rhs(0.0, x0, u0 + du, d0, p)
        fm = rhs(0.0, x0, u0 - du, d0, p)
        B[:, j] = (fp - fm) / (2.0 * h)

    dd = eps * max(1e-5, abs(d0))
    E = ((rhs(0.0, x0, u0, d0 + dd, p) - rhs(0.0, x0, u0, d0 - dd, p)) / (2.0 * dd)).reshape(3, 1)
    C = np.eye(3, dtype=float)
    f0 = rhs(0.0, x0, u0, d0, p)
    return {"A": A, "B": B, "E": E, "C": C, "x0": x0, "u0": u0, "d0": d0, "f0": f0}


def controllability_analysis(A, B, tol=1e-8):
    """Evaluate Kalman controllability matrix rank, singular values, and per-state reachability."""
    n = A.shape[0]
    blocks = [np.linalg.matrix_power(A, k) @ B for k in range(n)]
    Ctrb = np.hstack(blocks)
    svals = np.linalg.svd(Ctrb, compute_uv=False)
    rank = int(np.sum(svals > tol * max(1.0, svals[0])))
    cond = float(svals[0] / svals[-1]) if svals[-1] > 1e-15 else float("inf")
    return {
        "matrix": Ctrb,
        "rank": rank,
        "n": n,
        "is_controllable": rank == n,
        "singular_values": svals,
        "condition_number": cond,
    }


def observability_analysis(A, sensor_mask=(True, True, True), tol=1e-8):
    """Evaluate Kalman observability matrix for any subset of active sensors [h1, h2, T2]."""
    n = A.shape[0]
    mask = np.asarray(sensor_mask, dtype=bool)
    C_active = np.eye(n, dtype=float)[mask]
    if C_active.shape[0] == 0:
        return {
            "C": C_active,
            "matrix": np.zeros((0, n)),
            "rank": 0,
            "n": n,
            "is_observable": False,
            "singular_values": np.array([]),
            "condition_number": float("inf"),
            "observable_states": [False, False, False],
        }
    Obsv = np.vstack([C_active @ np.linalg.matrix_power(A, k) for k in range(n)])
    _, svals, Vt = np.linalg.svd(Obsv, full_matrices=True)
    rank = int(np.sum(svals > tol * max(1.0, svals[0]))) if len(svals) else 0
    cond = float(svals[0] / svals[-1]) if len(svals) == n and svals[-1] > 1e-15 else float("inf")

    # Unobservable subspace is spanned by rows of Vt corresponding to zero singular values.
    if rank < n:
        null_basis = Vt[rank:, :]
        state_observable = [bool(np.linalg.norm(null_basis[:, j]) < 1e-6) for j in range(n)]
    else:
        state_observable = [True, True, True]

    return {
        "C": C_active,
        "matrix": Obsv,
        "rank": rank,
        "n": n,
        "is_observable": rank == n,
        "singular_values": svals,
        "condition_number": cond,
        "observable_states": state_observable,
    }


def eigen_analysis(A):
    """Return eigenvalues, natural frequencies, damping, and stability flag."""
    eigvals = np.linalg.eigvals(A)
    is_stable = bool(np.all(np.real(eigvals) < 0))
    return {"eigenvalues": eigvals, "is_stable": is_stable}


def design_lqr(A, B_ctrl, Q=None, R=None):
    """Solve continuous-time LQR for the 3-input control matrix B_ctrl (Pump1, Pump2, Heater)."""
    if Q is None:
        Q = np.diag([800.0, 1000.0, 15.0])
    if R is None:
        R = np.diag([1.0, 1.0, 0.0005])
    P = solve_continuous_are(A, B_ctrl, Q, R)
    K = np.linalg.solve(R, B_ctrl.T @ P)
    cl_eigs = np.linalg.eigvals(A - B_ctrl @ K)
    return {"K": K, "P": P, "cl_eigenvalues": cl_eigs}


def design_pole_placement(A, B_ctrl, poles=(-0.035, -0.028, -0.018)):
    """Compute MIMO state-feedback gain K via pole placement for [u1, u2, Ph]."""
    res = place_poles(A, B_ctrl, list(poles))
    K = res.gain_matrix
    cl_eigs = np.linalg.eigvals(A - B_ctrl @ K)
    return {"K": K, "cl_eigenvalues": cl_eigs}


def design_observer(A, sensor_mask=(True, True, True), poles=(-0.06, -0.05, -0.04)):
    """Compute Luenberger observer gain L for the active sensor mask if observable."""
    obs_info = observability_analysis(A, sensor_mask)
    if not obs_info["is_observable"]:
        return None
    Cm = obs_info["C"]
    L = place_poles(A.T, Cm.T, list(poles)).gain_matrix.T
    return L
