/*
 *  File Name    : imu.c
 *  Description  : C source file containing ICM-42670-P IIC helper functions for register and MREG1 access,
 *                 with NACK detection and timeout handling
 *  Creation Date: 2025-11-25
 *  Author: Mohamed Ali	<mohamed.ali.zg@renesas.com>
 */
#include "imu_thread.h"
#include "imu.h"

/* Timeout-based IIC wait function */
static fsp_err_t iica_wait(void);

static volatile i2c_master_event_t g_iica_event; // IICA interrupt event

/* Initialize IIC peripheral and IMU */
void imu_init(void) {
	fsp_err_t err = FSP_SUCCESS;
	uint8_t wake = WHO_AM_I; // Register indicates which IMU is being accessed
	uint8_t device_id = 0;
	R_IICA_MASTER_Open(&g_iica_master_ctrl, &g_iica_master_cfg); // Open IIC peripheral

	g_iica_event = (i2c_master_event_t) 0; // Clear IIC event flag
	/* Write to the WHO_AM_I register*/
	err = R_IICA_MASTER_Write(&g_iica_master_ctrl, &wake, 1, true);
	if (FSP_SUCCESS == err) {
		iica_wait();
	}

	g_iica_event = (i2c_master_event_t) 0; // Clear IIC event flag
	/* Read 8-bit device ID */
	err = R_IICA_MASTER_Read(&g_iica_master_ctrl, &device_id, 1, false);
	if (FSP_SUCCESS == err) {
		iica_wait();
	}
}

/* Writes a value 'val' to an IMU register with address 'reg_addr' */
void imu_reg_write(uint8_t reg_addr, uint8_t val) {
	fsp_err_t err = FSP_SUCCESS;
	uint8_t imu_buf[2] = { reg_addr, val }; // Buffer contains register address and desired value

	g_iica_event = (i2c_master_event_t) 0; // Clear IIC event flag
	/* Set desired register setting */
	err = R_IICA_MASTER_Write(&g_iica_master_ctrl, imu_buf, 2, false);
	if (FSP_SUCCESS == err) {
		iica_wait();
	}
}

/* Writes a value 'val' to an MREG1 register with address 'reg_addr', through indirect access procedure */
void imu_mreg1_write(uint8_t reg_addr, uint8_t val) {
	imu_reg_write(BLK_SEL_W, MREG1_BLK); // Selects MREG1 block for writing
	imu_reg_write(MADDR_W, reg_addr); // Selects MREG1 register address
	imu_reg_write(M_W, val); // Data to be written to MREG1 register
	R_BSP_SoftwareDelay(10, BSP_DELAY_UNITS_MICROSECONDS); // 10 us delay per datasheet
}

/* Read from an IMU register with address 'reg_addr'. Result of length 'len' stored in 'p_dest' */
fsp_err_t imu_reg_read(uint8_t reg_addr, uint8_t *const p_dest, uint8_t len) {
	fsp_err_t err = FSP_SUCCESS;

	g_iica_event = (i2c_master_event_t) 0; // Clear IIC event flag
	/* Write to desired register to read its contents */
	err = R_IICA_MASTER_Write(&g_iica_master_ctrl, &reg_addr, 1, true);
	if (FSP_SUCCESS == err) {
		err = iica_wait();
	}

	if (err != FSP_SUCCESS) { // IIC transfer failed
		return err; // Return before attempting read
	}

	g_iica_event = (i2c_master_event_t) 0; // Clear IIC event flag
	/* Read the IMU register contents */
	err = R_IICA_MASTER_Read(&g_iica_master_ctrl, p_dest, len, false);
	if (FSP_SUCCESS == err) {
		err = iica_wait();
	}

	return err; // Return IIC transfer result
}

/* Timeout-based IIC wait function */
static fsp_err_t iica_wait(void) {
	/* Get current scheduler tick count*/
	TickType_t start_time = xTaskGetTickCount();
	TickType_t current_time = xTaskGetTickCount();

	/* Poll IIC interrupt flag until transfer completes or ABORT is detected */
	while ((current_time - start_time) < IMU_IIC_TO) {
		if ((g_iica_event == I2C_MASTER_EVENT_TX_COMPLETE) || (g_iica_event == I2C_MASTER_EVENT_RX_COMPLETE)) {
			return FSP_SUCCESS; // IIC transfer completed
		} else if (g_iica_event == I2C_MASTER_EVENT_ABORTED) { // IMU NACKed, wait 1 ms for recovery and return
			R_BSP_SoftwareDelay(1, BSP_DELAY_UNITS_MILLISECONDS);
			return FSP_ERR_ABORTED; // Peripheral aborted
		}
		current_time = xTaskGetTickCount(); // Update current time
	}

	/* Peripheral timed out */
	R_IICA_MASTER_Abort(&g_iica_master_ctrl);
	return FSP_ERR_TIMEOUT;
}

/* IICA interrupt callback */
void iica_cb(i2c_master_callback_args_t *p_args) {
	g_iica_event = p_args->event; // Update IIC event flag
}