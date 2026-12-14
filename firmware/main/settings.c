/* Brionix OmniPTT firmware - settings in NVS, device password, session token.  Copyright (c) 2026 Brionix, MIT License. */
#include <string.h>
#include <stdio.h>
#include "nvs_flash.h"
#include "nvs.h"
#include "esp_random.h"
#include "esp_log.h"
#include "mbedtls/pkcs5.h"
#include "mbedtls/md.h"
#include "omniptt.h"

#define SETTINGS_MAGIC 0x4F503035u      /* "OP05": changes whenever settings_t changes, older stored settings are then replaced by the defaults */
#define PBKDF2_ROUNDS  10000
static const char *TAG = "settings", *NS = "omniptt";
settings_t g_set;

static void defaults(void)
{
    memset(&g_set, 0, sizeof g_set);
    g_set.magic = SETTINGS_MAGIC;
    strcpy(g_set.hostname, "omniptt");
    g_set.tx_timeout_s = 120;
    g_set.rx_gain_db = 18;
    g_set.tx_atten_db = 12;
    g_set.squelch = 0;
    g_set.power_control = true;
    g_set.power_at_boot = false;
    g_set.tx_guard_s = 5;
    g_set.tx_current_ca = 55;
    g_set.prog_baud = 9600;
    g_set.prog_pace_ms = 10;
    g_set.dual_ptt = false;
}

esp_err_t settings_save(void)
{
    nvs_handle_t h;
    esp_err_t e = nvs_open(NS, NVS_READWRITE, &h);
    if (e != ESP_OK) return e;
    e = nvs_set_blob(h, "set", &g_set, sizeof g_set);
    if (e == ESP_OK) e = nvs_commit(h);
    nvs_close(h);
    return e;
}

esp_err_t settings_load(void)
{
    static settings_t tmp;
    size_t n = sizeof tmp;
    nvs_handle_t h;
    defaults();
    if (nvs_open(NS, NVS_READONLY, &h) == ESP_OK) {
        esp_err_t e = nvs_get_blob(h, "set", &tmp, &n);
        nvs_close(h);
        if (e == ESP_OK && n == sizeof tmp && tmp.magic == SETTINGS_MAGIC) { g_set = tmp; return ESP_OK; }
    }
    ESP_LOGW(TAG, "no stored settings, using defaults");
    return settings_save();
}

void settings_factory_reset(void)
{
    nvs_handle_t h;
    if (nvs_open(NS, NVS_READWRITE, &h) == ESP_OK) { nvs_erase_all(h); nvs_commit(h); nvs_close(h); }
    if (nvs_open("omniptt_tls", NVS_READWRITE, &h) == ESP_OK) { nvs_erase_all(h); nvs_commit(h); nvs_close(h); }   /* key and certificate */
}

static void hash_pw(const char *pw, const uint8_t salt[16], uint8_t out[32])
{
    mbedtls_pkcs5_pbkdf2_hmac_ext(MBEDTLS_MD_SHA256, (const unsigned char *)pw, strlen(pw), salt, 16, PBKDF2_ROUNDS, 32, out);
}

void settings_set_password(const char *pw)
{
    /* called while Wi-Fi is running, so the hardware random number generator has its entropy source */
    esp_fill_random(g_set.sess_key, sizeof g_set.sess_key);             /* new key: every existing sign-in ends */
    esp_fill_random(g_set.pw_salt, sizeof g_set.pw_salt);
    hash_pw(pw, g_set.pw_salt, g_set.pw_hash);
    g_set.pw_set = true;
}

bool settings_check_password(const char *pw)
{
    uint8_t h[32], diff = 0;
    if (!g_set.pw_set) return false;
    hash_pw(pw, g_set.pw_salt, h);
    for (int i = 0; i < 32; i++) diff |= h[i] ^ g_set.pw_hash[i];
    return diff == 0;
}

void settings_session_token(char out[65])
{
    uint8_t mac[32];
    mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), g_set.sess_key, sizeof g_set.sess_key, g_set.pw_hash, sizeof g_set.pw_hash, mac);
    for (int i = 0; i < 32; i++) sprintf(out + 2 * i, "%02x", mac[i]);
    out[64] = 0;
}
