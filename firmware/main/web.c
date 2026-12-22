/* Brionix OmniPTT firmware - web server: operating page, login, settings, firmware update and the WebSocket that carries
   audio (16 kHz mono, 16-bit, both ways) and control messages.  Copyright (c) 2026 Brionix, MIT License.

   WebSocket protocol:
     binary frames  : audio samples, little-endian int16
     browser -> dev : {"type":"auth","ticket":"..."} as the first message (ticket from GET /api/ticket, see below)
                      {"type":"ptt","on":true|false}   {"type":"power","on":true|false}   {"type":"ping"}
                      {"type":"ptt","on":true,"which":2} keys the second PTT output (radios with two PTT buttons; setting dual_ptt)
     dev -> browser : {"type":"status",...}   {"type":"ptt_ack","ok":bool}   {"type":"tx_stopped","reason":"..."}
                      {"type":"power_refused","reason":"..."}
   Programming mode (the radio's serial port as a TCP port, see prog.c) is switched with POST /api/prog.                    */
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <ctype.h>
#include <stdatomic.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include "sdkconfig.h"
#include "esp_http_server.h"
#include "esp_log.h"
#include "esp_check.h"
#include "esp_timer.h"
#include "esp_system.h"
#include "esp_random.h"
#include "omniptt.h"
#if CONFIG_IDF_TARGET_LINUX              /* host test build (../host_test): same handlers on plain http, no Wi-Fi, no update */
#define HOST_TEST 1
#else
#define HOST_TEST 0
#include "esp_https_server.h"
#include "esp_wifi.h"
#include "esp_ota_ops.h"
#endif

#define EMBED(name) extern const char name##_start[] asm("_binary_" #name "_start")
EMBED(index_html); EMBED(login_html); EMBED(settings_html); EMBED(setup_html); EMBED(modem_js);

#define MAX_CLIENTS   4
#define TX_IDLE_US    2000000        /* transmitter drops when no audio arrives for this long */
#define TX_TAIL_US    250000         /* queued audio is sent out after the button is released */
#define SESSION_COOKIE "omniptt_session="        /* name of the sign-in cookie, with the equals sign */
static const char *TAG = "web";
static httpd_handle_t s_srv;
static SemaphoreHandle_t s_lock;
static int s_clients[MAX_CLIENTS] = { -1, -1, -1, -1 };
static int s_talker = -1;
static int64_t s_tx_start, s_tx_last, s_release_at, s_restart_at, s_lock_until;
static atomic_int s_pending;
static volatile bool s_force_status, s_restart;
static int s_fail_count;

static int64_t now_us(void) { return esp_timer_get_time(); }
static void lock(void) { xSemaphoreTake(s_lock, portMAX_DELAY); }
static void unlock(void) { xSemaphoreGive(s_lock); }

/* ------------------------------------------------------------------ sending to WebSocket clients
   Other tasks hand a message to the server task as one work item for all its receivers: the server's work queue is short
   (CONFIG_LWIP_UDP_RECVMBOX_SIZE entries), and one item per receiver would overflow it with several users. */
typedef struct { httpd_ws_type_t type; size_t len; int n, fds[MAX_CLIENTS]; uint8_t data[]; } job_t;

static bool writable(int fd)                                     /* room in the connection's send buffer? */
{
    fd_set w;
    struct timeval tv = { 0, 0 };
    FD_ZERO(&w);
    FD_SET(fd, &w);
    return select(fd + 1, NULL, &w, NULL, &tv) > 0;
}
static void send_job(void *arg)                                  /* runs in the server task */
{
    job_t *j = arg;
    httpd_ws_frame_t f = { .final = true, .type = j->type, .payload = j->data, .len = j->len };
    for (int i = 0; i < j->n; i++) {
        int fd = j->fds[i];
        if (httpd_ws_get_fd_info(s_srv, fd) != HTTPD_WS_CLIENT_WEBSOCKET) continue;
        /* audio for a connection that has stalled is dropped, so that one bad link cannot hold up the server and the others */
        if (j->type == HTTPD_WS_TYPE_BINARY && !writable(fd)) continue;
        if (httpd_ws_send_frame_async(s_srv, fd, &f) != ESP_OK) httpd_sess_trigger_close(s_srv, fd);
        /* a listener only receives: mark it as in use, so that when all connection slots are taken the server closes an
           idle connection and not somebody who is listening */
        else if (j->type == HTTPD_WS_TYPE_TEXT) httpd_sess_update_lru_counter(s_srv, fd);
    }
    atomic_fetch_sub(&s_pending, 1);
    free(j);
}
static void ws_send(const int *fds, int n, httpd_ws_type_t type, const void *data, size_t len)
{
    job_t *j;
    if (n <= 0 || n > MAX_CLIENTS || !(j = malloc(sizeof *j + len))) return;
    j->type = type; j->len = len; j->n = n;
    memcpy(j->fds, fds, (size_t)n * sizeof *fds);
    memcpy(j->data, data, len);
    atomic_fetch_add(&s_pending, 1);
    if (httpd_queue_work(s_srv, send_job, j) != ESP_OK) { atomic_fetch_sub(&s_pending, 1); free(j); }
}
static void send_text(int fd, const char *s) { ws_send(&fd, 1, HTTPD_WS_TYPE_TEXT, s, strlen(s)); }
static int client_list(int *fds)
{
    int n = 0;
    lock();
    for (int i = 0; i < MAX_CLIENTS; i++) if (s_clients[i] >= 0) fds[n++] = s_clients[i];
    unlock();
    return n;
}
int web_clients(void) { int fds[MAX_CLIENTS]; return s_lock ? client_list(fds) : 0; }

