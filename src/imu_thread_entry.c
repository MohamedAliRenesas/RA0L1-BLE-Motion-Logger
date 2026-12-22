/*
 *  File Name    : imu_thread_entry.c
 *  Description  : C source file containing the IMU Thread, which configures wake-on-motion, reads X/Y/Z samples
 *                 with one retry on IIC failure, fades the LED based on motion, and packs samples into payload v1
 *                 blocks for the BLE Thread. Also contains the motion IRQ callback and the LPM Idle Hook
 *  Creation Date: 2025-11-25
 *  Author: Mohamed Ali	<mohamed.ali.zg@renesas.com>
 */
#include "imu_thread.h"
#include "imu.h"
#include "ble_imu_app.h"
#include <stdlib.h>

/* IMU Thread busy flag. True on init to avoid premature LPM entry */
static volatile bool g_imu_busy = true;
extern TaskHandle_t imu_thread; // IMU Thread handle

/* IMU Thread entry function */
void imu_thread_entry(void *pvParameters) {
	FSP_PARAMETER_NOT_USED(pvParameters);
	fsp_err_t err;
	imu_ble_packet_t packet = { 0 }; // IMU struct used in BLE advertising
	uint8_t sample_index = 0; // Index of IMU sample slot
	uint8_t seq = 1; // Indicates current IMU block
	int16_t accel_data[IMU_BUF_LEN] = { 0 }; // Current accelerometer data buffer
	int16_t accel_prev[IMU_BUF_LEN] = { 0 }; // Previous accelerometer data buffer
	bool prev_valid = false; // Validity flag for accel_prev
	uint32_t motion_level = 0; // Motion-based PWM duty cycle counts
	int32_t accel_diff = 0; // Stores difference of current and previous accel samples
	uint32_t accel_total = 0; // Stores total sample difference used for PWM step calculation
	TickType_t imu_timeout = portMAX_DELAY; // Timeout for Task Notification consumption

	imu_init(); // Initialize IMU
	imu_reg_write(INTF_CONFIG0, INTF_LITTLE_ENDIAN); // Configure little-endian sensor reporting
	imu_reg_write(INT_CONFIG, INT_CONFIG_INT1); // Configure INT1 in pulse mode, push-pull, active high
	imu_reg_write(ACCEL_CONFIG0, ACCEL_CONFIG_LPM); // Configure accelerometer for LPM operation
	imu_reg_write(PWR_MGMT0, ACCEL_LOW_NOISE); // Power accelerometer in low-noise for MREG1 access
	R_BSP_SoftwareDelay(20, BSP_DELAY_UNITS_MILLISECONDS); // Wait 20 ms to account for startup

	/* Configure MREG1 thresholds for 50 mg per axis */
	imu_mreg1_write(ACCEL_WOM_X_THR, WOM_THR_50); // Set X axis threshold
	imu_mreg1_write(ACCEL_WOM_Y_THR, WOM_THR_50); // Set Y axis threshold
	imu_mreg1_write(ACCEL_WOM_Z_THR, WOM_THR_50); // Set Z axis threshold

	imu_reg_write(INT_SOURCE1, INT_SOURCE1_XYZ); // Send X/Y/Z motion interrupts to INT1
	imu_reg_write(WOM_CONFIG, WOM_CMP); // Config WOM to compare current sample to previous
	imu_reg_write(WOM_CONFIG, WOM_CMP_EN); // Enable WOM compare
	imu_reg_write(PWR_MGMT0, ACCEL_LOW_POWER); // Switch accelerometer to LPM

	R_LPM_Open(&g_lpm0_ctrl, &g_lpm0_cfg); // Initialize LPM in Software Standby
	R_ICU_ExternalIrqOpen(&g_external_irq6_ctrl, &g_external_irq6_cfg); // Initialize ICU peripheral
	R_ICU_ExternalIrqEnable(&g_external_irq6_ctrl); // Enable channel 6 interrupt on P409

	/* Initialize and start TAU for PWM-driven LED control */
	R_TAU_PWM_Open(&g_timer_pwm_ctrl, &g_timer_pwm_cfg);
	R_TAU_PWM_Start(&g_timer_pwm_ctrl);

	g_imu_busy = false; // Clear flag to allow for Idle Hook LPM entry

	while (1) {
		g_imu_busy = (motion_level > IMU_RESTING); // Prevent LPM entry while LED is on

		/* Set motion IRQ timeout based on LED status */
		if (g_imu_busy) {
			imu_timeout = pdMS_TO_TICKS(20); // LED is on so wait no more than 20 ms
		} else {
			imu_timeout = portMAX_DELAY; // LED is off so go into LPM and wait indefinitely
		}

		uint32_t task_val = ulTaskNotifyTake(pdTRUE, imu_timeout); // Wait for Motion IRQ notification
		/* Notification consumption timed out so reduce duty cycle for LED fade effect */
		if (!task_val) {
			uint16_t decrement = (uint16_t) (motion_level / TAU_PWM_DECREMENT); // Calculate value to decrement
			/* Minimum decrement of 1 so fade reaches 0 */
			if (decrement == 0) {
				decrement = 1;
			}

			motion_level -= decrement; // Decrement duty cycle count
			if (motion_level == IMU_RESTING) { // Board is now resting
				prev_valid = false; // Last accelerometer sample is now stale
				sample_index = 0; // Reset sample index for future motion samples

				/* Motion has ended so advertise resting X/Y/Z orientation */
				if (g_ble_stack_ready) {
					err = imu_reg_read(ACCEL_X1, (uint8_t *) accel_data, sizeof(accel_data)); // Read X/Y/Z accelerometer data registers

					/* Retry once if register read failed/IMU NACKed */
					if (err != FSP_SUCCESS) {
						err = imu_reg_read(ACCEL_X1, (uint8_t *) accel_data, sizeof(accel_data)); // Retry IIC read
						if (err != FSP_SUCCESS) { // Retry failed again
							memcpy(accel_data, accel_prev, sizeof(accel_data)); // Advertise latest valid data
						}
					}

					/* Fill entire IMU block with resting sample to avoid advertising stale data */
					memcpy(packet.samples[0], accel_data, sizeof(accel_data));
					memcpy(packet.samples[1], accel_data, sizeof(accel_data));
					packet.motion = IMU_RESTING; // Set resting flag
					packet.seq = seq++; // Increment new IMU block counter

					/* Overwrite queue and advertise */
					xQueueOverwrite(g_imu_buf, &packet); // Update shared queue with resting IMU block
					xEventGroupSetBits(g_ble_event_group_handle, BLE_IMU_EVENT); // Set event bits for BLE Thread
				}
			}
			/* Update duty cycle and branch to top of loop */
			R_TAU_PWM_DutyCycleSet(&g_timer_pwm_ctrl, motion_level, TAU_PWM_IO_PIN_CHANNEL_2);
			continue;
		}

		err = imu_reg_read(ACCEL_X1, (uint8_t *) accel_data, sizeof(accel_data)); // Read X/Y/Z accelerometer data registers

		/* Retry once if register read failed/IMU NACKed */
		if (err != FSP_SUCCESS) {
			err = imu_reg_read(ACCEL_X1, (uint8_t *) accel_data, sizeof(accel_data)); // Retry IIC read
			if (err != FSP_SUCCESS) { // Retry failed again
				continue; // Discard this iteration of the loop
			}
		}
		if (prev_valid) { // Prevents stale data from causing fake motion spike
			memcpy(packet.samples[sample_index], accel_data, sizeof(accel_data)); // Copy accelerometer sample into block
			sample_index++; // Increment IMU sample counter
		}

		/* Now calculate LED fade duty cycle */
		accel_total = 0; // Reset total data difference

		/* Loop calculates total difference of X/Y/Z samples */
		for (uint8_t i = 0; i < IMU_BUF_LEN; i++) {
			accel_diff = (accel_data[i] - accel_prev[i]); // Difference of current and previous axis samples
			accel_prev[i] = accel_data[i]; // Update previous accelerometer buffer
			accel_total += (uint32_t) abs(accel_diff); // Add absolute value of new difference to total
		}

		uint16_t accel_step = (uint16_t) (accel_total / TAU_PWM_STEP); // Calculate duty step increase
		motion_level += accel_step; // Increment duty cycle
		if (!prev_valid) { // Ignore stale data
			motion_level = IMU_RESTING;
		} else if (motion_level > TAU_MAX_COUNT) { // Clamp max duty value
			motion_level = TAU_MAX_COUNT;
		}
		prev_valid = true; // Previous accelerometer data is now valid

		/* Update duty cycle based on motion intensity */
		R_TAU_PWM_DutyCycleSet(&g_timer_pwm_ctrl, motion_level, TAU_PWM_IO_PIN_CHANNEL_2);

		/* Transition to advertising IMU samples */
		if (sample_index == IMU_SAMPLES_PER_PACKET) { // IMU block has been filled
			packet.seq = seq++; // Increment new IMU block counter
			packet.motion = IMU_MOVING; // Set moving flag

			/* Overwrite queue and advertise */
			xQueueOverwrite(g_imu_buf, &packet); // Update shared queue with latest IMU block
			if (g_ble_stack_ready) { // Ensure stack is initialized
				xEventGroupSetBits(g_ble_event_group_handle, BLE_IMU_EVENT); // Set event bits for BLE Thread
			}
			sample_index = 0; // Reset index for filling new data
		}
	}
}

/* Motion IRQ callback triggered on IMU INT1/MCU P409 rising edge */
void motion_irq(external_irq_callback_args_t *p_args) {
	(void) p_args;
	BaseType_t woken = pdFALSE; // IMU Thread wake status flag
	vTaskNotifyGiveFromISR(imu_thread, &woken); // Wake IMU Thread
	portYIELD_FROM_ISR(woken); // Switch to IMU Thread
}

/* FreeRTOS Idle Task adapted for LPM Software Standby */
void vApplicationIdleHook(void) {
	__disable_irq();
	vTaskSuspendAll();

	/* Only enter Software Standby if BLE AND IMU Threads aren't busy */
	if (!g_ble_busy && !g_imu_busy) {
		R_LPM_LowPowerModeEnter(&g_lpm0_ctrl); // Enter Software Standby
	}

	__enable_irq();
	(void) xTaskResumeAll();
}