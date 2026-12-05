/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Native NSI interface/address/gateway provider for the in-process iOS Wine.
 * Report only information observed through getifaddrs and Network.framework.
 */
#include "config.h"
#include <Network/Network.h>
#include <dispatch/dispatch.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <net/if_dl.h>
#include <netinet/in.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "ntstatus.h"
#include "windef.h"
#include "winbase.h"
#include "winternl.h"
#define USE_WS_PREFIX
#include "winsock2.h"
#include "ifdef.h"
#include "netiodef.h"
#include "wine/nsi.h"

enum { PC_MAX_GATEWAYS = 16, PC_MAX_PATH_INTERFACES = 16 };
struct pc_path {
    struct sockaddr_storage gateways[PC_MAX_GATEWAYS];
    unsigned indices[PC_MAX_PATH_INTERFACES], gateway_count, interface_count;
    bool ready;
};
static struct pc_path pc_path_state;
static pthread_mutex_t pc_path_lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t pc_path_condition = PTHREAD_COND_INITIALIZER;
static pthread_once_t pc_path_once = PTHREAD_ONCE_INIT;

static void pc_start_path_monitor(void)
{
    /* Monitor and queue have process lifetime; updates cannot outlive state. */
    nw_path_monitor_t monitor = nw_path_monitor_create();
    if (!monitor) return;
    dispatch_queue_t queue = dispatch_queue_create("local.PCGameRuntime.network", DISPATCH_QUEUE_SERIAL);
    nw_path_monitor_set_queue(monitor, queue);
    nw_path_monitor_set_update_handler(monitor, ^(nw_path_t path) {
        __block struct pc_path snapshot = {0};
        nw_path_enumerate_interfaces(path, ^bool(nw_interface_t interface) {
            unsigned index = nw_interface_get_index(interface);
            if (index && snapshot.interface_count < PC_MAX_PATH_INTERFACES)
                snapshot.indices[snapshot.interface_count++] = index;
            return true;
        });
        nw_path_enumerate_gateways(path, ^bool(nw_endpoint_t endpoint) {
            const struct sockaddr *address = nw_endpoint_get_address(endpoint);
            if (!address || snapshot.gateway_count == PC_MAX_GATEWAYS) return true;
            size_t size = address->sa_family == AF_INET ? sizeof(struct sockaddr_in) :
                          address->sa_family == AF_INET6 ? sizeof(struct sockaddr_in6) : 0;
            if (size) memcpy(&snapshot.gateways[snapshot.gateway_count++], address, size);
            return true;
        });
        snapshot.ready = true;
        pthread_mutex_lock(&pc_path_lock);
        pc_path_state = snapshot;
        pthread_cond_broadcast(&pc_path_condition);
        pthread_mutex_unlock(&pc_path_lock);
    });
    nw_path_monitor_start(monitor);
}

static struct pc_path pc_copy_path(void)
{
    struct pc_path result;
    struct timespec deadline;
    pthread_once(&pc_path_once, pc_start_path_monitor);
    clock_gettime(CLOCK_REALTIME, &deadline);
    deadline.tv_sec += 2;
    pthread_mutex_lock(&pc_path_lock);
    while (!pc_path_state.ready)
        if (pthread_cond_timedwait(&pc_path_condition, &pc_path_lock, &deadline)) break;
    result = pc_path_state;
    pthread_mutex_unlock(&pc_path_lock);
    return result;
}

static UINT pc_if_type(struct ifaddrs *addresses, const char *name)
{
    for (struct ifaddrs *p = addresses; p; p = p->ifa_next) {
        if (strcmp(p->ifa_name, name)) continue;
        if (p->ifa_flags & IFF_LOOPBACK) return IF_TYPE_SOFTWARE_LOOPBACK;
        if (p->ifa_addr && p->ifa_addr->sa_family == AF_LINK) {
            unsigned type = ((struct sockaddr_dl *)p->ifa_addr)->sdl_type;
            if (type == 6) return IF_TYPE_ETHERNET_CSMACD;
            if (type == 23) return IF_TYPE_PPP;
        }
    }
    return IF_TYPE_OTHER;
}

