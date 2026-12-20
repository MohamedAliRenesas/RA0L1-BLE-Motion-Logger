/*
* Copyright (c) 2020 - 2026 Renesas Electronics Corporation and/or its affiliates
*
* SPDX-License-Identifier: BSD-3-Clause
*/

#ifndef R_BLE_GTL_H
#define R_BLE_GTL_H

/***********************************************************************************************************************
 * Includes
 **********************************************************************************************************************/
#include "r_ble_api.h"
#include "r_ble_gtl_typedef.h"
#include "r_ble_gtl_security.h"

/**********************************************************************************************************************
 * Macro definitions
 **********************************************************************************************************************/
#define R_BLE_GTL_PERIPHERAL_ROLE               0x0A
#define R_BLE_GTL_CENTRAL_ROLE                  0x05
#define R_BLE_GTL_ROLE_ALL                      0x0F

#define R_BLE_GTL_SRC_ID_MASK                   0x00FF
/**********************************************************************************************************************
 * Typedef definitions
 **********************************************************************************************************************/
typedef struct r_ble_gtl_transport_api
{
    /* To be called before any write or reads are executed */
    int (* open)(void *);
    int (* write)(void *, uint8_t * p_data, uint32_t len);
    int (* read)(void * const p_ctrl, void const * p_src, void * p_dest, uint32_t const length, uint8_t const bit_width);
    /* To be called after all write or reads are complete and module is disabled. */
    int (* close)(void *);
    void * p_context;
} r_ble_gtl_transport_api_t;

/**********************************************************************************************************************
 * Public Function Prototypes
 **********************************************************************************************************************/
ble_status_t R_BLE_GTL_Open (r_ble_gtl_transport_api_t *p_api);
ble_status_t R_BLE_GTL_Close (r_ble_gtl_transport_api_t *p_api);
ble_status_t R_BLE_GTL_Execute(void);
uint32_t     R_BLE_GTL_IsTaskFree(void);
ble_status_t R_BLE_GTL_GAP_Init(ble_gap_app_cb_t gap_cb);
ble_status_t R_BLE_GTL_GAP_Terminate(void);
ble_status_t R_BLE_GTL_GAP_ConnParamUpdateCfm(uint16_t conn_hdl, uint16_t accept);
ble_status_t R_BLE_GTL_GAP_ConnParamUpdateReq(uint16_t conn_hdl, st_ble_gap_conn_param_t * p_conn_updt_param);
ble_status_t R_BLE_GTL_GAP_SetDataLen(uint16_t conn_hdl, uint16_t tx_octets, uint16_t tx_time);
ble_status_t R_BLE_GTL_GAP_Disconnect(uint16_t conn_hdl, uint8_t reason);
ble_status_t R_BLE_GTL_GAP_GetVerInfo(void);
ble_status_t R_BLE_GTL_GAP_ReadRssi(uint16_t conn_hdl);
ble_status_t R_BLE_GTL_GAP_ReadChMap(uint16_t conn_hdl);
ble_status_t R_BLE_GTL_GAP_SetAdvParam(st_ble_gap_adv_param_t * p_adv_param);
ble_status_t R_BLE_GTL_GAP_SetAdvSresData(st_ble_gap_adv_data_t * p_adv_srsp_data);
ble_status_t R_BLE_GTL_GAP_StartAdv(uint8_t adv_hdl, uint16_t duration);
ble_status_t R_BLE_GTL_GAP_StopAdv(uint8_t adv_hdl);
ble_status_t R_BLE_GTL_GAP_GetRemainAdvBufSize(uint16_t * p_remain_adv_data_size, uint16_t * p_remain_perd_adv_data_size);
ble_status_t R_BLE_GTL_GAP_GetRemDevInfo(uint16_t conn_hdl);
ble_status_t R_BLE_GTL_GAP_StartScan(st_ble_gap_scan_param_t * p_scan_param, st_ble_gap_scan_on_t * p_scan_enable);
ble_status_t R_BLE_GTL_GAP_StopScan(void);
ble_status_t R_BLE_GTL_GAP_CreateConn(st_ble_gap_create_conn_param_t * p_param);
ble_status_t R_BLE_GTL_GAP_CancelConn(void);
ble_status_t R_BLE_GTL_GATT_GetMtu(uint16_t conn_hdl, uint16_t * p_mtu);
ble_status_t R_BLE_GTL_GATTS_RegisterCb(ble_gatts_app_cb_t cb, uint8_t priority);
ble_status_t R_BLE_GTL_GATTS_DeregisterCb(ble_gatts_app_cb_t cb);
ble_status_t R_BLE_GTL_GATTS_SetDbInst(st_ble_gatts_db_cfg_t * p_db_inst);
ble_status_t R_BLE_GTL_GATTS_Notification(uint16_t conn_hdl, st_ble_gatt_hdl_value_pair_t * p_ntf_data);
ble_status_t R_BLE_GTL_GATTS_Indication(uint16_t conn_hdl, st_ble_gatt_hdl_value_pair_t * p_ind_data);
ble_status_t R_BLE_GTL_GATTS_GetAttr(uint16_t conn_hdl, uint16_t attr_hdl, st_ble_gatt_value_t * p_value);
ble_status_t R_BLE_GTL_GATTS_SetAttr(uint16_t conn_hdl, uint16_t attr_hdl, st_ble_gatt_value_t * p_value);
 ble_status_t R_BLE_GTL_GATTS_ReadCfm(uint16_t conn_hdl, uint16_t attr_hdl, st_ble_gatt_value_t * p_value);
