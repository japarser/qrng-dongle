#!/usr/bin/env python3
"""Entropy model for a CMOS pixel illuminated by an LED (shot-noise QRNG).

Model of one raw pixel sample
    DN = clip( round( g * (N + E) + offset ), 0, 2^b - 1 )
    N ~ Poisson(mu)          photo-electrons (the quantum part)
    E ~ Normal(0, read_e)    read / technical noise, input referred, electrons
    g                        system gain in DN per electron (conversion gain x
                             analog gain x ADC scale)

Three figures are computed for every operating point:
  H_sh_q    Shannon entropy of the Poisson variable (what Sanguinetti et al.
            2014 credit), bits
  Hmin_tot  min-entropy of the full output distribution (quantum + classical),
            bits. NOT what we credit: it counts read noise as if it were secret.
  Hmin_q    conservative *quantum* min-entropy: the adversary is given the
            classical noise value E and the offset exactly and may even choose
            the sub-LSB phase; we take the worst case over that phase.
            = -log2 max_phase max_k P( round(g*N + phase) = k ).
            This is the number the extractor ratio is derived from.

Run:  .venv/bin/python analysis/entropy_model.py
Sensor numbers used for the OV2640 come from its datasheet (well capacity
12 ke-, S/N 40 dB, dynamic range 50 dB, 10-bit ADC); the mapping "full well ==
ADC full scale at 1x gain" and the read noise vs gain law are ASSUMPTIONS that
the first prototype must replace with a measured photon-transfer curve.
"""
import math
import numpy as np
from scipy.stats import poisson, norm


def hmin_quantum(mu, g, nbits, offset=0.0, phases=16):
    """Worst-case (over sub-LSB phase) min-entropy of round(g*N+phase)."""
    full = 2 ** nbits - 1
    lo = max(0, int(mu - 12 * math.sqrt(mu) - 5))
    hi = int(mu + 12 * math.sqrt(mu) + 5)
    n = np.arange(lo, hi + 1)
    p = poisson.pmf(n, mu)
    worst = 0.0
    for ph in np.linspace(0, 1, phases, endpoint=False):
        dn = np.clip(np.rint(g * n + offset + ph), 0, full).astype(int)
        acc = np.bincount(dn - dn.min(), weights=p)
        worst = max(worst, acc.max())
    return -math.log2(worst)


def hmin_total(mu, g, read_e, nbits, offset=0.0):
    """Min-entropy of the full quantised Poisson (+) Gaussian distribution."""
    full = 2 ** nbits - 1
    lo = max(0, int(mu - 12 * math.sqrt(mu) - 5))
    hi = int(mu + 12 * math.sqrt(mu) + 5)
    n = np.arange(lo, hi + 1)
    p = poisson.pmf(n, mu)
    ks = np.arange(0, full + 1)
    # P(DN=k) = sum_n p(n) * P(k-0.5 < g(n+E)+offset < k+0.5)
    sig = max(g * read_e, 1e-9)
    centre = g * n[None, :] + offset
    up = norm.cdf((ks[:, None] + 0.5 - centre) / sig)
    dn_ = norm.cdf((ks[:, None] - 0.5 - centre) / sig)
    up[-1, :] = 1.0          # clipping
    dn_[0, :] = 0.0
    pk = ((up - dn_) * p[None, :]).sum(axis=1)
    return -math.log2(pk.max()), float(pk[-1] + pk[0])


def h_shannon_poisson(mu):
    return 0.5 * math.log2(2 * math.pi * math.e * mu)


def read_noise(gain, r_pix=8.0, r_adc=36.0):
    """ASSUMED input-referred read noise (e-) vs analog gain.
    r_adc at 1x reproduces the datasheet 50 dB dynamic range (12000/316)."""
    return math.hypot(r_pix, r_adc / gain)


