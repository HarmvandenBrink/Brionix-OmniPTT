idf_component_register(
    SRCS "host_main.c" "../../main/web.c" "../../main/settings.c" "../../main/supply.c" "../../main/guard.c" "../../main/leds.c" "../../main/prog.c" "../../main/tls.c"
    INCLUDE_DIRS "../../main"
    PRIV_REQUIRES esp_http_server nvs_flash mbedtls esp_timer esp_system esp_event esp_hw_support
    EMBED_TXTFILES "../../main/www/index.html" "../../main/www/login.html" "../../main/www/settings.html" "../../main/www/setup.html" "../../main/www/modem.js")