static NET_LUID pc_luid(struct ifaddrs *addresses, const char *name)
{
    NET_LUID value = {0};
    value.Info.NetLuidIndex = if_nametoindex(name);
    value.Info.IfType = pc_if_type(addresses, name);
    return value;
}

union pc_key {
    NET_LUID luid;
    UINT index;
    struct nsi_ipv4_unicast_key unicast4;
    struct nsi_ipv6_unicast_key unicast6;
    struct nsi_ipv4_forward_key forward4;
    struct nsi_ipv6_forward_key forward6;
};
union pc_rw {
    struct nsi_ndis_ifinfo_rw interface;
    struct nsi_ip_unicast_rw unicast;
    struct nsi_ip_forward_rw forward;
};
union pc_dynamic {
    struct nsi_ndis_ifinfo_dynamic interface;
    struct nsi_ip_unicast_dynamic unicast;
    struct nsi_ipv4_forward_dynamic forward4;
    struct nsi_ipv6_forward_dynamic forward6;
};
union pc_static {
    struct nsi_ndis_ifinfo_static interface;
    struct nsi_ip_unicast_static unicast;
    struct nsi_ip_forward_static forward;
    NET_LUID luid;
};
struct pc_row { union pc_key key; union pc_rw rw; union pc_dynamic dynamic; union pc_static stat; };

static int pc_table(const NPI_MODULEID *module, UINT table, UINT sizes[4])
{
    static const BYTE tail[8] = {0x91,0x23,0x00,0x50,0x04,0x77,0x59,0xbc};
    if (!module || module->Type != MIT_GUID || module->Guid.Data2 != 0x9b1a ||
        module->Guid.Data3 != 0x11d4 || memcmp(module->Guid.Data4, tail, 8)) return -1;
    memset(sizes, 0, 4 * sizeof(*sizes));
    if (module->Guid.Data1 == 0xeb004a11) {
        if (table == NSI_NDIS_IFINFO_TABLE) {
            sizes[0] = sizeof(NET_LUID); sizes[1] = sizeof(struct nsi_ndis_ifinfo_rw);
            sizes[2] = sizeof(struct nsi_ndis_ifinfo_dynamic); sizes[3] = sizeof(struct nsi_ndis_ifinfo_static);
            return 0;
        }
        if (table == NSI_NDIS_INDEX_LUID_TABLE) {
            sizes[0] = sizeof(UINT); sizes[3] = sizeof(NET_LUID); return 1;
        }
        return -1;
    }
    int family = module->Guid.Data1 == 0xeb004a00 ? AF_INET :
                 module->Guid.Data1 == 0xeb004a01 ? AF_INET6 : 0;
    if (!family) return -1;
    if (table == NSI_IP_UNICAST_TABLE) {
        sizes[0] = family == AF_INET ? sizeof(struct nsi_ipv4_unicast_key) : sizeof(struct nsi_ipv6_unicast_key);
        sizes[1] = sizeof(struct nsi_ip_unicast_rw); sizes[2] = sizeof(struct nsi_ip_unicast_dynamic);
        sizes[3] = sizeof(struct nsi_ip_unicast_static); return family == AF_INET ? 2 : 3;
    }
    if (table == NSI_IP_FORWARD_TABLE) {
        sizes[0] = family == AF_INET ? sizeof(struct nsi_ipv4_forward_key) : sizeof(struct nsi_ipv6_forward_key);
        sizes[1] = sizeof(struct nsi_ip_forward_rw);
        sizes[2] = family == AF_INET ? sizeof(struct nsi_ipv4_forward_dynamic) : sizeof(struct nsi_ipv6_forward_dynamic);
        sizes[3] = sizeof(struct nsi_ip_forward_static); return family == AF_INET ? 4 : 5;
    }
    return -1;
}