static void on_rx_audio(const int16_t *pcm, size_t samples)
{
    int fds[MAX_CLIENTS], n;
    if (atomic_load(&s_pending) > 16) return;                    /* the server task is behind: drop audio instead of queueing without limit */
    n = client_list(fds);
    ws_send(fds, n, HTTPD_WS_TYPE_BINARY, pcm, samples * 2);
}

static void broadcast_status(void)
{
    char buf[760], err[112] = "null", why[64];
    const char *fault = guard_fault(), *warn = guard_warning();
    int fds[MAX_CLIENTS], n = client_list(fds), rssi = 0;
    if (!n) return;
    if (!audio_ok()) strcpy(err, "\"audio codec not responding\"");
    else if (fault) snprintf(err, sizeof err, "\"%s\"", fault);
    else if (g_set.power_control && !radio_power_get() && guard_supply_low(why, sizeof why)) snprintf(err, sizeof err, "\"%s\"", why);
#if !HOST_TEST
    wifi_ap_record_t ap;
    if (esp_wifi_sta_get_ap_info(&ap) == ESP_OK) rssi = ap.rssi;
#endif
    snprintf(buf, sizeof buf, "{\"type\":\"status\",\"ptt\":%s,\"ptt_which\":%d,\"dual\":%s,\"power\":%s,\"starting\":%s,\"power_control\":%s,\"receiving\":%s,\"rx_level\":%.3f,\"tx_enabled\":%s,"
             "\"tx_timeout\":%u,\"error\":%s,\"warn\":%s%s%s,\"vin\":%.1f,\"adjustable\":%s,\"vset\":%.1f,\"vradio\":%.1f,\"iradio\":%.2f,\"rssi\":%d,\"prog\":%u,\"fw\":\"%s\"}",
             radio_ptt_get() ? "true" : "false", radio_ptt_get(), g_set.dual_ptt ? "true" : "false", radio_power_get() ? "true" : "false", supply_starting() ? "true" : "false", g_set.power_control ? "true" : "false", audio_receiving() ? "true" : "false",
             audio_rx_level() / 100.0, prog_active() ? "false" : "true", (unsigned)g_set.tx_timeout_s, err, warn ? "\"" : "", warn ? warn : "null", warn ? "\"" : "",
             (double)guard_usb_volts(), supply_adjustable() ? "true" : "false", (double)supply_target(), (double)guard_volts(), (double)guard_amps(), rssi, prog_seconds_left(), FW_VERSION);
    ws_send(fds, n, HTTPD_WS_TYPE_TEXT, buf, strlen(buf));
}

/* ------------------------------------------------------------------ transmit control (call with the lock held) */
static void stop_tx_locked(const char *reason)
{
    int t = s_talker;
    radio_ptt_set(0);
    s_talker = -1; s_release_at = 0; s_force_status = true;
    if (reason && t >= 0) {
        char msg[144];
        snprintf(msg, sizeof msg, "{\"type\":\"tx_stopped\",\"reason\":\"%s\"}", reason);
        send_text(t, msg);
    }
}

void web_poll(void)
{
    static int64_t last_status;
    int64_t now = now_us();
    const char *trip;
    if (!s_lock) return;
    lock();
    trip = guard_poll(now);                                      /* supply voltage and radio current */
    if (trip) { stop_tx_locked(trip); supply_stop(); s_force_status = true; ESP_LOGW(TAG, "%s", trip); }
    if (s_talker != -1) {
        if (s_release_at && now >= s_release_at) stop_tx_locked(NULL);
        else if (now - s_tx_start > (int64_t)g_set.tx_timeout_s * 1000000) stop_tx_locked("time limit reached");
        else if (now - s_tx_last > TX_IDLE_US) stop_tx_locked("no audio received");
    } else if (radio_ptt_get()) {
        radio_ptt_set(0);                                        /* never transmit without someone holding the button */
    }
    unlock();
    if (s_force_status || now - last_status > 500000) { last_status = now; s_force_status = false; broadcast_status(); }
    if (s_restart && !s_restart_at) s_restart_at = now + 1500000;
    if (s_restart_at && now > s_restart_at) { prog_stop(); radio_ptt_set(0); esp_restart(); }
}

