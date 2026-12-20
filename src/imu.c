/*
 *  File Name    : imu.c
 *  Description  : C source file which includes ICM-42670-P IIC helper functions for register and MREG1 access
 *  Creation Date: 2025-11-25
 *  Author: Mohamed Ali	<mohamed.ali.zg@renesas.com>
 */
#include "imu_thread.h"
#include "imu.h"

/* Timeout-based IIC wait function */
static void iica_wait(void);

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
void imu_reg_read(uint8_t reg_addr, uint8_t *const p_dest, uint8_t len) {
	fsp_err_t err = FSP_SUCCESS;

	g_iica_event = (i2c_master_event_t) 0; // Clear IIC event flag
	/* Write to desired register to read its contents */
	err = R_IICA_MASTER_Write(&g_iica_master_ctrl, &reg_addr, 1, true);
	if (FSP_SUCCESS == err) {
		iica_wait();
	}

	g_iica_event = (i2c_master_event_t) 0; // Clear IIC event flag
	/* Read the IMU register contents */
	err = R_IICA_MASTER_Read(&g_iica_master_ctrl, p_dest, len, false);
	if (FSP_SUCCESS == err) {
		iica_wait();
	}
}

/* Timeout-based IIC wait function */
static void iica_wait(void) {
	/* Get current scheduler tick count*/
	TickType_t start_time = xTaskGetTickCount();
	TickType_t current_time = xTaskGetTickCount();

	/* Poll I2C interrupt flag until event is received or timeout */
	while ((current_time - start_time) < IMU_IIC_TO) {
		if (g_iica_event) {
			return; // IIC transfer completed
		}
		current_time = xTaskGetTickCount(); // Update current time
	}
	R_IICA_MASTER_Abort(&g_iica_master_ctrl); // Peripheral timed out
}

/* IICA interrupt callback */
void iica_cb(i2c_master_callback_args_t *p_args) {
	g_iica_event = p_args->event; // Update IIC event flag
}