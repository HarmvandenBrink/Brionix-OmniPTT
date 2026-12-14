/* Brionix OmniPTT firmware - device key and self-signed certificate, created on first start and kept in NVS.
   Copyright (c) 2026 Brionix, MIT License. */
#include <string.h>
#include <stdlib.h>
#include "nvs.h"
#include "esp_log.h"
#include "esp_random.h"
#include "mbedtls/version.h"
#include "mbedtls/pk.h"
#include "mbedtls/ecp.h"
#include "mbedtls/x509_crt.h"
#include "mbedtls/entropy.h"
#include "mbedtls/ctr_drbg.h"
#include "omniptt.h"

static const char *TAG = "tls", *NS = "omniptt_tls";
#define PEM_MAX 2048

static esp_err_t generate(char *cert, char *key)
{
    mbedtls_pk_context pk;
    mbedtls_x509write_cert crt;
    mbedtls_entropy_context entropy;
    mbedtls_ctr_drbg_context drbg;
    unsigned char serial[16];
    int r;
    mbedtls_pk_init(&pk); mbedtls_x509write_crt_init(&crt); mbedtls_entropy_init(&entropy); mbedtls_ctr_drbg_init(&drbg);
    r = mbedtls_ctr_drbg_seed(&drbg, mbedtls_entropy_func, &entropy, (const unsigned char *)"omniptt", 7);
    if (!r) r = mbedtls_pk_setup(&pk, mbedtls_pk_info_from_type(MBEDTLS_PK_ECKEY));
    if (!r) r = mbedtls_ecp_gen_key(MBEDTLS_ECP_DP_SECP256R1, mbedtls_pk_ec(pk), mbedtls_ctr_drbg_random, &drbg);
    if (!r) {
        esp_fill_random(serial, sizeof serial); serial[0] &= 0x7f; serial[0] |= 0x01;
        mbedtls_x509write_crt_set_subject_key(&crt, &pk);
        mbedtls_x509write_crt_set_issuer_key(&crt, &pk);
        mbedtls_x509write_crt_set_md_alg(&crt, MBEDTLS_MD_SHA256);
        mbedtls_x509write_crt_set_version(&crt, MBEDTLS_X509_CRT_VERSION_3);
        r = mbedtls_x509write_crt_set_subject_name(&crt, "CN=omniptt,O=Brionix OmniPTT");
    }
    if (!r) r = mbedtls_x509write_crt_set_issuer_name(&crt, "CN=omniptt,O=Brionix OmniPTT");
#if MBEDTLS_VERSION_NUMBER >= 0x03040000
    if (!r) r = mbedtls_x509write_crt_set_serial_raw(&crt, serial, sizeof serial);
#else
    if (!r) { mbedtls_mpi s; mbedtls_mpi_init(&s); r = mbedtls_mpi_read_binary(&s, serial, sizeof serial); if (!r) r = mbedtls_x509write_crt_set_serial(&crt, &s); mbedtls_mpi_free(&s); }
#endif
    if (!r) r = mbedtls_x509write_crt_set_validity(&crt, "20250101000000", "20491231235959");
    if (!r) r = mbedtls_x509write_crt_set_basic_constraints(&crt, 0, -1);
    if (!r) r = mbedtls_x509write_crt_pem(&crt, (unsigned char *)cert, PEM_MAX, mbedtls_ctr_drbg_random, &drbg);
    if (!r) r = mbedtls_pk_write_key_pem(&pk, (unsigned char *)key, PEM_MAX);
    mbedtls_x509write_crt_free(&crt); mbedtls_pk_free(&pk); mbedtls_ctr_drbg_free(&drbg); mbedtls_entropy_free(&entropy);
    if (r) { ESP_LOGE(TAG, "certificate generation failed: -0x%04x", -r); return ESP_FAIL; }
    return ESP_OK;
}

esp_err_t tls_get_cert(char **cert_pem, char **key_pem)
{
    char *cert = calloc(1, PEM_MAX), *key = calloc(1, PEM_MAX);
    nvs_handle_t h;
    size_t nc = PEM_MAX, nk = PEM_MAX;
    if (!cert || !key) { free(cert); free(key); return ESP_ERR_NO_MEM; }
    esp_err_t e = nvs_open(NS, NVS_READWRITE, &h);
    if (e != ESP_OK) { free(cert); free(key); return e; }
    if (nvs_get_str(h, "cert", cert, &nc) != ESP_OK || nvs_get_str(h, "key", key, &nk) != ESP_OK) {
        ESP_LOGI(TAG, "creating device key and certificate");
        e = generate(cert, key);
        if (e == ESP_OK) { nvs_set_str(h, "cert", cert); nvs_set_str(h, "key", key); nvs_commit(h); }
    }
    nvs_close(h);
    if (e != ESP_OK) { free(cert); free(key); return e; }
    *cert_pem = cert; *key_pem = key;
    return ESP_OK;
}
