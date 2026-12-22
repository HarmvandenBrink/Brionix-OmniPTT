/* Brionix OmniPTT - host test harness: the real web.c, settings.c and tls.c with a simulated radio and codec.
   Copyright (c) 2026 Brionix, MIT License.

   Listens on http://127.0.0.1:8080 .  Prints one line per simulated hardware event ("EVENT ..."), which test_web.py reads.
   On its serial port (programming mode test) the simulated radio answers every byte it receives with the same byte, inverted;
   after "uv5r 1" on standard input it behaves like a Baofeng UV-5R being programmed (see uv5r_byte below). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <signal.h>
#include <fcntl.h>
#include <unistd.h>
#include <time.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs_flash.h"
#include "nvs.h"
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
/* simulated measurements, changed by lines on standard input: "idle 0.07" and "tx 1.5" radio current
   while listening and while the button is held, "stuck 1" the radio transmits by itself, "flt 1" the eFuse reports a fault,
   "boot 1" as at start-up with "switch the radio on at start-up".  "rev 5": a board of revision 5, whose supply voltage is
   what "v 5.1" says.  "rev 6" (as at the start): the board with the converter, see below */
static volatile float s_volts = 12.1f, s_idle = 0.07f, s_tx = 1.5f;
static volatile bool s_stuck;
static volatile int s_rev = 6;
float radio_current_amps(void) { return !s_power ? 0 : (s_ptt || s_stuck) ? s_tx : s_idle; }

/* ---- revision 6: charger, USB-C controller and converter.  "charger 4" plugs in one of the chargers below (the board starts again with it);
   "pd 0": the controller behaves; "pd 1": it ignores the first request; "pd 2": its list is garbled; "pd 3": it does not answer at all;
   "conv 0.3": the converter gives this much more than calculated; "adc 0.98": the board measures this share of the real voltage;
   "sag 1": the charger's voltage collapses to 5 V */
