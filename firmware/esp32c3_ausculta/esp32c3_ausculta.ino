/* =====================================================================================
   AUSCULTA — firmware do estetoscópio digital (ESP32-C3 Super Mini, conversor interno)
   =====================================================================================

   O QUE FAZ
   Lê o sinal do microfone com o conversor A/D interno do ESP32-C3 (12 bits), 4000 vezes
   por segundo, e envia os valores crus ao aplicativo por Bluetooth (BLE) e pela porta
   USB. Não filtra nem calcula nada: toda a análise fica no aplicativo.

   POR QUE 4000 AMOSTRAS POR SEGUNDO
   O circuito analógico limita o sinal a cerca de 1 kHz (passa-baixas de 993 Hz). Para
   representar 1 kHz é preciso amostrar acima de 2 kHz; 4 kHz deixa folga para o filtro.

   LIGAÇÃO
     Sinal do circuito (ponto AIN0)  ->  GPIO4 do ESP32-C3 (canal 4 do ADC1)
   Na placa do grupo o AIN0 chega ao furo A0 do soquete J3 (onde ficava o módulo ADS), e o
   furo ALRT do mesmo soquete já tem trilha até o GPIO4. Basta um pedaço de fio ligando os
   furos ALRT e A0 do soquete J3, que são vizinhos. O módulo ADS não é usado.
   O sinal deve estar polarizado em cerca de 1,65 V e limitado entre 0 e 3,3 V. Com a
   atenuação de 11 dB o conversor mede até cerca de 2,5 V: acima disso satura.

   GRAVAÇÃO (Arduino IDE)
     Placa "ESP32C3 Dev Module", "USB CDC On Boot: Enabled", biblioteca NimBLE-Arduino 2.x.

   LED DA PLACA
     Três piscadas ao ligar; aceso enquanto um aparelho estiver conectado por Bluetooth.

   PROTOCOLO (o mesmo do aplicativo; valores em little-endian)
     Serviço BLE  0000ff00-0000-1000-8000-00805f9b34fb     Nome: Ausculta-C3
     DATA  ff01 (Notify)  [seq u16][N amostras u16]        N = 120, valores de 0 a 4095
     INFO  ff02 (Read)    [taxa u32][bits u8][flags u8][N u8][versão u8][perdidas u16]
                          flags bit1 = 1: a escala inteira é usada (satura em 0 e no fim)
     Quadro USB           A5 5A len payload xor   (payload = pacote DATA)
                          A5 5B 0A  payload xor   (payload = INFO, 1 vez por segundo)

   ESTADO: versão com conversor interno escrita em 03/12/2026.
   ===================================================================================== */

#include <NimBLEDevice.h>
#include "esp_timer.h"

#define ADC_PIN     4          // GPIO4 = ADC1, canal 4
#define LED_PIN     8
#define LED_ON      LOW        // o LED do Super Mini acende em nível baixo
#define LED_OFF     HIGH
#define FS          4000       // amostras por segundo
#define N_PER_PKT   120        // 2 + 120*2 = 242 bytes, cabe no MTU de 247
#define ADC_BITS    12

static NimBLECharacteristic* chData = nullptr;
static NimBLECharacteristic* chInfo = nullptr;
static volatile bool connected = false;
static TaskHandle_t loopTask = nullptr;
static uint16_t seq = 0;       // contador de pacotes: o aplicativo mede perdas com ele
static uint16_t missed = 0;    // amostras que não foram lidas no instante certo
static uint8_t  info[10];

static void fillInfo() {
  info[0] = FS & 0xFF;  info[1] = (FS >> 8) & 0xFF;  info[2] = 0;  info[3] = 0;
  info[4] = ADC_BITS;
  info[5] = 0x02;              // flags: sem sinal; escala inteira (ver cabeçalho)
  info[6] = N_PER_PKT;
  info[7] = 6;                 // versão do firmware
  info[8] = missed & 0xFF;     info[9] = missed >> 8;
}

/* Marca do tempo: um temporizador de alta resolução dispara a cada 250 µs e acorda a
   tarefa principal, que então lê o conversor. Entre uma amostra e outra o processador
   fica livre para a pilha Bluetooth.                                                    */
static void tick(void*) {
  xTaskNotifyGive(loopTask);
}

/* Só escreve se o quadro inteiro couber na fila da serial. Sem computador lendo, o quadro
   é descartado: a amostragem nunca fica parada esperando a porta.                        */
static void usbFrame(uint8_t type, const uint8_t* payload, uint8_t len) {
  if (Serial.availableForWrite() < len + 4) return;
  uint8_t head[3] = { 0xA5, type, len };
  uint8_t x = 0;
  for (uint8_t i = 0; i < len; i++) x ^= payload[i];
  Serial.write(head, 3);
  Serial.write(payload, len);
  Serial.write(&x, 1);
}

