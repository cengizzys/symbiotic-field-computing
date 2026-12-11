"""
SFC adim 1: Echo State Network (yazilim rezervuari) deneyi.
Fikir: karmasik bir sistem (rezervuar) girdiye kendi yanitini verir,
ustteki basit bir okuyucu (readout) bu yanittan anlam cikarir.
Rezervuarin ici egitilmez; sadece okuyucu ogrenir.
"""
import numpy as np

rng = np.random.default_rng(42)

# ---------- Veri: Mackey-Glass (kaotik zaman serisi) ----------
def mackey_glass(n, tau=17, dt=1.0):
    x = np.zeros(n + tau + 1)
    x[:tau + 1] = 1.2
    for t in range(tau, n + tau):
        xt, xd = x[t], x[t - tau]
        x[t + 1] = xt + dt * (0.2 * xd / (1 + xd ** 10) - 0.1 * xt)
    return x[tau + 1:]

# ---------- Rezervuar ----------
class Reservoir:
    def __init__(self, n=300, spectral_radius=0.9, input_scale=0.5,
                 leak=1.0, noise=0.0, dead_fraction=0.0, seed=0):
        r = np.random.default_rng(seed)
        W = r.uniform(-1, 1, (n, n)) * (r.random((n, n)) < 0.1)   # seyrek baglanti
        W *= spectral_radius / max(abs(np.linalg.eigvals(W)))
        self.W = W
        self.Win = r.uniform(-1, 1, n) * input_scale
        self.n, self.leak, self.noise = n, leak, noise
        self.alive = np.ones(n)
        if dead_fraction > 0:                                       # bozuk dugumler
            self.alive[r.choice(n, int(n * dead_fraction), replace=False)] = 0
        self.r = r

    def run(self, u):
        x = np.zeros(self.n); S = np.zeros((len(u), self.n))
        for t, ut in enumerate(u):
            pre = self.W @ x + self.Win * ut
            if self.noise > 0:
                pre = pre + self.noise * self.r.standard_normal(self.n)
            x = (1 - self.leak) * x + self.leak * np.tanh(pre)
            x = x * self.alive
            S[t] = x
        return S

def ridge_fit(S, y, lam=1e-6):
    A = np.hstack([S, np.ones((len(S), 1))])
    return np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ y)

def predict(S, w):
    return np.hstack([S, np.ones((len(S), 1))]) @ w

def nrmse(y, yh):
    return np.sqrt(np.mean((y - yh) ** 2)) / np.std(y)

# ---------- Deney 1: Mackey-Glass tahmini ----------
def mg_experiment(horizon=10, **kw):
    data = mackey_glass(6000)
    data = (data - data.mean()) / data.std()
    u, y = data[:-horizon], data[horizon:]
    res = Reservoir(**kw)
    S = res.run(u)
    wash, ntr = 200, 3500
    w = ridge_fit(S[wash:ntr], y[wash:ntr])
    return nrmse(y[ntr:], predict(S[ntr:], w))

# ---------- Deney 2: Hafiza kapasitesi ----------
def memory_capacity(max_delay=40, **kw):
    u = rng.uniform(-1, 1, 5000)
    res = Reservoir(**kw)
    S = res.run(u)
    wash, ntr = 200, 3500
    total, per = 0.0, []
    for k in range(1, max_delay + 1):
        y = np.roll(u, k)
        w = ridge_fit(S[wash:ntr], y[wash:ntr])
        yh = predict(S[ntr:], w)
        r2 = np.corrcoef(y[ntr:], yh)[0, 1] ** 2
        per.append(r2); total += r2
    return total, per

if __name__ == "__main__":
    print("=" * 60)
    print("1) TEMEL: 10 adim ilerisi tahmin (Mackey-Glass), NRMSE (dusuk = iyi)")
    print("=" * 60)
    base = np.mean([mg_experiment(seed=s) for s in range(5)])
    print(f"Temiz rezervuar (300 dugum): {base:.4f}")

    print("\n2) GURULTU: rezervuarin her adiminda rastgele bozulma")
    print("   (gercek malzeme = gurultulu)")
    for nz in [0.0, 0.001, 0.01, 0.05, 0.1, 0.3]:
        e = np.mean([mg_experiment(noise=nz, seed=s) for s in range(5)])
        print(f"   gurultu {nz:<6} -> NRMSE {e:.4f}")

    print("\n3) BOZUK DUGUMLER: dugumlerin bir kismi hic calismiyor")
    for df in [0.0, 0.2, 0.5, 0.8, 0.95]:
        e = np.mean([mg_experiment(dead_fraction=df, seed=s) for s in range(5)])
        print(f"   bozuk oran {df:<5} -> NRMSE {e:.4f}")

    print("\n4) BOYUT: kac dugum gerekli?")
    for n in [10, 30, 100, 300, 600]:
        e = np.mean([mg_experiment(n=n, seed=s) for s in range(5)])
        print(f"   {n:>4} dugum -> NRMSE {e:.4f}")

    print("\n5) HAFIZA KAPASITESI (rezervuar gecmis girdiyi ne kadar hatirliyor)")
    for sr in [0.5, 0.9, 0.99]:
        mc, per = memory_capacity(spectral_radius=sr, seed=1)
        print(f"   spectral_radius {sr}: toplam MC = {mc:.1f} (en fazla 300), "
              f"1.gecikme R2={per[0]:.2f}, 20.gecikme R2={per[19]:.2f}")
