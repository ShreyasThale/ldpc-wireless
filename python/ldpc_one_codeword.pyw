#!/usr/bin/env python3
# Simple QC-LDPC wireless demo: send ONE codeword, show BER and FER when it arrives.
# Double-click ldpc_one_codeword.pyw. Needs ldpc_qc_wireless.py in the same folder.
import threading, time, tkinter as tk
from tkinter import ttk, scrolledtext
import numpy as np
import ldpc_qc_wireless as q

def random_message():
    """A new random 12-bit message each time (no fixed seed)."""
    return np.random.default_rng().integers(0, 2, size=q.K).astype(np.uint8)

def make_frame_bytes(data, seq):
    data = bytes(int(x) for x in data)
    return bytes([0xAA, 0x55, seq & 0xFF, len(data)]) + data

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("QC-LDPC: send one codeword")
        self.geometry("620x520")
        self.rx_stop = None
        self.rx_thread = None
        self.original = None          # last 12-bit message received (ground truth)
        self._build()

    def _build(self):
        pad = {"padx": 8, "pady": 6}
        top = ttk.Frame(self)
        top.pack(fill="x", **pad)
        # Sender
        s = ttk.LabelFrame(self, text="Sender (laptop with TX Nano)")
        s.pack(fill="x", padx=10, pady=6)
        ttk.Label(s, text="COM port").grid(row=0, column=0, padx=8, pady=8, sticky="e")
        self.tx_port = ttk.Entry(s, width=10); self.tx_port.insert(0, "COM7")
        self.tx_port.grid(row=0, column=1, sticky="w")
        ttk.Button(s, text="Send one codeword", command=self.on_send).grid(row=0, column=2, padx=10)
        # Receiver
        r = ttk.LabelFrame(self, text="Receiver (laptop with RX Nano)")
        r.pack(fill="x", padx=10, pady=6)
        ttk.Label(r, text="COM port").grid(row=0, column=0, padx=8, pady=8, sticky="e")
        self.rx_port = ttk.Entry(r, width=10); self.rx_port.insert(0, "COM8")
        self.rx_port.grid(row=0, column=1, sticky="w")
        self.rx_btn = ttk.Button(r, text="Start listening", command=self.on_rx_toggle)
        self.rx_btn.grid(row=0, column=2, padx=10)
        self.result = tk.StringVar(value="Waiting for a codeword...")
        ttk.Label(self, textvariable=self.result, font=("Consolas", 12, "bold")).pack(pady=8)
        self.log_box = scrolledtext.ScrolledText(self, font=("Consolas", 9), height=18)
        self.log_box.pack(fill="both", expand=True, padx=10, pady=6)

    def log(self, text):
        self.after(0, lambda: (self.log_box.insert("end", text + "\n"), self.log_box.see("end")))

    # ---- Sender ----
    def on_send(self):
        threading.Thread(target=self._send, daemon=True).start()

    def _send(self):
        import serial
        try:
            u = random_message()
            cw = q.encode(u)
            with serial.Serial(self.tx_port.get(), 115200, timeout=1.0) as ser:
                time.sleep(2.0)                    # wait for the Nano to reset
                ser.write(make_frame_bytes(u, 0))  # 1st frame: original message (12 bytes)
                time.sleep(0.2)
                ser.write(q.make_frame(cw, 1))     # 2nd frame: codeword (24 bytes)
            self.log(f"Sent message {q.bits(u)}")
            self.log(f"Codeword      {q.bits(cw[:q.K])} | {q.bits(cw[q.K:])}")
        except Exception as e:
            self.log(f"Send error: {e}")

    # ---- Receiver ----
    def on_rx_toggle(self):
        if self.rx_thread and self.rx_thread.is_alive():
            self.rx_stop.set()
            self.rx_btn.config(text="Start listening")
            return
        self.rx_stop = threading.Event()
        self.rx_thread = threading.Thread(target=self._rx, daemon=True)
        self.rx_thread.start()
        self.rx_btn.config(text="Stop listening")
        self.log(f"Listening on {self.rx_port.get()}...")

    def _rx(self):
        import serial
        try:
            with serial.Serial(self.rx_port.get(), 115200, timeout=0.5) as ser:
                while not self.rx_stop.is_set():
                    if ser.read(1) == b"\xAA" and ser.read(1) == b"\x55":
                        rest = ser.read(30)
                        if len(rest) == 30:
                            data = q.parse_packet(bytes([0xAA, 0x55]) + rest)
                            if data is not None and len(data) == q.K:
                                self.original = np.frombuffer(data, dtype=np.uint8).copy()
                                self.log(f"Original message received: {q.bits(self.original)}")
                            elif data is not None and len(data) == q.N and self.original is not None:
                                self.show(np.frombuffer(data, dtype=np.uint8))
        except Exception as e:
            self.log(f"Receiver error: {e}")
        self.log("Stopped listening.")

    def show(self, r):
        u = self.original
        cw = q.encode(u)
        dec, iters, ok = q.sum_product(r)
        raw_err = int(np.sum(r != cw))
        msg_err = int(np.sum(dec[:q.K] != u))
        raw_ber = raw_err / q.N
        msg_ber = msg_err / q.K
        fer = 1 if msg_err else 0
        self.after(0, lambda: self.result.set(
            f"BER {msg_ber:.4f}   FER {fer}   (raw BER {raw_ber:.4f})"))
        self.log(f"Received      {q.bits(r[:q.K])} | {q.bits(r[q.K:])}")
        self.log(f"Decoded       {q.bits(dec[:q.K])}")
        self.log(f"Original      {q.bits(u)}")
        self.log(f"BER {msg_err}/{q.K} = {msg_ber:.4f}   FER {fer}   raw errors {raw_err}/{q.N}")
        self.log("-" * 60)

if __name__ == "__main__":
    App().mainloop()
