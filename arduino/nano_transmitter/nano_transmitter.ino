// nano_transmitter.ino - flash to Arduino Nano #1 (connected to the sending PC)
// Board: Arduino Nano (ATmega328P) | Library: RF24 by TMRh20
#include <SPI.h>
#include <nRF24L01.h>
#include <RF24.h>
#include <string.h>

#define CE_PIN 7    // Nano D7  -> nRF24L01+ CE
#define CSN_PIN 8   // Nano D8  -> nRF24L01+ CSN

RF24 radio(CE_PIN, CSN_PIN);

const byte RF_ADDRESS[6] = "LDPC1";
const uint8_t RF_PAYLOAD_SIZE = 32;   // fixed 32-byte radio payload
uint8_t txBuffer[RF_PAYLOAD_SIZE];

void setup() {
  Serial.begin(115200);
  while (!Serial) { ; }

  if (!radio.begin()) {
    Serial.println("ERR:nRF24L01_NOT_FOUND_CHECK_NANO_3V3_CAPACITOR");
    while (1) { delay(1000); }
  }

  radio.setChannel(108);               // 2.508 GHz
  radio.setPALevel(RF24_PA_LOW);       // keeps current draw low on the 3.3 V supply
  radio.setDataRate(RF24_250KBPS);
  radio.setAutoAck(false);             // no hardware retransmission
  radio.disableCRC();                  // let corrupted bits reach the decoder
  radio.setPayloadSize(RF_PAYLOAD_SIZE);
  radio.openWritingPipe(RF_ADDRESS);
  radio.stopListening();               // transmitter mode

  Serial.println("READY:NANO_TX_INITIALIZED");
}

void loop() {
  // Frame from the PC: [0xAA][0x55][SEQ][LEN][LEN data bytes]
  if (Serial.available() >= 4) {
    if (Serial.read() == 0xAA) {
      while (Serial.available() < 1) { ; }
      if (Serial.read() == 0x55) {
        while (Serial.available() < 2) { ; }
        uint8_t seqId = Serial.read();
        uint8_t dataLen = Serial.read();
        if (dataLen > 28) dataLen = 28;

        memset(txBuffer, 0, RF_PAYLOAD_SIZE);
        txBuffer[0] = 0xAA;
        txBuffer[1] = 0x55;
        txBuffer[2] = seqId;
        txBuffer[3] = dataLen;

        for (uint8_t i = 0; i < dataLen; i++) {
          unsigned long t0 = millis();
          while (!Serial.available() && (millis() - t0 < 100)) { ; }
          txBuffer[4 + i] = Serial.available() ? Serial.read() : 0x00;
        }

        radio.write(&txBuffer, RF_PAYLOAD_SIZE, true);   // true = do not wait for an ACK
        Serial.print("TX_OK:SEQ=");
        Serial.println(seqId);
      }
    }
  }
}