static void pc_string(IF_COUNTED_STRING *destination, const char *name)
{
    size_t size = strlen(name);
    if (size >= ARRAY_SIZE(destination->String)) size = ARRAY_SIZE(destination->String) - 1;
    for (size_t i = 0; i < size; ++i) destination->String[i] = (unsigned char)name[i];
    destination->Length = size * sizeof(WCHAR);
}

static void pc_interface_row(struct pc_row *row, struct ifaddrs *addresses, struct ifaddrs *entry, int kind)
{
    NET_LUID luid = pc_luid(addresses, entry->ifa_name);
    memset(row, 0, sizeof(*row));
    if (kind == 1) { row->key.index = luid.Info.NetLuidIndex; row->stat.luid = luid; return; }
    row->key.luid = luid;
    row->rw.interface.admin_status = entry->ifa_flags & IFF_UP ? MIB_IF_ADMIN_STATUS_UP : MIB_IF_ADMIN_STATUS_DOWN;
    pc_string(&row->rw.interface.alias, entry->ifa_name);
    row->dynamic.interface.oper_status = entry->ifa_flags & IFF_UP ? IfOperStatusUp : IfOperStatusDown;
    row->dynamic.interface.media_conn_state = entry->ifa_flags & IFF_RUNNING ? MediaConnectStateConnected : MediaConnectStateDisconnected;
    row->dynamic.interface.flags.not_media_conn = !(entry->ifa_flags & IFF_RUNNING);
    row->stat.interface.if_index = luid.Info.NetLuidIndex;
    row->stat.interface.type = luid.Info.IfType;
    row->stat.interface.access_type = entry->ifa_flags & IFF_LOOPBACK ? NET_IF_ACCESS_LOOPBACK : NET_IF_ACCESS_BROADCAST;
    row->stat.interface.conn_type = NET_IF_CONNECTION_DEDICATED;
    row->stat.interface.conn_present = !(entry->ifa_flags & IFF_LOOPBACK);
    row->stat.interface.if_guid.Data1 = luid.Info.NetLuidIndex;
    memcpy(row->stat.interface.if_guid.Data4 + 2, "NetDev", 6);
    pc_string(&row->stat.interface.descr, entry->ifa_name);
    for (struct ifaddrs *p = addresses; p; p = p->ifa_next) {
        if (strcmp(p->ifa_name, entry->ifa_name) || !p->ifa_addr || p->ifa_addr->sa_family != AF_LINK) continue;
        struct sockaddr_dl *link = (struct sockaddr_dl *)p->ifa_addr;
        if (link->sdl_alen <= sizeof(row->rw.interface.phys_addr.Address)) {
            row->rw.interface.phys_addr.Length = link->sdl_alen;
            memcpy(row->rw.interface.phys_addr.Address, LLADDR(link), link->sdl_alen);
            row->stat.interface.perm_phys_addr = row->rw.interface.phys_addr;
        }
        if (p->ifa_data) {
            struct if_data *data = p->ifa_data;
            row->dynamic.interface.mtu = data->ifi_mtu;
            row->dynamic.interface.in_octets = data->ifi_ibytes;
            row->dynamic.interface.out_octets = data->ifi_obytes;
            row->dynamic.interface.in_errors = data->ifi_ierrors;
            row->dynamic.interface.out_errors = data->ifi_oerrors;
            row->dynamic.interface.xmit_speed = row->dynamic.interface.rcv_speed = data->ifi_baudrate;
        }
        break;
    }
}

static unsigned pc_prefix(const unsigned char *mask, size_t size)
{
    unsigned bits = 0;
    for (size_t i = 0; i < size; ++i)
        for (unsigned bit = 0x80; bit; bit >>= 1) { if (!(mask[i] & bit)) return bits; ++bits; }
    return bits;
}

