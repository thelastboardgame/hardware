// ESP32-C3 16-Slot Edge-Socket Sync Hub Firmware — Prototype v3 (GDEF0253F16/F17, 425x425, JD79665)
// Combines v1's large 2.53" 425x425 (237 PPI) 4-color BWRY panel with v2's 5-pin edge-socket electronics:
//   - Native 3-wire 9-bit SPI (BS1=HIGH on tile; 9th MSB bit = D/C# -> eliminates DC# pin)
//   - P-FET switched 3V3_EPD rail + local tile RC power-on reset (eliminates RST# pin & 0.00 uA standby)
//   - 1.0R low-side shunt on ADC1_CH0 (GPIO0) senses HV boost current drop (eliminates 16x BUSY & 2x 74HC165)

#include <Arduino.h>
#include <driver/spi_master.h>

static constexpr int PIN_EPD_ISENSE  = 0;   // ADC1_CH0 across 1.0R GND_EPD shunt (1 mV = 1 mA)
static constexpr int PIN_EPD_PWR_EN  = 1;   // Active-LOW P-MOSFET gate (Q_PWR: AO3401A)
static constexpr int PIN_SR_CLK      = 4;   // 74HC595 SHCP
static constexpr int PIN_SR_LATCH    = 5;   // 74HC595 STCP
static constexpr int PIN_EPD_SCK     = 6;   // 3-wire 9-bit SPI SCK
static constexpr int PIN_EPD_MOSI    = 7;   // 3-wire 9-bit SPI SDA
static constexpr int PIN_SR_DATA     = 10;  // 74HC595 DS

// GDEF0253F16 / JD79665: 425 x 425 @ 2bpp -> rows padded to 428 px (107 bytes/row * 425 rows = 45,475 bytes)
static constexpr uint16_t EPD_W      = 425;
static constexpr uint16_t EPD_H      = 425;
static constexpr size_t ROW_BYTES    = (EPD_W + 3) / 4;     // 107 bytes
static constexpr size_t FRAME_BYTES  = ROW_BYTES * EPD_H;   // 45,475 bytes
static uint8_t frameBuf[FRAME_BYTES];

static spi_device_handle_t spi9;

void setCsMask(uint16_t activeLowMask) {
  digitalWrite(PIN_SR_LATCH, LOW);
  shiftOut(PIN_SR_DATA, PIN_SR_CLK, MSBFIRST, (activeLowMask >> 8) & 0xFF);
  shiftOut(PIN_SR_DATA, PIN_SR_CLK, MSBFIRST, activeLowMask & 0xFF);
  digitalWrite(PIN_SR_LATCH, HIGH);
}

void deselectAll() { setCsMask(0xFFFF); }

void send9Bit(uint8_t dcBit, uint8_t val) {
  spi_transaction_t t = {};
  t.cmd = dcBit & 1;
  t.length = 8;
  t.flags = SPI_TRANS_USE_TXDATA;
  t.tx_data[0] = val;
  spi_device_polling_transmit(spi9, &t);
}

void epdCmd(uint8_t cmd, uint16_t csMask) {
  setCsMask(csMask);
  send9Bit(0, cmd);
  deselectAll();
}

void epdDataByte(uint8_t d, uint16_t csMask) {
  setCsMask(csMask);
  send9Bit(1, d);
  deselectAll();
}

uint32_t readEpdCurrentMa() {
  uint32_t acc = 0;
  for (int i = 0; i < 8; i++) {
    acc += analogReadMilliVolts(PIN_EPD_ISENSE);
  }
  return acc / 8;
}

