"""Dynamic linearization, controllability, observability, and modern controller design for PHES."""
import numpy as np
from scipy.linalg import solve_continuous_are
from scipy.signal import place_poles
from core.plant import Params, rhs


def linearize_plant(x0, u0, d0, p: Params, eps=1e-5):
    """Compute local linear state-space matrices (A, B, E, C) around (x0, u0, d0) via central differences.

    Also extracts the 2-state controllable subsystem (A_sub, B_sub) for [h_u, omega]^T
    since total closed-loop water volume A_u*h_u + A_l*h_l is conserved.
    """
    x0 = np.asarray(x0, dtype=float)
    u0 = np.asarray(u0, dtype=float)
    d0 = np.asarray(d0, dtype=float)

    A = np.zeros((3, 3), dtype=float)
    for j in range(3):
        dx = np.zeros(3)
        dx[j] = eps
        fp = rhs(0.0, x0 + dx, u0, d0, p)
        fm = rhs(0.0, x0 - dx, u0, d0, p)
        A[:, j] = (fp - fm) / (2.0 * eps)

    B = np.zeros((3, 2), dtype=float)
    for j in range(2):
        du = np.zeros(2)
        h = eps * max(1.0, abs(u0[j]))
        du[j] = h
        # One-sided difference if at 0 boundary (e.g. u_p0 = 0 or a_t0 = 0)
        if u0[j] - h < 0.0:
            fp = rhs(0.0, x0, u0 + du, d0, p)
            f0_cur = rhs(0.0, x0, u0, d0, p)
            B[:, j] = (fp - f0_cur) / h
        else:
            fp = rhs(0.0, x0, u0 + du, d0, p)
            fm = rhs(0.0, x0, u0 - du, d0, p)
            B[:, j] = (fp - fm) / (2.0 * h)

    E = np.zeros((3, 2), dtype=float)
    for j in range(2):
        dd = np.zeros(2)
        h = eps * max(1.0, abs(d0[j]))
        dd[j] = h
        fp = rhs(0.0, x0, u0, d0 + dd, p)
        fm = rhs(0.0, x0, u0, d0 - dd, p)
        E[:, j] = (fp - fm) / (2.0 * h)

    C = np.eye(3, dtype=float)
    f0 = rhs(0.0, x0, u0, d0, p)

    # Reduced 2-state subsystem [h_u, omega] eliminating the conserved h_l mode:
    # delta_h_l = -(A_u / A_l) * delta_h_u
    A_sub = np.array([
        [A[0, 0] - (p.Au / p.Al) * A[0, 1], A[0, 2]],
        [A[2, 0] - (p.Au / p.Al) * A[2, 1], A[2, 2]],
    ], dtype=float)
    B_sub = np.array([
        [B[0, 0], B[0, 1]],
        [B[2, 0], B[2, 1]],
    ], dtype=float)

    return {
        "A": A,
        "B": B,
        "E": E,
        "C": C,
        "A_sub": A_sub,
        "B_sub": B_sub,
        "x0": x0,
        "u0": u0,
        "d0": d0,
        "f0": f0,
    }


def controllability_analysis(A, B, tol=1e-8):
    """Evaluate Kalman controllability matrix rank, singular values, and condition number."""
    n = A.shape[0]
    blocks = [np.linalg.matrix_power(A, k) @ B for k in range(n)]
    Ctrb = np.hstack(blocks)
    svals = np.linalg.svd(Ctrb, compute_uv=False)
    rank = int(np.sum(svals > tol * max(1.0, svals[0]))) if len(svals) else 0
    cond = float(svals[0] / svals[-1]) if len(svals) >= n and svals[-1] > 1e-15 else float("inf")
    return {
        "matrix": Ctrb,
        "rank": rank,
        "n": n,
        "is_controllable": rank == n,
        "singular_values": svals,
        "condition_number": cond,
    }


def observability_analysis(A, sensor_mask=(True, True, True), tol=1e-8):
    """Evaluate Kalman observability matrix for any subset of active sensors [h_u, h_l, omega]."""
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
            "observable_states": [False] * n,
        }
    Obsv = np.vstack([C_active @ np.linalg.matrix_power(A, k) for k in range(n)])
    _, svals, Vt = np.linalg.svd(Obsv, full_matrices=True)
    rank = int(np.sum(svals > tol * max(1.0, svals[0]))) if len(svals) else 0
    cond = float(svals[0] / svals[-1]) if len(svals) >= n and svals[-1] > 1e-15 else float("inf")

    if rank < n:
        null_basis = Vt[rank:, :]
        state_observable = [bool(np.linalg.norm(null_basis[:, j]) < 1e-6) for j in range(n)]
    else:
        state_observable = [True] * n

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
    """Return eigenvalues and local stability flag."""
    eigvals = np.linalg.eigvals(A)
    is_stable = bool(np.all(np.real(eigvals) < 1e-9))
    return {"eigenvalues": eigvals, "is_stable": is_stable}


def design_lqr(A_sub, B_sub, Q=None, R=None):
    """Solve continuous-time LQR for the 2-state controllable subsystem [h_u, omega]."""
    if Q is None:
        Q = np.diag([250.0, 0.05])
    if R is None:
        R = np.diag([1.0, 1.0])
    P = solve_continuous_are(A_sub, B_sub, Q, R)
    K = np.linalg.solve(R, B_sub.T @ P)
    cl_eigs = np.linalg.eigvals(A_sub - B_sub @ K)
    return {"K": K, "P": P, "cl_eigenvalues": cl_eigs}


def design_lqi(A_sub, B_sub, Q=None, Q_i=8.0, R=None):
    """Solve continuous-time LQI with integral action on upper-reservoir level h_u."""
    if Q is None:
        Q = np.diag([250.0, 0.05])
    if R is None:
        R = np.diag([1.0, 1.0])
    n = A_sub.shape[0]
    m = B_sub.shape[1]
    C_int = np.array([[1.0, 0.0]], dtype=float)
    A_aug = np.block([
        [A_sub, np.zeros((n, 1))],
        [-C_int, np.zeros((1, 1))],
    ])
    B_aug = np.vstack([B_sub, np.zeros((1, m))])
    Q_aug = np.block([
        [Q, np.zeros((n, 1))],
        [np.zeros((1, n)), np.array([[Q_i]])],
    ])
    P = solve_continuous_are(A_aug, B_aug, Q_aug, R)
    K_aug = np.linalg.solve(R, B_aug.T @ P)
    Kx = K_aug[:, :n]
    Ki = K_aug[:, n:]
    cl_eigs = np.linalg.eigvals(A_aug - B_aug @ K_aug)
    return {"Kx": Kx, "Ki": float(-Ki[0, 0]), "K_aug": K_aug, "cl_eigenvalues": cl_eigs}


def design_pole_placement(A_sub, B_sub, poles=(-0.08, -0.55)):
    """Compute MIMO state-feedback gain K via pole placement for [h_u, omega]."""
    res = place_poles(A_sub, B_sub, list(poles))
    K = res.gain_matrix
    cl_eigs = np.linalg.eigvals(A_sub - B_sub @ K)
    return {"K": K, "cl_eigenvalues": cl_eigs}


def design_observer(A, sensor_mask=(True, True, True), poles=(-0.12, -0.15, -0.60)):
    """Compute Luenberger observer gain L for the active sensor mask if observable."""
    obs_info = observability_analysis(A, sensor_mask)
    if not obs_info["is_observable"]:
        return None
    Cm = obs_info["C"]
    L = place_poles(A.T, Cm.T, list(poles)).gain_matrix.T
    return L