static void pc_unicast_row(struct pc_row *row, struct ifaddrs *addresses, struct ifaddrs *entry, int family)
{
    memset(row, 0, sizeof(*row));
    row->key.luid = pc_luid(addresses, entry->ifa_name);
    if (family == AF_INET) {
        memcpy(&row->key.unicast4.addr, &((struct sockaddr_in *)entry->ifa_addr)->sin_addr, 4);
        if (entry->ifa_netmask) row->rw.unicast.on_link_prefix = pc_prefix(
            (const unsigned char *)&((struct sockaddr_in *)entry->ifa_netmask)->sin_addr, 4);
    } else {
        struct sockaddr_in6 *address = (struct sockaddr_in6 *)entry->ifa_addr;
        memcpy(&row->key.unicast6.addr, &address->sin6_addr, 16);
        row->dynamic.unicast.scope_id = address->sin6_scope_id;
        if (entry->ifa_netmask) row->rw.unicast.on_link_prefix = pc_prefix(
            (const unsigned char *)&((struct sockaddr_in6 *)entry->ifa_netmask)->sin6_addr, 16);
    }
    /* BSD does not publish DHCP lifetimes/origins here; leave origins unknown. */
    row->rw.unicast.preferred_lifetime = row->rw.unicast.valid_lifetime = ~0u;
    row->dynamic.unicast.dad_state = entry->ifa_flags & IFF_UP ? IpDadStatePreferred : IpDadStateInvalid;
}

static struct ifaddrs *pc_gateway_interface(struct ifaddrs *addresses, const struct sockaddr *gateway,
                                           const struct pc_path *path)
{
    struct ifaddrs *single = NULL;
    unsigned candidates = 0;
    for (struct ifaddrs *p = addresses; p; p = p->ifa_next) {
        if (!p->ifa_addr || p->ifa_addr->sa_family != gateway->sa_family ||
            !(p->ifa_flags & IFF_UP) || (p->ifa_flags & IFF_LOOPBACK)) continue;
        unsigned index = if_nametoindex(p->ifa_name);
        if (gateway->sa_family == AF_INET6 && ((const struct sockaddr_in6 *)gateway)->sin6_scope_id == index)
            return p;
        if (gateway->sa_family == AF_INET && p->ifa_netmask) {
            unsigned mask = ((struct sockaddr_in *)p->ifa_netmask)->sin_addr.s_addr;
            unsigned local = ((struct sockaddr_in *)p->ifa_addr)->sin_addr.s_addr;
            unsigned remote = ((const struct sockaddr_in *)gateway)->sin_addr.s_addr;
            if (mask && (local & mask) == (remote & mask)) return p;
        }
        for (unsigned i = 0; i < path->interface_count; ++i)
            if (path->indices[i] == index) { single = p; ++candidates; break; }
    }
    return candidates == 1 ? single : NULL;
}