class ServerEvents : public NimBLEServerCallbacks {
  void onConnect(NimBLEServer* server, NimBLEConnInfo& connInfo) override {
    connected = true;
    // Intervalo de conexão de 7,5 a 15 ms, sem latência: vazão de sobra para 33 pacotes/s
    server->updateConnParams(connInfo.getConnHandle(), 6, 12, 0, 200);
    digitalWrite(LED_PIN, LED_ON);
  }
  void onDisconnect(NimBLEServer* server, NimBLEConnInfo& connInfo, int reason) override {
    connected = false;
    digitalWrite(LED_PIN, LED_OFF);
    NimBLEDevice::startAdvertising();          // volta a anunciar: o aplicativo reconecta sozinho
  }
};

void setup() {
  loopTask = xTaskGetCurrentTaskHandle();
  pinMode(LED_PIN, OUTPUT);
  for (int i = 0; i < 6; i++) {                // três piscadas: o firmware está rodando
    digitalWrite(LED_PIN, i % 2 ? LED_OFF : LED_ON);
    delay(120);
  }
  digitalWrite(LED_PIN, LED_OFF);

  Serial.setTxBufferSize(4096);
  Serial.begin(921600);                        // no C3 (USB nativa) o valor é ignorado
  #if ARDUINO_USB_CDC_ON_BOOT
    Serial.setTxTimeoutMs(0);                  // nunca bloquear se o computador não estiver lendo
  #endif

  analogReadResolution(ADC_BITS);
  analogSetPinAttenuation(ADC_PIN, ADC_11db);  // faixa de medida de 0 a cerca de 2,5 V
  analogRead(ADC_PIN);                         // primeira leitura configura o canal

  fillInfo();
  NimBLEDevice::init("Ausculta-C3");
  NimBLEDevice::setMTU(247);
  NimBLEDevice::setPower(ESP_PWR_LVL_P9);
  NimBLEServer* server = NimBLEDevice::createServer();
  server->setCallbacks(new ServerEvents());
  NimBLEService* service = server->createService("0000ff00-0000-1000-8000-00805f9b34fb");
  chData = service->createCharacteristic("0000ff01-0000-1000-8000-00805f9b34fb", NIMBLE_PROPERTY::NOTIFY);
  chInfo = service->createCharacteristic("0000ff02-0000-1000-8000-00805f9b34fb", NIMBLE_PROPERTY::READ);
  chInfo->setValue(info, sizeof(info));
  service->start();

  NimBLEAdvertising* adv = NimBLEDevice::getAdvertising();
  adv->addServiceUUID(service->getUUID());     // o aplicativo procura por este serviço
  adv->setName("Ausculta-C3");                 // o nome vai na resposta de varredura
  adv->enableScanResponse(true);
  adv->start();

  esp_timer_create_args_t args = {};
  args.callback = &tick;
  args.dispatch_method = ESP_TIMER_TASK;
  args.name = "amostra";
  esp_timer_handle_t timer;
  esp_timer_create(&args, &timer);
  ulTaskNotifyTake(pdTRUE, 0);
  esp_timer_start_periodic(timer, 1000000 / FS);   // 250 µs
}

void loop() {
  static uint8_t pkt[2 + 2 * N_PER_PKT];
  static uint16_t n = 0;
  static uint16_t pktsSinceInfo = 0;

  // Espera o próximo instante de amostragem. "ready" > 1 significa que instantes passaram
  // sem leitura; o valor atual é repetido no lugar deles, para manter a base de tempo.
  uint32_t ready = ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(100));
  if (ready == 0) return;
  uint16_t v = (uint16_t)analogRead(ADC_PIN);
  uint32_t extra = ready - 1;
  if (extra > 8) extra = 8;
  if (missed <= 0xFFFF - extra) missed += extra; else missed = 0xFFFF;

  for (uint32_t r = 0; r <= extra; r++) {
    pkt[2 + 2 * n] = v & 0xFF;
    pkt[3 + 2 * n] = v >> 8;
    if (++n < N_PER_PKT) continue;

    n = 0;
    pkt[0] = seq & 0xFF;
    pkt[1] = seq >> 8;
    seq++;                                     // avança mesmo sem enviar: o aplicativo vê a falha como perda
    if (connected) {
      chData->setValue(pkt, sizeof(pkt));
      chData->notify();
    }
    usbFrame(0x5A, pkt, (uint8_t)sizeof(pkt));
    if (++pktsSinceInfo >= FS / N_PER_PKT) {   // uma vez por segundo
      pktsSinceInfo = 0;
      fillInfo();
      chInfo->setValue(info, sizeof(info));
      usbFrame(0x5B, info, sizeof(info));
    }
  }
}