/* ------------------------------------------------------------------ small HTTP helpers */
static bool form_get(const char *body, const char *key, char *out, size_t outlen)
{
    size_t kl = strlen(key);
    for (const char *p = body; p && *p; ) {
        if (!strncmp(p, key, kl) && p[kl] == '=') {
            size_t n = 0;
            p += kl + 1;
            while (*p && *p != '&' && n + 1 < outlen) {
                if (*p == '+') { out[n++] = ' '; p++; }
                else if (*p == '%' && isxdigit((unsigned char)p[1]) && isxdigit((unsigned char)p[2])) { char hx[3] = { p[1], p[2], 0 }; out[n++] = (char)strtol(hx, NULL, 16); p += 3; }
                else out[n++] = *p++;
            }
            out[n] = 0;
            return true;
        }
        p = strchr(p, '&');
        if (p) p++;
    }
    return false;
}
static int read_body(httpd_req_t *req, char *buf, size_t max)
{
    int total = req->content_len, got = 0;
    if (total <= 0 || total >= (int)max) return -1;
    while (got < total) {
        int r = httpd_req_recv(req, buf + got, total - got);
        if (r == HTTPD_SOCK_ERR_TIMEOUT) continue;
        if (r <= 0) return -1;
        got += r;
    }
    buf[got] = 0;
    return got;
}
static bool authed(httpd_req_t *req)
{
    char tok[65], *cookie;
    const char *p;
    unsigned char diff = 1;
    size_t len = httpd_req_get_hdr_value_len(req, "Cookie");
    if (!g_set.pw_set || !len || len > 2048 || !(cookie = malloc(len + 1))) return false;
    if (httpd_req_get_hdr_value_str(req, "Cookie", cookie, len + 1) == ESP_OK && (p = strstr(cookie, SESSION_COOKIE)) && strlen(p += sizeof SESSION_COOKIE - 1) >= 64) {
        settings_session_token(tok);
        diff = 0;
        for (int i = 0; i < 64; i++) diff |= (unsigned char)(p[i] ^ tok[i]);
    }
    free(cookie);
    return diff == 0;
}
static bool same_origin(httpd_req_t *req)                        /* a browser on another site must not use the session cookie */
{
    char origin[160], host[128];
    const char *o;
    if (httpd_req_get_hdr_value_str(req, "Origin", origin, sizeof origin) != ESP_OK) return true;
    if (httpd_req_get_hdr_value_str(req, "Host", host, sizeof host) != ESP_OK) return false;
    o = strstr(origin, "://");
    return o && strcmp(o + 3, host) == 0;
}
static esp_err_t redirect(httpd_req_t *req, const char *to)
{
    httpd_resp_set_status(req, "303 See Other");
    httpd_resp_set_hdr(req, "Location", to);
    return httpd_resp_send(req, NULL, 0);
}
static esp_err_t forbidden(httpd_req_t *req) { return httpd_resp_send_err(req, HTTPD_403_FORBIDDEN, "Not signed in"); }
static esp_err_t page(httpd_req_t *req, const char *html)
{
    httpd_resp_set_type(req, "text/html");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    return httpd_resp_send(req, html, HTTPD_RESP_USE_STRLEN);
}

/* ------------------------------------------------------------------ pages */
static esp_err_t h_index(httpd_req_t *req) { return authed(req) ? page(req, index_html_start) : redirect(req, "/login"); }
static esp_err_t h_login(httpd_req_t *req) { return page(req, login_html_start); }
static esp_err_t h_favicon(httpd_req_t *req) { httpd_resp_set_status(req, "204 No Content"); return httpd_resp_send(req, NULL, 0); }
static esp_err_t h_settings(httpd_req_t *req) { return authed(req) ? page(req, settings_html_start) : redirect(req, "/login"); }
static esp_err_t h_modem(httpd_req_t *req)                       /* the script with the data modes, part of the operating page */
{
    if (!authed(req)) return forbidden(req);
    httpd_resp_set_type(req, "text/javascript");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    return httpd_resp_send(req, modem_js_start, HTTPD_RESP_USE_STRLEN);
}
static esp_err_t h_ca(httpd_req_t *req)                          /* the certificate to install on a phone.  Public by nature: no sign-in needed */
{
    size_t len;
    const uint8_t *der = tls_get_ca(&len);
    if (!len) return httpd_resp_send_err(req, HTTPD_404_NOT_FOUND, "No certificate");
    httpd_resp_set_type(req, "application/x-x509-ca-cert");      /* this type makes Safari offer it as a profile */
    return httpd_resp_send(req, (const char *)der, len);
}

static esp_err_t h_login_post(httpd_req_t *req)
{
    char body[256], pw[80], tok[65], cookie[176];
    bool ok = now_us() >= s_lock_until && read_body(req, body, sizeof body) > 0 && form_get(body, "password", pw, sizeof pw) && settings_check_password(pw);
    if (!ok) {
        if (++s_fail_count >= 5) { s_fail_count = 0; s_lock_until = now_us() + 60 * 1000000LL; ESP_LOGW(TAG, "five wrong passwords: sign-in blocked for a minute"); }
        return redirect(req, "/login?failed");
    }
    s_fail_count = 0;
    settings_session_token(tok);
    snprintf(cookie, sizeof cookie, SESSION_COOKIE "%s; Path=/; Max-Age=2592000; HttpOnly; Secure; SameSite=Strict", tok);
    httpd_resp_set_hdr(req, "Set-Cookie", cookie);
    return redirect(req, "/");
}

