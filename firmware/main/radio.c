/* Brionix OmniPTT firmware - PTT, radio supply (eFuse), supply voltage, radio current, lights, button and the radio's
   serial port.  Copyright (c) 2026 Brionix, MIT License. */
#include "driver/gpio.h"
#include "driver/uart.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_log.h"
#include "omniptt.h"

#define VSENSE_CHANNEL  ADC_CHANNEL_7         /* GPIO8 */
#define VSENSE_RATIO    11.0f                 /* 100k / 10k divider */
#define ISENSE_CHANNEL  ADC_CHANNEL_2         /* GPIO3 */
#define ISENSE_MV_PER_A 218.4f                /* the eFuse's monitor output: 182 uA per A (typical) into 1.2 kOhm */
#define SERIAL_PORT     UART_NUM_1
static const char *TAG = "radio";
static const gpio_num_t LED_PIN[LED_COUNT] = { PIN_LED_WIFI, PIN_LED_RADIO, PIN_LED_RX, PIN_LED_TX };
static adc_oneshot_unit_handle_t s_adc;
static adc_cali_handle_t s_cali, s_cali_i;
static bool s_have_cali, s_have_cali_i, s_power, s_serial;
static int s_ptt;                             /* 0 = off, 1 = PTT, 2 = second PTT */
static float s_izero;

static int read_mv(adc_channel_t ch, bool cal, adc_cali_handle_t h, int full_mv)      /* average of 8 conversions */
{
    int sum = 0, raw, mv = 0;
    if (!s_adc) return 0;
    for (int k = 0; k < 8; k++) { if (adc_oneshot_read(s_adc, ch, &raw) != ESP_OK) return 0; sum += raw; }
    raw = sum / 8;
    if (cal) adc_cali_raw_to_voltage(h, raw, &mv); else mv = raw * full_mv / 4095;
    return mv;
}

static void ptt_pin_as_output(void)           /* low, no pull resistors: the transistor's base resistor to ground keeps the line released */
{
    gpio_set_level(PIN_PTT, 0);
    gpio_config_t out = { .pin_bit_mask = BIT64(PIN_PTT), .mode = GPIO_MODE_OUTPUT };
    gpio_config(&out);
    gpio_set_level(PIN_PTT, 0);
}

void radio_init(void)
{
    /* outputs low before they are enabled: transmitter off, radio supply off, lights off */
    gpio_set_level(PIN_PWR_EN, 0);
    gpio_set_level(PIN_PTT2, 0);
    gpio_config_t out = { .pin_bit_mask = BIT64(PIN_PWR_EN) | BIT64(PIN_PTT2) | BIT64(PIN_LED_WIFI) | BIT64(PIN_LED_RADIO) | BIT64(PIN_LED_RX) | BIT64(PIN_LED_TX), .mode = GPIO_MODE_OUTPUT };
    ptt_pin_as_output();
    gpio_config(&out);
    gpio_set_level(PIN_PWR_EN, 0);
    gpio_set_level(PIN_PTT2, 0);
    for (int i = 0; i < LED_COUNT; i++) gpio_set_level(LED_PIN[i], 0);
    /* FLT is an open-drain output of the eFuse; the serial input idles high when a radio is connected */
    gpio_config_t in = { .pin_bit_mask = BIT64(PIN_BOOT) | BIT64(PIN_EFUSE_FLT) | BIT64(PIN_RADIO_URX), .mode = GPIO_MODE_INPUT, .pull_up_en = GPIO_PULLUP_ENABLE };
    gpio_config(&in);

    adc_oneshot_unit_init_cfg_t ucfg = { .unit_id = ADC_UNIT_1 };
    if (adc_oneshot_new_unit(&ucfg, &s_adc) != ESP_OK) { ESP_LOGE(TAG, "ADC init failed"); s_adc = NULL; return; }
    adc_oneshot_chan_cfg_t ccfg = { .atten = ADC_ATTEN_DB_6, .bitwidth = ADC_BITWIDTH_DEFAULT };            /* to 1.75 V: 19 V at the input */
    adc_oneshot_config_channel(s_adc, VSENSE_CHANNEL, &ccfg);
    adc_cali_curve_fitting_config_t cal = { .unit_id = ADC_UNIT_1, .chan = VSENSE_CHANNEL, .atten = ADC_ATTEN_DB_6, .bitwidth = ADC_BITWIDTH_DEFAULT };
    s_have_cali = adc_cali_create_scheme_curve_fitting(&cal, &s_cali) == ESP_OK;
    adc_oneshot_chan_cfg_t icfg = { .atten = ADC_ATTEN_DB_2_5, .bitwidth = ADC_BITWIDTH_DEFAULT };         /* to 1.25 V: 5.7 A */
    adc_oneshot_config_channel(s_adc, ISENSE_CHANNEL, &icfg);
    adc_cali_curve_fitting_config_t ical = { .unit_id = ADC_UNIT_1, .chan = ISENSE_CHANNEL, .atten = ADC_ATTEN_DB_2_5, .bitwidth = ADC_BITWIDTH_DEFAULT };
    s_have_cali_i = adc_cali_create_scheme_curve_fitting(&ical, &s_cali_i) == ESP_OK;
    /* the radio supply is off here, so what the converter shows now is its zero error (limited to 0.15 A) */
    s_izero = 0;
    for (int k = 0; k < 4; k++) s_izero += read_mv(ISENSE_CHANNEL, s_have_cali_i, s_cali_i, 1250) / ISENSE_MV_PER_A / 4.0f;
    if (s_izero > 0.15f) s_izero = 0.15f;
    ESP_LOGI(TAG, "supply %.1f V, current zero %.3f A", (double)radio_supply_volts(), (double)s_izero);
}

