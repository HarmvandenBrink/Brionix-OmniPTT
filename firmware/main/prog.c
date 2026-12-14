/* Brionix OmniPTT firmware - programming mode: the radio's serial port as a TCP port.  Copyright (c) 2026 Brionix, MIT License.

   CHIRP (and the manufacturers' own programs) talk to the radio over a serial cable.  In programming mode this device is that
   cable: whatever arrives on TCP port PROG_PORT goes to the radio, and whatever the radio sends goes back.  On the computer a
   small helper turns the TCP connection into a serial port (see firmware/README.md).

   The port is plain TCP, so it is kept closed unless somebody asks for it:
     - it opens only from the signed-in settings page, for a limited time (prog_start), and closes by itself;
     - it accepts one connection, and only from the computer that switched the mode on;
     - transmitting is blocked while it is open (the radio's data input is its PTT line).

   Start of a session.  A programming program wakes the radio with a few "magic" bytes, and CHIRP sends those of the UV-5R
   one at a time, 10 ms apart.  A network does not keep such gaps: bytes written shortly after each other often arrive
   together.  So the first bytes after a silence are passed on one by one, with the pause from the settings in between,
   until the radio answers (or PACE_BYTES have gone out).  From then on everything is passed on as it arrives.

   Uses radio_serial_*() only, so the same file runs in the PC test (host_test). */
#include <string.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "omniptt.h"

#define STEP_TICKS     (pdMS_TO_TICKS(5) ? pdMS_TO_TICKS(5) : 1)
#define PACE_BYTES     16          /* at most this many bytes are spaced out at the start of a session */
#define PACE_AFTER_US  1000000     /* a session starts with a new connection, or after the computer has been silent this long */
static const char *TAG = "prog";
static SemaphoreHandle_t s_mx;     /* guards the variables below between the bridge task and its callers */
static volatile bool s_active, s_closing, s_stop, s_conn_up;
static int64_t s_until;
static uint32_t s_ip;

static void take(void) { xSemaphoreTake(s_mx, portMAX_DELAY); }
static void give(void) { xSemaphoreGive(s_mx); }

static void prepare(int fd)        /* answers leave at once; a computer that vanished is noticed after about 11 s; no call waits */
{
    int one = 1, idle = 5, intvl = 2, cnt = 3;
    setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one);
    setsockopt(fd, SOL_SOCKET, SO_KEEPALIVE, &one, sizeof one);
    setsockopt(fd, IPPROTO_TCP, TCP_KEEPIDLE, &idle, sizeof idle);
    setsockopt(fd, IPPROTO_TCP, TCP_KEEPINTVL, &intvl, sizeof intvl);
    setsockopt(fd, IPPROTO_TCP, TCP_KEEPCNT, &cnt, sizeof cnt);
    fcntl(fd, F_SETFL, fcntl(fd, F_GETFL, 0) | O_NONBLOCK);
}

static bool send_all(int fd, const uint8_t *p, size_t n)         /* the connection does not wait: allow up to 2 s for room */
{
    for (int tries = 0; n && tries < 400; ) {
        int r = send(fd, p, n, 0);
        if (r > 0) { p += r; n -= (size_t)r; continue; }
        if (r < 0 && errno != EAGAIN && errno != EWOULDBLOCK) return false;
        tries++;
        vTaskDelay(STEP_TICKS);
    }
    return n == 0;
}

