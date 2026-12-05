// SPDX-License-Identifier: GPL-2.0-or-later
// Authored ordinary Windows program: original Wine Winsock PE/Unix ABI only.
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
DWORD WINAPI WinsockSmokeMain(void *peb) {
    (void)peb;WSADATA data;char name[256]={0};
    if(WSAStartup(MAKEWORD(2,2),&data) || data.wVersion!=MAKEWORD(2,2))return 31;
    if(gethostname(name,sizeof(name)) || !name[0])return 32;
    struct addrinfo hints={0},*result=NULL;
    hints.ai_family=AF_INET;hints.ai_socktype=SOCK_STREAM;hints.ai_protocol=IPPROTO_TCP;
    hints.ai_flags=AI_NUMERICHOST|AI_NUMERICSERV;
    if(getaddrinfo("127.0.0.1","80",&hints,&result) || !result || result->ai_addrlen!=sizeof(struct sockaddr_in))return 33;
    struct sockaddr_in *addr=(struct sockaddr_in *)result->ai_addr;
    if(addr->sin_family!=AF_INET || ntohs(addr->sin_port)!=80 || ntohl(addr->sin_addr.s_addr)!=0x7f000001)return 34;
    char host[64]={0},service[16]={0};
    if(getnameinfo(result->ai_addr,(int)result->ai_addrlen,host,sizeof(host),service,sizeof(service),NI_NUMERICHOST|NI_NUMERICSERV))return 35;
    const char expected[]="127.0.0.1";for(unsigned i=0;i<sizeof(expected);i++)if(host[i]!=expected[i])return 36;
    if(service[0]!='8' || service[1]!='0' || service[2])return 37;
    freeaddrinfo(result);if(WSACleanup())return 38;return 91;
}
