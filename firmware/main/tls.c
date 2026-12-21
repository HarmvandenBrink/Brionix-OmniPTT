/* Brionix OmniPTT firmware - the device's key and certificate, created on first start and kept in NVS.
   Copyright (c) 2026 Brionix, MIT License.

   A phone does not open the audio connection of a page whose certificate it does not trust, not even after the warning has
   been clicked away (iPhone, iPad).  So the device makes two certificates: one for an authority of its own, which can be
   installed on the phone (GET /omniptt-ca.cer), and one for the web server, signed by that authority and carrying the
   device's names.  The authority's private key exists in memory only, for the moment it takes to sign that one
   certificate: afterwards nobody, not even somebody who has the device in hands, can use an authority that a phone trusts
   to sign anything else.  The price: a new server certificate means a new authority, to be installed on the phone again.

   The dates follow what Apple asks of certificates: 825 days at most.  The device has no clock.  It takes the date from
   the browser (setup and settings pages send it), and the date this firmware was built when it has none. */
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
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
#define PEM_MAX    2048
#define DER_MAX    1024
#define DAY        86400
#define VALID_DAYS 820
static uint8_t s_ca[DER_MAX];
static size_t s_ca_len;
static uint32_t s_ip;                          /* the device's address, network byte order; 0 = not known */
static char s_names[96], s_until[12];

void tls_set_ip(uint32_t ip) { s_ip = ip; }
const uint8_t *tls_get_ca(size_t *len) { *len = s_ca_len; return s_ca; }
const char *tls_names(void) { return s_names; }
const char *tls_until(void) { return s_until; }

static int64_t build_time(void)                /* __DATE__ is "Dec 21 2026" */
{
    static const char MON[] = "JanFebMarAprMayJunJulAugSepOctNovDec";
    char m[4] = { 0 };
    int d = 1, y = 2026;
    memcpy(m, __DATE__, 3);
    sscanf(__DATE__ + 4, "%d %d", &d, &y);
    int mon = (int)(strstr(MON, m) - MON) / 3 + 1;
    y -= mon <= 2;                             /* days since 1970 of a calendar date */
    int era = y / 400, yoe = y - era * 400, doy = (153 * (mon + (mon > 2 ? -3 : 9)) + 2) / 5 + d - 1;
    return ((int64_t)era * 146097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719468) * DAY;
}
static void stamp(int64_t t, char out[15])     /* YYYYMMDDhhmmss */
{
    time_t tt = (time_t)t;
    struct tm tm;
    gmtime_r(&tt, &tm);
    strftime(out, 15, "%Y%m%d%H%M%S", &tm);
}

typedef struct { mbedtls_x509write_cert crt; mbedtls_pk_context key; } half_t;

static int begin(half_t *h, mbedtls_ctr_drbg_context *drbg, const char *from, const char *to)
{
    unsigned char serial[16];
    int r;
    r = mbedtls_pk_setup(&h->key, mbedtls_pk_info_from_type(MBEDTLS_PK_ECKEY));
    if (!r) r = mbedtls_ecp_gen_key(MBEDTLS_ECP_DP_SECP256R1, mbedtls_pk_ec(h->key), mbedtls_ctr_drbg_random, drbg);
    if (r) return r;
    esp_fill_random(serial, sizeof serial); serial[0] &= 0x7f; serial[0] |= 0x01;
    mbedtls_x509write_crt_set_subject_key(&h->crt, &h->key);
    mbedtls_x509write_crt_set_md_alg(&h->crt, MBEDTLS_MD_SHA256);
    mbedtls_x509write_crt_set_version(&h->crt, MBEDTLS_X509_CRT_VERSION_3);
#if MBEDTLS_VERSION_NUMBER >= 0x03040000
    r = mbedtls_x509write_crt_set_serial_raw(&h->crt, serial, sizeof serial);
#else
    { mbedtls_mpi s; mbedtls_mpi_init(&s); r = mbedtls_mpi_read_binary(&s, serial, sizeof serial); if (!r) r = mbedtls_x509write_crt_set_serial(&h->crt, &s); mbedtls_mpi_free(&s); }
#endif
    if (!r) r = mbedtls_x509write_crt_set_validity(&h->crt, from, to);
    return r;
}
static size_t name_list(unsigned char *out, char *text, size_t text_len)     /* the names in the certificate: DER, and as text for the settings page */
{
    char dns[2][sizeof g_set.hostname + 6];
    size_t n = 2;
    snprintf(dns[0], sizeof dns[0], "%s.local", g_set.hostname);
    snprintf(dns[1], sizeof dns[1], "%s", g_set.hostname);
    snprintf(text, text_len, "%s.local, %s", g_set.hostname, g_set.hostname);
    for (int i = 0; i < 2; i++) { size_t l = strlen(dns[i]); out[n++] = 0x82; out[n++] = (unsigned char)l; memcpy(out + n, dns[i], l); n += l; }
    if (s_ip) {
        const uint8_t *b = (const uint8_t *)&s_ip;
        size_t l = strlen(text);
        out[n++] = 0x87; out[n++] = 4; memcpy(out + n, b, 4); n += 4;
        snprintf(text + l, text_len - l, ", %u.%u.%u.%u", b[0], b[1], b[2], b[3]);
    }
    out[0] = 0x30; out[1] = (unsigned char)(n - 2);          /* 2 x (2 + 37) + 6 bytes at most: the short form of the length is enough */
    return n;
}