ble_status_t R_BLE_GTL_GATTC_RegisterCb(ble_gattc_app_cb_t cb, uint8_t priority);
ble_status_t R_BLE_GTL_GATTC_DeregisterCb(ble_gattc_app_cb_t cb);
ble_status_t R_BLE_GTL_GATTC_ReqExMtu(uint16_t conn_hdl, uint16_t mtu);
ble_status_t R_BLE_GTL_GATTC_DiscAllPrimServ(uint16_t conn_hdl);
ble_status_t R_BLE_GTL_GATTC_DiscPrimServ(uint16_t conn_hdl, uint8_t * p_uuid, uint8_t uuid_type);
ble_status_t R_BLE_GTL_GATTC_DiscIncServ(uint16_t conn_hdl, st_ble_gatt_hdl_range_t * p_range);
ble_status_t R_BLE_GTL_GATTC_DiscAllChar(uint16_t conn_hdl, st_ble_gatt_hdl_range_t * p_range);
ble_status_t R_BLE_GTL_GATTC_DiscCharByUuid(uint16_t                  conn_hdl,
                                            uint8_t                 * p_uuid,
                                            uint8_t                   uuid_type,
                                            st_ble_gatt_hdl_range_t * p_range);
ble_status_t R_BLE_GTL_GATTC_DiscAllCharDesc (uint16_t conn_hdl, st_ble_gatt_hdl_range_t * p_range);
ble_status_t R_BLE_GTL_GATTC_ReadChar(uint16_t conn_hdl, uint16_t value_hdl);
ble_status_t R_BLE_GTL_GATTC_ReadCharUsingUuid(uint16_t                  conn_hdl,
                                               uint8_t                 * p_uuid,
                                               uint8_t                   uuid_type,
                                               st_ble_gatt_hdl_range_t * p_range);
ble_status_t R_BLE_GTL_GATTC_ReadLongChar(uint16_t conn_hdl, uint16_t value_hdl, uint16_t offset, uint16_t length);
ble_status_t R_BLE_GTL_GATTC_ReadMultiChar(uint16_t conn_hdl, st_ble_gattc_rd_multi_req_param_t * p_list);
ble_status_t R_BLE_GTL_GATTC_WriteCharWithoutRsp(uint16_t conn_hdl, st_ble_gatt_hdl_value_pair_t * p_write_data);
ble_status_t R_BLE_GTL_GATTC_SignedWriteChar(uint16_t conn_hdl, st_ble_gatt_hdl_value_pair_t * p_write_data);
ble_status_t R_BLE_GTL_GATTC_WriteChar(uint16_t conn_hdl, st_ble_gatt_hdl_value_pair_t * p_write_data);
ble_status_t R_BLE_GTL_GATTC_WriteLongChar(uint16_t conn_hdl, st_ble_gatt_hdl_value_pair_t * p_write_data, uint16_t offset);
ble_status_t R_BLE_GTL_GATTC_ReliableWrites (uint16_t                                   conn_hdl,
                                             st_ble_gattc_reliable_writes_char_pair_t * p_char_pair,
                                             uint8_t                                    pair_num,
                                             uint8_t                                    auto_flag);