static void json_escape(const char *in, char *out, size_t outlen)
{
    size_t n = 0;
    for (; *in && n + 3 < outlen; in++) {
        if ((unsigned char)*in < 0x20) continue;
        if (*in == '"' || *in == '\\') out[n++] = '\\';
        out[n++] = *in;
    }
    out[n] = 0;
}
static esp_err_t h_settings_get(httpd_req_t *req)
{
    char buf[780], ssid[72];
    if (!authed(req)) return forbidden(req);
    json_escape(g_set.ssid, ssid, sizeof ssid);
    snprintf(buf, sizeof buf, "{\"tx_timeout\":%u,\"rx_gain\":%u,\"tx_atten\":%u,\"squelch\":%u,\"dual_ptt\":%d,\"power_control\":%d,\"adjustable\":%d,\"radio_volts\":%.1f,\"power_at_boot\":%d,\"tx_guard\":%u,\"tx_current\":%.2f,\"prog_baud\":%u,\"prog_pace\":%u,\"hostname\":\"%s\",\"ssid\":\"%s\",\"cert_names\":\"%s\",\"cert_until\":\"%s\",\"fw\":\"%s\"}",
             (unsigned)g_set.tx_timeout_s, (unsigned)g_set.rx_gain_db, (unsigned)g_set.tx_atten_db, (unsigned)g_set.squelch, g_set.dual_ptt, g_set.power_control, supply_adjustable(), g_set.radio_dv / 10.0, g_set.power_at_boot, (unsigned)g_set.tx_guard_s, g_set.tx_current_ca / 100.0,
             (unsigned)g_set.prog_baud, (unsigned)g_set.prog_pace_ms, g_set.hostname, ssid, tls_names(), tls_until(), FW_VERSION);
    httpd_resp_set_type(req, "application/json");
    return httpd_resp_sendstr(req, buf);
}

static const uint32_t BAUDS[] = { 1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200 };
static bool valid_hostname(const char *s)
{
    if (!*s || strlen(s) > 31) return false;
    for (; *s; s++) if (!isalnum((unsigned char)*s) && *s != '-') return false;
    return true;
}
static esp_err_t h_settings_post(httpd_req_t *req)
{
    char *body, v[80];
    const char *msg = "Saved.", *more = "";
    bool net = false;
    if (!authed(req) || !same_origin(req)) return forbidden(req);
    body = malloc(1024);
    if (!body) return ESP_ERR_NO_MEM;
    if (read_body(req, body, 1024) <= 0) { free(body); return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "Bad request"); }
    if (form_get(body, "tx_timeout", v, sizeof v) && atoi(v) >= 10 && atoi(v) <= 600) g_set.tx_timeout_s = atoi(v);
    if (form_get(body, "rx_gain", v, sizeof v) && atoi(v) >= 0 && atoi(v) <= 30) g_set.rx_gain_db = atoi(v) / 3 * 3;
    if (form_get(body, "tx_atten", v, sizeof v) && atoi(v) >= 0 && atoi(v) <= 40) g_set.tx_atten_db = atoi(v);
    if (form_get(body, "squelch", v, sizeof v) && atoi(v) >= 0 && atoi(v) <= 100) g_set.squelch = atoi(v);
    if (form_get(body, "dual_ptt", v, sizeof v)) {
        g_set.dual_ptt = atoi(v) != 0;
        lock();                                                  /* switched off while its output is on: that transmission ends here */
        if (!g_set.dual_ptt && radio_ptt_get() == 2) stop_tx_locked("second PTT switched off in the settings");
        unlock();
        s_force_status = true;
    }
    if (form_get(body, "power_control", v, sizeof v)) {
        g_set.power_control = atoi(v) != 0;
        lock();                                                  /* no supply without supervision */
        if (!g_set.power_control && (radio_power_get() || supply_starting())) { stop_tx_locked("radio switched off"); supply_stop(); }
        unlock();
    }
    if (form_get(body, "radio_volts", v, sizeof v) && supply_adjustable()) {
        char *comma = strchr(v, ','), *end;                       /* "8,3" is 8.3, not 8 */
        double volts;
        int dv;
        if (comma) *comma = '.';
        volts = strtod(v, &end);
        dv = end != v && !*end && volts > 0 && volts < 100 ? (int)(volts * 10 + 0.5) : 0;
        if (dv < RADIO_DV_MIN || dv > RADIO_DV_MAX) more = " The voltage for the radio was not changed: it can be 5.0 to 12.5 V.";
        else if (dv != g_set.radio_dv) {
            lock();                                              /* a new voltage is only for a radio that is switched on anew */
            if (radio_power_get() || supply_starting()) { stop_tx_locked("the voltage for the radio was changed"); supply_stop(); more = " The radio was switched off, because its voltage was changed."; }
            g_set.radio_dv = dv;
            unlock();
        }
        s_force_status = true;
    }
    if (form_get(body, "power_at_boot", v, sizeof v)) g_set.power_at_boot = atoi(v) != 0;
    if (form_get(body, "tx_guard", v, sizeof v) && v[0] && atoi(v) >= 0 && atoi(v) <= 60) g_set.tx_guard_s = atoi(v);
    if (form_get(body, "tx_current", v, sizeof v) && atof(v) >= 0.2 && atof(v) <= 2.5) g_set.tx_current_ca = (uint8_t)(atof(v) * 100 + 0.5);
    if (form_get(body, "prog_baud", v, sizeof v))
        for (size_t i = 0; i < sizeof BAUDS / sizeof *BAUDS; i++) if ((uint32_t)atoi(v) == BAUDS[i]) g_set.prog_baud = BAUDS[i];
    if (form_get(body, "prog_pace", v, sizeof v) && v[0] && atoi(v) >= 0 && atoi(v) <= 50) g_set.prog_pace_ms = atoi(v);
    if (form_get(body, "now", v, sizeof v)) tls_set_time(atoll(v));   /* a new host name needs a new certificate, and that a date */
    if (form_get(body, "hostname", v, sizeof v) && valid_hostname(v) && strcmp(v, g_set.hostname)) { strlcpy(g_set.hostname, v, sizeof g_set.hostname); net = true; }
    if (form_get(body, "ssid", v, sizeof v) && v[0] && strlen(v) <= 32 && strcmp(v, g_set.ssid)) { strlcpy(g_set.ssid, v, sizeof g_set.ssid); net = true; }
    if (form_get(body, "wifi_pass", v, sizeof v) && v[0] && strlen(v) <= 64) { strlcpy(g_set.wifi_pass, v, sizeof g_set.wifi_pass); net = true; }
    if (form_get(body, "password", v, sizeof v) && v[0]) {
        if (strlen(v) >= 10) { settings_set_password(v); msg = "Saved. The password changed: sign in again."; }
        else msg = "Saved, but the new password was too short (at least 10 characters) and was not changed.";
    }
    free(body);
    if (settings_save() != ESP_OK) msg = "Could not store the settings.";
    audio_apply_gains();
    if (net) { msg = "Saved. Restarting with the new network settings..."; s_restart = true; }
    httpd_resp_sendstr_chunk(req, msg);
    if (*more) httpd_resp_sendstr_chunk(req, more);
    return httpd_resp_sendstr_chunk(req, NULL);
}