static const struct { uint16_t mv, ma; } CHARGER[][7] = {
    { { 5000, 3000 } },                                                                                              /* 0: a computer's port, no Power Delivery */
    { { 5000, 3000 }, { 9000, 2220 } },                                                                              /* 1: 20 W */
    { { 5000, 3000 }, { 9000, 3000 }, { 12000, 2500 }, { 15000, 2000 }, { 20000, 1500 } },                           /* 2: 30 W */
    { { 5000, 3000 }, { 9000, 3000 }, { 15000, 3000 }, { 20000, 2250 } },                                            /* 3: 45 W without 12 V */
    { { 5000, 3000 }, { 9000, 3000 }, { 12000, 3000 }, { 15000, 3000 }, { 20000, 3250 } },                           /* 4: 65 W */
    { { 5000, 3000 }, { 9000, 2000 }, { 12000, 1500 } },                                                             /* 5: 18 W */
    { { 5000, 3000 }, { 9000, 3000 }, { 20000, 5000 }, { 28000, 5000 } },                                            /* 6: 140 W with 28 V, without 12 and 15 V */
};
static volatile int s_chg = 4, s_pd_mode;
static volatile float s_conv, s_adc = 1.0f;
static float s_vusb = 15.0f, s_vusb_to = 15.0f, s_vset, s_vrad;
static int64_t s_ask_at, s_sim_at;
static unsigned s_duty = CONVERTER_STOP, s_requests, s_pd_reads;
static bool offered(unsigned mv) { for (int i = 0; i < 7; i++) if (CHARGER[s_chg][i].mv == mv) return true; return false; }
static void plug_in(int n)                              /* the resistor at the controller asks for 15 V; a charger without 15 V stays at 5 V */
{
    s_chg = n; s_requests = 0; s_ask_at = 0;
    s_vusb = s_vusb_to = offered(15000) ? 15.0f : 5.1f;
    supply_init();
}
static void sim_step(void)                              /* everything up to now, in steps of 0.1 ms */
{
    int64_t now = esp_timer_get_time();
    if (!s_sim_at || now - s_sim_at > 500000) s_sim_at = now - 500000;
    for (; s_sim_at < now; s_sim_at += 100) {
        float load = radio_current_amps(), fb, out;
        if (s_ask_at && s_sim_at > s_ask_at + 120000) {                                                              /* a charger follows a request after 0.1 s, with 30 V per second at most */
            float d = s_vusb_to - s_vusb;
            s_vusb += d > 0.003f ? 0.003f : d < -0.003f ? -0.003f : d;
        }
        s_vset += ((float)s_duty / CONVERTER_STOP * 3.31f - s_vset) * 0.1f / 2.5f;                                   /* 330 Ohm and 7.5 uF */
        out = 1.0f * (1 + 39.0f / 10 + 39.0f / 5.03f) - s_vset * 39.0f / 5.03f + s_conv;                             /* what the feedback network asks for */
        fb = out < 0.8f ? 0 : out;
        if (fb > s_vusb * 0.98f - 0.2f * load) fb = s_vusb * 0.98f - 0.2f * load;                                    /* no more than comes in */
        if (s_vrad < fb) { s_vrad += 0.15f; if (s_vrad > fb) s_vrad = fb; }
        else if (s_vrad > fb) { s_vrad -= (s_vrad / 11000 + load) * 1e-4f / 70e-6f; if (s_vrad < fb) s_vrad = fb; }  /* 70 uF, emptied by resistors and by the radio */
        if (s_vrad < 0) s_vrad = 0;
    }
}
int   radio_board(void) { return s_rev; }
float radio_supply_volts(void) { if (s_rev < 6) return s_volts; sim_step(); return s_vrad * s_adc; }
float radio_usb_volts(void) { sim_step(); return s_vusb * 1.005f; }
void  radio_converter(unsigned duty) { sim_step(); if (duty != s_duty) printf("EVENT duty=%u\n", duty); s_duty = duty; }
int   pd_read(uint8_t reg)
{
    uint8_t list[30] = { 0 };
    int n = 0;
    s_pd_reads++;
    if (s_pd_mode == 3) return -1;
    if (reg == 0x09) return s_chg ? 0x08 : 0x00;
    if (reg < 0x60 || reg >= 0x60 + sizeof list || !s_chg) return 0;
    for (int i = 0; i < 7 && CHARGER[s_chg][i].mv; i++) { uint32_t p = CHARGER[s_chg][i].mv / 50 << 10 | CHARGER[s_chg][i].ma / 10; memcpy(list + 2 + 4 * n++, &p, 4); }
    if (n < 7) { const uint32_t pps = 0xC0DC213C; memcpy(list + 2 + 4 * n++, &pps, 4); }                             /* 3.3 to 11 V, adjustable: has to be skipped */
    list[0] = 0x61; list[1] = n << 4 | 1;
    return s_pd_mode == 2 && s_pd_reads % 7 == 0 ? 0xA5 : list[reg - 0x60];
}
bool  pd_write(uint8_t reg, uint8_t val)
{
    static const uint16_t MV[] = { 5000, 9000, 12000, 15000, 20000, 28000 };
    printf("EVENT asked reg=%02x val=%u\n", reg, val);
    if (s_pd_mode == 3) return false;
    if (reg != 0x0A || val > 5 || (++s_requests == 1 && s_pd_mode == 1)) return true;
    if (offered(MV[val])) { sim_step(); s_vusb_to = MV[val] / 1000.0f; s_ask_at = esp_timer_get_time(); }
    return true;
}
bool  radio_power_get(void) { return s_power; }
void  radio_power_set(bool on)
{
    if (!on) radio_ptt_set(0);
    if (on != s_power) {
        if (on && s_rev >= 6) { sim_step(); printf("EVENT closed usb=%.2f radio=%.2f\n", (double)s_vusb, (double)s_vrad); }
        printf("EVENT power=%d\n", on);
    }
    s_power = on;
}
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
static struct { char key[16]; float val; } s_job;
static void job(void)
{
    char key[16];
    int n = (int)s_job.val;
    if (!s_job.key[0]) return;
    strcpy(key, s_job.key);
    if (!strcmp(key, "boot")) guard_power_at_boot();
    else if (!strcmp(key, "rev")) { s_rev = n; supply_init(); }
    else if (!strcmp(key, "charger")) plug_in(n);
    else if (!strcmp(key, "pd")) { s_pd_mode = n; s_requests = 0; supply_init(); }
    else if (!strcmp(key, "sag")) { sim_step(); s_vusb = s_vusb_to = 5.1f; }
    printf("EVENT sim %s=%.2f\n", key, (double)s_job.val);
    s_job.key[0] = 0;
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
            else if (!strcmp(key, "conv")) s_conv = val; else if (!strcmp(key, "adc")) s_adc = val;
            else if (strstr("boot rev charger pd sag", key)) {      /* what touches the supply is done by the main loop, as on the board */
                while (s_job.key[0]) vTaskDelay(pdMS_TO_TICKS(5));
                s_job.val = val; strcpy(s_job.key, key);
                continue;
            }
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

static void settings_of_0_6(void)                       /* an update must not lose the network and the password: settings as firmware 0.6 stored them */
{
    settings_t old;
    nvs_handle_t h;
    ESP_ERROR_CHECK(settings_load());
    old = g_set;
    old.magic = 0x4F503035; old.tx_timeout_s = 77; old.dual_ptt = true; old.radio_dv = 0;
    strcpy(old.ssid, "old net");
    ESP_ERROR_CHECK(nvs_open("omniptt", NVS_READWRITE, &h));
    ESP_ERROR_CHECK(nvs_set_blob(h, "set", &old, sizeof old));
    ESP_ERROR_CHECK(nvs_commit(h));
    nvs_close(h);
    for (int k = 1; k <= 2; k++) {                      /* once from the old form, once from what was stored then */
        memset(&g_set, 0, sizeof g_set);
        ESP_ERROR_CHECK(settings_load());
        printf("EVENT update%d ssid=%s timeout=%u dual=%d volts=%.1f\n", k, g_set.ssid, (unsigned)g_set.tx_timeout_s, g_set.dual_ptt, g_set.radio_dv / 10.0);
    }
    nvs_flash_erase();
    ESP_ERROR_CHECK(nvs_flash_init());
}

void app_main(void)
{
    setvbuf(stdout, NULL, _IOLBF, 0);
    signal(SIGPIPE, SIG_IGN);                           /* on a PC, writing to a connection the other side has closed raises a signal */
    nvs_flash_erase();
    ESP_ERROR_CHECK(nvs_flash_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    settings_of_0_6();
    ESP_ERROR_CHECK(settings_load());
    supply_init();
    strcpy(g_set.ssid, "test \"net\"");                 /* a quote in the name: the settings reply must stay valid JSON */
    settings_set_password("correct horse 1");
    ESP_ERROR_CHECK(settings_save());
    ESP_ERROR_CHECK(web_start());
    xTaskCreate(fake_radio, "radio", 16384, NULL, 5, NULL);
    xTaskCreate(commands, "commands", 16384, NULL, 4, NULL);
    printf("EVENT ready\n");
    for (uint32_t tick = 0; ; tick++) { vTaskDelay(pdMS_TO_TICKS(20)); job(); web_poll(); leds_update(tick, false, true); }
}
