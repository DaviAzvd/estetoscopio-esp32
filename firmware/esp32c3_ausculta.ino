/*  ESP32-C3 Super Mini — firmware de ausculta (v2)
 *  Função: amostrar o ADC a FS Hz e enviar os valores crus. Só isso.
 *  Todo o processamento (filtros, RMS, frequência, espectrograma) é feito no app.
 *
 *  Saídas (as duas ao mesmo tempo):
 *    - BLE (celular/tablet/PC):  notificações na característica DATA
 *    - USB-C (PC, Chrome/Edge):  os mesmos pacotes em quadros binários pela serial USB
 *
 *  Biblioteca: "NimBLE-Arduino" (Gerenciador de bibliotecas), v2.x
 *  Placa: "ESP32C3 Dev Module"  (USB CDC On Boot: Enabled)
 *
 *  Protocolo BLE (little-endian):
 *    Serviço  0000ff00-0000-1000-8000-00805f9b34fb
 *    DATA     0000ff01-...  Notify  [seq u16][N x u16 amostras cruas]
 *    INFO     0000ff02-...  Read    [fs u32][bits u8][flags u8][N u8][versão u8]
 *                                   flags bit0 = 1 se as amostras forem int16 com sinal
 *                                   (o app lê INFO e se configura sozinho)
 *  Quadro USB:  A5 5A len payload xor   (payload = pacote DATA)
 *               A5 5B 08  payload xor   (payload = INFO, enviado 1x por segundo)
 *               xor = OU-exclusivo de todos os bytes do payload
 */
#include <NimBLEDevice.h>
#include <SPI.h>

// ======================= CONFIGURAÇÃO =======================================
#define FS           4000       // Hz. Com o passa-baixas analógico de 1 kHz (4ª ordem), use >= 3000 (ideal 4000)
#define N_PER_PKT    120        // 2 + 120*2 = 242 bytes <= MTU 247 - 3
#define LED_PIN      8          // LED onboard do Super Mini (ativo em nível baixo)
#define USB_STREAM   1          // 1 = também envia pela serial USB

// Fonte das amostras: escolha UMA
#define ADC_INTERNO  0          // ADC do próprio ESP32-C3 (12 bits)
#define ADC_MCP320X  1          // MCP3202 / MCP3204 / MCP3208 por SPI (12 bits)
#define ADC_FONTE    ADC_INTERNO

#if ADC_FONTE == ADC_INTERNO
  #define ADC_PIN    0          // GPIO0 = ADC1_CH0 (use só ADC1: GPIO0..4; ADC2 não funciona com o rádio ligado)
  #define ADC_BITS   12
#elif ADC_FONTE == ADC_MCP320X
  #define MCP_CANAIS 2          // 2 = MCP3202 ; 8 = MCP3204/MCP3208
  #define MCP_CANAL  0
  #define PIN_SCK    4
  #define PIN_MISO   5
  #define PIN_MOSI   6
  #define PIN_CS     7
  #define ADC_BITS   12
#endif
#define ADC_SIGNED   0          // 1 somente se readSample() devolver int16 com sinal (ex.: ADC diferencial)
// ============================================================================

static NimBLECharacteristic* chData = nullptr;
static volatile bool connected = false;
static uint16_t seq = 0;
static const uint8_t INFO[8] = { (uint8_t)(FS & 0xFF), (uint8_t)((FS >> 8) & 0xFF), (uint8_t)((FS >> 16) & 0xFF), 0,
                                 ADC_BITS, ADC_SIGNED, N_PER_PKT, 2 };

// Lê uma amostra crua. Para usar outro ADC, basta reescrever esta função (e ajustar ADC_BITS / ADC_SIGNED).
static inline uint16_t readSample() {
#if ADC_FONTE == ADC_INTERNO
  return analogRead(ADC_PIN);
#elif ADC_FONTE == ADC_MCP320X
  uint8_t tx[3], rx[3];
  #if MCP_CANAIS == 2          // MCP3202: start | SGL=1, ODD/SIGN=canal, MSBF=1
    tx[0] = 0x01; tx[1] = 0xA0 | (MCP_CANAL << 6); tx[2] = 0;
  #else                        // MCP3204/3208: start, SGL=1, D2..D0 = canal
    tx[0] = 0x06 | (MCP_CANAL >> 2); tx[1] = (MCP_CANAL & 0x03) << 6; tx[2] = 0;
  #endif
  digitalWrite(PIN_CS, LOW);
  SPI.transferBytes(tx, rx, 3);
  digitalWrite(PIN_CS, HIGH);
  return ((rx[1] & 0x0F) << 8) | rx[2];
#endif
}

