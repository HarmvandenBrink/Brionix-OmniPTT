/* Brionix OmniPTT firmware - what the radio is fed with.  Copyright (c) 2026 Brionix, MIT License.

   Board revision 6: charger -> USB-C controller U7 (asks the charger for a voltage) -> converter U10 (5 to 12.5 V, set here) -> eFuse U9 -> radio.
   Switching the radio on is a sequence of small steps, called every 20 ms:
     1. wait until the voltage from the charger stands still, and read (once) which voltages the charger offers;
     2. if the present one leaves the converter too little room or gives too little power, ask for a better one;
     3. set the converter and correct it by what is measured, 0.4 V at most;
     4. only when the right voltage has been measured, switch the eFuse on.
   More than 20 V is never asked for.  No answer is trusted: what counts at every step is the voltage that is measured.
   Board revision 5 has no converter: the charger's 12 V goes to the radio as it is, and is only checked.

   Uses no hardware of its own, only radio_*() and pd_*(), so the same file runs in the PC test (host_test). */
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "omniptt.h"

/* ---- revision 5: the fixed 12 V */
#define R5_MIN        10.5f
#define R5_MAX        16.0f
/* ---- revision 6 */
#define ROOM          1.8f       /* what cable, beads, coil and converter take at 3 A, on top of the radio's voltage */
#define FULL_LOAD     3.0f       /* A; a radio that transmits with 10 W draws about this much */
#define TRIM_MAX      0.4f       /* largest correction by measurement: more means that something is wrong */
#define CLOSE         0.10f      /* the measured voltage counts as right within this */
/* the converter's feedback network (hardware/scripts/design.py, R80 to R83): output voltage at 0 % duty cycle of the setting, and the fall to 100 % */
#define V_AT_0        (1.0f + 39.0f / 10.0f + 39.0f / 5.03f)
#define V_FALL        (3.31f * 39.0f / 5.03f)
/* registers of the CH224A */
#define PD_STATUS     0x09       /* bit 3: the charger speaks USB Power Delivery */
#define PD_REQUEST    0x0A       /* 1 = 9 V, 2 = 12 V, 3 = 15 V, 4 = 20 V.  (5 = 28 V: never used, pd_write() refuses it as well) */
#define PD_OFFERS     0x60       /* the charger's list as it was received: a header of 2 bytes, then 4 bytes per entry */
#define WAIT_BOOT_US  5000000    /* switch-on at start: time allowed for the charger to raise its voltage */
#define WAIT_PD_US    800000     /* time allowed for the charger to follow a request */

enum { OFF, CHARGER, LIST, PICK, ASKED, NUDGED, SETTLE, ON };
static const uint16_t FIXED_MV[] = { 0, 9000, 12000, 15000, 20000 };      /* index = code for PD_REQUEST */
static struct { uint16_t mv, ma; uint8_t code; } s_offer[7];     /* the fixed voltages of the charger that can be asked for */
static uint8_t s_raw[2][30];
static int s_state, s_n, s_pos, s_pass, s_bad, s_asking, s_good, s_cnt;
static unsigned s_tried, s_nudged;                               /* one bit per offer */
static bool s_listed, s_known, s_patient;                        /* the list has been dealt with; it came from the charger; waiting at start */
static int64_t s_t0, s_step, s_still;
static float s_usb, s_sum, s_last, s_trim, s_trim_for;
static char s_why[96], s_note[96];

bool  supply_adjustable(void) { return radio_board() >= 6; }
float supply_target(void) { return supply_adjustable() ? g_set.radio_dv / 10.0f : 12.0f; }
bool  supply_starting(void) { return s_state != OFF && s_state != ON; }
const char *supply_note(void) { return s_state == ON && s_note[0] ? s_note : NULL; }

static void converter(float volts)                               /* 0 = stopped */
{
    float d = (V_AT_0 - volts) / V_FALL;
    radio_converter(volts <= 0 ? CONVERTER_STOP : d < 0 ? 0 : (unsigned)lrintf(d * CONVERTER_STOP));
}

void supply_init(void) { s_state = OFF; s_listed = s_known = false; s_n = s_pos = s_pass = s_bad = 0; s_trim = s_trim_for = 0; s_note[0] = 0; if (supply_adjustable()) converter(0); }

void supply_stop(void)
{
    radio_power_set(false);
    if (supply_adjustable()) converter(0);
    s_state = OFF;
}

