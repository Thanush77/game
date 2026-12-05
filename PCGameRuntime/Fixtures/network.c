/* Original Windows network conformance workload. No game or activation data. */
#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <iphlpapi.h>
#include <wininet.h>
#include <stdio.h>
#include <stdlib.h>

static DWORD rejected_certificate(HINTERNET session, const WCHAR *url)
{
    HINTERNET request = InternetOpenUrlW(session, url, NULL, 0,
                        INTERNET_FLAG_RELOAD | INTERNET_FLAG_NO_CACHE_WRITE, 0);
    if (!request) return GetLastError();
    InternetCloseHandle(request);
    return ERROR_SUCCESS;
}

int main(void)
{
    ULONG size = 0, adapters = 0, active = 0, gateways = 0;
    ULONG flags = GAA_FLAG_INCLUDE_GATEWAYS | GAA_FLAG_SKIP_ANYCAST |
                  GAA_FLAG_SKIP_MULTICAST | GAA_FLAG_SKIP_DNS_SERVER;
    DWORD adapter_error = GetAdaptersAddresses(AF_UNSPEC, flags, NULL, NULL, &size);
    IP_ADAPTER_ADDRESSES *buffer = NULL;
    if (adapter_error == ERROR_BUFFER_OVERFLOW && size && size < (16u << 20)) {
        buffer = malloc(size);
        if (buffer) adapter_error = GetAdaptersAddresses(AF_UNSPEC, flags, NULL, buffer, &size);
        else adapter_error = ERROR_NOT_ENOUGH_MEMORY;
    }
    if (!adapter_error) {
        for (IP_ADAPTER_ADDRESSES *p = buffer; p; p = p->Next) {
            adapters++;
            if (p->OperStatus == IfOperStatusUp && p->FirstUnicastAddress &&
                p->IfType != IF_TYPE_SOFTWARE_LOOPBACK) active++;
            for (IP_ADAPTER_GATEWAY_ADDRESS *g = p->FirstGatewayAddress; g; g = g->Next)
                gateways++;
        }
    }
    free(buffer);
    DWORD state = 0;
    BOOL connected = InternetGetConnectedState(&state, 0);
    fprintf(stderr, "network: adapterError=%lu adapters=%lu active=%lu gateways=%lu connected=%d flags=%lx\n",
            (unsigned long)adapter_error, (unsigned long)adapters, (unsigned long)active,
            (unsigned long)gateways, !!connected, (unsigned long)state);

    /* Test DNS, sockets and TLS independently of adapter enumeration.
     * Certificate verification stays enabled; every request phase is bounded. */
    DWORD internet_error = 0, status = 0, bytes = 0, bad_host_error = 0, untrusted_error = 0;
    HINTERNET session = InternetOpenW(L"PCGameRuntime-network-test", INTERNET_OPEN_TYPE_DIRECT,
                                     NULL, NULL, 0);
    if (session) {
        DWORD timeout = 10000;
        InternetSetOptionW(session, INTERNET_OPTION_CONNECT_TIMEOUT, &timeout, sizeof(timeout));
        InternetSetOptionW(session, INTERNET_OPTION_SEND_TIMEOUT, &timeout, sizeof(timeout));
        InternetSetOptionW(session, INTERNET_OPTION_RECEIVE_TIMEOUT, &timeout, sizeof(timeout));
        HINTERNET request = InternetOpenUrlW(session, L"https://example.com/", NULL, 0,
                          INTERNET_FLAG_RELOAD | INTERNET_FLAG_NO_CACHE_WRITE, 0);
        if (request) {
            DWORD length = sizeof(status);
            char data[512];
            if (!HttpQueryInfoW(request, HTTP_QUERY_STATUS_CODE | HTTP_QUERY_FLAG_NUMBER,
                                &status, &length, NULL) ||
                !InternetReadFile(request, data, sizeof(data), &bytes))
                internet_error = GetLastError();
            InternetCloseHandle(request);
        } else internet_error = GetLastError();
        if (!internet_error && status == 200 && bytes) {
            /* Public badssl controls: a valid request must not imply that
             * wrong-host or self-signed certificates became trusted. */
            bad_host_error = rejected_certificate(session, L"https://wrong.host.badssl.com/");
            untrusted_error = rejected_certificate(session, L"https://self-signed.badssl.com/");
        }
        InternetCloseHandle(session);
    } else internet_error = GetLastError();
    BOOL https_verified = !internet_error && status == 200 && bytes;
    BOOL rejected = bad_host_error == ERROR_INTERNET_SEC_CERT_CN_INVALID &&
                    untrusted_error == ERROR_INTERNET_INVALID_CA;
    BOOL passed = !adapter_error && active && gateways && connected && https_verified && rejected;
    printf("{\"workload\":\"network\",\"adapterError\":%lu,\"adapters\":%lu,"
           "\"activeAdapters\":%lu,\"gateways\":%lu,\"connected\":%s,\"connectionFlags\":%lu,"
           "\"internetError\":%lu,\"httpStatus\":%lu,\"bodyBytes\":%lu,"
           "\"httpsVerified\":%s,\"badHostError\":%lu,\"untrustedRootError\":%lu,"
           "\"certificateRejectionVerified\":%s,\"passed\":%s}\n",
           (unsigned long)adapter_error, (unsigned long)adapters, (unsigned long)active,
           (unsigned long)gateways, connected ? "true" : "false", (unsigned long)state,
           (unsigned long)internet_error, (unsigned long)status, (unsigned long)bytes,
           https_verified ? "true" : "false", (unsigned long)bad_host_error,
           (unsigned long)untrusted_error, rejected ? "true" : "false", passed ? "true" : "false");
    return passed ? 0 : 1;
}