#if USB_STREAM
static void usbFrame(uint8_t type, const uint8_t* p, uint8_t len) {
  if (Serial.availableForWrite() < len + 4) return;      // sem PC lendo: descarta em vez de travar a amostragem
  uint8_t h[3] = { 0xA5, type, len }, x = 0;
  for (uint8_t i = 0; i < len; i++) x ^= p[i];
  Serial.write(h, 3); Serial.write(p, len); Serial.write(&x, 1);
}
#endif

class SrvCb : public NimBLEServerCallbacks {
  void onConnect(NimBLEServer* s, NimBLEConnInfo& info) override {
    connected = true;
    // intervalo de conexão 7,5–15 ms, latência 0, timeout 2 s: necessário para a vazão
    s->updateConnParams(info.getConnHandle(), 6, 12, 0, 200);
    digitalWrite(LED_PIN, LOW);
  }
  void onDisconnect(NimBLEServer* s, NimBLEConnInfo& info, int reason) override {
    connected = false; digitalWrite(LED_PIN, HIGH);
    NimBLEDevice::startAdvertising();
  }
};

void setup() {
  pinMode(LED_PIN, OUTPUT); digitalWrite(LED_PIN, HIGH);
#if USB_STREAM
  Serial.setTxBufferSize(2048);
  Serial.begin(921600);                      // USB CDC: a taxa é ignorada
  Serial.setTxTimeoutMs(0);                  // nunca bloquear se o PC não estiver lendo
#endif
#if ADC_FONTE == ADC_INTERNO
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);            // faixa ~0–2,5 V; polarize o sinal em ~1,25 V
#elif ADC_FONTE == ADC_MCP320X
  pinMode(PIN_CS, OUTPUT); digitalWrite(PIN_CS, HIGH);
  SPI.begin(PIN_SCK, PIN_MISO, PIN_MOSI, -1);
  SPI.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE0));   // 1 MHz: dentro do limite do MCP320x a 3,3 V
#endif

  NimBLEDevice::init("Ausculta-C3");
  NimBLEDevice::setMTU(247);
  NimBLEDevice::setPower(ESP_PWR_LVL_P9);
  NimBLEServer* srv = NimBLEDevice::createServer();
  srv->setCallbacks(new SrvCb());
  NimBLEService* svc = srv->createService("0000ff00-0000-1000-8000-00805f9b34fb");
  chData = svc->createCharacteristic("0000ff01-0000-1000-8000-00805f9b34fb", NIMBLE_PROPERTY::NOTIFY);
  NimBLECharacteristic* chInfo = svc->createCharacteristic("0000ff02-0000-1000-8000-00805f9b34fb", NIMBLE_PROPERTY::READ);
  chInfo->setValue(INFO, sizeof(INFO));
  svc->start();
  NimBLEAdvertising* adv = NimBLEDevice::getAdvertising();
  adv->addServiceUUID(svc->getUUID());       // o app filtra por este UUID: precisa estar no advertising
  adv->setName("Ausculta-C3");               // nome vai no scan response (UUID de 128 bits + nome não cabem em 31 bytes)
  adv->enableScanResponse(true);
  adv->start();
}

void loop() {
  static uint8_t pkt[2 + 2 * N_PER_PKT];
  static uint16_t n = 0, sinceInfo = 0;
  static uint32_t tNext = micros();
  const uint32_t period = 1000000UL / FS;

  while ((int32_t)(micros() - tNext) < 0) {}   // período fixo; jitter de poucos µs
  tNext += period;
  uint16_t v = readSample();
  pkt[2 + 2 * n] = v & 0xFF; pkt[3 + 2 * n] = v >> 8;
  if (++n == N_PER_PKT) {
    n = 0;
    pkt[0] = seq & 0xFF; pkt[1] = seq >> 8; seq++;   // seq avança mesmo se não enviar: o app conta a perda
    if (connected) { chData->setValue(pkt, sizeof(pkt)); chData->notify(); }
#if USB_STREAM
    usbFrame(0x5A, pkt, sizeof(pkt));
    if (++sinceInfo >= FS / N_PER_PKT) { sinceInfo = 0; usbFrame(0x5B, INFO, sizeof(INFO)); }
#endif
  }
}
