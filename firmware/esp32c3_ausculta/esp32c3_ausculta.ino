/* =====================================================================================
   AUSCULTA — firmware do estetoscópio digital
   Placa: ESP32-C3 Super Mini (ou ESP32 DevKit)   Conversor: ADS1015 ou ADS1115 (I2C)
   Projeto acadêmico, Engenharia Elétrica, UFMG. Não é dispositivo médico.

   O QUE ESTE PROGRAMA FAZ
   Lê o conversor analógico-digital e envia os valores crus, por Bluetooth (BLE) e pela
   porta USB ao mesmo tempo. Nada é filtrado nem calculado aqui: todo o processamento
   fica no aplicativo web. Motivo: o firmware fica pequeno e previsível, e qualquer
   ajuste de filtro ou de análise é feito sem regravar a placa.

   ADS1015 OU ADS1115: DETECÇÃO AUTOMÁTICA
   Os dois chips têm a mesma pinagem, o mesmo endereço e os mesmos registradores, e os
   módulos vendidos trazem a mesma placa ("GY-ADS1115/ADS1015") com qualquer um dos dois.
   Não existe registrador de identificação. A diferença é a velocidade: com o mesmo
   código de taxa máxima, o ADS1015 entrega 3300 conversões por segundo e o ADS1115, 860.
   Na partida, o firmware conta os pulsos do pino ALERT/RDY durante 250 ms e decide:
       cerca de 3300 por segundo -> ADS1015: 12 bits, banda do app até 1 kHz
       cerca de  860 por segundo -> ADS1115: 16 bits, banda do app até 387 Hz
   O resultado vai no INFO, e o aplicativo se configura sozinho.
   Para conferir no chip: marcação "BRPI" = ADS1015; "BOGI" = ADS1115.

   COMO GRAVAR (Arduino IDE 2.x)
     1. Gerenciador de placas: instalar "esp32" (Espressif), versão 3.x.
     2. Gerenciador de bibliotecas: instalar "NimBLE-Arduino" (h2zero), versão 2.x.
     3. Ferramentas > Placa: "ESP32C3 Dev Module" (ou "ESP32 Dev Module" no DevKit).
        No C3: Ferramentas > USB CDC On Boot: "Enabled" (necessário para o envio por USB).
     4. Carregar. Se a placa não entrar em modo de gravação, segure BOOT, aperte RESET,
        solte BOOT e carregue de novo.

   LIGAÇÃO DO MÓDULO ADS                     ESP32-C3 Super Mini      ESP32 DevKit
     VDD                                     3V3                      3V3
     GND                                     GND                      GND
     SDA                                     GPIO6                    GPIO21
     SCL                                     GPIO7                    GPIO22
     ALERT/RDY (obrigatório)                 GPIO4                    GPIO19
     ADDR                                    GND (endereço 0x48)      GND
     A0  <- saída do condicionamento analógico, polarizada em VDD/2 (cerca de 1,65 V)

   LED DA PLACA
     apagado                 funcionando, sem celular conectado
     aceso                   celular conectado
     piscando sem parar      o ADC não respondeu (conferir SDA, SCL e ALERT/RDY)

   PROTOCOLO (little-endian), igual ao que o aplicativo espera
     Serviço BLE  0000ff00-0000-1000-8000-00805f9b34fb     Nome: Ausculta-C3
     DATA  ff01 (Notify)  [seq u16][N amostras u16]
     INFO  ff02 (Read)    [taxa u32][bits u8][flags u8][N u8][versão u8][perdidas u16]
                          flags bit0 = 1 se as amostras forem int16 com sinal
                          perdidas = conversões que o ESP não conseguiu ler desde a partida
     Quadro USB           A5 5A len payload xor   (payload = pacote DATA)
                          A5 5B 0A  payload xor   (payload = INFO, 1 vez por segundo)
                          xor = ou-exclusivo de todos os bytes do payload

   ESTADO: compilado e gravado em 03/12/2026 (Arduino IDE 2.3.10, placa "ESP32C3 Dev Module",
   NimBLE-Arduino 2.6.0). Ao ligar, o LED apagado indica ADS encontrado e ALERT/RDY pulsando.
   ===================================================================================== */

#include <NimBLEDevice.h>
#include <Wire.h>

/* =====================================================================================
   CONFIGURAÇÃO
   ===================================================================================== */

#define USB_STREAM  1          // 1 = envia também pela porta USB (para o Chrome/Edge do computador)
#define ADS_ADDR    0x48

#if CONFIG_IDF_TARGET_ESP32C3   // ESP32-C3 Super Mini
  // Pinos conforme as trilhas da placa do grupo (soquetes J4/J5 e J3 do guia de soldagem):
  // IO6 -> SDA, IO7 -> SCL, IO4 -> ALERT/RDY
  #define ADS_SDA   6
  #define ADS_SCL   7
  #define ADS_RDY   4
  #define LED_PIN   8
  #define LED_ON    LOW        // o LED do Super Mini acende em nível baixo
