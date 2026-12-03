/* =====================================================================================
   AUSCULTA — firmware do estetoscópio digital
   Placa: ESP32-C3 Super Mini        Conversor: ADS1115 (I2C, 16 bits)
   Projeto acadêmico, Engenharia Elétrica, UFMG. Não é dispositivo médico.

   O QUE ESTE PROGRAMA FAZ
   Lê o conversor analógico-digital e envia os valores crus, por Bluetooth (BLE) e pela
   porta USB ao mesmo tempo. Nada é filtrado nem calculado aqui: todo o processamento
   fica no aplicativo web. Motivo: o firmware fica pequeno e previsível, e qualquer
   ajuste de filtro ou de análise é feito sem regravar a placa.

   COMO GRAVAR (Arduino IDE 2.x)
     1. Gerenciador de placas: instalar "esp32" (Espressif), versão 3.x.
     2. Gerenciador de bibliotecas: instalar "NimBLE-Arduino" (h2zero), versão 2.x.
     3. Ferramentas > Placa: "ESP32C3 Dev Module".
        Ferramentas > USB CDC On Boot: "Enabled"  (necessário para o envio por USB).
     4. Carregar. Se a placa não entrar em modo de gravação, segure BOOT, aperte RESET,
        solte BOOT e carregue de novo.

   LIGAÇÃO DO ADS1115
     VDD  -> 3V3          GND  -> GND          ADDR -> GND (endereço 0x48)
     SDA  -> GPIO5        SCL  -> GPIO6        ALERT/RDY -> GPIO7  (obrigatório)
     AIN0 <- saída do condicionamento analógico, polarizada em VDD/2 (cerca de 1,65 V)

   PROTOCOLO (little-endian), igual ao que o aplicativo espera
     Serviço BLE  0000ff00-0000-1000-8000-00805f9b34fb     Nome: Ausculta-C3
     DATA  ff01 (Notify)  [seq u16][N amostras u16]
     INFO  ff02 (Read)    [taxa u32][bits u8][flags u8][N u8][versão u8]
                          flags bit0 = 1 se as amostras forem int16 com sinal
     Quadro USB           A5 5A len payload xor   (payload = pacote DATA)
                          A5 5B 08  payload xor   (payload = INFO, 1 vez por segundo)
                          xor = ou-exclusivo de todos os bytes do payload

   ESTADO: este código ainda não foi compilado nem testado em placa. Ao ligar pela
   primeira vez, siga a lista de verificação de docs/ausculta_documentacao.pdf.
   ===================================================================================== */

#include <NimBLEDevice.h>
#include <Wire.h>

/* =====================================================================================
   CONFIGURAÇÃO
   ===================================================================================== */

#define LED_PIN     8     // LED da placa (acende em nível baixo): aceso = celular conectado
#define USB_STREAM  1     // 1 = envia também pela porta USB (para o Chrome/Edge do computador)

// Fonte das amostras: escolha UMA
#define ADC_ADS1115 1     // ADS1115 por I2C, 860 amostras/s (padrão do projeto)
#define ADC_INTERNO 2     // ADC do próprio ESP32-C3, 12 bits, 4000 amostras/s
#define ADC_FONTE   ADC_ADS1115

#if ADC_FONTE == ADC_ADS1115
  /* 860 amostras/s é o máximo do ADS1115. Consequências, tratadas no aplicativo e no
     circuito:
       - o app enxerga até cerca de 390 Hz (45 % de 860);
       - o passa-baixas analógico deve cortar em cerca de 350 Hz, e não em 1 kHz, para que
         o que está acima de 430 Hz não rebata para dentro da banda (aliasing);
       - a taxa real pode desviar até ±10 % de 860 (datasheet); o app mede a taxa
         verdadeira e se corrige sozinho.                                                 */
  #define FS         860          // taxa nominal, amostras por segundo
  #define N_PER_PKT  43           // amostras por pacote: 20 pacotes por segundo
  #define ADS_ADDR   0x48
  #define ADS_SDA    5
  #define ADS_SCL    6
  #define ADS_RDY    7
  /* Registrador de configuração 0x42E0:
       MUX  = 100  AIN0 em relação ao GND (modo simples)
       PGA  = 001  fundo de escala ±4,096 V (cobre 0 a 3,3 V)
       MODE = 0    conversão contínua
       DR   = 111  860 amostras/s
       COMP_QUE = 00  habilita o pino ALERT/RDY
     Em modo simples só existe a metade positiva da escala: valores de 0 a 32767, ou
     seja, 15 bits úteis. É isso que o INFO declara.                                      */
  #define ADS_CFG    0x42E0
  #define ADC_BITS   15