#if !HOST_TEST
static esp_err_t h_update(httpd_req_t *req)
{
    const esp_partition_t *part = esp_ota_get_next_update_partition(NULL);
    esp_ota_handle_t ota;
    char *buf;
    int left = req->content_len;
    bool ok = true;
    if (!authed(req) || !same_origin(req)) return forbidden(req);
    if (radio_ptt_get() || !part || left < 100000) return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "Not possible now, or not a firmware file");
    if (left > (int)part->size || esp_ota_begin(part, left, &ota) != ESP_OK) return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Update could not start");
    buf = malloc(4096);
    while (ok && buf && left > 0) {
        int r = httpd_req_recv(req, buf, left > 4096 ? 4096 : left);
        if (r == HTTPD_SOCK_ERR_TIMEOUT) continue;
        if (r <= 0 || esp_ota_write(ota, buf, r) != ESP_OK) ok = false; else left -= r;
    }
    free(buf);
    if (!ok || !buf) { esp_ota_abort(ota); return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Upload failed"); }
    if (esp_ota_end(ota) != ESP_OK || esp_ota_set_boot_partition(part) != ESP_OK) return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "Not a valid firmware image");
    s_restart = true;
    return httpd_resp_sendstr(req, "Firmware stored. Restarting...");
}
#endif

static esp_err_t h_cert_post(httpd_req_t *req)                   /* a new certificate, made at the restart that follows */
{
    char body[64], v[24];
    if (!authed(req) || !same_origin(req)) return forbidden(req);
    if (read_body(req, body, sizeof body) <= 0 || !form_get(body, "now", v, sizeof v)) return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "Bad request");
    if (radio_ptt_get()) return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "Not while transmitting");
    tls_set_time(atoll(v));
    if (tls_forget() != ESP_OK) return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Could not store this.");
    s_restart = true;
    return httpd_resp_sendstr(req, "Restarting with a new certificate. Install it on your phone again.");
}

/* ------------------------------------------------------------------ programming mode (prog.c)
   Switched on from the signed-in settings page only.  The TCP port then accepts the computer that asked for it and nobody else. */