def best_mu(g, nbits, read_e, fullwell, offset, headroom_sigma=6.0):
    """Largest mean that keeps mean + headroom*sigma below ADC full scale and
    below full well (linear regime)."""
    full = 2 ** nbits - 1
    # solve g*(mu + h*sqrt(mu + r^2)) + offset = full
    lo, hi = 1.0, fullwell
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        top = g * (mid + headroom_sigma * math.sqrt(mid + read_e ** 2)) + offset
        if top > full:
            hi = mid
        else:
            lo = mid
    return min(lo, 0.8 * fullwell)


def table(name, fullwell, adc_bits, out_bits, gains, offset_dn=16):
    k0 = (2 ** adc_bits - 1) / fullwell          # DN/e- at 1x (ASSUMED)
    shift = adc_bits - out_bits                    # MSB-aligned truncation
    print(f"\n{name}: full well {fullwell} e-, {adc_bits}-bit ADC, "
          f"{out_bits}-bit samples used, K0={k0:.4f} DN/e- at 1x (assumed)")
    print(" gain   g[DN/e]  mean_e  mean_DN  sig_q[DN] read_e  q-frac  "
          "H_sh_q  Hmin_tot  Hmin_q  bits/raw-bit")
    best = None
    for G in gains:
        g = k0 * G / (2 ** shift)
        r = read_noise(G)
        mu = best_mu(g, out_bits, r, fullwell, offset_dn / 2 ** shift)
        hq = hmin_quantum(mu, g, out_bits, offset_dn / 2 ** shift)
        ht, pclip = hmin_total(mu, g, r, out_bits, offset_dn / 2 ** shift)
        qfrac = mu / (mu + r * r)
        print(f" {G:4.0f}x  {g:7.3f} {mu:7.0f} {g*mu:8.1f} {g*math.sqrt(mu):9.2f}"
              f" {r:6.1f}  {qfrac:5.3f}  {h_shannon_poisson(mu):6.2f}"
              f"  {ht:7.2f}  {hq:6.2f}   {hq/out_bits:5.2f}"
              + ("  CLIP!" if pclip > 1e-6 else ""))
        if best is None or hq > best[1]:
            best = (G, hq, mu, g)
    print(f" -> best quantum min-entropy {best[1]:.2f} bit/sample at gain "
          f"{best[0]:.0f}x, mean {best[2]:.0f} e- ({best[3]*best[2]:.0f} DN)")
    return best


if __name__ == "__main__":
    gains = [1, 2, 4, 8, 12, 16, 24, 32]
    b10 = table("OV2640 RAW10", 12000, 10, 10, gains)
    b8 = table("OV2640 RAW10, top 8 bits only (8-bit DVP)", 12000, 10, 8, gains)

    # sweep of the mean at the best 10-bit gain: where does LED brightness
    # maximise the credited entropy?
    G = b10[0]
    g = 1023 / 12000 * G
    r = read_noise(G)
    print(f"\nLED sweep at gain {G}x (g={g:.2f} DN/e-), RAW10:")
    print(" mean_DN  mean_e  Hmin_q  Hmin_tot  P(clip)")
    for dn in (50, 100, 200, 300, 400, 500, 600, 700, 800, 850, 900, 950, 1000):
        mu = dn / g
        hq = hmin_quantum(mu, g, 10, 16)
        ht, pc = hmin_total(mu, g, r, 10, 16)
        print(f" {dn:6d} {mu:7.0f}  {hq:6.2f}  {ht:7.2f}   {pc:.1e}")

    # extractor bookkeeping (leftover hash lemma, Toeplitz / 2-universal):
    # eps <= 2^-((k - m)/2), k = credited min-entropy of the block, m = output
    print("\nExtractor block sizing (credited h bits/sample, n samples in, m bits out):")
    for h_credit, n, m in ((3.0, 64, 64), (3.0, 43, 64), (3.0, 128, 256),
                           (2.0, 64, 64), (4.0, 64, 128)):
        k = h_credit * n
        print(f" h={h_credit} n={n:4d} k={k:6.0f} m={m:4d}  eps=2^-{(k-m)/2:.0f}"
              f"  out/sample={m/n:.2f} bit")
