/* Brionix OmniPTT firmware - what the four lights show.  Copyright (c) 2026 Brionix, MIT License.

   PWR   (not driven from here: it hangs on the 3.3 V rail)
   WIFI  slow blink: waiting for first-time setup    fast blink: joining the network    on: connected
         on with a short gap every 2 s: connected and a browser has the operating page open
   RAD   (12V on board revision 5)  on: radio supply switched on    slow blink: being switched on
         fast blink: switched off because of a fault (see the page)    off: switched off
   RX    on: the radio receives a signal
   TX    on: transmitting
   RX and TX alternating: programming mode (the radio's serial port is open for CHIRP)

   Uses no hardware of its own, so the same file runs in the PC test (host_test). */
#include "omniptt.h"

void leds_update(uint32_t tick, bool setup, bool connected)      /* tick counts 20 ms steps */
{
    bool tx = radio_ptt_get();
    led_set(LED_WIFI, setup ? (tick / 25) & 1 : !connected ? (tick / 5) & 1 : web_clients() > 0 ? tick % 100 >= 5 : true);
    led_set(LED_RADIO, guard_fault() ? (tick / 5) & 1 : supply_starting() ? (tick / 12) & 1 : radio_power_get());
    if (prog_active()) {
        led_set(LED_RX, (tick / 12) & 1);
        led_set(LED_TX, !((tick / 12) & 1));
    } else {
        led_set(LED_RX, !tx && audio_receiving());
        led_set(LED_TX, tx);
    }
}