static uint32_t peer_ip(httpd_req_t *req)                        /* the browser's IPv4 address, network byte order; 0 when it has none */
{
    struct sockaddr_storage ss;
    socklen_t len = sizeof ss;
    if (getpeername(httpd_req_to_sockfd(req), (struct sockaddr *)&ss, &len) != 0) return 0;
    if (ss.ss_family == AF_INET) return ((struct sockaddr_in *)&ss)->sin_addr.s_addr;
#if CONFIG_LWIP_IPV6 || HOST_TEST
    if (ss.ss_family == AF_INET6) {                              /* the server listens on a dual-stack socket: IPv4 arrives as ::ffff:a.b.c.d */
        static const uint8_t mapped[12] = { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xff };
        const uint8_t *b = (const uint8_t *)&((struct sockaddr_in6 *)&ss)->sin6_addr;
        uint32_t ip;
        if (memcmp(b, mapped, 12)) return 0;
        memcpy(&ip, b + 12, 4);
        return ip;
    }
#endif
    return 0;
}
static esp_err_t prog_reply(httpd_req_t *req, const char *error)
{
    char buf[320], ip[16] = "";
    uint32_t a = prog_client_ip();
    const uint8_t *b = (const uint8_t *)&a;
    if (a) snprintf(ip, sizeof ip, "%u.%u.%u.%u", b[0], b[1], b[2], b[3]);
    snprintf(buf, sizeof buf, "{\"active\":%s,\"seconds\":%u,\"connected\":%s,\"port\":%d,\"baud\":%u,\"client\":\"%s\",\"error\":%s%s%s}",
             prog_active() ? "true" : "false", prog_seconds_left(), prog_connected() ? "true" : "false", PROG_PORT, (unsigned)g_set.prog_baud, ip,
             error ? "\"" : "", error ? error : "null", error ? "\"" : "");
    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    return httpd_resp_sendstr(req, buf);
}
static esp_err_t h_prog_get(httpd_req_t *req) { return authed(req) ? prog_reply(req, NULL) : forbidden(req); }
static esp_err_t h_prog_post(httpd_req_t *req)
{
    char body[96], v[16];
    const char *why = "";
    if (!authed(req) || !same_origin(req)) return forbidden(req);
    if (read_body(req, body, sizeof body) <= 0 || !form_get(body, "on", v, sizeof v)) return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "Bad request");
    if (atoi(v)) {
        unsigned secs = form_get(body, "seconds", v, sizeof v) && atoi(v) > 0 ? (unsigned)atoi(v) : PROG_DEFAULT_S;
        lock();                                                  /* the same lock as the PTT: no transmission can start in between */
        if (s_talker != -1 || radio_ptt_get()) why = "the transmitter is on";
        else prog_start(peer_ip(req), secs, &why);
        unlock();
    } else prog_stop();
    s_force_status = true;
    return prog_reply(req, *why ? why : NULL);
}

/* ------------------------------------------------------------------ WebSocket sign-in
   The page fetches a one-time ticket over its signed-in HTTP session and presents it as its first WebSocket message.
   Until then a connection receives nothing and anything else it sends closes it.  (The session cookie cannot be checked
   in the WebSocket handshake itself: depending on the ESP-IDF version the server library does not call the handler for
   it.  The ticket also keeps other web sites out: they cannot read the reply of /api/ticket.)                        */
#define TICKETS        4
#define TICKET_LIFE_US 15000000
static struct { char tok[33]; int64_t expires; } s_tickets[TICKETS];

static esp_err_t h_ticket(httpd_req_t *req)
{
    uint8_t rnd[16];
    char buf[64];
    int slot = 0;
    if (!authed(req)) return forbidden(req);
    esp_fill_random(rnd, sizeof rnd);
    lock();
    for (int i = 1; i < TICKETS; i++) if (s_tickets[i].expires < s_tickets[slot].expires) slot = i;       /* the oldest one */
    for (int i = 0; i < 16; i++) sprintf(s_tickets[slot].tok + 2 * i, "%02x", rnd[i]);
    s_tickets[slot].expires = now_us() + TICKET_LIFE_US;
    snprintf(buf, sizeof buf, "{\"ticket\":\"%s\"}", s_tickets[slot].tok);
    unlock();
    httpd_resp_set_type(req, "application/json");
    httpd_resp_set_hdr(req, "Cache-Control", "no-store");
    return httpd_resp_sendstr(req, buf);
}
static bool ticket_redeem(const char *tok)                       /* lock held; tok has at least 32 characters */
{
    bool ok = false;
    for (int i = 0; i < TICKETS; i++) {
        unsigned char diff = 0;
        if (!s_tickets[i].tok[0] || s_tickets[i].expires < now_us()) continue;
        for (int k = 0; k < 32; k++) diff |= (unsigned char)(tok[k] ^ s_tickets[i].tok[k]);
        if (!diff) { s_tickets[i].tok[0] = 0; ok = true; }        /* used once */
    }
    return ok;
}

