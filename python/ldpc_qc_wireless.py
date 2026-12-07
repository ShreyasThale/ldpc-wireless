#!/usr/bin/env python3
# QC-LDPC encoder + sum-product decoder over nRF24 wireless. No errors are added.
# Uses the same nano_transmitter.ino and nano_receiver.ino sketches as before.
#
# PC 1 (sender):   python ldpc_qc_wireless.py --mode tx --port COM7 --count 4
# PC 2 (receiver): python ldpc_qc_wireless.py --mode rx --port COM8 --count 4
# No hardware:     python ldpc_qc_wireless.py --mode demo --count 4
# Start RX first. Use the same --seed on both PCs (default 1).

import argparse, time, csv, os
from datetime import datetime
import numpy as np

# ---------- Quasi-cyclic code ----------
Z = 4                                    # lifting size: each base entry becomes a 4x4 block
BASE = np.array([[ 0,  1, -1,  0,  1, -1],
                 [-1,  0,  2,  1,  0,  1],
                 [ 2, -1,  0, -1,  1,  0]])   # 3 x 6 base matrix (-1 = zero block)
MB, NB = BASE.shape
N = NB * Z                               # codeword length = 24
M = MB * Z                               # parity bits = 12
K = N - M                                # message bits = 12
P_CH = 0.08                              # channel error estimate used by the decoder
MAX_ITER = 20

def expand(base, z):
    """Each entry s >= 0 becomes the identity shifted right by s; -1 becomes zeros."""
    H = np.zeros((base.shape[0]*z, base.shape[1]*z), dtype=np.uint8)
    for j in range(base.shape[0]):
        for i in range(base.shape[1]):
            if base[j, i] >= 0:
                H[j*z:(j+1)*z, i*z:(i+1)*z] = np.roll(np.eye(z, dtype=np.uint8), base[j, i], axis=1)
    return H

H = expand(BASE, Z)                      # parity-check matrix, 12 x 24
HU, HP = H[:, :K], H[:, K:]              # message part (12x12) and parity part (12x12)

def gf2_inverse(A):
    """Inverse over GF(2) by Gauss-Jordan elimination (XOR row operations)."""
    n = A.shape[0]
    aug = np.hstack([A.copy() % 2, np.eye(n, dtype=np.uint8)])
    for col in range(n):
        piv = next(r for r in range(col, n) if aug[r, col] == 1)
        aug[[col, piv]] = aug[[piv, col]]
        for r in range(n):
            if r != col and aug[r, col] == 1:
                aug[r] ^= aug[col]
    return aug[:, n:]

PGEN = (gf2_inverse(HP) @ HU) % 2        # precomputed once: parity = PGEN . message

def encode(u):
    """Systematic QC encoding: codeword = [u | p], p = PGEN.u mod 2."""
    p = (PGEN @ u) % 2
    return np.concatenate([u, p]).astype(np.uint8)

def syndrome(c):
    return (H @ c) % 2

# ---------- Sum-product (belief propagation) decoder, log domain ----------
NEIGH_CHECK = [np.where(H[j, :] == 1)[0] for j in range(M)]     # bits in check j
NEIGH_BIT   = [np.where(H[:, i] == 1)[0] for i in range(N)]     # checks on bit i

def sum_product(y):
    """y = received bits (0/1). Returns (decoded codeword, iterations used, converged)."""
    L_MAG = np.log((1 - P_CH) / P_CH)                 # 2.44 for p = 0.08
    r = np.where(y == 0, L_MAG, -L_MAG)               # channel LLRs
    z = (r < 0).astype(np.uint8)
    if not syndrome(z).any():                          # already a valid codeword
        return z, 0, True
    Mji = np.zeros((M, N))
    Eji = np.zeros((M, N))
    for i in range(N):
        Mji[NEIGH_BIT[i], i] = r[i]                    # initialise messages with channel LLR
    for it in range(1, MAX_ITER + 1):
        for j in range(M):                             # check-to-bit update
            nb = NEIGH_CHECK[j]
            t = np.tanh(np.clip(Mji[j, nb] / 2, -19, 19))
            for pos, i in enumerate(nb):
                prod = np.prod(np.delete(t, pos))
                prod = np.clip(prod, -0.999999, 0.999999)
                Eji[j, i] = 2 * np.arctanh(prod)
        total = r + Eji.sum(axis=0)                    # total LLR per bit
        z = (total < 0).astype(np.uint8)
        if not syndrome(z).any():
            return z, it, True
        for i in range(N):                             # bit-to-check update
            ch = NEIGH_BIT[i]
            s = Eji[ch, i].sum()
            for j in ch:
                Mji[j, i] = r[i] + (s - Eji[j, i])
    return z, MAX_ITER, False

# ---------- Framing: one codeword = one frame (24 data bytes, one byte per bit) ----------
def make_frame(cw, seq):
    return bytes([0xAA, 0x55, seq & 0xFF, len(cw)]) + bytes(cw)

def parse_packet(pkt):
    if len(pkt) < 4 or pkt[0] != 0xAA or pkt[1] != 0x55:
        return None
    return pkt[4:4 + pkt[3]]

def make_messages(count, seed):
    rng = np.random.default_rng(seed)
    return [rng.integers(0, 2, size=K).astype(np.uint8) for _ in range(count)]

def bits(a):
    return "".join(str(int(x)) for x in a)

def spaced(a):
    return " ".join(str(int(x)) for x in a)

