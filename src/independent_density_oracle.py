"""Standalone 4x4 density-matrix oracle using quantum channels, not Bell calculus.

Independent algebraic physics validation. This is NOT an independently installed
SeQUeNCe/NetSquid network simulator, nor a surrogate for one.
"""
from __future__ import annotations
import numpy as np

phi_p=np.array([1,0,0,1],dtype=complex)/np.sqrt(2)
phi_m=np.array([1,0,0,-1],dtype=complex)/np.sqrt(2)
psi_p=np.array([0,1,1,0],dtype=complex)/np.sqrt(2)
psi_m=np.array([0,1,-1,0],dtype=complex)/np.sqrt(2)
BELLS=[phi_p,phi_m,psi_p,psi_m]


def bell_density(probs):
    p=np.asarray(probs,dtype=float)
    return sum(x*np.outer(b,b.conj()) for x,b in zip(p,BELLS))


def phase_channel_on_second(rho, age_us, t2_ms):
    """One-qubit phase-damping Kraus map for one member of Bell pair."""
    lam=np.exp(-age_us/(t2_ms*1000)) if np.isfinite(t2_ms) else 1.
    K0=np.sqrt((1+lam)/2)*np.eye(2,dtype=complex)
    K1=np.sqrt((1-lam)/2)*np.diag([1,-1]).astype(complex)
    out=np.zeros((4,4),complex)
    for K in (K0,K1):
        A=np.kron(np.eye(2),K)
        out += A@rho@A.conj().T
    return out


def density_fidelity_rec(rho):
    f=float(np.real(phi_p.conj()@rho@phi_p))
    ev=np.linalg.eigvalsh((rho+rho.conj().T)*.5)
    diag=np.real(np.diag(rho))
    def H(a):
        a=np.maximum(np.asarray(a,float),0)
        return -np.sum(np.where(a>0,a*np.log2(np.maximum(a,1e-300)),0))
    return f, float(H(diag)-H(ev))


def swap_2_density(rho_ab,rho_bc):
    """Bell projection on intermediate B qubits with classical correction.
    For Bell-diagonal links, the normalized Phi+ outcome equals the corrected
    output. This checks the independent Bell-error XOR implementation.
    """
    total=np.kron(rho_ab,rho_bc).reshape((2,)*8)
    proj=phi_p.reshape(2,2)
    output=np.einsum('abcdABCD,bc,BC->adAD',total,proj,proj).reshape(4,4)
    probability=float(np.real(np.trace(output)))
    return output/probability


def validate_samples():
    from legacy_physics_reference import phase_dephase_werner, bell_fidelity_coherence, swap_bell_diagonal
    rng=np.random.default_rng(39821)
    err1=err2=0.
    for _ in range(80):
        p=rng.dirichlet(np.ones(4)*2.5)
        a=float(rng.uniform(0,800));t2=float(rng.uniform(0.05,1))
        old=bell_density(p)
        dm=phase_channel_on_second(old,a,t2)
        lam=np.exp(-a/(t2*1000));q=(1-lam)/2
        pred=np.array([p[0]*(1-q)+p[1]*q,p[1]*(1-q)+p[0]*q,p[2]*(1-q)+p[3]*q,p[3]*(1-q)+p[2]*q])
        err1=max(err1,np.max(abs(dm-bell_density(pred))))
        x=rng.dirichlet(np.ones(4)*2.0);y=rng.dirichlet(np.ones(4)*2.0)
        orig=swap_2_density(bell_density(x),bell_density(y))
        from_bell=swap_bell_diagonal(np.stack([x,y]))
        err2=max(err2,np.max(abs(orig-bell_density(from_bell))))
    return {'num_random_tests':80,'max_phase_channel_density_error':float(err1),
            'max_two_link_swapping_density_error':float(err2)}

if __name__=='__main__':print(validate_samples())
