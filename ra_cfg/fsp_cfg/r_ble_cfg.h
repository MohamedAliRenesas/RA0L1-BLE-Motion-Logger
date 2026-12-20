/* generated configuration header file - do not edit */
#ifndef R_BLE_CFG_H_
#define R_BLE_CFG_H_
#ifdef __cplusplus
            extern "C" {
            #endif

            #define DA14531_DEVICE      (1)
            #define DA14535_DEVICE      (2)

            #define BLE_CFG_DA14xxx_DEVICE  (DA14531_DEVICE)

            #define BLE_CFG_DA1453x_DEVICE (DA14531_DEVICE)

            #define BLE_CFG_RESET_PIN                   (BSP_IO_PORT_00_PIN_13)
            #define BLE_CFG_RESET_POLARITY              (00)
            #define BLE_CFG_RTS_PIN                     (BSP_IO_PORT_01_PIN_02)
            #define BLE_CFG_HOST_BOOT_MODE              (1)
            #define BLE_CFG_DREADY_PIN                  (BSP_IO_PORT_07_PIN_08)

            #if (2 == BLE_CFG_HOST_BOOT_MODE) && (1 == BLE_CFG_DA1453x_DEVICE)

            #define DA1453x_GTL_UART_RX_PIN     1
            #define DA1453x_GTL_UART_TX_PIN     0
            #define DA1453x_GTL_POR_PIN         9

            #else

            #define DA1453x_GTL_UART_RX_PIN     5
            #define DA1453x_GTL_UART_TX_PIN     6
            #define DA1453x_GTL_POR_PIN         0

            #endif

            #ifdef __cplusplus
            }
            #endif
#endif /* R_BLE_CFG_H_ */
