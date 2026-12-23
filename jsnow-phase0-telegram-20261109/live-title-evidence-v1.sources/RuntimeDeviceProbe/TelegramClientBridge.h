#ifndef PCGR_TELEGRAM_CLIENT_BRIDGE_H
#define PCGR_TELEGRAM_CLIENT_BRIDGE_H
#include <stdint.h>
int32_t pcgr_telegram_available(void);
int32_t pcgr_telegram_create(void);
void pcgr_telegram_send(int32_t client,const char *json);
const char *pcgr_telegram_receive(double timeout);
const char *pcgr_telegram_execute(const char *json);
#endif
