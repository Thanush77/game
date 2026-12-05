// SPDX-License-Identifier: GPL-2.0-or-later
// Genuine Windows imports exercise original Crypt32 DLL initialization,
// base64 conversion, and an actual invalid PFX error from native GnuTLS.
#include <windows.h>
#include <wincrypt.h>
void Crypt32SmokeMain(void) {
    const BYTE original[]={0x00,0x10,0xff,0x43};
    char encoded[64]={0};DWORD count=sizeof(encoded);
    if(!CryptBinaryToStringA(original,sizeof(original),CRYPT_STRING_BASE64|CRYPT_STRING_NOCRLF,encoded,&count))ExitProcess(1);
    if(encoded[0]!='A' || encoded[1]!='B' || encoded[2]!='D' || encoded[3]!='/' ||
       encoded[4]!='Q' || encoded[5]!='w' || encoded[6]!='=' || encoded[7]!='=')ExitProcess(2);
    BYTE decoded[16]={0};DWORD bytes=sizeof(decoded);
    if(!CryptStringToBinaryA(encoded,0,CRYPT_STRING_BASE64,decoded,&bytes,NULL,NULL) || bytes!=sizeof(original))ExitProcess(3);
    for(unsigned i=0;i<sizeof(original);i++)if(decoded[i]!=original[i])ExitProcess(4);
    CRYPT_DATA_BLOB invalid={sizeof(original),(BYTE *)original};
    // Pinned Wine pfx.c propagates NULL without setting LastError when its
    // Unix parser rejects the blob. Match that real implementation contract.
    SetLastError(0x5a);
    HCERTSTORE store=PFXImportCertStore(&invalid,L"",PKCS12_NO_PERSIST_KEY);
    if(store) { CertCloseStore(store,0);ExitProcess(5); }
    if(GetLastError()!=0x5a)ExitProcess(6);
    ExitProcess(92);
}
