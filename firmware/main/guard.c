/* Brionix OmniPTT firmware - supervision of the supply voltage and the radio current.  Copyright (c) 2026 Brionix, MIT License.

   The radio is fed through the board: USB-C charger -> fuse -> converter (board revision 6) -> eFuse -> radio.  The eFuse protects by itself
   against a short circuit, a long overload and a voltage that is far too high (14.2 V; 16.8 V on revision 5), and it keeps the radio's capacitor
   from feeding back into a supply that has dropped; it also tells how much current the radio draws: little while listening, much more while
   transmitting.  How the radio is switched on, and with which voltage, is in supply.c.  This file watches, and decides when it has to be switched off:
     - the voltage for the radio is too low or too high;
     - the radio draws more than the board is made for, or the eFuse reports that it has switched off;
     - the radio transmits although nobody holds the button (a stuck transmitter).
   It uses no hardware of its own: only radio_*(), supply_*() and the settings, so the same file runs in the PC test (host_test). */
#include <stdio.h>
#include "omniptt.h"

/* revision 5: the charger's 12 V */
#define R5_ON_MIN      10.5f      /* below this the radio is not switched on */
#define R5_LOW         9.0f       /* below this for 0.3 s: switched off */
#define R5_HIGH        16.0f      /* above this: not switched on; for 0.1 s while on: switched off */
#define R5_I_MAX       2.4f       /* above this for 0.1 s: switched off (the eFuse itself limits at 2.5 .. 3.1 A) */
/* revision 6: the voltage that is set */
#define R6_LOW         0.85f      /* below this share of it for 0.3 s: switched off */
#define R6_HIGH        0.6f       /* this much above it for 0.04 s: switched off (V) */
#define R6_I_MAX       3.1f       /* the eFuse itself limits at 3.0 .. 3.7 A */
#define SETTLE_US      400000     /* after switching on: the capacitor in the battery eliminator charges */
#define PTT_SETTLE_US  700000     /* after the button changes: the radio needs a moment to follow */
#define BOOT_WELL_US   15000000   /* the board still runs this long after switching the radio on at start-up: that went well */

static const char *s_fault, *s_warn;
static int64_t s_on_at, s_ptt_change, s_low, s_high, s_over, s_stuck, s_flt, s_boot_at;
static bool s_was_on, s_was_ptt, s_was_starting, s_have, s_boot;
static float s_v, s_i, s_u;

static int64_t held(int64_t *since, bool cond, int64_t now)      /* how long 'cond' has been true without interruption */
{
    if (!cond) { *since = 0; return 0; }
    if (!*since) *since = now;
    return now - *since;
}

const char *guard_fault(void) { return s_fault; }
const char *guard_warning(void) { return s_warn ? s_warn : supply_note(); }
float guard_volts(void) { return s_have ? s_v : radio_supply_volts(); }
float guard_usb_volts(void) { return !supply_adjustable() ? guard_volts() : s_have ? s_u : radio_usb_volts(); }
float guard_amps(void) { return s_i; }

void guard_power_at_boot(void)
{
    if (!settings_boot_try(true)) { s_fault = "the board restarted while switching the radio on: do that by hand"; return; }
    s_boot = true; s_boot_at = 0;
    supply_start(true, NULL, 0);
}

bool guard_supply_low(char *why, size_t len)
{
    /* revision 6: the charger is only asked for more when the radio is to be switched on, so its voltage before that says little */
    if (supply_adjustable() || guard_volts() >= R5_ON_MIN) return false;
    snprintf(why, len, "supply is %.1f V, the radio needs 12 V", (double)guard_volts());
    return true;
}

const char *guard_poll(int64_t now)       /* every 20 ms; returns the reason when the radio has to be switched off right now */
{
    bool on, ptt = radio_ptt_get(), r6 = supply_adjustable();
    const char *trip = supply_poll(now);                         /* steps of switching on: a reason here means that it has failed */
    float v = radio_supply_volts(), i = radio_current_amps(), u = r6 ? radio_usb_volts() : v, thr = g_set.tx_current_ca / 100.0f;
    float low = r6 ? supply_target() * R6_LOW : R5_LOW, high = r6 ? supply_target() + R6_HIGH : R5_HIGH;
    if (now <= 0) now = 1;
    if (!s_have) { s_v = v; s_i = i; s_u = u; s_have = true; }
    s_v += (v - s_v) * 0.25f; s_i += (i - s_i) * 0.25f; s_u += (u - s_u) * 0.25f;          /* smoothed values for the display */

    if (s_boot) {
        if (!s_boot_at) s_boot_at = now;
        else if (now - s_boot_at > BOOT_WELL_US) { s_boot = false; settings_boot_try(false); }
    }
    if (supply_starting() && !s_was_starting) s_fault = NULL;    /* a new attempt: the earlier fault is cleared */
    s_was_starting = supply_starting();
    if (trip) { s_fault = trip; s_was_on = false; return trip; }
    on = radio_power_get();
    if (on && !s_was_on) { s_on_at = now; s_fault = NULL; }      /* switched on (again): earlier fault is cleared */
    if (ptt != s_was_ptt) s_ptt_change = now;
    s_was_on = on; s_was_ptt = ptt;
    if (!on || !g_set.power_control) { s_low = s_high = s_over = s_stuck = s_flt = 0; s_warn = NULL; return NULL; }

    if (held(&s_high, v > high, now) > (r6 ? 40000 : 100000)) trip = "supply voltage too high: radio switched off";
    else if (now - s_on_at < SETTLE_US) return NULL;             /* too high is never waited for; the rest only counts once the radio has started */
    else if (held(&s_low, v < low, now) > 300000) trip = "supply voltage too low: radio switched off";
    else if (held(&s_over, i > (r6 ? R6_I_MAX : R5_I_MAX), now) > 100000) trip = "radio draws too much current: switched off";
    else if (held(&s_flt, radio_efuse_fault(), now) > 40000)     /* the fault line also goes low when the supply falls below what the radio's capacitor still holds */
        trip = v < (r6 ? low * 1.08f : R5_ON_MIN) ? "supply voltage dropped: radio switched off" : "overload or short circuit at the radio output: switched off";
    else if (g_set.tx_guard_s && held(&s_stuck, !ptt && now - s_ptt_change > PTT_SETTLE_US && i > thr, now) > (int64_t)g_set.tx_guard_s * 1000000)
        trip = "radio transmitted without the button: switched off";
    s_warn = ptt && now - s_ptt_change > PTT_SETTLE_US && i < thr ? "Check the radio: it does not seem to transmit." : NULL;
    if (trip) { s_fault = trip; s_low = s_high = s_over = s_stuck = s_flt = 0; s_warn = NULL; }
    return trip;
}