typedef void (*pc_row_callback)(const struct pc_row *, void *);
static NTSTATUS pc_rows(int kind, pc_row_callback callback, void *context)
{
    struct ifaddrs *addresses;
    if (getifaddrs(&addresses)) return STATUS_NOT_SUPPORTED;
    struct pc_row row;
    if (kind < 2) {
        for (struct ifaddrs *p = addresses; p; p = p->ifa_next) {
            bool first = true;
            for (struct ifaddrs *q = addresses; q != p; q = q->ifa_next)
                if (!strcmp(q->ifa_name, p->ifa_name)) { first = false; break; }
            if (!first || !if_nametoindex(p->ifa_name)) continue;
            pc_interface_row(&row, addresses, p, kind); callback(&row, context);
        }
    } else if (kind < 4) {
        int family = kind == 2 ? AF_INET : AF_INET6;
        for (struct ifaddrs *p = addresses; p; p = p->ifa_next) {
            if (!p->ifa_addr || p->ifa_addr->sa_family != family) continue;
            pc_unicast_row(&row, addresses, p, family); callback(&row, context);
        }
    } else {
        int family = kind == 4 ? AF_INET : AF_INET6;
        struct pc_path path = pc_copy_path();
        if (!path.ready) { freeifaddrs(addresses); return STATUS_TIMEOUT; }
        for (unsigned i = 0; i < path.gateway_count; ++i) {
            const struct sockaddr *gateway = (const struct sockaddr *)&path.gateways[i];
            if (gateway->sa_family != family) continue;
            struct ifaddrs *interface = pc_gateway_interface(addresses, gateway, &path);
            if (!interface) continue;
            memset(&row, 0, sizeof(row));
            NET_LUID luid = pc_luid(addresses, interface->ifa_name);
            if (family == AF_INET) {
                row.key.forward4.luid = row.key.forward4.luid2 = luid;
                memcpy(&row.key.forward4.next_hop, &((const struct sockaddr_in *)gateway)->sin_addr, 4);
            } else {
                row.key.forward6.luid = row.key.forward6.luid2 = luid;
                memcpy(&row.key.forward6.next_hop, &((const struct sockaddr_in6 *)gateway)->sin6_addr, 16);
            }
            row.rw.forward.protocol = MIB_IPPROTO_NETMGMT;
            row.rw.forward.valid_lifetime = row.rw.forward.preferred_lifetime = ~0u;
            row.rw.forward.immortal = 1;
            callback(&row, context);
        }
    }
    freeifaddrs(addresses);
    return STATUS_SUCCESS;
}

struct pc_enumeration { struct nsi_enumerate_all_ex *params; UINT_PTR count; };
static void pc_enum_row(const struct pc_row *row, void *context)
{
    struct pc_enumeration *enumeration = context;
    struct nsi_enumerate_all_ex *p = enumeration->params;
    UINT_PTR index = enumeration->count++;
    if (index >= p->count) return;
    if (p->key_size) memcpy((BYTE *)p->key_data + index * p->key_size, &row->key, p->key_size);
    if (p->rw_size) memcpy((BYTE *)p->rw_data + index * p->rw_size, &row->rw, p->rw_size);
    if (p->dynamic_size) memcpy((BYTE *)p->dynamic_data + index * p->dynamic_size, &row->dynamic, p->dynamic_size);
    if (p->static_size) memcpy((BYTE *)p->static_data + index * p->static_size, &row->stat, p->static_size);
}

static NTSTATUS pc_nsi_enumerate_impl(void *args)
{
    struct nsi_enumerate_all_ex *p = args;
    UINT sizes[4];
    if (!p) return STATUS_INVALID_PARAMETER;
    int kind = pc_table(p->module, p->table, sizes);
    if (kind < 0) return STATUS_NOT_SUPPORTED;
    UINT requested[4] = {p->key_size,p->rw_size,p->dynamic_size,p->static_size};
    void *data[4] = {p->key_data,p->rw_data,p->dynamic_data,p->static_data};
    bool wants_data = false;
    for (unsigned i = 0; i < 4; ++i) {
        if (requested[i] && (requested[i] != sizes[i] || !data[i])) return STATUS_INVALID_PARAMETER;
        wants_data |= requested[i] != 0;
    }
    struct pc_enumeration enumeration = {p,0};
    NTSTATUS status = pc_rows(kind, pc_enum_row, &enumeration);
    if (status) return status;
    if (wants_data && enumeration.count > p->count) return STATUS_BUFFER_OVERFLOW;
    p->count = enumeration.count;
    return STATUS_SUCCESS;
}

struct pc_lookup { const void *key; UINT key_size; bool found; struct pc_row row; };
static void pc_find_row(const struct pc_row *row, void *context)
{
    struct pc_lookup *lookup = context;
    if (!memcmp(lookup->key, &row->key, lookup->key_size)) { lookup->row = *row; lookup->found = true; }
}

