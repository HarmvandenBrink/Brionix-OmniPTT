/* Brionix OmniPTT firmware - ES8311 codec on I2S: receive audio from the radio, transmit audio to the radio.
   Copyright (c) 2026 Brionix, MIT License. */
#include <string.h>
#include <stdlib.h>
#include <math.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/stream_buffer.h"
#include "driver/i2s_std.h"
#include "driver/i2c.h"
#include "esp_log.h"
#include "esp_check.h"
#include "es8311.h"
#include "omniptt.h"

#define I2C_PORT       I2C_NUM_0
#define CODEC_ADDR     0x18                           /* ES8311 with its CE pin tied to ground */
#define TX_PREBUFFER   (5 * FRAME_SAMPLES * 2)        /* 100 ms queued before playing: absorbs network jitter */
#define MCLK_MULTIPLE  256
#define TX_BUFFER      (SAMPLE_RATE / 2 * 2)          /* 0.5 s of transmit audio */
static const char *TAG = "audio";
static i2s_chan_handle_t s_tx, s_rx;
static es8311_handle_t s_codec;
static StreamBufferHandle_t s_txbuf;
static audio_rx_cb_t s_cb;
static volatile float s_level;
static volatile bool s_receiving, s_ok;

void audio_set_rx_callback(audio_rx_cb_t cb) { s_cb = cb; }
int  audio_rx_level(void) { return (int)(s_level * 100.0f); }
bool audio_receiving(void) { return s_receiving; }
bool audio_ok(void) { return s_ok; }

/* The driver component sets the input amplifier to its maximum (30 dB, meant for a microphone capsule).  The radio delivers
   a line-level signal, so the gain registers are written here directly (ES8311 register map):
     0x14  bit 4 = analog input MIC1P/MIC1N, bits 3..0 = input amplifier gain in 3 dB steps
     0x16  digital gain shift (0 = none)      0x17  ADC volume, 0xBF = 0 dB
     0x32  DAC volume, 0xBF = 0 dB, 0.5 dB per step                                                                        */
static esp_err_t codec_write(uint8_t reg, uint8_t val)
{
    const uint8_t buf[2] = { reg, val };
    return i2c_master_write_to_device(I2C_PORT, CODEC_ADDR, buf, sizeof buf, pdMS_TO_TICKS(100));
}

void audio_apply_gains(void)
{
    unsigned gain = g_set.rx_gain_db > 30 ? 30 : g_set.rx_gain_db, atten = g_set.tx_atten_db > 40 ? 40 : g_set.tx_atten_db;
    if (!s_codec) return;
    codec_write(0x14, 0x10 | (gain / 3));
    codec_write(0x16, 0x00);
    codec_write(0x17, 0xBF);
    codec_write(0x32, 0xBF - 2 * atten);
}

size_t audio_tx_write(const int16_t *pcm, size_t samples)
{
    return s_txbuf ? xStreamBufferSend(s_txbuf, pcm, samples * 2, 0) / 2 : 0;       /* drops what does not fit */
}

static void audio_task(void *arg)
{
    static int16_t rx[FRAME_SAMPLES], tx[FRAME_SAMPLES];
    int hang = 0;
    bool playing = false;
    for (;;) {
        size_t got = 0;
        if (i2s_channel_read(s_rx, rx, sizeof rx, &got, pdMS_TO_TICKS(500)) != ESP_OK || got < 2) { s_ok = false; vTaskDelay(pdMS_TO_TICKS(50)); continue; }
        s_ok = true;
        size_t n = got / 2;
        double sum = 0;
        for (size_t i = 0; i < n; i++) sum += (double)rx[i] * rx[i];
        float rms = sqrtf((float)(sum / n)) / 32768.0f;
        s_level = s_level * 0.7f + rms * 0.3f;
        /* "receiving": above the threshold, with half a second of hang time */
        float thr = (g_set.squelch ? g_set.squelch : 3) / 100.0f * 0.3f;
        if (rms > thr) hang = 25; else if (hang) hang--;
        s_receiving = hang > 0 && !radio_ptt_get();
        if (s_cb && !radio_ptt_get() && (g_set.squelch == 0 || s_receiving)) s_cb(rx, n);
        /* transmit: one frame out per frame in keeps both directions in step.  This task is the only reader of the queue. */
        if (!radio_ptt_get()) {
            while (xStreamBufferReceive(s_txbuf, tx, sizeof tx, 0) > 0) { }           /* not transmitting: discard */
            playing = false;
        } else {
            if (!playing && xStreamBufferBytesAvailable(s_txbuf) >= TX_PREBUFFER) playing = true;
            if (playing) {
                size_t have = xStreamBufferReceive(s_txbuf, tx, sizeof tx, 0), done = 0;
                if (have) i2s_channel_write(s_tx, tx, have, &done, pdMS_TO_TICKS(100));
                else playing = false;                                                  /* ran dry: fill up again first */
            }
        }
    }
}