#else                           // ESP32 DevKit (WROOM)
  #define ADS_SDA   21
  #define ADS_SCL   22
  #define ADS_RDY   19
  #define LED_PIN   2
  #define LED_ON    HIGH
#endif
#define LED_OFF     (!LED_ON)

/* Registrador de configuração 0x42E0, válido para os dois chips:
     MUX  = 100  A0 em relação ao GND (modo simples)
     PGA  = 001  fundo de escala ±4,096 V (cobre 0 a 3,3 V)
     MODE = 0    conversão contínua
     DR   = 111  taxa máxima: 3300/s no ADS1015, 860/s no ADS1115
     COMP_QUE = 00  habilita o pino ALERT/RDY                                             */
#define ADS_CFG     0x42E0

#define MAX_PER_PKT 120        // 2 + 120*2 = 242 bytes, cabe no MTU de 247

/* =====================================================================================
   VARIÁVEIS
   ===================================================================================== */

static NimBLECharacteristic* chData = nullptr;
static NimBLECharacteristic* chInfo = nullptr;
static volatile bool connected = false;
static TaskHandle_t loopTask = nullptr;
static volatile uint32_t rdyPulses = 0;        // pulsos do ALERT/RDY (usado só na detecção)

static bool     isAds1015 = false;
static uint16_t fsNominal = 860;               // taxa nominal, amostras por segundo
static uint8_t  nPerPkt   = 43;                // amostras por pacote
static uint8_t  adcBits   = 15;                // bits úteis em modo simples
static uint16_t seq       = 0;                 // contador de pacotes: o app mede perdas com ele
static uint16_t missed    = 0;                 // conversões não lidas a tempo
static uint8_t  info[10];

static void fillInfo() {
  info[0] = fsNominal & 0xFF;  info[1] = fsNominal >> 8;  info[2] = 0;  info[3] = 0;
  info[4] = adcBits;
  info[5] = 0;                 // flags: amostras sem sinal
  info[6] = nPerPkt;
  info[7] = 5;                 // versão do firmware
  info[8] = missed & 0xFF;     info[9] = missed >> 8;
}

/* =====================================================================================
   LEITURA DO ADC
   ===================================================================================== */

static void adsWrite(uint8_t reg, uint16_t value) {
  Wire.beginTransmission(ADS_ADDR);
  Wire.write(reg);
  Wire.write(value >> 8);
  Wire.write(value & 0xFF);
  Wire.endTransmission();
}

/* O ADS pulsa o pino ALERT/RDY ao terminar cada conversão. A interrupção acorda a tarefa
   principal, que então lê o valor. Assim quem marca o tempo é o próprio conversor e o
   processador dorme entre uma amostra e outra, deixando tempo para a pilha Bluetooth.    */
static void IRAM_ATTR adsIsr() {
  rdyPulses = rdyPulses + 1;
  BaseType_t woke = pdFALSE;
  vTaskNotifyGiveFromISR(loopTask, &woke);
  if (woke) portYIELD_FROM_ISR();
}

/* Configura o ADC e descobre qual chip está ligado, pela taxa de conversão medida.
   Devolve false se não houver pulsos (ADC ausente ou ALERT/RDY desligado).               */
static bool adcBegin() {
  Wire.begin(ADS_SDA, ADS_SCL, 400000);        // I2C rápido: cada leitura leva cerca de 0,1 ms
  adsWrite(0x02, 0x0000);                      // Lo_thresh com bit mais alto 0  } esta combinação faz o
  adsWrite(0x03, 0x8000);                      // Hi_thresh com bit mais alto 1  } pino sinalizar "conversão pronta"
  adsWrite(0x01, ADS_CFG);
  Wire.beginTransmission(ADS_ADDR);            // deixa o ponteiro no registrador de conversão:
  Wire.write(0x00);                            // daí em diante cada leitura são só 2 bytes
  Wire.endTransmission();
  pinMode(ADS_RDY, INPUT_PULLUP);              // ALERT/RDY é dreno aberto
  attachInterrupt(digitalPinToInterrupt(ADS_RDY), adsIsr, FALLING);

  delay(50);                                   // deixa a conversão contínua estabilizar
  uint32_t before = rdyPulses;
  delay(250);
  uint32_t perSecond = (rdyPulses - before) * 4;
  ulTaskNotifyTake(pdTRUE, 0);                 // descarta os avisos acumulados durante a medida

  if (perSecond < 400) return false;
  /* Limiar em 1800/s: bem acima do máximo do ADS1115 (860 + 10 % = 946) e bem abaixo do
     mínimo do ADS1015 (3300 - 10 % = 2970).                                              */
  isAds1015 = perSecond > 1800;
  if (isAds1015) { fsNominal = 3300; nPerPkt = 120; adcBits = 11; }
  else           { fsNominal = 860;  nPerPkt = 43;  adcBits = 15; }
  return true;
}