#else
  /* ADC interno: 4000 amostras/s cobrem a banda inteira do pulmão com o passa-baixas de
     1 kHz, ao custo de 12 bits em vez de 15. Usar só o ADC1 (GPIO0 a GPIO4): o ADC2 não
     funciona com o rádio ligado.                                                         */
  #define FS         4000
  #define N_PER_PKT  120          // 2 + 120*2 = 242 bytes, cabe no MTU de 247
  #define ADC_PIN    0
  #define ADC_BITS   12
#endif

/* =====================================================================================
   VARIÁVEIS
   ===================================================================================== */

static NimBLECharacteristic* chData = nullptr;
static volatile bool connected = false;
static TaskHandle_t loopTask = nullptr;
static uint16_t seq = 0;                       // contador de pacotes: o app usa para medir perdas

static const uint8_t INFO[8] = {
  (uint8_t)(FS & 0xFF), (uint8_t)((FS >> 8) & 0xFF), (uint8_t)((FS >> 16) & 0xFF), 0,   // taxa (u32)
  ADC_BITS,                                                                              // bits
  0,                                                                                     // flags: amostras sem sinal
  N_PER_PKT,                                                                             // amostras por pacote
  4                                                                                      // versão do firmware
};

/* =====================================================================================
   LEITURA DO ADC
   ===================================================================================== */

#if ADC_FONTE == ADC_ADS1115

static void adsWrite(uint8_t reg, uint16_t value) {
  Wire.beginTransmission(ADS_ADDR);
  Wire.write(reg);
  Wire.write(value >> 8);
  Wire.write(value & 0xFF);
  Wire.endTransmission();
}

/* O ADS1115 pulsa o pino ALERT/RDY ao terminar cada conversão. A interrupção acorda a
   tarefa principal, que então lê o valor. Assim quem marca o tempo é o próprio conversor
   (não há amostra repetida nem pulada) e o processador dorme entre uma amostra e outra,
   deixando tempo para a pilha Bluetooth.                                                 */
static void IRAM_ATTR adsIsr() {
  BaseType_t woke = pdFALSE;
  vTaskNotifyGiveFromISR(loopTask, &woke);
  if (woke) portYIELD_FROM_ISR();
}

static void adcBegin() {
  Wire.begin(ADS_SDA, ADS_SCL, 400000);        // I2C rápido: a leitura leva cerca de 0,1 ms
  adsWrite(0x02, 0x0000);                      // Lo_thresh com bit mais alto 0  } esta combinação faz o
  adsWrite(0x03, 0x8000);                      // Hi_thresh com bit mais alto 1  } pino sinalizar "conversão pronta"
  adsWrite(0x01, ADS_CFG);
  Wire.beginTransmission(ADS_ADDR);            // deixa o ponteiro no registrador de conversão:
  Wire.write(0x00);                            // daí em diante cada leitura são só 2 bytes
  Wire.endTransmission();
  pinMode(ADS_RDY, INPUT_PULLUP);              // ALERT/RDY é dreno aberto
  attachInterrupt(digitalPinToInterrupt(ADS_RDY), adsIsr, FALLING);
}

/* Espera a próxima conversão e a devolve. Retorna false se o ADC não responder em 100 ms
   (fio solto, por exemplo); nesse caso nenhuma amostra é inventada.                      */
static bool adcRead(uint16_t* out) {
  if (ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(100)) == 0) return false;
  if (Wire.requestFrom(ADS_ADDR, 2) != 2) return false;
  int16_t v = (int16_t)((Wire.read() << 8) | Wire.read());
  *out = v < 0 ? 0 : (uint16_t)v;              // modo simples: valores negativos são só ruído em torno de 0 V
  return true;
}

