/* Brionix OmniPTT - host test harness: the real web.c, settings.c and tls.c with a simulated radio and codec.
   Copyright (c) 2026 Brionix, MIT License.

   Listens on http://127.0.0.1:8080 .  Prints one line per simulated hardware event ("EVENT ..."), which test_web.py reads.
   On its serial port (programming mode test) the simulated radio answers every byte it receives with the same byte, inverted;
   after "uv5r 1" on standard input it behaves like a Baofeng UV-5R being programmed (see uv5r_byte below). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <signal.h>
#include <fcntl.h>
#include <unistd.h>
#include <time.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs_flash.h"
#include "esp_event.h"
#include "omniptt.h"

/* ESP-IDF has no esp_timer implementation for the PC: microseconds since start, from the system clock */
int64_t esp_timer_get_time(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (int64_t)ts.tv_sec * 1000000 + ts.tv_nsec / 1000;
}

static volatile bool s_power, s_serial, s_flt;
static volatile int s_ptt;                              /* 0 = off, 1 = PTT, 2 = second PTT */
static volatile uint8_t s_reply[4096];
static volatile size_t s_reply_w, s_reply_r;
static const char *const LED_NAME[LED_COUNT] = { "wifi", "radio", "rx", "tx" };
static int s_led[LED_COUNT] = { -1, -1, -1, -1 };
static audio_rx_cb_t s_cb;
static size_t s_tx_samples;
/* transmit audio as audio.c treats it: a queue of half a second that starts to play once a tenth of a second is in it.  Counted
   are samples that did not fit and the times the queue ran dry in the middle of a transmission.  Can be recorded ("rec file"). */
static struct { double fill; int64_t at; bool playing, dry; unsigned lost, gaps; FILE *rec; } s_q;
static void queue_step(void)
{
    int64_t now = esp_timer_get_time();
    if (s_q.playing && (s_q.fill -= (double)(now - s_q.at) * SAMPLE_RATE / 1e6) <= 0) { s_q.fill = 0; s_q.playing = false; s_q.dry = true; }
    s_q.at = now;
}

int   radio_ptt_get(void) { return s_ptt; }
void  radio_ptt_set(int which)
{
    /* as on the board (radio.c): the line carries data in programming mode; the second output only with the setting; never both */
    if (s_serial || which < 0 || which > 2 || (which == 2 && !g_set.dual_ptt)) which = 0;
    if (which != s_ptt) {
        if (s_ptt) printf("EVENT queue lost=%u gaps=%u\nEVENT ptt=0 tx_samples=%u\n", s_q.lost, s_q.gaps, (unsigned)s_tx_samples);
        if (which) { s_tx_samples = 0; s_q.fill = 0; s_q.playing = s_q.dry = false; s_q.lost = s_q.gaps = 0; printf("EVENT ptt=%d\n", which); }
    }
    s_ptt = which;
}
bool  radio_power_get(void) { return s_power; }
void  radio_power_set(bool on) { if (!on) radio_ptt_set(0); if (on != s_power) printf("EVENT power=%d\n", on); s_power = on; }
/* simulated measurements, changed by lines on standard input: "v 5.1" supply voltage, "idle 0.07" and "tx 1.5" radio current
   while listening and while the button is held, "stuck 1" the radio transmits by itself, "flt 1" the eFuse reports a fault,
   "boot 1" as at start-up with "switch the radio on at start-up" */
static volatile float s_volts = 12.1f, s_idle = 0.07f, s_tx = 1.5f;
static volatile bool s_stuck;
float radio_supply_volts(void) { return s_volts; }
float radio_current_amps(void) { return !s_power ? 0 : (s_ptt || s_stuck) ? s_tx : s_idle; }
bool  radio_efuse_fault(void) { return s_power && s_flt; }
void  led_set(int led, bool on) { if (s_led[led] != on) { s_led[led] = on; if (led != LED_WIFI) printf("EVENT led %s=%d\n", LED_NAME[led], on); } }
bool  radio_serial_begin(uint32_t baud) { if (s_serial || s_ptt) return false; s_serial = true; s_reply_w = s_reply_r = 0; printf("EVENT serial begin baud=%u\n", (unsigned)baud); return true; }
void  radio_serial_end(void) { if (s_serial) printf("EVENT serial end\n"); s_serial = false; }
static void reply(uint8_t b) { s_reply[s_reply_w++ % sizeof s_reply] = b; }

