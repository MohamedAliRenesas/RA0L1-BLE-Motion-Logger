/*
 *  File Name    : qe_ble_profile.h
 *  Description  : C header file consisting of the GATT attribute struct and profile table declaration for the GTL driver
 *  Creation Date: 2025-12-15
 *  Author: Mohamed Ali	<mohamed.ali.zg@renesas.com>
 */
#ifndef QE_BLE_PROFILE_H
#define QE_BLE_PROFILE_H

#include <stdint.h>

/* UUID sizes in bytes (the driver compares these against attribute_t.uuid_length) */
#define QE_BLE_PROFILE_UUID_SIZE_ADOPTED (2U)  // 16-bit UUID assigned by the Bluetooth SIG
#define QE_BLE_PROFILE_UUID_SIZE_CUSTOM  (16U) // 128-bit custom UUID

/* Number of entries in qe_ble_profile[] */
#define QE_ATTRIBUTE_HANDLE_PROFILE_END (1U)

/* GATT write-request message, defined inside r_ble_gtl.c */
struct r_ble_gtl_gattc_write_req_ind;

/* Optional handler the driver calls when a peer writes an attribute. Return 0 to accept the write. */
typedef uint8_t (*r_ble_gtl_attr_write_cmd_t)(uint16_t conn_hdl, uint16_t db_index,
		struct r_ble_gtl_gattc_write_req_ind *p_param);

/* One entry per GATT attribute */
typedef struct {
	uint16_t handle;                   // Attribute handle (its index in qe_ble_profile[])
	uint16_t encapsulated_attributes;  // Entry [0]: total entries. Service declaration: entries in the service, itself included
	uint8_t permissions;               // 0x01 read, 0x02 write. Service declaration: security in bits 7:5 (0x00 = none)
	uint8_t *uuid;                     // Attribute type, little-endian (e.g. 0x2800 primary service, 0x2803 characteristic)
	uint8_t uuid_length;               // 2 or 16
	uint8_t *value;                    // Attribute value buffer
	uint16_t value_length;             // Value length in bytes
	uint8_t notify_read;               // 1 = application supplies the value when a peer reads it
	r_ble_gtl_attr_write_cmd_t p_write_cmd_cb; // Write handler, or NULL
} attribute_t;

extern attribute_t qe_ble_profile[QE_ATTRIBUTE_HANDLE_PROFILE_END];

#endif /* QE_BLE_PROFILE_H */
