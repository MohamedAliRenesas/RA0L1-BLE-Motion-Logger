/* generated thread header file - do not edit */
#ifndef IMU_THREAD_H_
#define IMU_THREAD_H_
#include "bsp_api.h"
                #include "FreeRTOS.h"
                #include "task.h"
                #include "semphr.h"
                #include "hal_data.h"
                #ifdef __cplusplus
                extern "C" void imu_thread_entry(void * pvParameters);
                #else
                extern void imu_thread_entry(void * pvParameters);
                #endif
#include "r_tau_pwm.h"
#include "r_timer_api.h"
#include "r_lpm.h"
#include "r_lpm_api.h"
#include "r_iica_master.h"
#include "r_i2c_master_api.h"
FSP_HEADER
/** TAU PWM Timer Instance */
extern const timer_instance_t g_timer_pwm;

/** Access the TAU PWM instance using these structures when calling API functions directly (::p_api is not used). */
extern tau_pwm_instance_ctrl_t g_timer_pwm_ctrl;
extern const timer_cfg_t g_timer_pwm_cfg;

#ifndef NULL
void NULL(timer_callback_args_t * p_args);
#endif
/** lpm Instance */
extern const lpm_instance_t g_lpm0;

/** Access the LPM instance using these structures when calling API functions directly (::p_api is not used). */
extern lpm_instance_ctrl_t g_lpm0_ctrl;
extern const lpm_cfg_t g_lpm0_cfg;
/* IICA Master on IICA Instance. */
extern const i2c_master_instance_t g_iica_master;

/** Access the IICA Master instance using these structures when calling API functions directly (::p_api is not used). */
extern iica_master_instance_ctrl_t g_iica_master_ctrl;
extern const i2c_master_cfg_t g_iica_master_cfg;

#ifndef iica_cb
void iica_cb(i2c_master_callback_args_t * p_args);
#endif
FSP_FOOTER
#endif /* IMU_THREAD_H_ */
