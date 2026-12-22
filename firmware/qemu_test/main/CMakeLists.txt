set(FW ../../main)
idf_component_register(
    SRCS "qemu_main.c" "${FW}/web.c" "${FW}/settings.c" "${FW}/tls.c" "${FW}/supply.c" "${FW}/guard.c" "${FW}/leds.c" "${FW}/prog.c"
    INCLUDE_DIRS "${FW}"
    PRIV_REQUIRES nvs_flash mbedtls esp_timer esp_https_server esp_http_server esp_wifi esp_eth esp_netif esp_event app_update driver
    EMBED_TXTFILES "${FW}/www/index.html" "${FW}/www/login.html" "${FW}/www/settings.html" "${FW}/www/setup.html" "${FW}/www/modem.js")
