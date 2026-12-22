/*
 *  File Name    : ble_imu_app.h
 *  Description  : C header file containing BLE advertising defines, the payload v1 layout, the IMU packet struct,
 *                 and event bits and flags shared between the IMU and BLE Threads
 *
 *                 Payload v1 manufacturer data (after Renesas company ID 0x0036), little-endian:
 *                   [0]      Version (0x01)
 *                   [1]      Sequence number (+1 per new block, wraps at 255)
 *                   [2]      Flags (bit 0: 1 = moving, 0 = resting; bits 1-7 reserved)
 *                   [3..14]  Two X/Y/Z int16 accelerometer samples (+/-2 g, 16384 LSB/g)
 *                 Sequence 0 with all-zero samples is the boot placeholder (no data yet)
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
#define BLE_IMU_EVENT (0x1001U) // Bit pattern for new IMU data transmission
#define DEVICE_ID_LEN (6U) // Local name AD length: type + 5 name characters
#define IMU_SAMPLES_PER_PACKET (2U) // Number of IMU samples advertised in one payload
#define IMU_SAMPLE_BYTES (6U) // Number of bytes in one IMU accelerometer sample
#define IMU_HEADER_LEN (3U) // Version + Sequence + Motion flag
#define IMU_PAYLOAD_VER (0x01U) // IMU payload version
#define BLE_IMU_BUF_LEN (IMU_SAMPLE_BYTES * IMU_SAMPLES_PER_PACKET) // IMU buffer length for BLE advertising
#define ID_IMU_DATA_LEN (1U + 2U + IMU_HEADER_LEN + BLE_IMU_BUF_LEN) // Type + 2-byte company ID + IMU header + IMU buffer length
#define BLE_PAYLOAD_LEN (1U + DEVICE_ID_LEN + 1U + ID_IMU_DATA_LEN) // Total advertising payload
#define TYPE_LOCAL_NAME (0x09U) // AD type: Complete Local Name
#define TYPE_MANUFACTURER (0xFFU) // AD type: Manufacturer Specific Data
#define RENESAS_ID_LOW_BYTE (0x36U) // Renesas company ID low byte
#define RENESAS_ID_HIGH_BYTE (0x00U) // Renesas company ID high byte
#define IMU_PLACEHOLDER (0x00U) // Placeholder until first IMU sample arrives

extern EventGroupHandle_t g_ble_event_group_handle; // BLE event group handler
extern volatile bool g_ble_stack_ready; // BLE readiness callback flag
extern volatile bool g_ble_busy; // BLE Thread busy flag checked by Idle Hook
/* IMU BLE packet descriptor */
typedef struct {
    uint8_t seq; // Indicates current IMU block count
    uint8_t motion; // Accelerometer status flag
    int16_t samples[IMU_SAMPLES_PER_PACKET][3]; // 2D array holding an IMU sample block
} imu_ble_packet_t;

/* Allows compiler to check if payload exceeds 28-byte GTL max */
_Static_assert(BLE_PAYLOAD_LEN <= 28U, "BLE payload exceeds GTL maximum");
#endif /* BLE_IMU_APP_H_ */