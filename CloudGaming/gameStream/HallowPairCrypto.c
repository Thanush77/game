// SPDX-License-Identifier: GPL-3.0-or-later
#include "HallowPairCrypto.h"
#include <openssl/evp.h>
#include <openssl/pem.h>
#include <openssl/pkcs12.h>
#include <openssl/rand.h>
#include <openssl/rsa.h>
#include <openssl/x509.h>
#include <string.h>

struct HallowPairIdentity { EVP_PKEY *key; X509 *certificate; };
void HallowPairIdentityFree(HallowPairIdentity *identity) {
    if (identity) { EVP_PKEY_free(identity->key); X509_free(identity->certificate); OPENSSL_clear_free(identity, sizeof(*identity)); }
}
static int validKey(EVP_PKEY *key) {
    return key && EVP_PKEY_is_a(key,"RSA") && EVP_PKEY_get_bits(key)>=2048 && EVP_PKEY_get_bits(key)<=4096;
}
static X509 *certificate(const uint8_t *data, size_t size) {
    if (!data || size<32 || size>16384) return NULL;
    BIO *bio=BIO_new_mem_buf(data,(int)size);
    if (!bio) return NULL;
    X509 *cert=PEM_read_bio_X509(bio,NULL,NULL,NULL); BIO_free(bio);
    if (!cert) return NULL;
    EVP_PKEY *key=X509_get_pubkey(cert);
    int valid=validKey(key) && X509_cmp_current_time(X509_get0_notBefore(cert))<0 && X509_cmp_current_time(X509_get0_notAfter(cert))>0;
    EVP_PKEY_free(key);
    if (!valid) { X509_free(cert); return NULL; }
    return cert;
}
HallowPairIdentity *HallowPairIdentityCreate(void) {
    HallowPairIdentity *id=OPENSSL_zalloc(sizeof(*id));
    EVP_PKEY_CTX *ctx=EVP_PKEY_CTX_new_id(EVP_PKEY_RSA,NULL);
    int ok=id && ctx && EVP_PKEY_keygen_init(ctx)>0 && EVP_PKEY_CTX_set_rsa_keygen_bits(ctx,2048)>0 && EVP_PKEY_keygen(ctx,&id->key)>0;
    EVP_PKEY_CTX_free(ctx);
    uint8_t random[8]; uint64_t serial=0;
    if (!ok || RAND_bytes(random,sizeof(random))!=1) goto fail;
    for (size_t i=0;i<sizeof(random);i++) serial=(serial<<8)|random[i];
    serial=(serial & INT64_MAX)|1;
    id->certificate=X509_new();
    if (!id->certificate || X509_set_version(id->certificate,2)!=1 || ASN1_INTEGER_set_uint64(X509_get_serialNumber(id->certificate),serial)!=1 ||
        !X509_gmtime_adj(X509_getm_notBefore(id->certificate),-3600) || !X509_gmtime_adj(X509_getm_notAfter(id->certificate),315360000L) ||
        X509_set_pubkey(id->certificate,id->key)!=1) goto fail;
    X509_NAME *name=X509_get_subject_name(id->certificate);
    if (!name || X509_NAME_add_entry_by_txt(name,"CN",MBSTRING_ASC,(const unsigned char*)"HALLOW GameStream Client",-1,-1,0)!=1 ||
        X509_set_issuer_name(id->certificate,name)!=1 || X509_sign(id->certificate,id->key,EVP_sha256())<=0) goto fail;
    return id;
fail: HallowPairIdentityFree(id); return NULL;
}
HallowPairIdentity *HallowPairIdentityImport(const uint8_t *bytes, size_t size, const char *password) {
    if (!bytes || !size || size>65536 || !password) return NULL;
    const unsigned char *cursor=bytes;
    PKCS12 *p12=d2i_PKCS12(NULL,&cursor,(long)size);
    HallowPairIdentity *id=OPENSSL_zalloc(sizeof(*id));
    int ok=p12 && id && cursor==bytes+size && PKCS12_parse(p12,password,&id->key,&id->certificate,NULL)==1 &&
           validKey(id->key) && id->certificate && X509_check_private_key(id->certificate,id->key)==1;
    PKCS12_free(p12);
    if (!ok) { HallowPairIdentityFree(id); return NULL; }
    return id;
}
int HallowPairIdentityExport(HallowPairIdentity *id,int kind,const char *password,uint8_t *output,size_t capacity,size_t *length) {
    if (length) *length=0;
    if (!id || !output || !length) return 0;
    BIO *bio=BIO_new(BIO_s_mem()); PKCS12 *p12=NULL;
    if (!bio) return 0;
    int ok=0;
    if (kind==0) ok=PEM_write_bio_X509(bio,id->certificate)==1;
    else if (kind==1) ok=i2d_X509_bio(bio,id->certificate)==1;
    else if (kind==2 && password) {
        // Match Apple's PKCS12 importer, as documented by pinned Moonlight
        // mkcert.c: encrypted key, clear certificate, explicit SHA1 bundle MAC.
        // The actual GameStream signatures and challenges use SHA256.
        p12=PKCS12_create(password,"HALLOW",id->key,id->certificate,NULL,NID_pbe_WithSHA1And3_Key_TripleDES_CBC,-1,2048,-1,0);
        ok=p12 && PKCS12_set_mac(p12,password,-1,NULL,0,1,EVP_sha1())==1 && i2d_PKCS12_bio(bio,p12)==1;
    }
    char *data=NULL; long size=BIO_get_mem_data(bio,&data);
    ok=ok && size>0 && (size_t)size<=capacity;
    if (ok) { memcpy(output,data,(size_t)size); *length=(size_t)size; }
    PKCS12_free(p12); BIO_free(bio); return ok;
}
int HallowPairSign(HallowPairIdentity *id,const uint8_t *data,size_t size,uint8_t *signature,size_t capacity,size_t *used) {
    if (used) *used=0;
    if (!id || !data || !size || size>4096 || !signature || !used) return 0;
    EVP_MD_CTX *ctx=EVP_MD_CTX_new(); size_t length=0;
    int ok=ctx && EVP_DigestSignInit(ctx,NULL,EVP_sha256(),NULL,id->key)>0 && EVP_DigestSignUpdate(ctx,data,size)>0 &&
        EVP_DigestSignFinal(ctx,NULL,&length)>0 && length<=capacity && EVP_DigestSignFinal(ctx,signature,&length)>0;
    if (ok) *used=length;
    EVP_MD_CTX_free(ctx); return ok;
}
int HallowPairVerify(const uint8_t *pem,size_t pemSize,const uint8_t *data,size_t size,const uint8_t *signature,size_t sigSize) {
    if (!data || !size || size>4096 || !signature || sigSize<256 || sigSize>512) return 0;
    X509 *cert=certificate(pem,pemSize); if (!cert) return 0;
    EVP_PKEY *key=X509_get_pubkey(cert); EVP_MD_CTX *ctx=EVP_MD_CTX_new();
    int ok=key && ctx && EVP_DigestVerifyInit(ctx,NULL,EVP_sha256(),NULL,key)>0 && EVP_DigestVerifyUpdate(ctx,data,size)>0 &&
           EVP_DigestVerifyFinal(ctx,signature,sigSize)==1;
    EVP_MD_CTX_free(ctx); EVP_PKEY_free(key); X509_free(cert); return ok;
}
int HallowPairCertificate(const uint8_t *pem,size_t pemSize,uint8_t *der,size_t derCap,size_t *derSize,
                          uint8_t *sig,size_t sigCap,size_t *sigSize) {
    if (derSize) *derSize=0;
    if (sigSize) *sigSize=0;
    if (!der || !derSize || !sig || !sigSize) return 0;
    X509 *cert=certificate(pem,pemSize); if (!cert) return 0;
    const ASN1_BIT_STRING *signature=NULL; X509_get0_signature(&signature,NULL,cert);
    int needed=i2d_X509(cert,NULL);
    int ok=signature && signature->length>0 && (size_t)signature->length<=sigCap && needed>0 && (size_t)needed<=derCap;
    if (ok) {
        unsigned char *cursor=der; ok=i2d_X509(cert,&cursor)==needed;
        if (ok) { memcpy(sig,signature->data,(size_t)signature->length); *sigSize=(size_t)signature->length; *derSize=(size_t)needed; }
    }
    X509_free(cert); return ok;
}
int HallowPairAES(const uint8_t *key,size_t keySize,const uint8_t *input,size_t size,uint8_t *output,size_t cap,int encrypt) {
    if (!key || keySize!=16 || !input || !size || size>4096 || size%16 || !output || cap<size || (encrypt!=0 && encrypt!=1)) return 0;
    uint8_t temporary[4112]; int used=0,final=0;
    EVP_CIPHER_CTX *ctx=EVP_CIPHER_CTX_new();
    int ok=ctx && EVP_CipherInit_ex(ctx,EVP_aes_128_ecb(),NULL,key,NULL,encrypt)==1 && EVP_CIPHER_CTX_set_padding(ctx,0)==1 &&
        EVP_CipherUpdate(ctx,temporary,&used,input,(int)size)==1 && EVP_CipherFinal_ex(ctx,temporary+used,&final)==1 && (size_t)(used+final)==size;
    if (ok) memcpy(output,temporary,size);
    OPENSSL_cleanse(temporary,sizeof(temporary)); EVP_CIPHER_CTX_free(ctx); return ok;
}