esp_err_t audio_init(void)
{
    s_txbuf = xStreamBufferCreate(TX_BUFFER, 2);
    ESP_RETURN_ON_FALSE(s_txbuf, ESP_ERR_NO_MEM, TAG, "no memory");

    const i2c_config_t i2c_cfg = {
        .mode = I2C_MODE_MASTER, .sda_io_num = PIN_I2C_SDA, .scl_io_num = PIN_I2C_SCL,
        .sda_pullup_en = GPIO_PULLUP_ENABLE, .scl_pullup_en = GPIO_PULLUP_ENABLE, .master.clk_speed = 100000,
    };
    ESP_RETURN_ON_ERROR(i2c_param_config(I2C_PORT, &i2c_cfg), TAG, "i2c config");
    ESP_RETURN_ON_ERROR(i2c_driver_install(I2C_PORT, I2C_MODE_MASTER, 0, 0, 0), TAG, "i2c install");

    i2s_chan_config_t chan_cfg = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_MASTER);
    chan_cfg.auto_clear = true;                         /* silence instead of repeated data when nothing is written */
    ESP_RETURN_ON_ERROR(i2s_new_channel(&chan_cfg, &s_tx, &s_rx), TAG, "i2s channel");
    i2s_std_config_t std_cfg = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(SAMPLE_RATE),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO),
        .gpio_cfg = { .mclk = PIN_I2S_MCLK, .bclk = PIN_I2S_BCLK, .ws = PIN_I2S_WS, .dout = PIN_I2S_DOUT, .din = PIN_I2S_DIN },
    };
    std_cfg.clk_cfg.mclk_multiple = MCLK_MULTIPLE;
    ESP_RETURN_ON_ERROR(i2s_channel_init_std_mode(s_tx, &std_cfg), TAG, "i2s tx");
    ESP_RETURN_ON_ERROR(i2s_channel_init_std_mode(s_rx, &std_cfg), TAG, "i2s rx");
    ESP_RETURN_ON_ERROR(i2s_channel_enable(s_tx), TAG, "i2s tx enable");
    ESP_RETURN_ON_ERROR(i2s_channel_enable(s_rx), TAG, "i2s rx enable");

    s_codec = es8311_create(I2C_PORT, ES8311_ADDRRES_0);          /* = CODEC_ADDR */
    ESP_RETURN_ON_FALSE(s_codec, ESP_FAIL, TAG, "es8311 create");
    const es8311_clock_config_t clk = {
        .mclk_inverted = false, .sclk_inverted = false, .mclk_from_mclk_pin = true,
        .mclk_frequency = SAMPLE_RATE * MCLK_MULTIPLE, .sample_frequency = SAMPLE_RATE,
    };
    ESP_RETURN_ON_ERROR(es8311_init(s_codec, &clk, ES8311_RESOLUTION_16, ES8311_RESOLUTION_16), TAG, "es8311 init (codec not answering on I2C?)");
    ESP_RETURN_ON_ERROR(es8311_sample_frequency_config(s_codec, SAMPLE_RATE * MCLK_MULTIPLE, SAMPLE_RATE), TAG, "es8311 sample rate");
    ESP_RETURN_ON_ERROR(es8311_microphone_config(s_codec, false), TAG, "es8311 input");
    audio_apply_gains();

    xTaskCreatePinnedToCore(audio_task, "audio", 6144, NULL, 10, NULL, 1);
    return ESP_OK;
}