static esp_err_t generate(char *cert, char *key, int64_t now)
{
    static const unsigned char SERVER_AUTH[] = { 0x30, 0x0A, 0x06, 0x08, 0x2B, 0x06, 0x01, 0x05, 0x05, 0x07, 0x03, 0x01 };
    unsigned char names[128];
    char ca_name[96], srv_name[80], from[15], to[15];
    mbedtls_entropy_context entropy;
    mbedtls_ctr_drbg_context drbg;
    half_t ca, srv;
    size_t n;
    int r;
    mbedtls_x509write_crt_init(&ca.crt); mbedtls_pk_init(&ca.key); mbedtls_x509write_crt_init(&srv.crt); mbedtls_pk_init(&srv.key);
    mbedtls_entropy_init(&entropy); mbedtls_ctr_drbg_init(&drbg);
    stamp(now - DAY, from); stamp(now + VALID_DAYS * DAY, to);
    snprintf(s_until, sizeof s_until, "%.4s-%.2s-%.2s", to, to + 4, to + 6);
    /* the name shows up in the phone's list of trusted certificates; the number tells an old one from a new one */
    snprintf(ca_name, sizeof ca_name, "CN=OmniPTT %s %.4s-%.2s %04x,O=Brionix OmniPTT", g_set.hostname, from, from + 4, (unsigned)(esp_random() & 0xffff));
    snprintf(srv_name, sizeof srv_name, "CN=%s.local,O=Brionix OmniPTT", g_set.hostname);
    n = name_list(names, s_names, sizeof s_names);

    r = mbedtls_ctr_drbg_seed(&drbg, mbedtls_entropy_func, &entropy, (const unsigned char *)"omniptt", 7);
    if (!r) r = begin(&ca, &drbg, from, to);
    if (!r) r = begin(&srv, &drbg, from, to);
    mbedtls_x509write_crt_set_issuer_key(&ca.crt, &ca.key);
    mbedtls_x509write_crt_set_issuer_key(&srv.crt, &ca.key);
    if (!r) r = mbedtls_x509write_crt_set_subject_name(&ca.crt, ca_name);
    if (!r) r = mbedtls_x509write_crt_set_issuer_name(&ca.crt, ca_name);
    if (!r) r = mbedtls_x509write_crt_set_subject_name(&srv.crt, srv_name);
    if (!r) r = mbedtls_x509write_crt_set_issuer_name(&srv.crt, ca_name);
    if (!r) r = mbedtls_x509write_crt_set_basic_constraints(&ca.crt, 1, 0);
    if (!r) r = mbedtls_x509write_crt_set_basic_constraints(&srv.crt, 0, -1);
    if (!r) r = mbedtls_x509write_crt_set_key_usage(&ca.crt, MBEDTLS_X509_KU_KEY_CERT_SIGN);
    if (!r) r = mbedtls_x509write_crt_set_key_usage(&srv.crt, MBEDTLS_X509_KU_DIGITAL_SIGNATURE);
#if defined(MBEDTLS_SHA1_C)
    if (!r) r = mbedtls_x509write_crt_set_subject_key_identifier(&ca.crt);
    if (!r) r = mbedtls_x509write_crt_set_subject_key_identifier(&srv.crt);
    if (!r) r = mbedtls_x509write_crt_set_authority_key_identifier(&srv.crt);
#endif
    if (!r) r = mbedtls_x509write_crt_set_extension(&srv.crt, "\x55\x1D\x25", 3, 0, SERVER_AUTH, sizeof SERVER_AUTH);     /* extended key usage */
    if (!r) r = mbedtls_x509write_crt_set_extension(&srv.crt, "\x55\x1D\x11", 3, 0, names, n);                            /* subject alternative name */
    if (!r) { r = mbedtls_x509write_crt_der(&ca.crt, s_ca, sizeof s_ca, mbedtls_ctr_drbg_random, &drbg); if (r > 0) { s_ca_len = (size_t)r; memmove(s_ca, s_ca + sizeof s_ca - r, r); r = 0; } }      /* written at the end of the buffer */
    if (!r) r = mbedtls_x509write_crt_pem(&srv.crt, (unsigned char *)cert, PEM_MAX, mbedtls_ctr_drbg_random, &drbg);
    if (!r) r = mbedtls_pk_write_key_pem(&srv.key, (unsigned char *)key, PEM_MAX);
    mbedtls_x509write_crt_free(&ca.crt); mbedtls_x509write_crt_free(&srv.crt);
    mbedtls_pk_free(&ca.key);                                /* wipes the authority's private key: it was never stored */
    mbedtls_pk_free(&srv.key);
    mbedtls_ctr_drbg_free(&drbg); mbedtls_entropy_free(&entropy);
    if (r) { ESP_LOGE(TAG, "certificate generation failed: -0x%04x", -r); s_ca_len = 0; return ESP_FAIL; }
    return ESP_OK;
}

