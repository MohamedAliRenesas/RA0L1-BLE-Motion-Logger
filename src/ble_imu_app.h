/*
 *  File Name    : ble_imu_app.h
 *  Description  : C header file consisting of BLE advertising defines, event bits, and flags shared between threads
 *  Creation Date: 2025-11-25
 *  Author: Mohamed Ali	<mohamed.ali.zg@renesas.com>
 */
#ifndef BLE_IMU_APP_H_
#define BLE_IMU_APP_H_
#include <stdbool.h>
#include "FreeRTOS.h"
#include "event_groups.h"

#define BLE_EVENT_PATTERN (0x0A0AU) // Event bits set by GTL driver when it has work queued
#define BLE_GAP_INTERVAL_UNITS (320U) // 320 x .625 = 200 ms between advertising packets
#define BLE_IMU_EVENT (0x1001) // Bit pattern for new IMU data transmission
#define BLE_IMU_BUF_LEN ((uint8_t) 6) // IMU buffer length for BLE advertising
#define DEVICE_ID_LEN (6) // Local name AD length: type + 5 name characters
#define TYPE_LOCAL_NAME (0x09) // AD type: Complete Local Name
#define TYPE_MANUFACTURER (0xFF) // AD type: Manufacturer Specific Data
#define ID_IMU_DATA_LEN (9) // Manufacturer AD length: type + 2-byte company ID + 6 IMU bytes
#define BLE_PAYLOAD_LEN (17) // Total advertising payload
#define RENESAS_ID_LOW_BYTE (0x36) // Renesas company ID low byte
#define RENESAS_ID_HIGH_BYTE (0x00) // Renesas company ID high byte
#define IMU_PLACEHOLDER (0xFF) // Placeholder until first IMU sample arrives


extern EventGroupHandle_t g_ble_event_group_handle; // BLE event group handler
extern volatile bool g_ble_stack_ready; // BLE readiness callback flag
extern volatile bool g_ble_busy; // BLE Thread busy flag checked by Idle Hook
#endif /* BLE_IMU_APP_H_ */