/* Espera a próxima conversão e a devolve. "extra" recebe quantas conversões anteriores
   ficaram sem leitura (o ESP estava ocupado). Retorna false se o ADC não responder em
   100 ms; nesse caso nenhuma amostra é inventada.                                        */
static bool adcRead(uint16_t* out, uint32_t* extra) {
  uint32_t ready = ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(100));
  if (ready == 0) return false;
  if (Wire.requestFrom(ADS_ADDR, 2) != 2) return false;
  int16_t v = (int16_t)((Wire.read() << 8) | Wire.read());
  if (v < 0) v = 0;                            // modo simples: negativo é só ruído em torno de 0 V
  /* ADS1115: 0 a 32767 (15 bits). ADS1015: o resultado de 12 bits vem alinhado à
     esquerda; deslocando 4 bits sobra 0 a 2047 (11 bits).                                */
  *out = isAds1015 ? (uint16_t)(v >> 4) : (uint16_t)v;
  *extra = ready - 1;
  return true;
}

/* =====================================================================================
   ENVIO
   ===================================================================================== */

#if USB_STREAM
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
#endif

class ServerEvents : public NimBLEServerCallbacks {
  void onConnect(NimBLEServer* server, NimBLEConnInfo& connInfo) override {
    connected = true;
    // Intervalo de conexão de 7,5 a 15 ms, sem latência, tempo limite de 2 s: vazão de sobra para ~28 pacotes/s
    server->updateConnParams(connInfo.getConnHandle(), 6, 12, 0, 200);
    digitalWrite(LED_PIN, LED_ON);
  }
  void onDisconnect(NimBLEServer* server, NimBLEConnInfo& connInfo, int reason) override {
    connected = false;
    digitalWrite(LED_PIN, LED_OFF);
    NimBLEDevice::startAdvertising();          // volta a anunciar: o app reconecta sozinho
  }
};

/* =====================================================================================
   PARTIDA E LAÇO PRINCIPAL
   ===================================================================================== */

void setup() {
  loopTask = xTaskGetCurrentTaskHandle();
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LED_OFF);

#if USB_STREAM
  Serial.setTxBufferSize(2048);
  Serial.begin(921600);                        // no C3 (USB nativa) o valor é ignorado; no DevKit é a taxa real
  #if ARDUINO_USB_CDC_ON_BOOT
    Serial.setTxTimeoutMs(0);                  // USB nativa: nunca bloquear se o computador não estiver lendo
  #endif
#endif

  // O ADC vem primeiro: o INFO anunciado pelo Bluetooth depende do chip detectado
  while (!adcBegin()) {
    detachInterrupt(digitalPinToInterrupt(ADS_RDY));
    for (int i = 0; i < 10; i++) {             // pisca 1 s e tenta de novo
      digitalWrite(LED_PIN, i % 2 ? LED_OFF : LED_ON);
      delay(100);
    }
  }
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
  adv->addServiceUUID(service->getUUID());     // o app procura por este serviço: ele precisa estar no anúncio
  adv->setName("Ausculta-C3");                 // o nome vai na resposta de varredura (não cabe junto do UUID)
  adv->enableScanResponse(true);
  adv->start();

  ulTaskNotifyTake(pdTRUE, 0);                 // descarta conversões acumuladas durante a partida do Bluetooth
}

void loop() {
  static uint8_t pkt[2 + 2 * MAX_PER_PKT];
  static uint16_t n = 0;
  static uint16_t pktsSinceInfo = 0;

  uint16_t v;
  uint32_t extra;
  if (!adcRead(&v, &extra)) return;            // sem conversão nova: tenta de novo

  /* Conversões não lidas a tempo: o valor atual é repetido no lugar delas, para manter a
     base de tempo (a alternativa, pular, comprimiria o sinal no tempo). O total vai no
     INFO e o aplicativo avisa quando isso acontece.                                      */
  if (extra > 8) extra = 8;
  if (missed <= 0xFFFF - extra) missed += extra; else missed = 0xFFFF;

  for (uint32_t r = 0; r <= extra; r++) {
    pkt[2 + 2 * n] = v & 0xFF;
    pkt[3 + 2 * n] = v >> 8;
    if (++n < nPerPkt) continue;

    // Pacote completo
    n = 0;
    const size_t len = 2 + 2 * (size_t)nPerPkt;
    pkt[0] = seq & 0xFF;
    pkt[1] = seq >> 8;
    seq++;                                     // avança mesmo sem enviar: o app enxerga a falha como perda
    if (connected) {
      chData->setValue(pkt, len);
      chData->notify();
    }
#if USB_STREAM
    usbFrame(0x5A, pkt, (uint8_t)len);
#endif
    if (++pktsSinceInfo >= fsNominal / nPerPkt) {   // uma vez por segundo
      pktsSinceInfo = 0;
      fillInfo();
      chInfo->setValue(info, sizeof(info));    // quem ler o INFO pelo Bluetooth vê o contador atual
#if USB_STREAM
      usbFrame(0x5B, info, sizeof(info));
#endif
    }
  }
}
