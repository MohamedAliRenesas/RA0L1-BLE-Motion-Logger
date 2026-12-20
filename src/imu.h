/*
 *  File Name    : imu.h
 *  Description  : C header file containing ICM-42670-P register defines, IMU and LED application
 *                 settings, and IIC helper function declarations
 *  Creation Date: 2025-11-25
 *  Author: Mohamed Ali	<mohamed.ali.zg@renesas.com>
 */
#ifndef IMU_H_
#define IMU_H_
#include <stdint.h>

/* ICM-42670-P register-specific macros */
#define WHO_AM_I (0x75) // Device ID register
#define ACCEL_X1 (0x0B) // Start of X/Y/Z accelerometer data block
#define PWR_MGMT0 (0x1F) // Power management register
#define ACCEL_LOW_NOISE (0x03) // Low noise mode accelerometer configuration
#define ACCEL_LOW_POWER (0x02) // Low power mode accelerometer configuration
#define ACCEL_CONFIG0 (0x21) // Accelerometer full-scale range and ODR register
#define ACCEL_CONFIG_LPM (0x6A) // 2g full-scale range, 50 Hz ODR
#define BLK_SEL_W (0x79) // MREG bank select for indirect writes
#define MREG1_BLK (0x00) // Select MREG1 bank
#define MADDR_W (0x7A) // MREG register address for indirect writes
#define M_W (0x7B) // Data byte for indirect MREG writes
#define INT_CONFIG (0x06) // INT pin config register
#define INT_CONFIG_INT1 (0x03) // INT1 pulsed mode, push-pull, active high
#define INTF_CONFIG0 (0x35) // INTF configuration register
#define INTF_LITTLE_ENDIAN (0x20) // Configures sensor data reported as little-endian
#define ACCEL_WOM_X_THR (0x4B) // MREG1 X axis WOM threshold register
#define ACCEL_WOM_Y_THR (0x4C) // MREG1 Y axis WOM threshold register
#define ACCEL_WOM_Z_THR (0x4D) // MREG1 Z axis WOM threshold register
#define WOM_THR_50 (0x0D) // 13 x 3.9 mg = ~50 mg WOM threshold
#define INT_SOURCE1 (0x2C) // INT1 interrupt source enable register
#define INT_SOURCE1_XYZ (0x07) // Route X/Y/Z WOM interrupts to INT1
#define WOM_CONFIG (0x27) // WOM configuration register
#define WOM_CMP (0x02) // Compare current sample to previous sample (WOM disabled)
#define WOM_CMP_EN (0x03) // Compare current sample to previous sample (WOM enabled)
/* Application-specific macros */
#define IMU_IIC_TO (pdMS_TO_TICKS(50)) // 50 ms IIC timeout
#define IMU_ADV_INT (5) // IMU samples per BLE advertising update
#define TAU_MAX_COUNT (32000) // 32 MHz CK00 / 1000 Hz
#define TAU_PWM_STEP (16) // Divisor for PWM step calculation
#define TAU_PWM_DECREMENT (12) // Divisor for PWM decrement calculation
#define IMU_BUF_LEN (3) // Combined axis high/low byte IMU buffer length

/* Initializes IIC peripheral and IMU */
void imu_init(void);
/* Writes a value 'val' to an IMU register with address 'reg_addr' */
void imu_reg_write(uint8_t reg_addr, uint8_t val);
/* Writes a value 'val' to an MREG1 register with address 'reg_addr', through indirect access */
void imu_mreg1_write(uint8_t reg_addr, uint8_t val);
/* Read from an IMU register with address 'reg_addr'. Result of length 'len' stored in 'p_dest' */
void imu_reg_read(uint8_t reg_addr, uint8_t *const p_dest, uint8_t len);
#endif /* IMU_H_ */