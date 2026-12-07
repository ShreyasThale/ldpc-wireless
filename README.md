# Wireless Data Transmission and Reception Using LDPC

Mini project, Department of Electronics and Telecommunication Engineering,
K. J. Somaiya Institute of Technology, Mumbai (2026-27).

A random 12-bit message is encoded with a quasi-cyclic LDPC code on one PC, sent through an
Arduino Nano and an nRF24L01+ radio, received by a second Nano and radio, and decoded with the
sum-product algorithm on a second PC.

## Team
- Chaitali Kiran Khalane (B-68)
- Rutika Ajit Khorate (B-70)
- Rushikesh Mahendra Patil (B-73)
- Shreyas Santosh Thale (B-81)

Guide: Dr. Harshawardhan Ahire

## Code parameters
| Item | Value |
|---|---|
| Base matrix | 3 x 6, lifting size Z = 4 |
| Parity-check matrix H | 12 x 24 |
| Message bits k | 12 |
| Parity bits | 12 |
| Codeword length n | 24 (rate 1/2) |
| Decoder | log-domain sum-product, up to 20 iterations |

## Files
```
python/ldpc_qc_wireless.py      QC-LDPC encoder, sum-product decoder, framing (also a command-line tool)
python/ldpc_one_codeword.pyw    simple window: send one random codeword, show BER and FER on arrival
arduino/nano_transmitter/       sketch for Nano #1 (sender side)
arduino/nano_receiver/          sketch for Nano #2 (receiver side)
requirements.txt                Python packages
```
Keep both Python files in the same folder: `ldpc_one_codeword.pyw` imports `ldpc_qc_wireless.py`.

## Hardware (per node)
Arduino Nano + nRF24L01+ + 100 uF capacitor across the radio's VCC and GND + 7 jumper wires.

| nRF24L01+ pin | Arduino Nano |
|---|---|
| 1 GND | GND |
| 2 VCC | 3V3 (3.3 V only, never 5 V) |
| 3 CE | D7 |
| 4 CSN | D8 |
| 5 SCK | D13 |
| 6 MOSI | D11 |
| 7 MISO | D12 |
| 8 IRQ | not connected |

## Setup
1. Install Python 3.9 or newer, then run: `python -m pip install -r requirements.txt`
2. In the Arduino IDE, install the **RF24** library by TMRh20.
3. Flash `nano_transmitter.ino` to Nano #1 and `nano_receiver.ino` to Nano #2
   (Board: Arduino Nano, Processor: ATmega328P, or "Old Bootloader" if upload fails).
4. Note each Nano's COM port in Device Manager. Close the Arduino Serial Monitor before using Python.

## Usage
Window version (one codeword):
1. Receiver laptop: run `ldpc_one_codeword.pyw`, enter the RX COM port, click **Start listening**.
2. Sender laptop: run `ldpc_one_codeword.pyw`, enter the TX COM port, click **Send one codeword**.
3. The receiver shows the original, received and decoded message, with BER and FER.

Command line (no hardware needed to test the code):
```
python python/ldpc_qc_wireless.py --mode demo --count 4
```

## Notes and limitations
- Observed range: about 30 to 40 m in open space. Links between closed rooms failed.
- No formal BER or FER measurement campaign was carried out.
- With two bit errors in one codeword the decoder sometimes fails (the base matrix has short cycles).
- The code was developed with AI assistance (Claude); see the project report for details.
