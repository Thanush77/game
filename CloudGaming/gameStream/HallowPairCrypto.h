// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <stddef.h>
#include <stdint.h>

typedef struct HallowPairIdentity HallowPairIdentity;
HallowPairIdentity *HallowPairIdentityCreate(void);
HallowPairIdentity *HallowPairIdentityImport(const uint8_t *p12, size_t length, const char *password);
void HallowPairIdentityFree(HallowPairIdentity *identity);
// kind0=PEM certificate,1=DER certificate,2=PKCS12. Password is required for2.
int HallowPairIdentityExport(HallowPairIdentity *, int kind, const char *password,
                            uint8_t *output, size_t capacity, size_t *length);
int HallowPairSign(HallowPairIdentity *, const uint8_t *data, size_t length,
                   uint8_t *signature, size_t capacity, size_t *signatureLength);
int HallowPairVerify(const uint8_t *certificate, size_t certificateLength,
                     const uint8_t *data, size_t length, const uint8_t *signature, size_t signatureLength);
int HallowPairCertificate(const uint8_t *pem, size_t pemLength,
                          uint8_t *der, size_t derCapacity, size_t *derLength,
                          uint8_t *signature, size_t signatureCapacity, size_t *signatureLength);
// GameStream's pairing protocol requires AES128-ECB/no padding, not a new
// media transport. Inputs are bounded to4096bytes and whole AES blocks.
int HallowPairAES(const uint8_t *key, size_t keyLength, const uint8_t *input, size_t length,
                  uint8_t *output, size_t capacity, int encrypt);