/* ------------------------------------------------------------------ WebSocket */
static void ws_closed(void *ctx)
{
    int fd = (int)(intptr_t)ctx - 1;
    lock();
    for (int i = 0; i < MAX_CLIENTS; i++) if (s_clients[i] == fd) s_clients[i] = -1;
    if (s_talker == fd) stop_tx_locked(NULL);                     /* the browser is gone: stop transmitting at once */
    unlock();
}
/* value of a member of a small JSON object: points just behind "key": with white space skipped, or NULL */
static const char *json_val(const char *s, const char *key)
{
    char pat[16];
    const char *p;
    snprintf(pat, sizeof pat, "\"%s\"", key);
    if (!(p = strstr(s, pat))) return NULL;
    p += strlen(pat);
    while (isspace((unsigned char)*p)) p++;
    if (*p++ != ':') return NULL;
    while (isspace((unsigned char)*p)) p++;
    return p;
}
static void handle_text(int fd, const char *s)
{
    const char *type = json_val(s, "type"), *val = json_val(s, "on"), *wv = json_val(s, "which");
    bool on = val && !strncmp(val, "true", 4);
    int which = wv ? atoi(wv) : 1;                               /* which PTT output: 1 unless the message says 2 */
    if (!type) return;
    if (!strncmp(type, "\"ptt\"", 5)) {
        lock();
        if (on) {
            bool ok = (which == 1 || (which == 2 && g_set.dual_ptt)) && (s_talker == -1 || s_talker == fd) && audio_ok() && (!g_set.power_control || radio_power_get()) && !prog_active();
            /* the other PTT of the user who is transmitting: only once the first one has been released (within its tail) */
            if (ok && s_talker == fd && radio_ptt_get() != which && !s_release_at) ok = false;
            if (ok && (s_talker == -1 || radio_ptt_get() != which)) {
                s_talker = fd; s_release_at = 0; s_tx_start = s_tx_last = now_us();
                radio_ptt_set(which);                            /* releases the other output first */
            } else if (ok) {                                     /* pressed again during the tail of its own transmission: carry on */
                s_release_at = 0; s_tx_last = now_us();
            }
            unlock();
            send_text(fd, ok ? "{\"type\":\"ptt_ack\",\"ok\":true}" : "{\"type\":\"ptt_ack\",\"ok\":false}");
        } else {
            if (s_talker == fd && !s_release_at) s_release_at = now_us() + TX_TAIL_US;
            unlock();
        }
        s_force_status = true;
    } else if (!strncmp(type, "\"power\"", 7) && g_set.power_control) {
        char why[64], msg[128];
        bool refused = false;
        lock();
        if (on) refused = !supply_start(false, why, sizeof why);   /* on revision 6 this only begins here; how it ends shows in the status */
        else {
            if (s_talker != -1) stop_tx_locked("radio switched off");
            supply_stop();
        }
        unlock();
        if (refused) { snprintf(msg, sizeof msg, "{\"type\":\"power_refused\",\"reason\":\"%s\"}", why); send_text(fd, msg); }
        s_force_status = true;
    }
}
static esp_err_t ws_sign_in(httpd_req_t *req, int fd, const httpd_ws_frame_t *f, const char *text)
{
    const char *type = f->type == HTTPD_WS_TYPE_TEXT ? json_val(text, "type") : NULL, *t = type ? json_val(text, "ticket") : NULL;
    int slot = -1;
    if (!type || strncmp(type, "\"auth\"", 6) || !t || t[0] != '"' || strnlen(t + 1, 32) < 32) return ESP_FAIL;
    lock();
    if (ticket_redeem(t + 1)) {
        for (int i = 0; i < MAX_CLIENTS; i++) if (s_clients[i] < 0) { slot = i; break; }
        if (slot >= 0) s_clients[slot] = fd;
    }
    unlock();
    if (slot < 0) return ESP_FAIL;                               /* wrong, used or expired ticket, or too many users */
    req->sess_ctx = (void *)(intptr_t)(fd + 1);                  /* ws_closed() runs when this connection ends */
    req->free_ctx = ws_closed;
    s_force_status = true;
    return ESP_OK;
}
static esp_err_t h_ws(httpd_req_t *req)
{
    int fd = httpd_req_to_sockfd(req);
    httpd_ws_frame_t f = { 0 };
    uint8_t *buf;
    bool known = false;
    esp_err_t ret = ESP_OK;
    if (req->method == HTTP_GET) return ESP_OK;                  /* the handshake itself (older ESP-IDF versions call the handler for it) */
    if (httpd_ws_recv_frame(req, &f, 0) != ESP_OK || f.len > 8192) return ESP_FAIL;
    buf = malloc(f.len + 1);
    if (!buf) return ESP_ERR_NO_MEM;
    f.payload = buf;
    if (f.len && httpd_ws_recv_frame(req, &f, f.len) != ESP_OK) { free(buf); return ESP_FAIL; }
    buf[f.len] = 0;
    lock();
    for (int i = 0; i < MAX_CLIENTS; i++) if (s_clients[i] == fd) known = true;
    if (known && f.type == HTTPD_WS_TYPE_BINARY && fd == s_talker && radio_ptt_get() && !s_release_at) {
        audio_tx_write((const int16_t *)buf, f.len / 2);
        s_tx_last = now_us();
    }
    unlock();
    if (!known) ret = ws_sign_in(req, fd, &f, (const char *)buf);   /* returning an error closes the connection */
    else if (f.type == HTTPD_WS_TYPE_TEXT) handle_text(fd, (const char *)buf);
    free(buf);
    return ret;
}