#else  // ADC interno

static void adcBegin() {
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);              // faixa de cerca de 0 a 2,5 V: polarizar o sinal em 1,25 V
}

static bool adcRead(uint16_t* out) {
  static uint32_t tNext = micros();
  while ((int32_t)(micros() - tNext) < 0) {}   // período fixo de 250 µs
  tNext += 1000000UL / FS;
  *out = analogRead(ADC_PIN);
  return true;
}

#endif

/* =====================================================================================
   ENVIO
   ===================================================================================== */

#if USB_STREAM
/* Só escreve se o quadro inteiro couber na fila da USB. Sem computador lendo, o quadro é
   descartado: a amostragem nunca fica parada esperando a porta.                          */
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
  void onConnect(NimBLEServer* server, NimBLEConnInfo& info) override {
    connected = true;
    // Intervalo de conexão de 7,5 a 15 ms, sem latência, tempo limite de 2 s: dá vazão de sobra para 20 pacotes/s
    server->updateConnParams(info.getConnHandle(), 6, 12, 0, 200);
    digitalWrite(LED_PIN, LOW);
  }
  void onDisconnect(NimBLEServer* server, NimBLEConnInfo& info, int reason) override {
    connected = false;
    digitalWrite(LED_PIN, HIGH);
    NimBLEDevice::startAdvertising();          // volta a anunciar: o app reconecta sozinho
  }
};

/* =====================================================================================
   PARTIDA E LAÇO PRINCIPAL
   ===================================================================================== */

void setup() {
  loopTask = xTaskGetCurrentTaskHandle();
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, HIGH);

#if USB_STREAM
  Serial.setTxBufferSize(2048);
  Serial.begin(921600);                        // USB nativa: o valor da taxa é ignorado
  Serial.setTxTimeoutMs(0);                    // nunca bloquear se o computador não estiver lendo
#endif

  NimBLEDevice::init("Ausculta-C3");
  NimBLEDevice::setMTU(247);
  NimBLEDevice::setPower(ESP_PWR_LVL_P9);
  NimBLEServer* server = NimBLEDevice::createServer();
  server->setCallbacks(new ServerEvents());
  NimBLEService* service = server->createService("0000ff00-0000-1000-8000-00805f9b34fb");
  chData = service->createCharacteristic("0000ff01-0000-1000-8000-00805f9b34fb", NIMBLE_PROPERTY::NOTIFY);
  NimBLECharacteristic* chInfo =
      service->createCharacteristic("0000ff02-0000-1000-8000-00805f9b34fb", NIMBLE_PROPERTY::READ);
  chInfo->setValue(INFO, sizeof(INFO));
  service->start();

  NimBLEAdvertising* adv = NimBLEDevice::getAdvertising();
  adv->addServiceUUID(service->getUUID());     // o app procura por este serviço: ele precisa estar no anúncio
  adv->setName("Ausculta-C3");                 // o nome vai na resposta de varredura (não cabe junto do UUID)
  adv->enableScanResponse(true);
  adv->start();

  adcBegin();                                  // por último: a partir daqui as interrupções do ADC começam
}

void loop() {
  static uint8_t pkt[2 + 2 * N_PER_PKT];
  static uint16_t n = 0;
  static uint16_t pktsSinceInfo = 0;

  uint16_t v;
  if (!adcRead(&v)) return;                    // sem conversão nova: tenta de novo

  pkt[2 + 2 * n] = v & 0xFF;
  pkt[3 + 2 * n] = v >> 8;
  if (++n < N_PER_PKT) return;

  // Pacote completo
  n = 0;
  pkt[0] = seq & 0xFF;
  pkt[1] = seq >> 8;
  seq++;                                       // avança mesmo sem enviar: o app enxerga a falha como perda
  if (connected) {
    chData->setValue(pkt, sizeof(pkt));
    chData->notify();
  }
#if USB_STREAM
  usbFrame(0x5A, pkt, sizeof(pkt));
  if (++pktsSinceInfo >= FS / N_PER_PKT) {     // uma vez por segundo
    pktsSinceInfo = 0;
    usbFrame(0x5B, INFO, sizeof(INFO));
  }
#endif
}