/* A UV-5R as a programming program sees it (after the UV-5R driver of CHIRP):
     the program sends 7 "magic" bytes, the radio answers 06; the program sends 02, the radio answers with 8 bytes that
     name its version; the program sends 06, the radio answers 06.  After that:  S hi lo n  reads n bytes at an address
     (answer: X hi lo n and the bytes),  X hi lo n and n bytes  writes them (answer: 06),  a single 06 is answered with 06.
   This radio takes the magic bytes only when they come at least 5 ms apart, which is what the pause at the start of a
   programming session (prog.c) is for; a magic that arrives in one go is ignored, as is everything in the 0.5 s after it. */
static volatile bool s_uv5r;
static void uv5r_byte(uint8_t b, int64_t gap_us)
{
    static const uint8_t MAGIC[7] = { 0x50, 0xBB, 0xFF, 0x01, 0x25, 0x98, 0x4D }, IDENT[8] = { 0xAA, 0x36, 0x74, 0x04, 0x00, 0x05, 0x20, 0xDD };
    static uint8_t mem[0x2000], cmd[4 + 255];
    static int state, have;                             /* state 0: waits for the magic, 1: for 02, 2: for 06, 3: programming */
    static bool filled;
    static int64_t deaf_us;
    if (!filled) { for (size_t i = 0; i < sizeof mem; i++) mem[i] = (uint8_t)(i * 7 + 3); filled = true; }
    if (gap_us > 3000000) state = have = 0;             /* a long silence: the radio has left programming mode */
    if (state == 0) {
        if (deaf_us > 0 && (deaf_us -= gap_us) > 0) return;
        deaf_us = 0;
        if (have && gap_us < 5000) { printf("EVENT uv5r magic ignored: byte %d came %d us after the one before\n", have + 1, (int)gap_us); have = 0; deaf_us = 500000; return; }
        have = b == MAGIC[have] ? have + 1 : b == MAGIC[0];
        if (have == 7) { printf("EVENT uv5r magic accepted\n"); reply(0x06); state = 1; have = 0; }
    } else if (state == 1) {
        if (b == 0x02) { for (int i = 0; i < 8; i++) reply(IDENT[i]); state = 2; } else state = 0;
    } else if (state == 2) {
        if (b == 0x06) { reply(0x06); state = 3; } else state = 0;
    } else {
        unsigned addr, n;
        if (!have && b == 0x06) { reply(0x06); return; }
        if (!have && b != 'S' && b != 'X') return;
        cmd[have++] = b;
        if (have < 4) return;
        addr = (unsigned)cmd[1] << 8 | cmd[2]; n = cmd[3];
        if (cmd[0] == 'S') {
            reply('X'); reply(cmd[1]); reply(cmd[2]); reply(cmd[3]);
            for (unsigned i = 0; i < n; i++) reply(mem[(addr + i) % sizeof mem]);
            have = 0;
        } else if (have == 4 + (int)n) {
            for (unsigned i = 0; i < n; i++) mem[(addr + i) % sizeof mem] = cmd[4 + i];
            printf("EVENT uv5r wrote %u bytes at 0x%04x\n", n, addr);
            reply(0x06);
            have = 0;
        }
    }
}
void  radio_serial_write(const uint8_t *d, size_t n)
{
    static int64_t last;
    int64_t now = esp_timer_get_time();
    for (size_t i = 0; i < n; i++) {
        if (s_uv5r) uv5r_byte(d[i], i ? 0 : now - last); else reply((uint8_t)~d[i]);
    }
    last = now;
}
size_t radio_serial_read(uint8_t *d, size_t max) { size_t n = 0; while (n < max && s_reply_r != s_reply_w) d[n++] = s_reply[s_reply_r++ % sizeof s_reply]; return n; }
static volatile bool s_busy = true;                     /* "busy 0": the radio receives nothing */
static FILE *volatile s_play;                           /* "play file n": received audio from a file (16 kHz, 16 bit, mono), n times as fast as real time */
#define MAX_SPEED 8
static volatile int s_speed = 1;
static bool file_command(const char *line)
{
    char key[8], path[200];
    int n = 1;
    if (sscanf(line, "%7s %199s %d", key, path, &n) < 2) return false;
    if (!strcmp(key, "play")) { s_speed = n < 1 ? 1 : n > MAX_SPEED ? MAX_SPEED : n; s_play = fopen(path, "rb"); }
    else if (!strcmp(key, "rec")) { if (s_q.rec) fclose(s_q.rec); s_q.rec = !strcmp(path, "-") ? NULL : fopen(path, "wb"); }
    else if (!strcmp(key, "cert")) {                    /* certificate and key as the board would use them */
        char *cert, *priv;
        FILE *f = fopen(path, "wb");
        if (f && tls_get_cert(&cert, &priv) == ESP_OK) { fputs(cert, f); fputs(priv, f); free(cert); free(priv); }
        if (f) fclose(f);
    } else return false;
    printf("EVENT file %s\n", key);
    return true;
}
static void commands(void *arg)                         /* standard input is polled: a task that waits inside read() would keep the others from running */
{
    static char line[256];
    char key[16], c;
    size_t n = 0;
    float val;
    (void)arg;
    fcntl(STDIN_FILENO, F_SETFL, fcntl(STDIN_FILENO, F_GETFL) | O_NONBLOCK);
    for (;;) {
        vTaskDelay(pdMS_TO_TICKS(20));
        while (read(STDIN_FILENO, &c, 1) == 1) {
            if (c != '\n') { if (n < sizeof line - 1) line[n++] = c; continue; }
            line[n] = 0; n = 0;
            if (file_command(line) || sscanf(line, "%15s %f", key, &val) != 2) continue;
            if (!strcmp(key, "v")) s_volts = val; else if (!strcmp(key, "idle")) s_idle = val; else if (!strcmp(key, "tx")) s_tx = val; else if (!strcmp(key, "stuck")) s_stuck = val != 0;
            else if (!strcmp(key, "flt")) s_flt = val != 0; else if (!strcmp(key, "uv5r")) s_uv5r = val != 0; else if (!strcmp(key, "busy")) s_busy = val != 0;
            else if (!strcmp(key, "boot")) guard_power_at_boot();
            printf("EVENT sim %s=%.2f\n", key, (double)val);
        }
    }
}

