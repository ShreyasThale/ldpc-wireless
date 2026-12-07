// nano_receiver.ino - flash to Arduino Nano #2 (connected to the receiving PC)
// Board: Arduino Nano (ATmega328P) | Library: RF24 by TMRh20
#include <SPI.h>
#include <nRF24L01.h>
#include <RF24.h>

#define CE_PIN 7    // Nano D7  -> nRF24L01+ CE
#define CSN_PIN 8   // Nano D8  -> nRF24L01+ CSN

RF24 radio(CE_PIN, CSN_PIN);

const byte RF_ADDRESS[6] = "LDPC1";
const uint8_t RF_PAYLOAD_SIZE = 32;
uint8_t rxBuffer[RF_PAYLOAD_SIZE];

void setup() {
  Serial.begin(115200);
  while (!Serial) { ; }

  if (!radio.begin()) {
    Serial.println("ERR:nRF24L01_NOT_FOUND_CHECK_NANO_3V3_CAPACITOR");
    while (1) { delay(1000); }
  }

  radio.setChannel(108);               // must match the transmitter
  radio.setPALevel(RF24_PA_LOW);
  radio.setDataRate(RF24_250KBPS);
  radio.setAutoAck(false);
  radio.disableCRC();                  // forward raw bits to the PC for decoding
  radio.setPayloadSize(RF_PAYLOAD_SIZE);
  radio.openReadingPipe(1, RF_ADDRESS);
  radio.startListening();              // receiver mode
}

void loop() {
  if (radio.available()) {
    radio.read(&rxBuffer, RF_PAYLOAD_SIZE);
    if (rxBuffer[0] == 0xAA && rxBuffer[1] == 0x55) {
      Serial.write(rxBuffer, RF_PAYLOAD_SIZE);   // pass the 32 bytes to the PC unchanged
      Serial.flush();
    }
  }
}
