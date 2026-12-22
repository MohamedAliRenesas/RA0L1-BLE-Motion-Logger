/*
 *  File Name    : ble_thread_entry.c
 *  Description  : C source file containing the BLE Thread, which boots the DA14531 and advertises payload v1
 *                 IMU blocks (sequence number, motion flag, two X/Y/Z samples) received from the IMU Thread
 *  Creation Date: 2025-11-25
 *  Author: Mohamed Ali	<mohamed.ali.zg@renesas.com>
 */
#include "ble_thread.h"
#include "ble_imu_app.h"

/* BLE Thread busy flag. True on init so Idle Hook doesn't prematurely enter Software Standby */
volatile bool g_ble_busy = true;
volatile bool g_ble_stack_ready = false; // BLE GAP callback flag
EventGroupHandle_t g_ble_event_group_handle; // BLE event handle used by GTL driver

/* Unused GATT server/client callback parameters referenced by g_ble_abs0_cfg */
ble_abs_gatt_server_callback_set_t gs_abs_gatts_cb_param[] = {
	{ .gatt_server_callback_function = NULL },
	{ .gatt_server_callback_function = NULL },
};
ble_abs_gatt_client_callback_set_t gs_abs_gattc_cb_param[] = {
	{ .gatt_client_callback_function = NULL },
	{ .gatt_client_callback_function = NULL },
};

/* BLE Thread entry function */
/* pvParameters contains TaskHandle_t */
void ble_thread_entry(void *pvParameters) {
	FSP_PARAMETER_NOT_USED(pvParameters);
	g_ble_event_group_handle = xEventGroupCreate(); // Create BLE event group
	imu_ble_packet_t packet = { 0 }; // Struct for IMU Thread queue storage

	/* Initialize BLE GAP parameters */
	st_ble_gap_adv_param_t ble_param = { 0 };
	ble_param.adv_prop_type = BLE_GAP_LEGACY_PROP_ADV_NONCONN_IND;
	ble_param.adv_intv_min = ble_param.adv_intv_max = BLE_GAP_INTERVAL_UNITS;
	ble_param.adv_ch_map = BLE_GAP_ADV_CH_ALL;

	/* Initialize BLE GAP data and payload */
	st_ble_gap_adv_data_t ble_data = { 0 };
	ble_data.data_type = BLE_GAP_ADV_DATA_MODE;

	/* Payload used in BLE advertising */
	uint8_t payload[BLE_PAYLOAD_LEN] = {
		DEVICE_ID_LEN,
		TYPE_LOCAL_NAME,
		'R',
		'A',
		'0',
		'L',
		'1',
		ID_IMU_DATA_LEN,
		TYPE_MANUFACTURER,
		RENESAS_ID_LOW_BYTE,
		RENESAS_ID_HIGH_BYTE,
		IMU_PAYLOAD_VER,
		IMU_PLACEHOLDER,
		IMU_PLACEHOLDER,
		IMU_PLACEHOLDER,
		IMU_PLACEHOLDER,
		IMU_PLACEHOLDER,
		IMU_PLACEHOLDER,
		IMU_PLACEHOLDER,
		IMU_PLACEHOLDER,
		IMU_PLACEHOLDER,
		IMU_PLACEHOLDER,
		IMU_PLACEHOLDER,
		IMU_PLACEHOLDER,
		IMU_PLACEHOLDER,
		IMU_PLACEHOLDER
	};

	ble_data.p_data = payload; // Consists of device name, ID, and IMU buffer
	ble_data.data_length = sizeof(payload);
	const uint8_t imu_offset = BLE_PAYLOAD_LEN - BLE_IMU_BUF_LEN; // Index to start of IMU buffer
	const uint8_t header_offset = imu_offset - IMU_HEADER_LEN; // Index to start of IMU struct fields

	/* Bring up DA14531, initialize BLE stack and GAP layer */
	RM_BLE_ABS_Open(&g_ble_abs0_ctrl, &g_ble_abs0_cfg);

	/* Execute queued BLE tasks until stack is initialized */
	while (!g_ble_stack_ready) {
		R_BLE_Execute();
		/* Put BLE Thread to sleep until GTL driver has something to process */
		xEventGroupWaitBits(g_ble_event_group_handle, BLE_EVENT_PATTERN, pdTRUE, pdFALSE, portMAX_DELAY);
	}

	R_BLE_GAP_SetAdvParam(&ble_param); // Store advertising parameters in BLE driver
	R_BLE_GAP_SetAdvSresData(&ble_data); // Store advertising data in BLE driver
	R_BLE_GAP_StartAdv(0, 0, 0); // Build and send advertising event to DA14531

	/* DA14531 advertises X/Y/Z data upon WOM interrupt from IMU Thread */
	while (1) {
		do {
			R_BLE_Execute(); // Drain queued BLE events
		} while (!R_BLE_IsTaskFree());

		/* Sleep until new BLE event arrives */
		g_ble_busy = false; // Clear flag to allow for Idle Hook LPM entry
		EventBits_t bits = xEventGroupWaitBits(g_ble_event_group_handle, BLE_EVENT_PATTERN | BLE_IMU_EVENT, pdTRUE, pdFALSE, portMAX_DELAY);
		g_ble_busy = true; // Reinstate flag to maintain UART comms

		/* Update BLE payload if IMU event bits are set */
		if (bits & BLE_IMU_EVENT) {
			/* Copy IMU queue into local packet struct */
			if (xQueueReceive(g_imu_buf, &packet, 0) == pdPASS) {
				payload[header_offset + 1] = packet.seq; // Update payload with sequence
				payload[header_offset + 2] = packet.motion; // Update payload with motion flag

				/* Copy IMU samples into BLE payload and advertise */
				memcpy(&payload[imu_offset], packet.samples, BLE_IMU_BUF_LEN);
				R_BLE_GAP_StopAdv(0); // Stop advertising
				R_BLE_GAP_SetAdvSresData(&ble_data); // Store advertising data in BLE driver
				R_BLE_GAP_StartAdv(0, 0, 0); // Resume advertising with new data
			}
		}
	}
}

/* GAP callback indicating stack initialization */
void gap_cb(uint16_t type, ble_status_t result, st_ble_evt_data_t *p_data) {
	(void) result;
	(void) p_data;
	if (type == BLE_GAP_EVENT_STACK_ON) {
		g_ble_stack_ready = true; // BLE stack is ready
	}
}

/* Unused vendor-specific callback */
void vs_cb(uint16_t type, ble_status_t result, st_ble_vs_evt_data_t *p_data) {
	(void) result;
	(void) p_data;
	(void) type;
}
