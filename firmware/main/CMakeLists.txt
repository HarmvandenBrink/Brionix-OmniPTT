idf_component_register(
    SRCS "main.c" "settings.c" "radio.c" "supply.c" "guard.c" "leds.c" "prog.c" "audio.c" "web.c" "tls.c"
    INCLUDE_DIRS "."
    EMBED_TXTFILES "www/index.html" "www/login.html" "www/settings.html" "www/setup.html" "www/modem.js")