void powerCycleAndInitAllTiles() {
  deselectAll();
  digitalWrite(PIN_EPD_PWR_EN, HIGH);
  delay(45);
  digitalWrite(PIN_EPD_PWR_EN, LOW);
  delay(40);

  // Broadcast JD79665 425x425 4-color BWRY init sequence to all 16 slots simultaneously
  const uint16_t ALL = 0x0000;
  epdCmd(0x4D, ALL); epdDataByte(0x78, ALL);
  epdCmd(0x00, ALL); epdDataByte(0x0F, ALL); epdDataByte(0x29, ALL);
  epdCmd(0x01, ALL); epdDataByte(0x07, ALL); epdDataByte(0x00, ALL);
  epdCmd(0x06, ALL); epdDataByte(0x0D, ALL); epdDataByte(0x12, ALL); epdDataByte(0x24, ALL);
  epdCmd(0x61, ALL);
  epdDataByte(EPD_W >> 8, ALL); epdDataByte(EPD_W & 0xFF, ALL);
  epdDataByte(EPD_H >> 8, ALL); epdDataByte(EPD_H & 0xFF, ALL);
  epdCmd(0x04, ALL); // Power ON internal HV charge pumps
  delay(200);
}

void loadSlotFrame(int slot, const uint8_t* data) {
  uint16_t mask = ~(1U << slot);
  epdCmd(0x10, mask);
  setCsMask(mask);
  for (size_t i = 0; i < FRAME_BYTES; i++) {
    send9Bit(1, data[i]);
  }
  deselectAll();
}

void refreshAllSimultaneously() {
  const uint16_t ALL = 0x0000;
  epdCmd(0x12, ALL); // Parallel full refresh (~16s across all 16 tiles!)
  epdDataByte(0x00, ALL);

  delay(450);
  unsigned long t0 = millis();
  while (millis() - t0 < 24000) {
    if (millis() - t0 > 2500 && readEpdCurrentMa() <= 2) {
      break; // All docked JD79665 controllers finished waveform!
    }
    delay(80);
  }
  epdCmd(0x02, ALL); epdDataByte(0x00, ALL); // Power OFF HV charge pumps
  delay(60);
  digitalWrite(PIN_EPD_PWR_EN, HIGH);        // Cut 3V3_EPD rail -> 0.00 uA standby!
}

void setup() {
  Serial.begin(921600);
  pinMode(PIN_EPD_PWR_EN, OUTPUT);
  digitalWrite(PIN_EPD_PWR_EN, HIGH);
  pinMode(PIN_SR_CLK, OUTPUT);
  pinMode(PIN_SR_LATCH, OUTPUT);
  pinMode(PIN_SR_DATA, OUTPUT);
  analogReadResolution(12);
  deselectAll();

  spi_bus_config_t buscfg = {};
  buscfg.mosi_io_num = PIN_EPD_MOSI;
  buscfg.miso_io_num = -1;
  buscfg.sclk_io_num = PIN_EPD_SCK;
  buscfg.quadwp_io_num = -1;
  buscfg.quadhd_io_num = -1;
  spi_bus_initialize(SPI2_HOST, &buscfg, SPI_DMA_CH_AUTO);

  spi_device_interface_config_t devcfg = {};
  devcfg.command_bits = 1; // 9-bit 3-wire SPI: MSB is D/C#
  devcfg.clock_speed_hz = 10 * 1000 * 1000;
  devcfg.mode = 0;
  devcfg.spics_io_num = -1;
  devcfg.queue_size = 1;
  spi_bus_add_device(SPI2_HOST, &devcfg, &spi9);

  Serial.println("READY: v3 16-Slot 2.53in Square (GDEF0253F16/F17) ESP32-C3 Edge-Socket Hub");
}

void loop() {
  if (!Serial.available()) return;
  char cmd = Serial.read();
  if (cmd == 'I') {
    powerCycleAndInitAllTiles();
    Serial.println("OK INIT");
  } else if (cmd == 'F') {
    while (!Serial.available()) {}
    uint8_t slot = Serial.read();
    size_t got = Serial.readBytes(frameBuf, FRAME_BYTES);
    if (got == FRAME_BYTES && slot < 16) {
      loadSlotFrame(slot, frameBuf);
      Serial.printf("OK SLOT %u\n", slot);
    }
  } else if (cmd == 'R') {
    refreshAllSimultaneously();
    Serial.println("OK REFRESHED_ALL");
  }
}