/* ------------------------------------------------------------------ what the charger offers */
static bool read_offers(const uint8_t *r)                        /* false: this is not the list of a charger */
{
    unsigned n = r[1] >> 4 & 7;
    s_n = 0;
    if ((r[0] & 31) != 1 || !n) return false;                    /* message type "source capabilities" */
    for (unsigned i = 0; i < n; i++) {
        uint32_t p = r[2 + 4 * i] | (uint32_t)r[3 + 4 * i] << 8 | (uint32_t)r[4 + 4 * i] << 16 | (uint32_t)r[5 + 4 * i] << 24;
        unsigned mv = (p >> 10 & 1023) * 50, ma = (p & 1023) * 10;
        if (p >> 30) continue;                                   /* an adjustable range, not a fixed voltage */
        if (i == 0 && mv != 5000) return false;                  /* the first entry of every charger is 5 V */
        for (unsigned c = 1; c < sizeof FIXED_MV / sizeof *FIXED_MV; c++)
            if (mv == FIXED_MV[c] && ma) { s_offer[s_n].mv = mv; s_offer[s_n].ma = ma; s_offer[s_n++].code = c; }
    }
    return true;
}
static bool list_step(void)                                      /* four registers per call; true when finished, with a list or without */
{
    for (int k = 0; k < 4; k++) {
        uint8_t *r = s_raw[s_pass];
        int b = pd_read(PD_OFFERS + s_pos);
        if (b >= 0) {
            r[s_pos++] = b;
            if (s_pos < 2 || s_pos < 2 + 4 * (r[1] >> 4 & 7)) continue;
            if (!s_pass) { s_pass = 1; s_pos = 0; continue; }            /* read twice: the controller sometimes returns bytes of an older message */
            if (!memcmp(s_raw[0], s_raw[1], s_pos) && read_offers(r)) { s_listed = s_known = true; return true; }
        }
        s_pos = s_pass = 0;
        if (++s_bad < 3) return false;                           /* another attempt at the next call */
        /* no list: assume that the charger may have any of the four */
        for (s_n = 0; s_n < 4; s_n++) { s_offer[s_n].code = s_n + 1; s_offer[s_n].mv = FIXED_MV[s_n + 1]; s_offer[s_n].ma = 3000; }
        s_listed = true; s_known = false;
        return true;
    }
    return false;
}
static float watts(int i) { return s_offer[i].mv * 1e-3f * s_offer[i].ma * 1e-3f; }
static bool  is_at(int i) { return fabsf(s_usb - s_offer[i].mv * 1e-3f) < s_offer[i].mv * 0.08e-3f; }

static int pick(float target)                                    /* the offer to use, -1 = none is left that is any good */
{
    float need = target * FULL_LOAD / 0.92f + 1, most = 0;
    int best = -1;
    for (int i = 0; i < s_n; i++) if (!(s_tried >> i & 1) && s_offer[i].mv >= (target + ROOM) * 1000 && watts(i) > most) most = watts(i);
    if (need > most * 0.95f) need = most * 0.95f;                /* a small charger: whatever gives the most */
    for (int i = 0; i < s_n; i++) {
        if (s_tried >> i & 1 || s_offer[i].mv < (target + ROOM) * 1000 || watts(i) < need) continue;
        if (is_at(i)) return i;                                  /* what is there already does: every request is a moment in which the charger could cut the power */
        if (best < 0 || s_offer[i].mv < s_offer[best].mv) best = i;
    }
    if (best >= 0) return best;
    for (int i = 0; i < s_n; i++)                                /* nothing with enough room: the highest there is */
        if (!(s_tried >> i & 1) && s_offer[i].mv >= target * 1000 + 500 && (best < 0 || s_offer[i].mv > s_offer[best].mv)) best = i;
    return best;
}

/* ------------------------------------------------------------------ switching on */
bool supply_start(bool at_boot, char *why, size_t len)
{
    float v;
    if (s_state != OFF) return true;                             /* on already, or on its way */
    s_note[0] = 0;
    if (!supply_adjustable() && !at_boot) {
        v = radio_supply_volts();
        if (v < R5_MIN) { snprintf(why, len, "supply is %.1f V, the radio needs 12 V", (double)v); return false; }
        if (v > R5_MAX) { snprintf(why, len, "supply is %.1f V, too high for the radio", (double)v); return false; }
        radio_power_set(true);
        s_state = ON;
        return true;
    }
    s_state = CHARGER; s_patient = at_boot; s_t0 = 0; s_tried = s_nudged = 0;
    return true;
}

static const char *give_up(void) { supply_stop(); return s_why; }

