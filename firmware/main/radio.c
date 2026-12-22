/* Brionix OmniPTT firmware - PTT, radio supply (converter and eFuse), USB-C controller, voltages, radio current, lights, button and
   the radio's serial port.  Copyright (c) 2026 Brionix, MIT License. */
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "driver/i2c.h"                       /* the older driver, because the codec's component uses it: the two cannot be mixed */
#include "driver/ledc.h"
#include "driver/uart.h"
#include "esp_rom_sys.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_log.h"
#include "omniptt.h"

#define VSENSE_CHANNEL  ADC_CHANNEL_7         /* GPIO8 */
#define VSENSE_RATIO    11.0f                 /* 100k / 10k divider */
#define ISENSE_CHANNEL  ADC_CHANNEL_2         /* GPIO3 */
#define ISENSE_UA_PER_A 182.0f                /* the eFuse's monitor output (typical), into 1 kOhm; 1.2 kOhm on board revision 5 */
#define USB_CHANNEL     ADC_CHANNEL_1         /* GPIO2.  All three on the first converter: the Wi-Fi driver keeps the second one for itself */
#define SERIAL_PORT     UART_NUM_1
#define PD_PORT         I2C_NUM_1             /* the codec has the first one */
#define PD_TIMEOUT      pdMS_TO_TICKS(20)
#define SET_CHANNEL     LEDC_CHANNEL_0
static const char *TAG = "radio";
static const gpio_num_t LED_PIN[LED_COUNT] = { PIN_LED_WIFI, PIN_LED_RADIO, PIN_LED_RX, PIN_LED_TX };
static adc_oneshot_unit_handle_t s_adc;
static adc_cali_handle_t s_cali, s_cali_i, s_cali_u;
static bool s_have_cali, s_have_cali_i, s_have_cali_u, s_power, s_serial;
static int s_ptt;                             /* 0 = off, 1 = PTT, 2 = second PTT */
static int s_board = 5;
static uint8_t s_pd;                          /* address of the USB-C controller, 0 = none */
static float s_izero, s_mv_per_a;

static int read_mv(adc_channel_t ch, bool cal, adc_cali_handle_t h, int full_mv)      /* average of 8 conversions */
{
    int sum = 0, raw, mv = 0;
    if (!s_adc) return 0;
    for (int k = 0; k < 8; k++) { if (adc_oneshot_read(s_adc, ch, &raw) != ESP_OK) return 0; sum += raw; }
    raw = sum / 8;
    if (cal) adc_cali_raw_to_voltage(h, raw, &mv); else mv = raw * full_mv / 4095;
    return mv;
}

static bool adc_channel(adc_channel_t ch, adc_atten_t atten, adc_cali_handle_t *cal)
{
    adc_oneshot_chan_cfg_t cfg = { .atten = atten, .bitwidth = ADC_BITWIDTH_DEFAULT };
    adc_cali_curve_fitting_config_t cc = { .unit_id = ADC_UNIT_1, .chan = ch, .atten = atten, .bitwidth = ADC_BITWIDTH_DEFAULT };
    adc_oneshot_config_channel(s_adc, ch, &cfg);
    return adc_cali_create_scheme_curve_fitting(&cc, cal) == ESP_OK;
}

/* Which board is this?  On revision 6 the pin that sets the converter has 10 uF behind 330 Ohm, on revision 5 it is not connected.  So: high for
   15 ms (which also keeps the converter still), let go with a weak pull to ground, look a moment later.  A capacitor holds the level. */
static int board_revision(void)
{
    gpio_config_t pin = { .pin_bit_mask = BIT64(PIN_VSET), .mode = GPIO_MODE_OUTPUT };
    int held;
    gpio_set_level(PIN_VSET, 1);
    gpio_config(&pin);
    gpio_set_level(PIN_VSET, 1);
    vTaskDelay(pdMS_TO_TICKS(15));
    pin.mode = GPIO_MODE_INPUT; pin.pull_down_en = GPIO_PULLDOWN_ENABLE;
    gpio_config(&pin);
    esp_rom_delay_us(300);
    held = gpio_get_level(PIN_VSET);
    gpio_set_pull_mode(PIN_VSET, GPIO_FLOATING);
    return held ? 6 : 5;
}