void   audio_apply_gains(void) { printf("EVENT gains rx_gain=%u tx_atten=%u\n", (unsigned)g_set.rx_gain_db, (unsigned)g_set.tx_atten_db); }
size_t audio_tx_write(const int16_t *pcm, size_t samples)
{
    size_t room;
    queue_step();
    if (s_q.dry) { s_q.gaps++; s_q.dry = false; }
    room = (size_t)(SAMPLE_RATE / 2 - s_q.fill);
    if (samples > room) { s_q.lost += samples - room; samples = room; }
    s_q.fill += samples;
    if (s_q.fill >= SAMPLE_RATE / 10) s_q.playing = true;
    if (s_q.rec) { fwrite(pcm, 2, samples, s_q.rec); fflush(s_q.rec); }
    s_tx_samples += samples;
    return samples;
}
int    audio_rx_level(void) { return 12; }
bool   audio_receiving(void) { return s_busy && !s_ptt; }
bool   audio_ok(void) { return true; }
void   audio_set_rx_callback(audio_rx_cb_t cb) { s_cb = cb; }

static void fake_radio(void *arg)                       /* 50 frames of "received audio" per second, as the codec task does */
{
    static int16_t frame[MAX_SPEED * FRAME_SAMPLES];
    uint16_t n = 0;
    (void)arg;
    for (;;) {
        vTaskDelay(pdMS_TO_TICKS(20));
        if (s_play) {
            size_t want = (size_t)s_speed * FRAME_SAMPLES, got = fread(frame, 2, want, s_play);
            memset(frame + got, 0, sizeof frame - 2 * got);
            if (got < want) { fclose(s_play); s_play = NULL; printf("EVENT file played\n"); }
            if (s_cb && !s_ptt) s_cb(frame, want);           /* faster than real time: longer frames, not more of them */
            continue;
        }
        for (int i = 0; i < FRAME_SAMPLES; i++) frame[i] = (int16_t)(n++ * 37);
        if (s_cb && !s_ptt) s_cb(frame, FRAME_SAMPLES);
    }
}

void app_main(void)
{
    setvbuf(stdout, NULL, _IOLBF, 0);
    signal(SIGPIPE, SIG_IGN);                           /* on a PC, writing to a connection the other side has closed raises a signal */
    nvs_flash_erase();
    ESP_ERROR_CHECK(nvs_flash_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    ESP_ERROR_CHECK(settings_load());
    strcpy(g_set.ssid, "test \"net\"");                 /* a quote in the name: the settings reply must stay valid JSON */
    settings_set_password("correct horse 1");
    ESP_ERROR_CHECK(settings_save());
    ESP_ERROR_CHECK(web_start());
    xTaskCreate(fake_radio, "radio", 16384, NULL, 5, NULL);
    xTaskCreate(commands, "commands", 16384, NULL, 4, NULL);
    printf("EVENT ready\n");
    for (uint32_t tick = 0; ; tick++) { vTaskDelay(pdMS_TO_TICKS(20)); web_poll(); leds_update(tick, false, true); }
}