static bool stored(nvs_handle_t h, char *cert, char *key)    /* a complete set for the present host name? */
{
    char host[32];
    size_t nc = PEM_MAX, nk = PEM_MAX, na = sizeof s_ca, nh = sizeof host, nn = sizeof s_names, nu = sizeof s_until;
    bool ok = nvs_get_str(h, "cert", cert, &nc) == ESP_OK && nvs_get_str(h, "key", key, &nk) == ESP_OK && nvs_get_blob(h, "ca", s_ca, &na) == ESP_OK &&
              nvs_get_str(h, "host", host, &nh) == ESP_OK && nvs_get_str(h, "names", s_names, &nn) == ESP_OK && nvs_get_str(h, "until", s_until, &nu) == ESP_OK && !strcmp(host, g_set.hostname);
    s_ca_len = ok ? na : 0;
    return ok;
}

bool tls_missing(void)
{
    char *cert = calloc(1, PEM_MAX), *key = calloc(1, PEM_MAX);
    nvs_handle_t h;
    bool ok = false;
    if (cert && key && nvs_open(NS, NVS_READONLY, &h) == ESP_OK) { ok = stored(h, cert, key); nvs_close(h); }
    free(cert); free(key);
    return !ok;
}

esp_err_t tls_get_cert(char **cert_pem, char **key_pem)
{
    char *cert = calloc(1, PEM_MAX), *key = calloc(1, PEM_MAX);
    int64_t now = 0, built = build_time();
    nvs_handle_t h;
    if (!cert || !key) { free(cert); free(key); return ESP_ERR_NO_MEM; }
    esp_err_t e = nvs_open(NS, NVS_READWRITE, &h);
    if (e != ESP_OK) { free(cert); free(key); return e; }
    if (!stored(h, cert, key)) {
        if (nvs_get_i64(h, "now", &now) != ESP_OK || now < built) now = built;
        ESP_LOGI(TAG, "creating device key and certificates");
        memset(cert, 0, PEM_MAX); memset(key, 0, PEM_MAX);
        e = generate(cert, key, now);
        if (e == ESP_OK) {
            nvs_set_str(h, "cert", cert); nvs_set_str(h, "key", key); nvs_set_blob(h, "ca", s_ca, s_ca_len);
            nvs_set_str(h, "host", g_set.hostname); nvs_set_str(h, "names", s_names); nvs_set_str(h, "until", s_until);
            nvs_commit(h);
        }
    }
    nvs_close(h);
    if (e != ESP_OK) { free(cert); free(key); return e; }
    *cert_pem = cert; *key_pem = key;
    return ESP_OK;
}

void tls_set_time(int64_t now)                               /* the date for the next certificate, as the browser gives it: from this firmware's date to 20 years later */
{
    int64_t built = build_time();
    nvs_handle_t h;
    if (now < built || now > built + 7300LL * DAY || nvs_open(NS, NVS_READWRITE, &h) != ESP_OK) return;
    nvs_set_i64(h, "now", now);
    nvs_commit(h);
    nvs_close(h);
}
esp_err_t tls_forget(void)                                   /* the next start makes a new certificate */
{
    nvs_handle_t h;
    esp_err_t e = nvs_open(NS, NVS_READWRITE, &h);
    if (e != ESP_OK) return e;
    nvs_erase_key(h, "cert"); nvs_erase_key(h, "key"); nvs_erase_key(h, "ca");
    e = nvs_commit(h);
    nvs_close(h);
    return e;
}