/* ------------------------------------------------------------------ servers */
static void add(const char *uri, httpd_method_t m, esp_err_t (*fn)(httpd_req_t *), bool ws)
{
    httpd_uri_t u = { .uri = uri, .method = m, .handler = fn, .is_websocket = ws };
    httpd_register_uri_handler(s_srv, &u);
}

static void server_options(httpd_config_t *c)
{
    c->max_open_sockets = 10;                                   /* 4 users with two connections each, and two spare.  With the
                                                                   server's own 3 and the 2 of programming mode that makes 15:
                                                                   CONFIG_LWIP_MAX_SOCKETS is 16 in sdkconfig.defaults */
    c->max_uri_handlers = 18;
    c->lru_purge_enable = true;
    c->stack_size = 12288;
    c->send_wait_timeout = 2;
}

esp_err_t web_start(void)
{
    s_lock = xSemaphoreCreateMutex();
#if HOST_TEST
    httpd_config_t conf = HTTPD_DEFAULT_CONFIG();
    server_options(&conf);
    conf.server_port = 8080;
    {   /* plain http here, but the certificate is made as on the device, so that the test can examine it */
        char *cert, *key;
        ESP_RETURN_ON_ERROR(tls_get_cert(&cert, &key), TAG, "no certificate");
        free(cert); free(key);
    }
    ESP_RETURN_ON_ERROR(httpd_start(&s_srv, &conf), TAG, "http server did not start");
#else
    char *cert = NULL, *key = NULL;
    httpd_ssl_config_t conf = HTTPD_SSL_CONFIG_DEFAULT();
    ESP_RETURN_ON_ERROR(tls_get_cert(&cert, &key), TAG, "no certificate");
    conf.servercert = (const uint8_t *)cert; conf.servercert_len = strlen(cert) + 1;
    conf.prvtkey_pem = (const uint8_t *)key; conf.prvtkey_len = strlen(key) + 1;
    server_options(&conf.httpd);
    ESP_RETURN_ON_ERROR(httpd_ssl_start(&s_srv, &conf), TAG, "https server did not start");
    add("/api/update", HTTP_POST, h_update, false);
#endif
    add("/", HTTP_GET, h_index, false);
    add("/login", HTTP_GET, h_login, false);
    add("/login", HTTP_POST, h_login_post, false);
    add("/settings", HTTP_GET, h_settings, false);
    add("/api/settings", HTTP_GET, h_settings_get, false);
    add("/api/settings", HTTP_POST, h_settings_post, false);
    add("/api/ticket", HTTP_GET, h_ticket, false);
    add("/api/prog", HTTP_GET, h_prog_get, false);
    add("/api/prog", HTTP_POST, h_prog_post, false);
    add("/api/cert", HTTP_POST, h_cert_post, false);
    add("/modem.js", HTTP_GET, h_modem, false);
    add("/omniptt-ca.cer", HTTP_GET, h_ca, false);
    add("/favicon.ico", HTTP_GET, h_favicon, false);
    add("/ws", HTTP_GET, h_ws, true);
    audio_set_rx_callback(on_rx_audio);
    return ESP_OK;
}

/* first-time setup: plain http on the device's own access point */
static esp_err_t h_setup(httpd_req_t *req) { return page(req, setup_html_start); }
static esp_err_t h_setup_post(httpd_req_t *req)
{
    char body[512], ssid[40], wp[72], pw[72];
    if (read_body(req, body, sizeof body) <= 0 || !form_get(body, "ssid", ssid, sizeof ssid) || !ssid[0] || strlen(ssid) > 32 ||
        !form_get(body, "password", pw, sizeof pw) || strlen(pw) < 10 || strlen(pw) > 64)
        return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "Fill in the network name and a device password of at least 10 characters.");
    if (!form_get(body, "wifi_pass", wp, sizeof wp) || strlen(wp) > 64) wp[0] = 0;
    strlcpy(g_set.ssid, ssid, sizeof g_set.ssid);
    strlcpy(g_set.wifi_pass, wp, sizeof g_set.wifi_pass);
    settings_set_password(pw);
    if (settings_save() != ESP_OK) return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Could not store the settings.");
    if (form_get(body, "now", wp, sizeof wp)) tls_set_time(atoll(wp));   /* the date for the certificate that is made after the restart */
    s_restart = true;
    return httpd_resp_sendstr(req, "Saved. The device restarts and joins your network.");
}
esp_err_t web_start_setup(void)
{
    httpd_config_t conf = HTTPD_DEFAULT_CONFIG();
    s_lock = xSemaphoreCreateMutex();
    ESP_RETURN_ON_ERROR(httpd_start(&s_srv, &conf), TAG, "setup server did not start");
    add("/", HTTP_GET, h_setup, false);
    add("/setup", HTTP_POST, h_setup_post, false);
    return ESP_OK;
}