static void bridge(void *arg)
{
    static uint8_t in[256], out[256];
    int lst = (int)(intptr_t)arg, conn = -1, pace = 0;
    int64_t last_in = 0;
    for (;;) {
        struct sockaddr_in peer;
        socklen_t pl = sizeof peer;
        bool go, quiet = true;
        size_t m;
        int c, n;
        take();
        go = !s_stop && esp_timer_get_time() < s_until;
        if (!go) s_closing = true;                               /* from here on prog_start() adds no more time */
        give();
        if (!go) break;

        c = accept(lst, (struct sockaddr *)&peer, &pl);
        if (c >= 0) {
            if (conn >= 0 || peer.sin_addr.s_addr != s_ip) close(c);          /* one connection, from the computer that asked for it */
            else {
                conn = c;
                prepare(conn);
                s_conn_up = true;
                pace = PACE_BYTES;
                while (radio_serial_read(out, sizeof out)) { }                 /* drop what the radio sent before anybody listened */
            }
        }
        if (conn >= 0) {
            n = recv(conn, in, sizeof in, 0);
            if (n > 0) {
                int i = 0;
                quiet = false;
                if (esp_timer_get_time() - last_in > PACE_AFTER_US) pace = PACE_BYTES;
                while (i < n && pace > 0 && g_set.prog_pace_ms && conn >= 0) {  /* start of a session: byte by byte, until the radio answers */
                    radio_serial_write(in + i++, 1);
                    pace--;
                    vTaskDelay(pdMS_TO_TICKS(g_set.prog_pace_ms) + 1);
                    m = radio_serial_read(out, sizeof out);
                    if (m) { pace = 0; if (!send_all(conn, out, m)) { close(conn); conn = -1; s_conn_up = false; } }
                }
                if (i < n) radio_serial_write(in + i, (size_t)(n - i));
                last_in = esp_timer_get_time();
            } else if (n == 0 || (errno != EAGAIN && errno != EWOULDBLOCK)) { close(conn); conn = -1; s_conn_up = false; }
        }
        m = radio_serial_read(out, sizeof out);
        if (m) {
            quiet = false;
            pace = 0;
            if (conn >= 0 && !send_all(conn, out, m)) { close(conn); conn = -1; s_conn_up = false; }
        }
        if (quiet) vTaskDelay(STEP_TICKS);
    }
    if (conn >= 0) close(conn);
    close(lst);
    radio_serial_end();
    take();
    s_conn_up = false; s_active = false; s_closing = false;
    give();
    ESP_LOGI(TAG, "programming mode ended");
    vTaskDelete(NULL);
}

bool prog_start(uint32_t client_ip, unsigned seconds, const char **why)       /* called from the web server's task only */
{
    struct sockaddr_in a = { .sin_family = AF_INET, .sin_port = htons(PROG_PORT), .sin_addr.s_addr = htonl(INADDR_ANY) };
    int lst, one = 1;
    if (seconds < 10) seconds = 10;
    if (seconds > 3600) seconds = 3600;
    *why = "";
    if (!s_mx && !(s_mx = xSemaphoreCreateMutex())) { *why = "out of memory"; return false; }
    if (!client_ip) { *why = "the address of this computer is not known"; return false; }
    take();
    if (s_active) {
        bool ok = false;
        if (s_closing) *why = "it is just closing: try again";
        else if (s_ip != client_ip) *why = "in use from another computer: stop it there first";
        else { s_until = esp_timer_get_time() + (int64_t)seconds * 1000000; ok = true; }   /* the same computer asks again: a new time */
        give();
        return ok;
    }
    give();
    lst = socket(AF_INET, SOCK_STREAM, 0);
    if (lst < 0) { *why = "no network connection free"; return false; }
    setsockopt(lst, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    if (bind(lst, (struct sockaddr *)&a, sizeof a) != 0 || listen(lst, 1) != 0) { close(lst); *why = "the network port could not be opened"; return false; }
    fcntl(lst, F_SETFL, fcntl(lst, F_GETFL, 0) | O_NONBLOCK);
    if (!radio_serial_begin(g_set.prog_baud)) { close(lst); *why = "the serial port could not be opened"; return false; }
    take();
    s_ip = client_ip; s_stop = false; s_closing = false; s_conn_up = false;
    s_until = esp_timer_get_time() + (int64_t)seconds * 1000000;
    s_active = true;
    give();
    if (xTaskCreate(bridge, "prog", 8192, (void *)(intptr_t)lst, 6, NULL) != pdPASS) {
        s_active = false; close(lst); radio_serial_end(); *why = "out of memory"; return false;
    }
    ESP_LOGI(TAG, "programming mode: TCP port %d open for %u s, %u baud", PROG_PORT, seconds, (unsigned)g_set.prog_baud);
    return true;
}

void prog_stop(void)
{
    if (!s_mx) return;
    take();
    if (s_active) s_stop = true;
    give();
    for (int i = 0; s_active && i < 300; i++) vTaskDelay(STEP_TICKS);          /* the bridge task closes everything itself */
}

bool prog_active(void) { return s_active; }
bool prog_connected(void) { return s_active && s_conn_up; }
uint32_t prog_client_ip(void) { return s_active ? s_ip : 0; }
unsigned prog_seconds_left(void)
{
    int64_t left;
    if (!s_mx || !s_active) return 0;
    take();
    left = s_until - esp_timer_get_time();
    give();
    return s_active && left > 0 ? (unsigned)((left + 999999) / 1000000) : 0;
}