static NTSTATUS pc_nsi_get_all_impl(void *args)
{
    struct nsi_get_all_parameters_ex *p = args;
    UINT sizes[4];
    if (!p) return STATUS_INVALID_PARAMETER;
    int kind = pc_table(p->module,p->table,sizes);
    if (kind < 0) return STATUS_NOT_SUPPORTED;
    if (!p->key || p->key_size != sizes[0] ||
        (p->rw_size && (p->rw_size != sizes[1] || !p->rw_data)) ||
        (p->dynamic_size && (p->dynamic_size != sizes[2] || !p->dynamic_data)) ||
        (p->static_size && (p->static_size != sizes[3] || !p->static_data))) return STATUS_INVALID_PARAMETER;
    struct pc_lookup lookup = {.key=p->key,.key_size=p->key_size};
    NTSTATUS status = pc_rows(kind,pc_find_row,&lookup);
    if (status) return status;
    if (!lookup.found) return STATUS_OBJECT_NAME_NOT_FOUND;
    if (p->rw_size) memcpy(p->rw_data,&lookup.row.rw,p->rw_size);
    if (p->dynamic_size) memcpy(p->dynamic_data,&lookup.row.dynamic,p->dynamic_size);
    if (p->static_size) memcpy(p->static_data,&lookup.row.stat,p->static_size);
    return STATUS_SUCCESS;
}

static NTSTATUS pc_nsi_get_parameter_impl(void *args)
{
    struct nsi_get_parameter_ex *p = args;
    UINT sizes[4];
    if (!p) return STATUS_INVALID_PARAMETER;
    int kind = pc_table(p->module,p->table,sizes);
    if (kind < 0) return STATUS_NOT_SUPPORTED;
    if (p->param_type > 2 || p->key_size != sizes[0] || !p->key ||
        p->data_offset > sizes[p->param_type+1] ||
        p->data_size > sizes[p->param_type+1] - p->data_offset ||
        (p->data_size && !p->data)) return STATUS_INVALID_PARAMETER;
    struct pc_lookup lookup = {.key=p->key,.key_size=p->key_size};
    NTSTATUS status = pc_rows(kind,pc_find_row,&lookup);
    if (status) return status;
    if (!lookup.found) return STATUS_OBJECT_NAME_NOT_FOUND;
    const void *fields[] = {&lookup.row.rw,&lookup.row.dynamic,&lookup.row.stat};
    if (p->data_size) memcpy(p->data,(const BYTE *)fields[p->param_type] + p->data_offset,p->data_size);
    return STATUS_SUCCESS;
}

/* Explicit, bounded diagnostics; no interface addresses, packet data or tokens. */
static void pc_nsi_diagnostic(const char *api, const NPI_MODULEID *module,
                              UINT table, NTSTATUS status, UINT_PTR count)
{
    static atomic_uint messages;
    const char *enabled = getenv("PC_WINE_NETWORK_DIAGNOSTICS");
    if (!enabled || strcmp(enabled, "1") || atomic_fetch_add(&messages, 1) >= 64) return;
    dprintf(2, "[nsi-ios] api=%s module=%08x table=%u status=%08x count=%llu\n",
            api, module ? module->Guid.Data1 : 0, table, (unsigned)status,
            (unsigned long long)count);
}

NTSTATUS pc_nsi_enumerate(void *args)
{
    struct nsi_enumerate_all_ex *p = args;
    NTSTATUS status = pc_nsi_enumerate_impl(args);
    pc_nsi_diagnostic("enumerate", p ? p->module : NULL, p ? p->table : 0,
                      status, p ? p->count : 0);
    return status;
}

NTSTATUS pc_nsi_get_all(void *args)
{
    struct nsi_get_all_parameters_ex *p = args;
    NTSTATUS status = pc_nsi_get_all_impl(args);
    pc_nsi_diagnostic("get-all", p ? p->module : NULL, p ? p->table : 0, status, 0);
    return status;
}

NTSTATUS pc_nsi_get_parameter(void *args)
{
    struct nsi_get_parameter_ex *p = args;
    NTSTATUS status = pc_nsi_get_parameter_impl(args);
    pc_nsi_diagnostic("get-parameter", p ? p->module : NULL, p ? p->table : 0, status, 0);
    return status;
}
