/* Brionix OmniPTT firmware - shared declarations.  Copyright (c) 2026 Brionix, MIT License. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include "esp_err.h"

#define FW_VERSION      "0.7.0"

/* ---- board: Brionix OmniPTT rev 6, 7 and 8, which have the same circuit and the same pins (see hardware/scripts/design.py): what is said about rev 6 in
   these files holds for rev 7 and 8 too.  Rev 5 is recognised and works as well: there the radio gets the charger's 12 V ---- */
#define PIN_BOOT        0      /* button to ground */
#define PIN_USB_VSENSE  2      /* rev 6: ADC1 channel 1: USB-C supply voltage / 11 */
#define PIN_ISENSE      3      /* ADC1 channel 2: current monitor of the eFuse, 0.182 V per A (182 uA per A into 1 kOhm; rev 5: 0.218 V, 1.2 kOhm) */
#define PIN_VSENSE      8      /* ADC1 channel 7: voltage ahead of the eFuse / 11 (rev 6: output of the converter; rev 5: USB-C supply) */
#define PIN_PTT2        9      /* high = transmit through the second PTT contact (tip of the 3.5 mm plug, terminal contact PT2) */
#define PIN_RADIO_URX   10     /* serial data from the radio */
#define PIN_I2S_DOUT    11     /* to codec DSDIN  */
#define PIN_I2S_WS      12
#define PIN_I2S_DIN     13     /* from codec ASDOUT */
#define PIN_I2S_BCLK    14
#define PIN_PTT         16     /* high = transmit.  In programming mode: serial data to the radio, inverted (the PTT transistor inverts it back) */
#define PIN_PWR_EN      17     /* high = radio supply on (EN of the eFuse) */
#define PIN_VSET        18     /* rev 6: PWM signal that sets the converter: 12.65 V at 0 %, 5.0 V at 30 %; high all the time = converter stopped.  Pin open: 4.9 V */
#define PIN_I2S_MCLK    21
#define PIN_LED_WIFI    38
#define PIN_LED_RADIO   39     /* "RAD" on the board (rev 5: "12V") */
#define PIN_LED_RX      40
#define PIN_LED_TX      41
#define PIN_EFUSE_FLT   46     /* low = the eFuse has switched the radio supply off by itself; open drain, pull-up inside the ESP32 */
#define PIN_I2C_SCL     47
#define PIN_I2C_SDA     48
/* expansion sockets (470 Ohm in series, 100 pF to ground).  J4: this firmware leaves the two pins alone, they stay high-impedance;
   both are ADC1 inputs as well (channels 3 and 5).  J3: I2C.  On rev 6 the USB-C controller U7 (CH224A, address 0x22 or 0x23) hangs on the same
   bus and pulls it up; on rev 5 the bus is not used and has no pull-ups. */
#define PIN_EXP_TXD     4      /* J4 pin 3: serial data out, e.g. to a GPS receiver */
#define PIN_EXP_SCL     5      /* J3 pin 4 */
#define PIN_EXP_RXD     6      /* J4 pin 4: serial data in */
#define PIN_EXP_SDA     7      /* J3 pin 3 */

#define SAMPLE_RATE     16000
#define FRAME_SAMPLES   320    /* 20 ms */

/* ---- settings (stored in NVS) ---- */
typedef struct {
    uint32_t magic;               /* layout version */
    char     ssid[33], wifi_pass[65], hostname[32];
    uint8_t  pw_salt[16], pw_hash[32], sess_key[32];
    bool     pw_set;
    uint16_t tx_timeout_s;        /* longest single transmission */
    uint8_t  rx_gain_db;          /* codec input amplifier: 0, 3 .. 30 dB */
    uint8_t  tx_atten_db;         /* codec output attenuation: 0 (loudest) .. 40 dB */
    uint8_t  squelch;             /* 0 = always stream; else level (0..100) above which received audio is streamed */
    bool     power_control;       /* the radio is powered through this board */
    bool     power_at_boot;       /* switch the radio on when the device starts */
    uint8_t  tx_guard_s;          /* radio switched off when it transmits this long without the button; 0 = not watched */
    uint8_t  tx_current_ca;       /* radio current above which it is taken to be transmitting, in 0.01 A */
    uint32_t prog_baud;           /* speed of the radio's serial port in programming mode */
    uint8_t  prog_pace_ms;        /* pause between the first bytes of a programming session, in ms; 0 = none (see prog.c) */
    bool     dual_ptt;            /* the radio has two PTT buttons: the second PTT output may be used.  Off: that output is never switched on */
    uint8_t  radio_dv;            /* supply voltage of the radio in 0.1 V (board revision 6) */
} settings_t;
#define RADIO_DV_MIN     50       /* 5.0 V, also the default */
#define RADIO_DV_MAX     125      /* 12.5 V */
extern settings_t g_set;
esp_err_t settings_load(void);
esp_err_t settings_save(void);
void      settings_factory_reset(void);
void      settings_set_password(const char *pw);
bool      settings_check_password(const char *pw);
void      settings_session_token(char out[65]);          /* hex, changes with the password */
bool      settings_boot_try(bool begin);                 /* see settings.c */

