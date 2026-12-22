/* Brionix OmniPTT - the real web.c, settings.c and tls.c on an emulated ESP32-S3 (QEMU), with HTTPS as on the board.
   Copyright (c) 2026 Brionix, MIT License.

   QEMU has no Wi-Fi: the network is its wired one.  Radio and codec are stand-ins that deliver 50 frames of "received audio" per
   second and count what is transmitted.  test_https.py starts this program and reads the lines that begin with EVENT. */
#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs_flash.h"
#include "esp_eth.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "esp_system.h"
#include "omniptt.h"

static int s_ptt;
static bool s_power;
static volatile bool s_connected;
static audio_rx_cb_t s_cb;
static size_t s_tx;

int   radio_ptt_get(void) { return s_ptt; }
void  radio_ptt_set(int which)
{
    if (which == s_ptt) return;
    if (which) { s_tx = 0; printf("EVENT ptt=%d\n", which); } else printf("EVENT ptt=0 tx_samples=%u\n", (unsigned)s_tx);
    s_ptt = which;
}
bool  radio_power_get(void) { return s_power; }
void  radio_power_set(bool on) { s_power = on; }
float radio_supply_volts(void) { return 12.1f; }
int   radio_board(void) { return 5; }                   /* the supply is not what is tested here */
float radio_usb_volts(void) { return 12.1f; }
void  radio_converter(unsigned duty) { (void)duty; }
int   pd_read(uint8_t reg) { (void)reg; return -1; }
bool  pd_write(uint8_t reg, uint8_t val) { (void)reg; (void)val; return false; }
float radio_current_amps(void) { return 0.07f; }
bool  radio_efuse_fault(void) { return false; }
bool  boot_button_pressed(void) { return false; }
void  led_set(int led, bool on) { (void)led; (void)on; }
bool  radio_serial_begin(uint32_t baud) { (void)baud; return true; }
void  radio_serial_end(void) { }
void  radio_serial_write(const uint8_t *data, size_t len) { (void)data; (void)len; }
size_t radio_serial_read(uint8_t *data, size_t max) { (void)data; (void)max; return 0; }
void  audio_apply_gains(void) { }
size_t audio_tx_write(const int16_t *pcm, size_t samples) { (void)pcm; s_tx += samples; return samples; }
int   audio_rx_level(void) { return 12; }
bool  audio_receiving(void) { return !s_ptt; }
bool  audio_ok(void) { return true; }
void  audio_set_rx_callback(audio_rx_cb_t cb) { s_cb = cb; }

static void fake_radio(void *arg)
{
    static int16_t frame[FRAME_SAMPLES];
    uint16_t n = 0;
    TickType_t t = xTaskGetTickCount();
    (void)arg;
    for (;;) {
        vTaskDelayUntil(&t, pdMS_TO_TICKS(20));
        for (int i = 0; i < FRAME_SAMPLES; i++) frame[i] = (int16_t)(n++ * 37);
        if (s_cb && !s_ptt) s_cb(frame, FRAME_SAMPLES);
    }
}

static void on_ip(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    const ip_event_got_ip_t *e = data;
    (void)arg; (void)base; (void)id;
    tls_set_ip(e->ip_info.ip.addr);
    s_connected = true;
}
static void network(void)
{
    esp_netif_config_t nc = ESP_NETIF_DEFAULT_ETH();
    eth_mac_config_t mc = ETH_MAC_DEFAULT_CONFIG();
    eth_phy_config_t pc = ETH_PHY_DEFAULT_CONFIG();
    esp_eth_handle_t eth = NULL;
    esp_netif_t *netif = esp_netif_new(&nc);
    pc.autonego_timeout_ms = 100;
    esp_eth_config_t ec = ETH_DEFAULT_CONFIG(esp_eth_mac_new_openeth(&mc), esp_eth_phy_new_dp83848(&pc));
    ESP_ERROR_CHECK(esp_eth_driver_install(&ec, &eth));
    ESP_ERROR_CHECK(esp_netif_attach(netif, esp_eth_new_netif_glue(eth)));
    ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_ETH_GOT_IP, on_ip, NULL));
    ESP_ERROR_CHECK(esp_eth_start(eth));
    while (!s_connected) vTaskDelay(pdMS_TO_TICKS(20));
}

void app_main(void)
{
    ESP_ERROR_CHECK(nvs_flash_init());
    ESP_ERROR_CHECK(settings_load());
    if (!g_set.pw_set) {                                /* first start; after a restart everything comes from the flash */
        strcpy(g_set.ssid, "test");
        g_set.power_control = false;
        settings_set_password("correct horse 1");
        ESP_ERROR_CHECK(settings_save());
    }
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    network();
    ESP_ERROR_CHECK(web_start());
    xTaskCreatePinnedToCore(fake_radio, "radio", 6144, NULL, 10, NULL, 1);
    printf("EVENT ready stack_left=%u\n", (unsigned)uxTaskGetStackHighWaterMark(NULL));
    for (uint32_t tick = 0; ; tick++) {
        vTaskDelay(pdMS_TO_TICKS(20));
        web_poll();
        leds_update(tick, false, true);
        if (tick % 100 == 0) printf("EVENT memory free=%u lowest=%u\n", (unsigned)esp_get_free_heap_size(), (unsigned)esp_get_minimum_free_heap_size());
    }
}
