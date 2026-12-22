/* Brionix OmniPTT firmware - start-up, Wi-Fi, main loop.  Copyright (c) 2026 Brionix, MIT License.

   Normal mode : joins the configured Wi-Fi network and serves https://<host name>.local/ (operating page, WebSocket audio).
   Setup mode  : when no network or device password is stored, opens the access point "OmniPTT-Setup-xxxx" and serves a
                 setup page on http://192.168.4.1/ .  Holding the BOOT button for 5 seconds erases the settings.            */
#include <string.h>
#include <stdio.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs_flash.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "esp_wifi.h"
#include "esp_mac.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "esp_system.h"
#include "esp_task_wdt.h"
#include "esp_ota_ops.h"
#include "mdns.h"
#include "omniptt.h"

static const char *TAG = "omniptt";
static volatile bool s_connected, s_want_connect;

static void on_event(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    if (base == WIFI_EVENT && id == WIFI_EVENT_STA_START) s_want_connect = true;
    else if (base == WIFI_EVENT && id == WIFI_EVENT_STA_DISCONNECTED) { s_connected = false; s_want_connect = true; }
    else if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) {
        ip_event_got_ip_t *e = data;
        s_connected = true;
        tls_set_ip(e->ip_info.ip.addr);
        ESP_LOGI(TAG, "connected: https://" IPSTR "/  or https://%s.local/", IP2STR(&e->ip_info.ip), g_set.hostname);
    }
}

static void wifi_common(void)
{
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_event, NULL, NULL));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(IP_EVENT, IP_EVENT_STA_GOT_IP, on_event, NULL, NULL));
}

static void wifi_station(void)
{
    wifi_config_t wc = { 0 };
    esp_netif_t *netif = esp_netif_create_default_wifi_sta();
    esp_netif_set_hostname(netif, g_set.hostname);
    wifi_common();
    strlcpy((char *)wc.sta.ssid, g_set.ssid, sizeof wc.sta.ssid);
    strlcpy((char *)wc.sta.password, g_set.wifi_pass, sizeof wc.sta.password);
    wc.sta.threshold.authmode = g_set.wifi_pass[0] ? WIFI_AUTH_WPA2_PSK : WIFI_AUTH_OPEN;
    wc.sta.pmf_cfg.capable = true;
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &wc));
    ESP_ERROR_CHECK(esp_wifi_start());
    esp_wifi_set_ps(WIFI_PS_NONE);                               /* no modem sleep: steady audio */
}

static void wifi_setup_ap(void)
{
    wifi_config_t wc = { 0 };
    uint8_t mac[6] = { 0 };
    esp_netif_create_default_wifi_ap();
    wifi_common();
    esp_read_mac(mac, ESP_MAC_WIFI_SOFTAP);
    wc.ap.ssid_len = snprintf((char *)wc.ap.ssid, sizeof wc.ap.ssid, "OmniPTT-Setup-%02X%02X", mac[4], mac[5]);
    wc.ap.channel = 6;
    wc.ap.max_connection = 2;
    wc.ap.authmode = WIFI_AUTH_OPEN;
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_AP));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_AP, &wc));
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_LOGI(TAG, "setup mode: join Wi-Fi network \"%s\" and open http://192.168.4.1/", (char *)wc.ap.ssid);
}

void app_main(void)
{
    int64_t boot_press = 0, next_connect = 0;
    uint32_t tick = 0;
    bool setup, web_ok = false, confirmed = false;

    radio_init();                                                /* first of all: transmitter and radio supply off */
    esp_err_t e = nvs_flash_init();
    if (e == ESP_ERR_NVS_NO_FREE_PAGES || e == ESP_ERR_NVS_NEW_VERSION_FOUND) { ESP_ERROR_CHECK(nvs_flash_erase()); e = nvs_flash_init(); }
    ESP_ERROR_CHECK(e);
    ESP_ERROR_CHECK(settings_load());
    supply_init();
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    ESP_LOGI(TAG, "Brionix OmniPTT firmware %s, board revision %d", FW_VERSION, radio_board());

    setup = !g_set.pw_set || !g_set.ssid[0];
    if (setup) {
        wifi_setup_ap();
        ESP_ERROR_CHECK(web_start_setup());
    } else {
        wifi_station();
        /* a new certificate should carry the device's address: wait for it, 15 s at most (first start, or another host name) */
        if (tls_missing())
            for (int i = 0; i < 750 && !s_connected; i++) {
                vTaskDelay(pdMS_TO_TICKS(20));
                if (s_want_connect && i % 150 == 0) { s_want_connect = false; esp_wifi_connect(); }
                leds_update(i, false, false);
            }
        if (audio_init() != ESP_OK) ESP_LOGE(TAG, "audio codec did not start: no audio");
        web_ok = web_start() == ESP_OK;
        if (!web_ok) ESP_LOGE(TAG, "web server did not start");
        if (mdns_init() == ESP_OK) {                             /* https://<host name>.local/ */
            mdns_hostname_set(g_set.hostname);
            mdns_instance_name_set("Brionix OmniPTT");
            mdns_service_add(NULL, "_https", "_tcp", 443, NULL, 0);
        }
        if (g_set.power_control && g_set.power_at_boot) guard_power_at_boot();   /* switched on by the supervision, once the charger has raised its voltage */
    }
    esp_task_wdt_add(NULL);

    for (;;) {
        int64_t now;
        vTaskDelay(pdMS_TO_TICKS(20));
        esp_task_wdt_reset();
        now = esp_timer_get_time();
        tick++;
        web_poll();                                              /* transmit time limits, status to the browsers */
        if (!confirmed && (setup || (s_connected && web_ok))) {  /* a new firmware is kept only once it can be reached; */
            esp_ota_mark_app_valid_cancel_rollback();            /* otherwise the next restart returns to the previous one */
            confirmed = true;
        }
        if (s_want_connect && now >= next_connect) { s_want_connect = false; next_connect = now + 3000000; esp_wifi_connect(); }   /* (re)join, at most every 3 s */
        leds_update(tick, setup, s_connected);                   /* WIFI, RAD, RX and TX lights: see leds.c */
        if (boot_button_pressed()) {
            if (!boot_press) boot_press = now;
            else if (now - boot_press > 5000000) {
                ESP_LOGW(TAG, "BOOT held: erasing settings");
                prog_stop();
                supply_stop();
                settings_factory_reset();
                esp_restart();
            }
        } else boot_press = 0;
    }
}