/* ---- revision 6: setting of the converter (PWM, 78 kHz, filtered on the board) and the USB-C controller on the bus of socket J3 */
static void converter_init(void)
{
    const ledc_timer_config_t t = { .speed_mode = LEDC_LOW_SPEED_MODE, .duty_resolution = LEDC_TIMER_10_BIT, .timer_num = LEDC_TIMER_0, .freq_hz = 78125, .clk_cfg = LEDC_AUTO_CLK };
    const ledc_channel_config_t c = { .gpio_num = PIN_VSET, .speed_mode = LEDC_LOW_SPEED_MODE, .channel = SET_CHANNEL, .timer_sel = LEDC_TIMER_0, .duty = CONVERTER_STOP };
    if (ledc_timer_config(&t) != ESP_OK || ledc_channel_config(&c) != ESP_OK) ESP_LOGE(TAG, "converter: PWM did not start");
}
void radio_converter(unsigned duty)
{
    if (s_board < 6) return;
    ledc_set_duty(LEDC_LOW_SPEED_MODE, SET_CHANNEL, duty > CONVERTER_STOP ? CONVERTER_STOP : duty);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, SET_CHANNEL);
}

static void pd_init(void)
{
    /* 50 kHz: the controller's pull-ups (about 10 kOhm) have to charge the filters of the socket */
    const i2c_config_t cfg = { .mode = I2C_MODE_MASTER, .sda_io_num = PIN_EXP_SDA, .scl_io_num = PIN_EXP_SCL, .sda_pullup_en = true, .scl_pullup_en = true, .master.clk_speed = 50000 };
    uint8_t reg = 0x09, val;
    if (i2c_param_config(PD_PORT, &cfg) != ESP_OK || i2c_driver_install(PD_PORT, I2C_MODE_MASTER, 0, 0, 0) != ESP_OK) return;
    for (int k = 0; k < 6 && !s_pd; k++)
        if (i2c_master_write_read_device(PD_PORT, 0x22 + (k & 1), &reg, 1, &val, 1, PD_TIMEOUT) == ESP_OK) s_pd = 0x22 + (k & 1);
}
int pd_read(uint8_t reg)
{
    uint8_t val;
    return s_pd && i2c_master_write_read_device(PD_PORT, s_pd, &reg, 1, &val, 1, PD_TIMEOUT) == ESP_OK ? val : -1;
}
bool pd_write(uint8_t reg, uint8_t val)
{
    const uint8_t b[2] = { reg, val };
    if (!s_pd || reg != 0x0A || val < 1 || val > 4) return false;      /* only the request for a voltage, and never more than 20 V */
    ESP_LOGI(TAG, "asking the charger for %d V", (const int[]){ 9, 12, 15, 20 }[val - 1]);
    return i2c_master_write_to_device(PD_PORT, s_pd, b, sizeof b, PD_TIMEOUT) == ESP_OK;
}
int radio_board(void) { return s_board; }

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

    s_board = board_revision();
    s_mv_per_a = ISENSE_UA_PER_A * (s_board >= 6 ? 1.0f : 1.2f);
    if (s_board >= 6) { converter_init(); pd_init(); }

    adc_oneshot_unit_init_cfg_t ucfg = { .unit_id = ADC_UNIT_1 };
    if (adc_oneshot_new_unit(&ucfg, &s_adc) != ESP_OK) { ESP_LOGE(TAG, "ADC init failed"); s_adc = NULL; return; }
    s_have_cali = adc_channel(VSENSE_CHANNEL, ADC_ATTEN_DB_6, &s_cali);              /* to 1.75 V: 19 V ahead of the eFuse */
    s_have_cali_i = adc_channel(ISENSE_CHANNEL, ADC_ATTEN_DB_2_5, &s_cali_i);        /* to 1.25 V: 6.9 A (revision 5: 5.7 A) */
    if (s_board >= 6) s_have_cali_u = adc_channel(USB_CHANNEL, ADC_ATTEN_DB_12, &s_cali_u);      /* to 3.1 V: 34 V */
    /* the radio supply is off here, so what the converter shows now is its zero error (limited to 0.15 A) */
    s_izero = 0;
    for (int k = 0; k < 4; k++) s_izero += read_mv(ISENSE_CHANNEL, s_have_cali_i, s_cali_i, 1250) / s_mv_per_a / 4.0f;
    if (s_izero > 0.15f) s_izero = 0.15f;
    if (s_board >= 6) ESP_LOGI(TAG, "USB-C %.1f V, controller %s", (double)radio_usb_volts(), s_pd ? "found" : "does not answer");
    ESP_LOGI(TAG, "radio supply %.1f V, current zero %.3f A", (double)radio_supply_volts(), (double)s_izero);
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

float radio_usb_volts(void)
{
    return read_mv(USB_CHANNEL, s_have_cali_u, s_cali_u, 3100) * VSENSE_RATIO / 1000.0f;
}

float radio_current_amps(void)
{
    float a = read_mv(ISENSE_CHANNEL, s_have_cali_i, s_cali_i, 1250) / s_mv_per_a - s_izero;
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