const char *supply_poll(int64_t now)                             /* every 20 ms; returns the reason when switching on has failed */
{
    float target = supply_target(), v, u, e;
    if (now <= 0) now = 1;
    if (s_state == ON && !radio_power_get()) s_state = OFF;      /* switched off elsewhere */
    if (s_state == OFF || s_state == ON) return NULL;
    v = radio_supply_volts();
    u = supply_adjustable() ? radio_usb_volts() : v;
    if (!s_t0) { s_t0 = s_step = s_still = now; s_usb = u; }
    if (fabsf(u - s_usb) > 0.3f || u < 4.0f) { s_usb = u; s_still = now; }          /* it is still moving */
    else s_usb += (u - s_usb) * 0.2f;

    switch (s_state) {
    case CHARGER:                                                /* a charger starts at 5 V and raises its voltage within a second or two */
        if (!supply_adjustable()) {
            if (v < R5_MIN || v > R5_MAX) s_still = now;
            if (now - s_still > 200000) { radio_power_set(true); s_state = ON; }
            else if (now - s_t0 > WAIT_BOOT_US) { strcpy(s_why, "supply voltage not 12 V: radio not switched on"); return give_up(); }
            break;
        }
        if ((now - s_still > 200000 && (!s_patient || u > 8.0f || now - s_t0 > WAIT_BOOT_US / 2)) || now - s_t0 > WAIT_BOOT_US) s_state = s_listed ? PICK : LIST;
        break;
    case LIST:
        if (list_step()) {
            int st = s_known ? 0 : pd_read(PD_STATUS), i = pick(target);
            if (st < 0) s_tried = ~0u;                           /* the controller does not answer: take what is there */
            else if (!s_known && u < 6.0f && !(st >> 3 & 1)) s_tried = i < 0 ? ~0u : ~(1u << i);      /* a plain 5 V port, it seems: ask for one voltage, not for all four */
            s_state = PICK;
        }
        break;
    case PICK: {
        int i = pick(target);
        if (i >= 0 && !is_at(i) && (s_known || u < target + ROOM)) {      /* without a list: only when what is there will not do */
            s_asking = i; s_step = now; s_state = ASKED;
            pd_write(PD_REQUEST, s_offer[i].code);
            break;
        }
        if (u < target + 0.5f) {
            unsigned c = 1;
            while (FIXED_MV[c] < (target + ROOM) * 1000) c++;
            snprintf(s_why, sizeof s_why, "the charger gives %.1f V; for %.1f V at the radio it has to offer %u V or more", (double)u, (double)target, FIXED_MV[c] / 1000);
            return give_up();
        }
        if (u < target + ROOM) snprintf(s_note, sizeof s_note, "The charger gives only %.0f V: the radio may get less than %.1f V while it transmits.", (double)u, (double)target);
        if (s_trim_for != target) { s_trim = 0; s_trim_for = target; }
        converter(target + s_trim);
        s_state = SETTLE; s_t0 = s_step = now; s_good = s_cnt = 0; s_sum = 0; s_last = v;
        break; }
    case ASKED:
        if (is_at(s_asking) && now - s_still > 100000) s_state = PICK;
        else if (now - s_step > WAIT_PD_US) {
            /* some of these controllers ignore the first request: another one (9 V) in between makes them listen */
            if (!(s_nudged >> s_asking & 1)) { s_nudged |= 1u << s_asking; pd_write(PD_REQUEST, 1); s_state = NUDGED; s_step = now; }
            else { s_tried |= 1u << s_asking; s_state = PICK; }
        }
        break;
    case NUDGED:
        if (now - s_step > 300000) { pd_write(PD_REQUEST, s_offer[s_asking].code); s_state = ASKED; s_step = now; }
        break;
    case SETTLE:                                                 /* judged every 0.1 s.  Setting and measurement are filtered and the converter starts softly: the first 40 ms do not count */
        if (now - s_step > 40000) { s_sum += v; s_cnt++; }
        if (now - s_step < 100000 || !s_cnt) break;
        v = s_sum / s_cnt; e = target - v;
        s_step = now; s_sum = 0; s_cnt = 0;
        if (fabsf(e) <= CLOSE) {
            if (++s_good >= 2) { radio_power_set(true); s_state = ON; }
        } else if (now - s_t0 > (v > target ? 4000000 : 1000000)) {      /* down from a higher voltage takes longer: only a few resistors empty the capacitors */
            snprintf(s_why, sizeof s_why, "the converter gives %.1f V instead of %.1f V: radio not switched on", (double)v, (double)target);
            return give_up();
        } else {
            s_good = 0;
            if (fabsf(e) < 1.0f && s_last - v < 0.05f) {         /* near, and not still on its way down */
                s_trim += e;
                s_trim = s_trim > TRIM_MAX ? TRIM_MAX : s_trim < -TRIM_MAX ? -TRIM_MAX : s_trim;
                converter(target + s_trim);
            }
        }
        s_last = v;
        break;
    }
    return NULL;
}
