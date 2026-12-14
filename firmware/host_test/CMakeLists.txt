# Host test: builds the firmware's web module (web.c, settings.c) for the PC ("linux" target of ESP-IDF) with a simulated
# radio and audio codec, so that sign-in, settings, the WebSocket protocol and the transmit safeguards can be exercised
# without hardware.  See README.md in this folder.
cmake_minimum_required(VERSION 3.16)
set(COMPONENTS main)
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(omniptt_host_test)