/* ---- radio control ---- */
void  radio_init(void);
int   radio_ptt_get(void);                               /* 0 = not transmitting, 1 = PTT, 2 = second PTT */
void  radio_ptt_set(int which);                          /* 0 = off.  Only one of the two is ever on; 2 only with the setting dual_ptt */
bool  radio_power_get(void);
void  radio_power_set(bool on);                          /* the eFuse.  Not to be called directly: supply_start() and supply_stop() */
float radio_supply_volts(void);                          /* ahead of the eFuse: what the radio gets, or would get */
float radio_current_amps(void);
int   radio_board(void);                                 /* revision of the board: 5 or 6 */
float radio_usb_volts(void);                             /* rev 6: voltage from the charger */
#define CONVERTER_STOP  1024
void  radio_converter(unsigned duty);                    /* rev 6: 0 .. CONVERTER_STOP, share of the time the setting pin is high; CONVERTER_STOP = converter stopped */
int   pd_read(uint8_t reg);                              /* rev 6: one register of the USB-C controller, -1 = no answer */
bool  pd_write(uint8_t reg, uint8_t val);
bool  radio_efuse_fault(void);                           /* the eFuse reports that it has switched off (overload, over-temperature) */
bool  boot_button_pressed(void);
enum { LED_WIFI, LED_RADIO, LED_RX, LED_TX, LED_COUNT };
void  led_set(int led, bool on);
/* the radio's serial port, used in programming mode only; it takes over the PTT line */
bool   radio_serial_begin(uint32_t baud);
void   radio_serial_end(void);
void   radio_serial_write(const uint8_t *data, size_t len);
size_t radio_serial_read(uint8_t *data, size_t max);     /* what has arrived so far, without waiting */

/* ---- lights (leds.c) ---- */
void  leds_update(uint32_t tick, bool setup, bool connected);   /* every 20 ms */

/* ---- programming mode (prog.c): the radio's serial port as a TCP port, for CHIRP ---- */
#define PROG_PORT       8023
#define PROG_DEFAULT_S  900
bool        prog_start(uint32_t client_ip, unsigned seconds, const char **why);   /* client_ip: IPv4 address in network byte order */
void        prog_stop(void);
bool        prog_active(void);
bool        prog_connected(void);
unsigned    prog_seconds_left(void);
uint32_t    prog_client_ip(void);

/* ---- the radio's supply (supply.c) ---- */
void        supply_init(void);
bool        supply_adjustable(void);                     /* rev 6: the voltage for the radio is a setting */
float       supply_target(void);                         /* the voltage the radio is to get */
bool        supply_start(bool at_boot, char *why, size_t len);  /* begin switching the radio on; false (with the reason) when that is not possible */
bool        supply_starting(void);                       /* under way: takes 0.4 s, or some seconds when the charger has to change its voltage */
void        supply_stop(void);                           /* radio off, at once */
const char *supply_poll(int64_t now_us);                 /* every 20 ms, called by guard_poll() */
const char *supply_note(void);                           /* the charger is a little weak for the voltage set; else NULL */

/* ---- supervision of supply voltage and radio current (guard.c) ---- */
const char *guard_poll(int64_t now_us);                  /* every 20 ms; returns the reason when the radio must be switched off now */
const char *guard_fault(void);                           /* why the radio was switched off, until it is switched on again; else NULL */
const char *guard_warning(void);
bool        guard_supply_low(char *why, size_t len);     /* rev 5, radio off: true when the charger does not give the 12 V the radio needs */
void        guard_power_at_boot(void);                   /* "switch the radio on at start-up" */
float       guard_volts(void);                           /* what the radio gets */
float       guard_usb_volts(void);                       /* what the charger gives */
float       guard_amps(void);

/* ---- audio ---- */
esp_err_t audio_init(void);
void      audio_apply_gains(void);
size_t    audio_tx_write(const int16_t *pcm, size_t samples);   /* queue audio for transmission (played only while PTT is on) */
int       audio_rx_level(void);                                  /* 0..100 */
bool      audio_receiving(void);
bool      audio_ok(void);
typedef void (*audio_rx_cb_t)(const int16_t *pcm, size_t samples);
void      audio_set_rx_callback(audio_rx_cb_t cb);

/* ---- TLS certificate (tls.c) ---- */
esp_err_t      tls_get_cert(char **cert_pem, char **key_pem);   /* creates key and certificates on first use and when the host name has changed */
bool           tls_missing(void);                               /* true when tls_get_cert() is going to make a new one */
void           tls_set_ip(uint32_t ip);                         /* address to put in a new certificate, network byte order */
void           tls_set_time(int64_t now);                       /* date for the next certificate, seconds since 1970 */
esp_err_t      tls_forget(void);                                /* the next start makes a new certificate */
const uint8_t *tls_get_ca(size_t *len);                         /* the authority's certificate (DER), for phones */
const char    *tls_names(void);
const char    *tls_until(void);                                 /* YYYY-MM-DD */

/* ---- web ---- */
esp_err_t web_start(void);            /* https server: page, login, settings, websocket */
esp_err_t web_start_setup(void);      /* plain http server for first-time setup (access-point mode) */
void      web_poll(void);             /* call every 20 ms: transmit watchdogs, status broadcast */
int       web_clients(void);