int radio_ptt_get(void) { return s_ptt; }
void radio_ptt_set(int which)
{
    /* the PTT line carries data to the radio in programming mode: no transmitting then.  The second output is for radios with
       two PTT buttons only: on other radios its contact (tip of the 3.5 mm plug) carries a supply voltage from the radio */
    if (s_serial || which < 0 || which > 2 || (which == 2 && !g_set.dual_ptt)) which = 0;
    if (which != s_ptt) {                     /* both released first: the two are never on together */
        if (!s_serial) gpio_set_level(PIN_PTT, 0);
        gpio_set_level(PIN_PTT2, 0);
        if (which == 1) gpio_set_level(PIN_PTT, 1);
        else if (which == 2) gpio_set_level(PIN_PTT2, 1);
    }
    s_ptt = which;
    gpio_set_level(PIN_LED_TX, which != 0);
}

bool radio_power_get(void) { return s_power; }
void radio_power_set(bool on)                 /* switching off and on again also releases the eFuse after it has tripped */
{
    if (!on) radio_ptt_set(0);
    s_power = on;
    gpio_set_level(PIN_PWR_EN, on);
}

float radio_supply_volts(void)
{
    return read_mv(VSENSE_CHANNEL, s_have_cali, s_cali, 1750) * VSENSE_RATIO / 1000.0f;
}

float radio_current_amps(void)
{
    float a = read_mv(ISENSE_CHANNEL, s_have_cali_i, s_cali_i, 1250) / ISENSE_MV_PER_A - s_izero;
    return a > 0 ? a : 0;
}

bool radio_efuse_fault(void) { return gpio_get_level(PIN_EFUSE_FLT) == 0; }
bool boot_button_pressed(void) { return gpio_get_level(PIN_BOOT) == 0; }
void led_set(int led, bool on) { if (led >= 0 && led < LED_COUNT) gpio_set_level(LED_PIN[led], on); }

/* ---- serial port to the radio (programming mode).  The radio's data input is its PTT line: the UART's output goes to the
   PTT pin, inverted, because the PTT transistor inverts once more.  Idle is then: pin low, transistor off, line released. */
bool radio_serial_begin(uint32_t baud)
{
    const uart_config_t cfg = { .baud_rate = (int)baud, .data_bits = UART_DATA_8_BITS, .parity = UART_PARITY_DISABLE, .stop_bits = UART_STOP_BITS_1,
                                .flow_ctrl = UART_HW_FLOWCTRL_DISABLE, .source_clk = UART_SCLK_DEFAULT };
    if (s_serial || s_ptt) return false;
    if (uart_driver_install(SERIAL_PORT, 2048, 2048, 0, NULL, 0) != ESP_OK) return false;
    /* the inversion is set before the pin is handed to the UART, so the line never sees the UART's idle level uninverted;
       received bytes are passed on after a silence of 2 character times instead of the driver's usual 10: short answers arrive sooner */
    if (uart_param_config(SERIAL_PORT, &cfg) != ESP_OK || uart_set_line_inverse(SERIAL_PORT, UART_SIGNAL_TXD_INV) != ESP_OK ||
        uart_set_rx_timeout(SERIAL_PORT, 2) != ESP_OK ||
        uart_set_pin(SERIAL_PORT, PIN_PTT, PIN_RADIO_URX, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE) != ESP_OK) {
        uart_driver_delete(SERIAL_PORT);
        ptt_pin_as_output();
        return false;
    }
    gpio_set_pull_mode(PIN_RADIO_URX, GPIO_PULLUP_ONLY);
    s_serial = true;
    return true;
}

void radio_serial_end(void)
{
    if (!s_serial) return;
    uart_wait_tx_done(SERIAL_PORT, pdMS_TO_TICKS(200));
    uart_driver_delete(SERIAL_PORT);
    ptt_pin_as_output();                      /* back to an ordinary output, low */
    s_serial = false;
}

void radio_serial_write(const uint8_t *data, size_t len) { if (s_serial && len) uart_write_bytes(SERIAL_PORT, data, len); }

size_t radio_serial_read(uint8_t *data, size_t max)
{
    size_t n = 0;
    int r;
    if (!s_serial || uart_get_buffered_data_len(SERIAL_PORT, &n) != ESP_OK || !n) return 0;
    r = uart_read_bytes(SERIAL_PORT, data, n > max ? max : n, 0);
    return r > 0 ? (size_t)r : 0;
}
