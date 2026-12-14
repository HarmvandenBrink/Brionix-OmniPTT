/* Brionix OmniPTT firmware - supervision of the supply voltage and the radio current.  Copyright (c) 2026 Brionix, MIT License.

   The radio is fed through the board (USB-C PD -> fuse -> eFuse -> battery eliminator).  The eFuse protects by itself against
   a short circuit, a long overload and an input above 16.8 V, and it keeps the radio's capacitor from feeding back into a
   supply that has dropped; it also tells how much current the radio draws: little while listening, much more while transmitting.  This file decides when the radio may be switched on and when it has to be
   switched off:
     - the supply is too low (a USB-C charger without a 12 V output gives 5 V) or too high;
     - the radio draws more than the board is made for, or the eFuse reports that it has switched off;
     - the radio transmits although nobody holds the button (a stuck transmitter).
   It uses no hardware of its own: only radio_*() and the settings, so the same file runs in the PC test (host_test). */
#include <stdio.h>
#include "omniptt.h"

#define V_ON_MIN       10.5f      /* below this the radio is not switched on */
#define V_RUN_MIN      9.0f       /* below this for 0.3 s: switched off */
#define V_MAX          16.0f      /* above this: not switched on; for 0.1 s while on: switched off */
#define I_MAX          2.4f       /* above this for 0.1 s: switched off (the eFuse itself limits at 2.5 .. 3.1 A) */
#define SETTLE_US      400000     /* after switching on: the capacitor in the battery eliminator charges */
#define PTT_SETTLE_US  700000     /* after the button changes: the radio needs a moment to follow */
#define BOOT_WAIT_US   5000000    /* switch-on at start: time allowed for the USB-C charger to go from 5 V to 12 V */

static const char *s_fault, *s_warn;
static int64_t s_on_at, s_ptt_change, s_low, s_high, s_over, s_stuck, s_flt, s_boot_t0, s_boot_ok;
static bool s_was_on, s_was_ptt, s_boot_wanted, s_have;
static float s_v, s_i;

static int64_t held(int64_t *since, bool cond, int64_t now)      /* how long 'cond' has been true without interruption */
{
    if (!cond) { *since = 0; return 0; }
    if (!*since) *since = now;
    return now - *since;
}

const char *guard_fault(void) { return s_fault; }
const char *guard_warning(void) { return s_warn; }
float guard_volts(void) { return s_have ? s_v : radio_supply_volts(); }
float guard_amps(void) { return s_i; }
void guard_power_at_boot(void) { s_boot_t0 = s_boot_ok = 0; s_boot_wanted = true; }

bool guard_power_refused(char *why, size_t len)                  /* true (with the reason) when the radio may not be switched on now */
{
    float v = radio_supply_volts();
    if (v < V_ON_MIN) { snprintf(why, len, "supply is %.1f V, the radio needs 12 V", (double)v); return true; }
    if (v > V_MAX) { snprintf(why, len, "supply is %.1f V, too high for the radio", (double)v); return true; }
    return false;
}

const char *guard_poll(int64_t now)       /* every 20 ms; returns the reason when the radio has to be switched off right now */
{
    bool on = radio_power_get(), ptt = radio_ptt_get();
    float v = radio_supply_volts(), i = radio_current_amps(), thr = g_set.tx_current_ca / 100.0f;
    const char *trip = NULL;
    if (now <= 0) now = 1;
    if (!s_have) { s_v = v; s_i = i; s_have = true; }
    s_v += (v - s_v) * 0.25f; s_i += (i - s_i) * 0.25f;          /* smoothed values for the display */

    if (s_boot_wanted) {                                         /* switch-on at start, once the supply has been in range for 0.2 s */
        if (!s_boot_t0) s_boot_t0 = now;
        if (!g_set.power_control || on) s_boot_wanted = false;
        else if (held(&s_boot_ok, v >= V_ON_MIN && v <= V_MAX, now) > 200000) { s_boot_wanted = false; radio_power_set(true); on = true; }
        else if (now - s_boot_t0 > BOOT_WAIT_US) { s_boot_wanted = false; s_fault = "supply voltage not 12 V: radio not switched on"; }
    }
    if (on && !s_was_on) { s_on_at = now; s_fault = NULL; }      /* switched on (again): earlier fault is cleared */
    if (ptt != s_was_ptt) s_ptt_change = now;
    s_was_on = on; s_was_ptt = ptt;
    if (!on || !g_set.power_control) { s_low = s_high = s_over = s_stuck = s_flt = 0; s_warn = NULL; return NULL; }
    if (now - s_on_at < SETTLE_US) return NULL;

    if (held(&s_high, v > V_MAX, now) > 100000) trip = "supply voltage too high: radio switched off";
    else if (held(&s_low, v < V_RUN_MIN, now) > 300000) trip = "supply voltage too low: radio switched off";
    else if (held(&s_over, i > I_MAX, now) > 100000) trip = "radio draws too much current: switched off";
    else if (held(&s_flt, radio_efuse_fault(), now) > 40000)     /* the fault line also goes low when the supply falls below what the radio's capacitor still holds */
        trip = v < V_ON_MIN ? "supply voltage dropped: radio switched off" : "overload or short circuit at the radio output: switched off";
    else if (g_set.tx_guard_s && held(&s_stuck, !ptt && now - s_ptt_change > PTT_SETTLE_US && i > thr, now) > (int64_t)g_set.tx_guard_s * 1000000)
        trip = "radio transmitted without the button: switched off";
    s_warn = ptt && now - s_ptt_change > PTT_SETTLE_US && i < thr ? "the radio does not seem to transmit" : NULL;
    if (trip) { s_fault = trip; s_low = s_high = s_over = s_stuck = s_flt = 0; s_warn = NULL; }
    return trip;
}
