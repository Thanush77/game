#include "TelegramClientBridge.h"
#if PCGR_TELEGRAM_CLIENT
#include <td/telegram/td_json_client.h>
int32_t pcgr_telegram_available(void) { return 1; }
int32_t pcgr_telegram_create(void) { return td_create_client_id(); }
void pcgr_telegram_send(int32_t client,const char *json) { if (client>0 && json) td_send(client,json); }
const char *pcgr_telegram_receive(double timeout) { return td_receive(timeout); }
const char *pcgr_telegram_execute(const char *json) { return json ? td_execute(json) : 0; }
#else
int32_t pcgr_telegram_available(void) { return 0; }
int32_t pcgr_telegram_create(void) { return 0; }
void pcgr_telegram_send(int32_t client,const char *json) { (void)client;(void)json; }
const char *pcgr_telegram_receive(double timeout) { (void)timeout;return 0; }
const char *pcgr_telegram_execute(const char *json) { (void)json;return 0; }
#endif