ble_status_t R_BLE_GTL_GAP_ConfWhiteList (uint8_t op_code, st_ble_dev_addr_t * p_addr, uint8_t device_num);
ble_status_t R_BLE_GTL_GATTS_ServiceChanged(uint16_t conn_hdl, uint16_t start_handle, uint16_t end_handle);

ble_status_t R_BLE_GTL_GATTC_ExecWrite(uint16_t conn_hdl, uint8_t exe_flag);
ble_status_t R_BLE_GTL_L2CAP_RegisterCfPsm (ble_l2cap_cf_app_cb_t cb, uint16_t psm, uint16_t lwm);
ble_status_t R_BLE_GTL_L2CAP_DeregisterCfPsm (uint16_t psm);
ble_status_t R_BLE_GTL_L2CAP_ReqCfConn(uint16_t conn_hdl, st_ble_l2cap_conn_req_param_t * p_conn_req_param);
ble_status_t R_BLE_GTL_L2CAP_DisconnectCf(uint16_t lcid);
ble_status_t R_BLE_GTL_L2CAP_SendCfCredit(uint16_t lcid, uint16_t credit);
ble_status_t R_BLE_GTL_L2CAP_SendCfData(uint16_t conn_hdl, uint16_t lcid, uint16_t data_len, uint8_t * p_sdu);
ble_status_t R_BLE_GTL_VS_Init(ble_vs_app_cb_t vs_cb);
ble_status_t R_BLE_GTL_VS_GetBdAddr(uint8_t addr_type);
ble_status_t R_BLE_GTL_VS_GetBdAddr_dflash(uint8_t addr_type, st_ble_dev_addr_t * p_addr);
ble_status_t R_BLE_GTL_VS_SetBdAddr(st_ble_dev_addr_t * p_addr);
ble_status_t R_BLE_GTL_VS_GetRand(uint8_t rand_size);
ble_status_t R_BLE_GTL_VS_GetTxPower(uint16_t conn_hdl);
ble_status_t R_BLE_GTL_VS_SetTxPower (uint16_t conn_hdl, uint8_t tx_power);
ble_status_t R_BLE_GTL_VS_SetSleepMode(uint8_t sleep_mode, uint8_t ram_retention, uint8_t pin_selection);
ble_status_t R_BLE_GTL_VS_SetSleepModeExt(uint8_t sleep_mode, uint8_t ram_retention, uint16_t wkup_pin_mask, uint16_t wkup_pol_mask);
ble_status_t R_BLE_GTL_VS_GetEncKey(uint8_t rand_size, r_ble_gtl_app_gen_enc_key_rsp_t *data);

ble_status_t R_BLE_GTL_GAP_SetPairingParams (st_ble_gap_pairing_param_t * p_pair_param);
ble_status_t R_BLE_GTL_ReplyLtkReq(uint16_t conn_hdl, uint16_t ediv, uint8_t * p_peer_rand, uint8_t response);
ble_status_t r_ble_gtl_send_gapc_bond_cfm(uint16_t conn_hdl, r_ble_gtl_gapc_bond_t bond, bool accept, uint32_t passkey);
ble_status_t r_ble_gtl_send_gapc_encrypt_cfm(uint16_t conn_hdl, bool found);
ble_status_t r_ble_gtl_gapc_ltk_rsp_comp(uint16_t conn_hdl, bool found);
ble_status_t r_ble_gtl_app_get_rand_cust(uint8_t rand_size, r_ble_gtl_app_gen_rand_rsp_t *data);
ble_status_t r_ble_gtl_security_cmd(uint16_t conn_hdl);

// CENTRAL_ROLE
ble_status_t r_ble_gtl_send_bond_cmd(uint16_t conn_hdl);
ble_status_t r_ble_gtl_send_enc_cmd(uint16_t conn_hdl);

ble_status_t r_ble_gtl_resolve_address_from_connected_evt_cmd(uint16_t conn_hdl,
                                                              uint8_t *peer_addr,
                                                              uint8_t num_of_rec,
                                                              uint8_t *irks,
                                                              r_ble_gtl_gapm_addr_solved_ind_t *addr_solved_rsp);
ble_status_t r_ble_gtl_connection_cfm_cmd(uint16_t conn_hdl, uint8_t auth_par);

#endif                                 /* R_BLE_GTL_H */