# ---------- Report ----------
def report(messages, sent, recv, frames_sent, frames_recv):
    print("=" * 72)
    print("CODE SIZES")
    print(f"  Lifting size Z            : {Z}  (circulant blocks are {Z} x {Z} identity shifts)")
    print(f"  Base matrix               : {MB} x {NB}")
    print(f"  Parity-check matrix H     : {M} x {N}")
    print(f"  Message part Hu           : {M} x {K}")
    print(f"  Parity part Hp (invertible): {M} x {M}")
    print(f"  Message length k          : {K} bits")
    print(f"  Codeword length n         : {N} bits")
    print(f"  Code rate k/n             : {K}/{N} = {K/N:.2f}")
    print("=" * 72)
    raw = msg = fer = 0
    for i, u in enumerate(messages):
        print(f"\nCodeword {i}")
        print(f"  Original message  : {spaced(u)}")
        print(f"  Encoded codeword  : {spaced(sent[i][:K])} | {spaced(sent[i][K:])}")
        if i < len(recv):
            r = recv[i]
            d, iters, ok = sum_product(r)
            dec = d[:K]
            e_raw = int(np.sum(r != sent[i]))
            e_msg = int(np.sum(dec != u))
            raw += e_raw; msg += e_msg; fer += int(e_msg > 0)
            print(f"  Received codeword : {spaced(r[:K])} | {spaced(r[K:])}")
            print(f"  Syndrome H.c      : {'all zero' if not syndrome(r).any() else 'NOT zero'}")
            print(f"  SPA iterations    : {iters}  (converged={ok})")
            print(f"  Decoded message   : {spaced(dec)}")
            print(f"  Bit errors (raw)  : {e_raw} of {N}")
            print(f"  Bit errors (msg)  : {e_msg} of {K}")
        else:
            fer += 1
            print("  Received codeword : NOT RECEIVED")
    t = len(messages)
    print("\n" + "=" * 72)
    print("LINK RESULTS")
    print(f"  Frames sent / received    : {frames_sent} / {frames_recv}")
    print(f"  Codewords sent / received : {t} / {len(recv)}")
    print(f"  Raw BER (channel)         : {raw} / {t*N} = {raw/(t*N):.4f}")
    print(f"  BER (after decoding)      : {msg} / {t*K} = {msg/(t*K):.4f}")
    print(f"  FER (codeword)            : {fer} / {t} = {fer/t:.4f}")
    print("=" * 72)
    return {"codewords_sent": t, "codewords_received": len(recv),
            "raw_ber": raw/(t*N), "msg_ber": msg/(t*K), "fer": fer/t}

RESULTS_FILE = "results.csv"

def save_result(distance, m):
    new = not os.path.exists(RESULTS_FILE)
    with open(RESULTS_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "distance_m", "codewords_sent", "codewords_received",
                        "raw_ber", "msg_ber", "fer"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), distance,
                    m["codewords_sent"], m["codewords_received"],
                    f"{m['raw_ber']:.6f}", f"{m['msg_ber']:.6f}", f"{m['fer']:.6f}"])
    print(f"Saved to {RESULTS_FILE}")

# ---------- Modes ----------
def run_demo(count, seed):
    messages = make_messages(count, seed)
    sent = [encode(u) for u in messages]
    frames = [make_frame(c, i) for i, c in enumerate(sent)]
    packets = [f + bytes(32 - len(f)) for f in frames]
    recv = [np.frombuffer(parse_packet(p), dtype=np.uint8) for p in packets]
    report(messages, sent, recv, len(frames), len(packets))

def run_tx(port, count, seed):
    import serial
    messages = make_messages(count, seed)
    sent = [encode(u) for u in messages]
    with serial.Serial(port, 115200, timeout=1.0) as ser:
        time.sleep(2.0)                               # wait for Nano reset
        for i, c in enumerate(sent):
            ser.write(make_frame(c, i))
            time.sleep(0.1)
    for i, u in enumerate(messages):
        print(f"Codeword {i}: message {spaced(u)} -> encoded {spaced(sent[i][:K])} | {spaced(sent[i][K:])}")
    print(f"Sent {count} codewords.")

def run_rx(port, count, seed, distance):
    import serial
    messages = make_messages(count, seed)
    sent = [encode(u) for u in messages]
    recv, frames_recv = [], 0
    with serial.Serial(port, 115200, timeout=0.5) as ser:
        print("Waiting for data... (start this before the transmitter)")
        idle = 0
        while len(recv) < count and idle < 20:        # stop after ~10 s of silence
            if ser.read(1) == b"\xAA" and ser.read(1) == b"\x55":
                rest = ser.read(30)
                if len(rest) == 30:
                    data = parse_packet(bytes([0xAA, 0x55]) + rest)
                    if data is not None and len(data) == N:
                        recv.append(np.frombuffer(data, dtype=np.uint8))
                        frames_recv += 1
                        idle = 0
                        continue
            idle += 1
    m = report(messages, sent, recv, count, frames_recv)
    if distance is not None:
        save_result(distance, m)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["demo", "tx", "rx"], default="demo")
    ap.add_argument("--port", default="COM3")
    ap.add_argument("--count", type=int, default=4)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--distance", type=float, default=None, help="metres between the two nodes (RX side)")
    a = ap.parse_args()
    if a.mode == "demo":
        run_demo(a.count, a.seed)
    elif a.mode == "tx":
        run_tx(a.port, a.count, a.seed)
    else:
        run_rx(a.port, a.count, a.seed, a.distance)
