/* generated vector header file - do not edit */
        #ifndef VECTOR_DATA_H
        #define VECTOR_DATA_H
        #ifdef __cplusplus
        extern "C" {
        #endif
                /* Number of interrupts allocated */
        #ifndef VECTOR_DATA_IRQ_COUNT
        #define VECTOR_DATA_IRQ_COUNT    (5)
        #endif
        /* ISR prototypes */
        void r_icu_isr(void);
        void fcu_frdyi_isr(void);
        void sau_uart_txi_isr(void);
        void sau_uart_rxi_isr(void);
        void iica_master_txrxi_isr(void);

        /* Vector table allocations */
        #define VECTOR_NUMBER_ICU_IRQ6 ((IRQn_Type) 8) /* ICU IRQ6 (External pin interrupt 6) */
        #define ICU_IRQ6_IRQn          ((IRQn_Type) 8) /* ICU IRQ6 (External pin interrupt 6) */
        #define VECTOR_NUMBER_FCU_FRDYI ((IRQn_Type) 11) /* FCU FRDYI (Flash ready interrupt) */
        #define FCU_FRDYI_IRQn          ((IRQn_Type) 11) /* FCU FRDYI (Flash ready interrupt) */
        #define VECTOR_NUMBER_SAU0_UART_TXI0 ((IRQn_Type) 18) /* SAU0 UART TXI0 (SAU UART TX 0/I2C 00/SPI 00) */
        #define SAU0_UART_TXI0_IRQn          ((IRQn_Type) 18) /* SAU0 UART TXI0 (SAU UART TX 0/I2C 00/SPI 00) */
        #define VECTOR_NUMBER_SAU0_UART_RXI0 ((IRQn_Type) 27) /* SAU0 UART RXI0 (SAU UART RX 0/I2C 01/SPI 01) */
        #define SAU0_UART_RXI0_IRQn          ((IRQn_Type) 27) /* SAU0 UART RXI0 (SAU UART RX 0/I2C 01/SPI 01) */
        #define VECTOR_NUMBER_IICA1_TXRXI ((IRQn_Type) 42) /* IICA1 TXRXI (End of IICA1 communication) */
        #define IICA1_TXRXI_IRQn          ((IRQn_Type) 42) /* IICA1 TXRXI (End of IICA1 communication) */
        /* The number of entries required for the ICU vector table. */
        #define BSP_ICU_VECTOR_NUM_ENTRIES (43)

        #ifdef __cplusplus
        }
        #endif
        #endif /* VECTOR_DATA_H */
