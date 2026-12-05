// SPDX-License-Identifier: GPL-3.0-or-later
// Original bounded host: runs the project's own x86-64 console fixture through
// the pinned Madeira Wine/FEX runtime. Requires an executable pool prepared by
// a debugger that detaches before Wine starts. No game code is involved.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import <QuartzCore/CAMetalLayer.h>
#include "WineIOSRenderGate.h"
#import <UIKit/UIKit.h>
#include "WineProbe.h"
#include "IOSDisplayShim.h"
#include "ExecutionProbe.h"
#include "WineIOSLifecycle.h"
#include "PrefixExtractor.h"
#include "GTANullWriteExperiment.h"
#include "WineIOSWritableGame.h"
#include "WineIOSDebuggerHandoff.h"
#include <CommonCrypto/CommonDigest.h>
#include "Winios/Winios.h"
#include <crt_externs.h>
#include <errno.h>
#include <fcntl.h>
#include <mach/mach.h>
#include <os/proc.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <unistd.h>

extern void __wine_main(int argc, char *argv[]);
extern int wineserver_main(int argc, char *argv[]);
extern void wineserver_log_set_file(const char *path);
extern void wineserver_set_nls_dir(const char *path);
extern void wineserver_inject_client_fd(int fd);
extern int foreground;
extern volatile int g_wineserver_should_stop;
extern volatile int pc_gta_nullwrite_experiment_enabled;
extern volatile int pc_gta_nullwrite_experiment_used;

static const vm_address_t kExeWindow = 0x140000000ul;
static const vm_size_t kExeWindowBytes = 0x8000000ul;
// The pinned FEX fork mis-emits its dispatcher for pools below this address,
// and Wine treats [0x7000000000, 0x8000000000) as the guest image band.
static const vm_address_t kPoolFloor = 0x119000000ul;
static const vm_address_t kGuestBandLow = 0x7000000000ul, kGuestBandHigh = 0x8000000000ul;
static const vm_size_t kPageBytes = 16384;

// The console fixture must print exactly its line; the Direct3D fixture
// renders off-screen, reads pixels back and prints a JSON verdict.
typedef struct {
    const char *argument, *resource, *guestName, *guestPath, *expected;
    bool exactMatch;
    int timeoutSeconds;
} WineFixture;
static const WineFixture kFixtures[] = {
    {"console", "hello-x64", "pcg-console-fixture.exe", "C:\\pcg\\pcg-console-fixture.exe",
     "PCGameRuntime x64 guest: 42\n", true, 180},
    // For JSON fixtures, `expected` is the required "workload" value.
    {"api-hooks", "api-hooks", "pcg-api-hooks.exe", "C:\\pcg\\pcg-api-hooks.exe",
     "api-hooks", false, 180},
    {"thread-context", "thread-context", "pcg-thread-context.exe", "C:\\pcg\\pcg-thread-context.exe",
     "thread-context", false, 180},
    {"network", "network", "pcg-network.exe", "C:\\pcg\\pcg-network.exe",
     "network", false, 180},
    {"exec-memory", "exec-memory", "pcg-exec-memory.exe", "C:\\pcg\\pcg-exec-memory.exe",
     "exec-memory", false, 180},
    {"d3d11", "d3d11-triangle", "pcg-d3d11-triangle.exe", "C:\\pcg\\pcg-d3d11-triangle.exe",
     "d3d11-triangle", false, 300},
    {"geometry", "d3d11-geometry", "pcg-d3d11-geometry.exe", "C:\\pcg\\pcg-d3d11-geometry.exe",
     "d3d11-geometry", false, 300},
    {"present", "d3d11-present", "pcg-d3d11-present.exe", "C:\\pcg\\pcg-d3d11-present.exe",
     "d3d11-present", false, 300},
};
static const WineFixture *g_fixture = &kFixtures[0];

// Game mode: an imported installation folder becomes drive D: and its
// executable runs without a timeout or expected output.
static WineFixture g_game_fixture;
static char g_game_folder[PATH_MAX], g_game_guest_path[512];
static bool g_game_explorer_session;

int pc_wine_probe_configure_game(const char *game_folder, const char *executable) {
    if (!game_folder || !executable || !*executable || strchr(executable, '/') || strchr(executable, '\\') ||
        strlen(game_folder) >= sizeof(g_game_folder) || strlen(executable) > 255)
        return 1;
    strlcpy(g_game_folder, game_folder, sizeof(g_game_folder));
    snprintf(g_game_guest_path, sizeof(g_game_guest_path), "D:\\%s", executable);
    g_game_fixture = (WineFixture){"game", NULL, NULL, g_game_guest_path, NULL, false, 0};
    g_fixture = &g_game_fixture;
    return 0;
}

volatile int pc_wine_probe_placement_ready;
volatile uint64_t pc_wine_probe_requested_pool_bytes = PC_WINE_PROBE_POOL_BYTES;
__attribute__((used, visibility("default"))) volatile int pc_wine_probe_debugger_release_requested;
__attribute__((used, visibility("default"))) volatile int pc_wine_probe_debugger_release_completed;
__attribute__((used, visibility("default"))) volatile int pc_wine_probe_debugger_release_result = -1;
__attribute__((used, visibility("default"))) volatile uint64_t pc_wine_probe_helper_session;
__attribute__((used, visibility("default"))) volatile int pc_wine_probe_helper_failed;

static vm_address_t g_window, g_placeholder;
static vm_size_t g_placeholder_bytes;
static volatile bool g_placeholder_released;
enum { MaxPlugs = 16 };
static vm_address_t g_plug_base[MaxPlugs];
static vm_size_t g_plug_bytes[MaxPlugs];
static int g_plugs;

static bool launched_for_wine_probe(void) {
    char **argv = *_NSGetArgv();
#ifdef PC_WINE_HOST_ALWAYS
    // The main app can launch a game at any time, so it always reserves.
    bool requested = true;
    pc_wine_probe_requested_pool_bytes = 512ull << 20;
#else
    bool requested = false;
#endif
    for (int i = 1; i < *_NSGetArgc(); i++) {
        if (!argv[i]) continue;
        if (strcmp(argv[i], "--run-wine-probe") == 0) requested = true;
        if (strcmp(argv[i], "--wine-pool-mib=256") == 0) pc_wine_probe_requested_pool_bytes = 256ull << 20;
        if (strcmp(argv[i], "--wine-pool-mib=512") == 0) pc_wine_probe_requested_pool_bytes = 512ull << 20;
        for (size_t f = 0; f < sizeof(kFixtures) / sizeof(kFixtures[0]); f++) {
            char option[64];
            snprintf(option, sizeof(option), "--wine-fixture=%s", kFixtures[f].argument);
            if (strcmp(argv[i], option) == 0) g_fixture = &kFixtures[f];
        }
    }
    return requested;
}

// Runs before main so that nothing the app allocates can take these ranges:
// the fixed-base executable window, and the run directly above it that the
// debugger's first-fit pool allocation should land in.
__attribute__((constructor(101))) static void reserve_wine_address_space(void) {
    if (!launched_for_wine_probe()) return;
    vm_address_t address = kExeWindow;
    if (vm_allocate(mach_task_self(), &address, kExeWindowBytes, VM_FLAGS_FIXED) == KERN_SUCCESS) {
        vm_protect(mach_task_self(), address, kExeWindowBytes, FALSE, VM_PROT_NONE);
        g_window = address;
    }
    for (vm_size_t size = 1024ul << 20; size >= pc_wine_probe_requested_pool_bytes; size -= 16ul << 20) {
        address = kExeWindow + kExeWindowBytes;
        if (vm_allocate(mach_task_self(), &address, size, VM_FLAGS_FIXED) == KERN_SUCCESS) {
            vm_protect(mach_task_self(), address, size, FALSE, VM_PROT_NONE);
            g_placeholder = address;
            g_placeholder_bytes = size;
            return;
        }
    }
    // Launch-time mappings vary; when the run above the window is taken, hold
    // the lowest free run above the FEX floor that is outside the window and
    // the guest band instead.
    vm_address_t cursor = kPoolFloor;
    while (cursor < kGuestBandLow) {
        vm_address_t region = cursor;
        vm_size_t region_size = 0;
        vm_region_basic_info_data_64_t info;
        mach_msg_type_number_t count = VM_REGION_BASIC_INFO_COUNT_64;
        mach_port_t object = MACH_PORT_NULL;
        if (vm_region_64(mach_task_self(), &region, &region_size, VM_REGION_BASIC_INFO_64,
                         (vm_region_info_t)&info, &count, &object) != KERN_SUCCESS) region = kGuestBandLow;
        vm_address_t start = cursor, end = region < kGuestBandLow ? region : kGuestBandLow;
        const vm_address_t window_end = kExeWindow + kExeWindowBytes;
        if (start < window_end && end > kExeWindow) {
            // The window may be free (unreserved); take the part below it if
            // that fits, otherwise the part above it.
            if (start < kExeWindow && kExeWindow - start >= pc_wine_probe_requested_pool_bytes) end = kExeWindow;
            else start = window_end;
        }
        if (end > start && end - start >= pc_wine_probe_requested_pool_bytes) {
            vm_size_t size = end - start;
            if (size > (1024ul << 20)) size = 1024ul << 20;
            address = start;
            if (vm_allocate(mach_task_self(), &address, size, VM_FLAGS_FIXED) == KERN_SUCCESS) {
                vm_protect(mach_task_self(), address, size, FALSE, VM_PROT_NONE);
                g_placeholder = address;
                g_placeholder_bytes = size;
                return;
            }
        }
        if (region >= kGuestBandLow) break;
        cursor = region + region_size;
    }
}

static pthread_mutex_t g_lock = PTHREAD_MUTEX_INITIALIZER;
static NSMutableDictionary *g_report;
static NSMutableArray *g_events;
static NSString *g_run_path, *g_last_path, *g_root;
static atomic_int g_state;
static char g_summary[256] = "NOT STARTED";
static PCWineInvocation g_invocation;
static PCWineInvocation g_server_invocation;
static atomic_int g_wine_done, g_server_done;
static int g_invoke_status, g_server_status, g_server_invoke_status;

static NSString *timestamp(void) {
    static NSISO8601DateFormatter *formatter;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ formatter = [NSISO8601DateFormatter new]; });
    return [formatter stringFromDate:[NSDate date]];
}

static void persist_locked(void) {
    NSData *data = [NSJSONSerialization dataWithJSONObject:g_report
        options:NSJSONWritingPrettyPrinted | NSJSONWritingSortedKeys error:nil];
    [data writeToFile:g_run_path atomically:YES];
    [data writeToFile:g_last_path atomically:YES];
}

// Persists before each potentially fatal step, so a killed process still
// leaves its last attempted stage behind.
static void stage(const char *name, long long value, int error) {
    @autoreleasepool {
        pthread_mutex_lock(&g_lock);
        [g_events addObject:@{@"stage": @(name), @"value": @(value), @"errorNumber": @(error), @"time": timestamp()}];
        persist_locked();
        pthread_mutex_unlock(&g_lock);
    }
}

static void set_field(NSString *key, id value) {
    pthread_mutex_lock(&g_lock);
    g_report[key] = value ?: [NSNull null];
    persist_locked();
    pthread_mutex_unlock(&g_lock);
}

static void set_summary(const char *text) {
    pthread_mutex_lock(&g_lock);
    strlcpy(g_summary, text, sizeof(g_summary));
    pthread_mutex_unlock(&g_lock);
}

const char *pc_wine_probe_summary(void) {
    static char copy[sizeof(g_summary)];
    pthread_mutex_lock(&g_lock);
    memcpy(copy, g_summary, sizeof(copy));
    pthread_mutex_unlock(&g_lock);
    return copy;
}

int pc_wine_probe_state(void) { return atomic_load(&g_state); }

static NSString *hex(uintptr_t value) { return [NSString stringWithFormat:@"0x%lx", (unsigned long)value]; }

static void init_report(void) {
    NSString *runID = [NSUUID UUID].UUIDString;
    g_root = [NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES).firstObject
              stringByAppendingPathComponent:@"wine-probe"];
    [[NSFileManager defaultManager] createDirectoryAtPath:g_root withIntermediateDirectories:YES attributes:nil error:nil];
    NSString *documents = g_root.stringByDeletingLastPathComponent;
    g_run_path = [documents stringByAppendingPathComponent:[NSString stringWithFormat:@"wine-probe-%@.json", runID]];
    g_last_path = [documents stringByAppendingPathComponent:@"last-wine-probe.json"];
    g_events = [NSMutableArray array];
    g_report = [@{
        @"schemaVersion": @1, @"runID": runID,
#if TARGET_OS_SIMULATOR
        @"scope": @"SIMULATOR TEST — not physical iPhone evidence",
#else
        @"scope": @"PHYSICAL IPHONE TEST",
#endif
        @"osVersion": [NSProcessInfo processInfo].operatingSystemVersionString,
        @"hardwareModel": @(pc_probe_hardware()), @"architecture": @(pc_probe_architecture()),
        @"method": @"Debugger allocates the requested RX pool (poolRequestedBytes) after the app shapes its address space, then detaches. "
                   @"The app creates a public RW alias, starts the pinned wineserver as a thread and runs the "
                   @"selected Windows executable through __wine_main with the vendored "
                   @"ARM64EC Windows modules, FEX xtajit64.dll and DXMT. Game mode has no expected-output verdict.",
        @"fixture": @(g_fixture->argument), @"guestPath": @(g_fixture->guestPath),
        @"expectedStdout": g_fixture->expected ? @(g_fixture->expected) : NSNull.null,
        @"expectedStdoutExact": @(g_fixture->exactMatch),
        @"expectedExitCode": g_fixture->expected ? @0 : NSNull.null,
        @"status": @"RUNNING", @"events": g_events,
    } mutableCopy];
    pthread_mutex_lock(&g_lock);
    persist_locked();
    pthread_mutex_unlock(&g_lock);
}

// Free ranges of at least 64 MiB between the app image and the guest band:
// the upper bound on any executable pool the debugger could hand over.
static NSArray *free_range_census(void) {
    NSMutableArray *ranges = [NSMutableArray array];
    vm_address_t cursor = 0x100000000ul;
    while (cursor < kGuestBandLow) {
        vm_address_t address = cursor;
        vm_size_t size = 0;
        vm_region_basic_info_data_64_t info;
        mach_msg_type_number_t count = VM_REGION_BASIC_INFO_COUNT_64;
        mach_port_t object = MACH_PORT_NULL;
        if (vm_region_64(mach_task_self(), &address, &size, VM_REGION_BASIC_INFO_64,
                         (vm_region_info_t)&info, &count, &object) != KERN_SUCCESS) address = kGuestBandLow;
        vm_address_t end = address < kGuestBandLow ? address : kGuestBandLow;
        if (end > cursor && end - cursor >= (64ul << 20))
            [ranges addObject:@{@"base": hex(cursor), @"mebibytes": @((end - cursor) >> 20)}];
        if (address >= kGuestBandLow) break;
        cursor = address + size;
    }
    return ranges;
}

// Query the actual imported folder; Wine errors alone cannot distinguish
// filesystem permissions from Windows handle/security translation errors.
static bool check_game_folder_writes(void) {
    if (g_fixture->resource || !g_game_folder[0]) return true;
    struct stat info = {0};
    int stat_result = stat(g_game_folder, &info);
    int stat_error = stat_result ? errno : 0;
    char temporary[PATH_MAX];
    int length = snprintf(temporary, sizeof(temporary), "%s/.pcg-write-XXXXXX", g_game_folder);
    int fd = length > 0 && (size_t)length < sizeof(temporary) ? mkstemp(temporary) : -1;
    int create_error = fd < 0 ? ((size_t)length >= sizeof(temporary) ? ENAMETOOLONG : errno) : 0;
    bool verified = false;
    int cleanup_error = 0;
    if (fd >= 0) {
        const char payload[] = "PCGameRuntime filesystem check";
        char observed[sizeof(payload)] = {0};
        verified = write(fd, payload, sizeof(payload)) == sizeof(payload) &&
                   pread(fd, observed, sizeof(observed), 0) == sizeof(observed) &&
                   memcmp(payload, observed, sizeof(payload)) == 0;
        close(fd);
        if (unlink(temporary)) cleanup_error = errno;
    }
    set_field(@"gameFolderAccess", @{@"path": @(g_game_folder),
        @"mode": @(info.st_mode & 07777), @"ownerUID": @(info.st_uid),
        @"appUID": @(getuid()), @"statError": @(stat_error),
        @"createError": @(create_error), @"nativeWriteReadVerified": @(verified),
        @"cleanupError": @(cleanup_error)});
    return verified && !cleanup_error;
}

static void finish(NSString *status, const char *summary);

static void install_existing_completed_save(NSString *prefix) {
    // The supplied completed save was previously installed under APPDATA.
    // This installation actually requests D:\SAVE. Preserve existing slots.
    if (!g_game_folder[0] || ![NSFileManager.defaultManager fileExistsAtPath:
        [@(g_game_folder) stringByAppendingPathComponent:@"GTA5.exe"]]) return;
    NSString *profile = @"Goldberg SocialClub Emu Saves/GTA V/0F74F4C4";
    NSString *source = [[prefix stringByAppendingPathComponent:
        @"drive_c/users/mythic/AppData/Roaming"] stringByAppendingPathComponent:profile];
    NSFileManager *files = NSFileManager.defaultManager;
    if (![files fileExistsAtPath:[source stringByAppendingPathComponent:@"SGTA50015"]]) return;
    NSString *destination = [[@(g_game_folder) stringByAppendingPathComponent:@"SAVE"]
        stringByAppendingPathComponent:profile];
    NSError *error = nil;
    if (![files createDirectoryAtPath:destination withIntermediateDirectories:YES
        attributes:@{NSFilePosixPermissions: @0700} error:&error]) {
        set_field(@"completedSaveInstallError", error.localizedDescription); return;
    }
    unsigned installed = 0;
    for (NSString *name in @[@"SGTA50015", @"SGTA50015.bak"]) {
        NSString *from = [source stringByAppendingPathComponent:name];
        NSString *to = [destination stringByAppendingPathComponent:name];
        if (![files fileExistsAtPath:from] || [files fileExistsAtPath:to]) continue;
        if (clonefile(from.fileSystemRepresentation, to.fileSystemRepresentation, CLONE_NOOWNERCOPY | CLONE_NOFOLLOW) ||
            chmod(to.fileSystemRepresentation, 0600)) {
            set_field(@"completedSaveInstallError", @(strerror(errno))); return;
        }
        ++installed;
    }
    set_field(@"completedSave", @{@"source": source, @"destination": destination,
        @"newSlotsInstalled": @(installed), @"loadVerified": @NO, @"freeRoamVerified": @NO});
}

// Release immediately before stopping for the debugger's first-fit allocation.
// Mach calls only: no locks or heap allocation. Older app builds also expose
// this function for the legacy debugger-call preparation method.
__attribute__((used, visibility("default"))) int pc_wine_probe_release_placeholder(void) {
    if (!g_placeholder || g_placeholder_released) return -1;
    // Fill every hole below the placeholder that could host the pool, and a
    // hole touching it (it merges once the placeholder is freed), then free
    // the placeholder so the pool lands exactly there.
    vm_address_t cursor = 0x100000000ul;
    while (cursor < g_placeholder && g_plugs < MaxPlugs) {
        vm_address_t address = cursor;
        vm_size_t size = 0;
        vm_region_basic_info_data_64_t info;
        mach_msg_type_number_t count = VM_REGION_BASIC_INFO_COUNT_64;
        mach_port_t object = MACH_PORT_NULL;
        if (vm_region_64(mach_task_self(), &address, &size, VM_REGION_BASIC_INFO_64,
                         (vm_region_info_t)&info, &count, &object) != KERN_SUCCESS) break;
        bool merges = address >= g_placeholder && cursor < g_placeholder;
        if (address > cursor && (merges || address - cursor >= pc_wine_probe_requested_pool_bytes)) {
            if (merges) address = g_placeholder;
            vm_address_t plug = cursor;
            if (vm_allocate(mach_task_self(), &plug, address - cursor, VM_FLAGS_FIXED) == KERN_SUCCESS) {
                vm_protect(mach_task_self(), plug, address - cursor, FALSE, VM_PROT_NONE);
                g_plug_base[g_plugs] = plug;
                g_plug_bytes[g_plugs++] = address - cursor;
            }
        }
        cursor = address + size;
    }
    kern_return_t released = vm_deallocate(mach_task_self(), g_placeholder, g_placeholder_bytes);
    if (released != KERN_SUCCESS) return -released;
    g_placeholder_released = true;
    return g_plugs;
}

int pc_wine_probe_debugger_release_if_requested(void) {
    return pc_wine_debugger_handoff(&pc_wine_probe_debugger_release_requested,
        &pc_wine_probe_debugger_release_completed, &pc_wine_probe_debugger_release_result,
        pc_wine_probe_release_placeholder);
}

int pc_wine_probe_can_cancel(void) {
    return !g_placeholder_released && !pc_wine_probe_debugger_release_requested &&
        !pc_wine_probe_debugger_release_completed && !pc_probe_debugger_rx_ready &&
        !pc_probe_debugger_rx_address && pc_probe_debugger_attached() == 0 &&
        atomic_load(&g_state) == 0;
}

int pc_wine_probe_cancel_preparation(void) {
    if (!pc_wine_probe_can_cancel()) return 1;
    pc_wine_probe_placement_ready = 0;
    pc_wine_probe_helper_session = 0;
    pc_wine_probe_helper_failed = 0;
    set_summary("LAUNCH CANCELLED");
    if (g_report) stage("launchCancelled", 0, 0);
    return 0;
}

const char *pc_wine_probe_helper_context(void) {
    static char context[2048];
    if (!pc_wine_probe_placement_ready || !pc_wine_probe_can_cancel()) return NULL;
    if (!pc_wine_probe_helper_session) {
        uint64_t nonce;
        arc4random_buf(&nonce, sizeof(nonce));
        pc_wine_probe_helper_session = nonce ? nonce : 1;
    }
    // Hex strings preserve all 64 bits through JavaScript/JSON serialization.
    NSDictionary *value = @{@"pid": @(getpid()),
        @"nonce": hex(pc_wine_probe_helper_session),
        @"failed": hex((uintptr_t)&pc_wine_probe_helper_failed),
        @"session": hex((uintptr_t)&pc_wine_probe_helper_session),
        @"placement": hex((uintptr_t)&pc_wine_probe_placement_ready),
        @"requested": hex((uintptr_t)&pc_wine_probe_requested_pool_bytes),
        @"releaseRequest": hex((uintptr_t)&pc_wine_probe_debugger_release_requested),
        @"releaseCompleted": hex((uintptr_t)&pc_wine_probe_debugger_release_completed),
        @"releaseResult": hex((uintptr_t)&pc_wine_probe_debugger_release_result),
        @"address": hex((uintptr_t)&pc_probe_debugger_rx_address),
        @"bytes": hex((uintptr_t)&pc_probe_debugger_rx_bytes),
        @"ready": hex((uintptr_t)&pc_probe_debugger_rx_ready),
        @"pool": hex(pc_wine_probe_requested_pool_bytes),
        @"expectedBase": hex(g_placeholder)};
    NSData *data = [NSJSONSerialization dataWithJSONObject:value options:NSJSONWritingSortedKeys error:nil];
    if (!data || data.length >= sizeof(context)) return NULL;
    memcpy(context, data.bytes, data.length);
    context[data.length] = 0;
    return context;
}

int pc_wine_probe_prepare_placement(void) {
    if (!g_report) init_report();
    if (!check_game_folder_writes()) {
        NSDictionary *cloneReport = nil;
        NSError *error = nil;
        set_field(@"sourceGameFolderAccess", g_report[@"gameFolderAccess"]);
        NSString *writable = pc_writable_game(@(g_game_folder),
            [g_root stringByAppendingPathComponent:@"writable-game"], &cloneReport, &error);
        if (!writable || strlen(writable.fileSystemRepresentation) >= sizeof(g_game_folder)) {
            set_field(@"writableGameError", error.localizedDescription ?: @"Writable game path unavailable");
            finish(@"FAILED — writable game folder", "FAILED — game filesystem access");
            return 1;
        }
        strlcpy(g_game_folder, writable.fileSystemRepresentation, sizeof(g_game_folder));
        set_field(@"writableGame", cloneReport);
        if (!check_game_folder_writes()) {
            finish(@"FAILED — writable game folder verification", "FAILED — game filesystem access");
            return 1;
        }
    }
    set_field(@"availableMemoryBytesAtLaunch", @(os_proc_available_memory()));
    set_field(@"poolRequestedBytes", @((unsigned long long)pc_wine_probe_requested_pool_bytes));
    set_field(@"executableWindow", g_window ? hex(g_window) : nil);
    set_field(@"freeRangesBeforePlacement", free_range_census());
    if (g_placeholder)
        set_field(@"poolPlaceholder", @{@"base": hex(g_placeholder), @"bytes": @(g_placeholder_bytes)});
    stage("placementPrepared", g_placeholder ? 1 : 0, 0);
    pc_wine_probe_placement_ready = 1;
    char waiting[64];
    snprintf(waiting, sizeof(waiting), "WAITING FOR DEBUGGER POOL (%llu MiB)",
             (unsigned long long)(pc_wine_probe_requested_pool_bytes >> 20));
    set_summary(waiting);
    return g_placeholder ? 0 : 1;
}

@interface PCGWineMetalView : UIView
@end
@implementation PCGWineMetalView
+ (Class)layerClass { return CAMetalLayer.class; }
- (void)pressGuestKey:(UIButton *)sender {
    int key = (int)sender.tag;
    winios_post_key(key, 1);
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 60 * NSEC_PER_MSEC), dispatch_get_main_queue(), ^{
        winios_post_key(key, 0);
    });
}
@end

// Fills the window and keeps the 1280x720 game area aspect-fit inside it, so
// rotating to landscape re-places both the Metal layer and Wine's compositor.
@interface PCGWineContainerView : UIView
@property (nonatomic, weak) UIView *gameView;
@property (nonatomic, weak) UIView *keysView;
@property (nonatomic) BOOL drivesCompositor;
@end
@implementation PCGWineContainerView
- (UIView *)hitTest:(CGPoint)point withEvent:(UIEvent *)event {
    // Only the key buttons take touches; everything else falls through.
    UIView *hit = [super hitTest:point withEvent:event];
    return hit == self ? nil : hit;
}
- (void)layoutSubviews {
    [super layoutSubviews];
    CGRect bounds = self.bounds;
    CGFloat scale = MIN(bounds.size.width / 1280.0, bounds.size.height / 720.0);
    CGSize fit = CGSizeMake(1280.0 * scale, 720.0 * scale);
    CGRect frame = CGRectMake((bounds.size.width - fit.width) / 2, (bounds.size.height - fit.height) / 2,
                              fit.width, fit.height);
    self.gameView.frame = frame;
    UIEdgeInsets safe = self.safeAreaInsets;
    CGFloat keysWidth = MIN(bounds.size.width - safe.left - safe.right - 40, 400);
    self.keysView.frame = CGRectMake((bounds.size.width - keysWidth) / 2, safe.top + 8, keysWidth, 40);
    if (self.drivesCompositor) {
        CGRect inHost = [self convertRect:bounds toView:self.superview];
        winios_set_compositor_frame(inHost.origin.x, inHost.origin.y, inHost.size.width, inHost.size.height);
    }
}
@end

// DXMT's swapchain presents into the one layer registered with the display
// shim, so it lives for the whole process and sits directly on the window
// (outside SwiftUI layout).
static PCGWineMetalView *g_display_view;
static PCGWineContainerView *g_display_container;
static bool g_display_visible;
extern uint64_t madeira_get_present_count(void);

int pc_wine_probe_has_presented(void) { return madeira_get_present_count() != 0; }

void pc_wine_probe_set_display_visible(int visible) {
    void (^update)(void) = ^{
        g_display_visible = visible != 0;
        // Close submissions before hiding a live borrowed layer. Keep the
        // layer and compositor alive for Wine's outstanding references.
        if (!g_display_visible) pc_wine_render_set_active(0);
        g_display_container.hidden = !g_display_visible;
        winios_set_compositor_visible(g_display_visible);
        if (g_display_visible) {
            [g_display_container setNeedsLayout];
            [g_display_container layoutIfNeeded];
            winios_refresh_compositor();
            pc_wine_render_set_active(UIApplication.sharedApplication.applicationState == UIApplicationStateActive);
        }
        UIApplication.sharedApplication.idleTimerDisabled = g_display_visible;
    };
    if (NSThread.isMainThread) update();
    else dispatch_sync(dispatch_get_main_queue(), update);
}

void pc_wine_probe_hide_startup_keys(void) {
    if (NSThread.isMainThread) g_display_container.keysView.hidden = YES;
    else dispatch_async(dispatch_get_main_queue(), ^{ g_display_container.keysView.hidden = YES; });
}

void pc_wine_probe_attach_display(void) {
    void (^attach)(void) = ^{
        if (g_display_view) { pc_wine_probe_set_display_visible(1); return; }
        if (!g_report) init_report();
        UIWindow *window = nil;
        for (UIScene *scene in UIApplication.sharedApplication.connectedScenes) {
            if (![scene isKindOfClass:UIWindowScene.class]) continue;
            for (UIWindow *candidate in ((UIWindowScene *)scene).windows)
                if (candidate.isKeyWindow || !window) window = candidate;
        }
        if (!window) {
            stage("displayWindowMissing", 0, 0);
            return;
        }
        bool game = !g_fixture->resource;
        if (game) {
            // Windows startup dialogs use GDI before a D3D swapchain exists;
            // the compositor hosts both GDI and per-window DXMT layers. Wine
            // reads the desktop size when the compositor lays out.
            setenv("MADEIRA_DESKTOP", "1", 1);
            setenv("MADEIRA_SCREEN_W", "1280", 1);
            setenv("MADEIRA_SCREEN_H", "720", 1);
            winios_set_game_fullscreen(1);
        }
        // UIKit rotates the root controller's view. Direct UIWindow subviews
        // don't follow that transform and can leave the game sideways/clipped.
        UIView *host = window.rootViewController.view ?: window;
        g_display_container = [[PCGWineContainerView alloc] initWithFrame:host.bounds];
        g_display_container.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
        g_display_container.backgroundColor = game ? UIColor.blackColor : UIColor.clearColor;
        g_display_container.drivesCompositor = game;
        g_display_view = [[PCGWineMetalView alloc] initWithFrame:CGRectZero];
        g_display_view.userInteractionEnabled = NO;
        g_display_view.backgroundColor = UIColor.blackColor;
        g_display_view.contentScaleFactor = window.screen.scale;
        CAMetalLayer *layer = (CAMetalLayer *)g_display_view.layer;
        layer.device = MTLCreateSystemDefaultDevice();
        layer.pixelFormat = MTLPixelFormatBGRA8Unorm;
        layer.framebufferOnly = YES;
        layer.drawableSize = CGSizeMake(1280, 720);
        [g_display_container addSubview:g_display_view];
        g_display_container.gameView = g_display_view;
        if (game) {
            UIStackView *keys = [[UIStackView alloc] init];
            keys.axis = UILayoutConstraintAxisHorizontal;
            keys.distribution = UIStackViewDistributionFillEqually;
            keys.spacing = 8;
            NSArray<NSString *> *titles = @[@"Enter", @"Escape", @"Tab", @"Space"];
            const int codes[] = {0x0d, 0x1b, 0x09, 0x20};
            for (NSUInteger i = 0; i < titles.count; i++) {
                UIButton *button = [UIButton buttonWithType:UIButtonTypeSystem];
                button.configuration = UIButtonConfiguration.tintedButtonConfiguration;
                [button setTitle:titles[i] forState:UIControlStateNormal];
                button.accessibilityLabel = [@"Windows " stringByAppendingString:titles[i]];
                button.tag = codes[i];
                [button addTarget:g_display_view action:@selector(pressGuestKey:) forControlEvents:UIControlEventTouchUpInside];
                [keys addArrangedSubview:button];
            }
            [g_display_container addSubview:keys];
            g_display_container.keysView = keys;
        }
        [host addSubview:g_display_container];
        g_display_visible = true;
        winios_set_compositor_visible(1);
        [g_display_container layoutIfNeeded];
        if (game) {
            // Games run in landscape; the container re-fits after rotation.
            UIWindowSceneGeometryPreferencesIOS *landscape =
                [[UIWindowSceneGeometryPreferencesIOS alloc] initWithInterfaceOrientations:UIInterfaceOrientationMaskLandscape];
            [window.windowScene requestGeometryUpdateWithPreferences:landscape errorHandler:^(NSError *error) {
                stage("landscapeRequestFailed", error.code, 0);
            }];
        }
        UIApplication.sharedApplication.idleTimerDisabled = YES;
        madeira_display_set_layer(layer);
        pc_wine_render_enable(UIApplication.sharedApplication.applicationState == UIApplicationStateActive);
        NSNotificationCenter *center = NSNotificationCenter.defaultCenter;
        for (NSNotificationName name in @[UIApplicationWillResignActiveNotification,
                                           UIApplicationDidEnterBackgroundNotification]) {
            [center addObserverForName:name object:nil queue:NSOperationQueue.mainQueue usingBlock:^(NSNotification *note) {
                pc_wine_render_set_active(0);
                stage("renderPaused", 0, 0);
            }];
        }
        [center addObserverForName:UIApplicationDidBecomeActiveNotification object:nil
                            queue:NSOperationQueue.mainQueue usingBlock:^(NSNotification *note) {
            [g_display_container setNeedsLayout];
            [g_display_container layoutIfNeeded];
            winios_refresh_compositor();
            pc_wine_render_set_active(g_display_visible);
            stage("renderResumed", g_display_visible, 0);
        }];
        CGRect frame = g_display_view.frame;
        set_field(@"displayLayer", @{@"x": @(frame.origin.x), @"y": @(frame.origin.y),
                                     @"width": @(frame.size.width), @"height": @(frame.size.height),
                                     @"landscapeRequested": @(game),
                                     @"device": layer.device.name ?: @"none"});
        stage("displayLayerRegistered", 1, 0);
    };
    if (NSThread.isMainThread) attach();
    else dispatch_sync(dispatch_get_main_queue(), attach);
}

// A game's Wine log grows too large to copy off the phone while it runs, so
// each session tick publishes its size, its last 128 KiB, and the milestone
// lines (process starts, loaded modules, errors) seen since the last tick.
static off_t g_digest_offset;
static off_t g_digest_key_bytes;

static bool digest_line_matches(const char *line, size_t length) {
    static const char *const keep[] = {
        "[Wine child]", "[x64-child]", "Loaded L\"", "err:", "Unhandled", "xception", "ERR_", "wine: ",
        "[winios", "[win-pos]", "[mach_exc]", "[fault_rip]", "[av-detail]", "dxmt", "DXMT",
        "[gta-nullwrite-experiment]",
        "[nsi-ios]", "[crypt32-ios]", "warn:",
    };
    static const char *const drop[] = {
        "err:seh:init_syscall_frame", "err:seh:ios_setup_mach_exception_handler", "pProcessEvents called",
        "[map-notify]", "[exec-req]", "mixed-arch fallback", "[cs-life]", "[read-src]",
    };
    char buffer[512];
    size_t n = length < sizeof(buffer) - 1 ? length : sizeof(buffer) - 1;
    memcpy(buffer, line, n);
    buffer[n] = 0;
    for (size_t i = 0; i < sizeof(drop) / sizeof(*drop); i++)
        if (strstr(buffer, drop[i])) return false;
    for (size_t i = 0; i < sizeof(keep) / sizeof(*keep); i++)
        if (strstr(buffer, keep[i])) return true;
    return false;
}

static void publish_stderr_digest(NSString *stderrPath) {
    int fd = open(stderrPath.fileSystemRepresentation, O_RDONLY);
    if (fd < 0) return;
    struct stat info;
    if (fstat(fd, &info) != 0) {
        close(fd);
        return;
    }
    set_field(@"stderrBytes", @(info.st_size));
    const off_t tail_bytes = 128 * 1024;
    off_t tail_start = info.st_size > tail_bytes ? info.st_size - tail_bytes : 0;
    NSMutableData *tail = [NSMutableData dataWithLength:(NSUInteger)(info.st_size - tail_start)];
    ssize_t got = pread(fd, tail.mutableBytes, tail.length, tail_start);
    if (got >= 0) {
        tail.length = (NSUInteger)got;
        [tail writeToFile:[g_root stringByAppendingPathComponent:@"wine-stderr-tail.log"] atomically:YES];
    }
    const size_t chunk_limit = 8u << 20;
    const off_t key_limit = 16 * 1024 * 1024;
    if (info.st_size > g_digest_offset && g_digest_key_bytes < key_limit) {
        size_t want = (size_t)MIN((off_t)chunk_limit, info.st_size - g_digest_offset);
        char *chunk = malloc(want);
        ssize_t read_bytes = chunk ? pread(fd, chunk, want, g_digest_offset) : -1;
        if (read_bytes > 0) {
            // Only consume whole lines; a partial last line waits for the next tick
            // unless the chunk is full and has no newline at all.
            size_t end = (size_t)read_bytes;
            while (end > 0 && chunk[end - 1] != '\n') end--;
            if (end == 0) end = (size_t)read_bytes;
            NSString *keyPath = [g_root stringByAppendingPathComponent:@"wine-stderr-key.log"];
            int key = open(keyPath.fileSystemRepresentation, O_WRONLY | O_CREAT | O_APPEND, 0644);
            for (size_t start = 0; key >= 0 && start < end;) {
                char *newline = memchr(chunk + start, '\n', end - start);
                size_t stop = newline ? (size_t)(newline - chunk) + 1 : end;
                if (digest_line_matches(chunk + start, stop - start)) {
                    if (write(key, chunk + start, stop - start) > 0) g_digest_key_bytes += (off_t)(stop - start);
                }
                start = stop;
            }
            if (key >= 0) close(key);
            g_digest_offset += (off_t)end;
        }
        free(chunk);
    }
    set_field(@"stderrDigestOffset", @(g_digest_offset));
    close(fd);
}

static void release_plugs(void) {
    for (int i = 0; i < g_plugs; i++) vm_deallocate(mach_task_self(), g_plug_base[i], g_plug_bytes[i]);
    g_plugs = 0;
}

static void server_entry(int argc, char **argv) {
    g_server_status = wineserver_main(argc, argv);
}

static void *server_thread(void *unused) {
    (void)unused;
    @autoreleasepool {
        NSString *nls = [NSBundle.mainBundle.bundlePath stringByAppendingPathComponent:@"nls"];
        wineserver_log_set_file([g_root stringByAppendingPathComponent:@"wineserver.log"].fileSystemRepresentation);
        wineserver_set_nls_dir(nls.fileSystemRepresentation);
        foreground = 1;
        static char arg0[] = "wineserver", arg1[] = "--foreground";
        char *argv[] = {arg0, arg1, NULL};
        g_server_invoke_status = pc_wine_invoke(server_entry, 2, argv, &g_server_invocation);
        if (g_server_invoke_status)
            g_server_status = g_server_invoke_status;
        else if (!g_server_invocation.returnedNormally)
            g_server_status = g_server_invocation.exitCode;
        stage("wineserverReturned", g_server_status, g_server_invoke_status);
    }
    atomic_store(&g_server_done, 1);
    return NULL;
}

static void *wine_thread(void *unused) {
    (void)unused;
    static char arg0[] = "wine", arg1[512], bootstrap[] = "C:\\pcg\\runtime-bootstrap.exe",
                explorer[] = "C:\\windows\\system32\\explorer.exe",
                desktop[] = "/desktop=shell,1280x720";
    strlcpy(arg1, g_fixture->guestPath, sizeof(arg1));
    char *argv[] = {arg0, arg1, NULL, NULL, NULL};
    int argc = 2;
    if (g_game_explorer_session) {
        // Keep the ARM64 desktop root; services and x64 children get their
        // normal startup paths before launching the game.
        bool direct = [NSProcessInfo.processInfo.arguments containsObject:@"--wine-direct-launch"];
        argv[1] = explorer; argv[2] = desktop; argv[3] = direct ? arg1 : bootstrap; argc = 4;
    }
    g_invoke_status = pc_wine_invoke(__wine_main, argc, argv, &g_invocation);
    atomic_store(&g_wine_done, 1);
    // Park instead of returning: Wine has attached per-thread state to this
    // pthread and its key destructors are not ours to run.
    for (;;) pause();
}

static int start_thread(pthread_t *thread, void *(*body)(void *), size_t stack_bytes) {
    pthread_attr_t attributes;
    int status = pthread_attr_init(&attributes);
    if (status) return status;
    status = pthread_attr_set_qos_class_np(&attributes, QOS_CLASS_USER_INTERACTIVE, 0);
    if (!status && stack_bytes) status = pthread_attr_setstacksize(&attributes, stack_bytes);
    if (!status) status = pthread_create(thread, &attributes, body, NULL);
    pthread_attr_destroy(&attributes);
    return status;
}

static NSString *tail_of(NSString *path, NSUInteger bytes) {
    NSData *data = [NSData dataWithContentsOfFile:path];
    if (!data) return nil;
    if (data.length > bytes) data = [data subdataWithRange:NSMakeRange(data.length - bytes, bytes)];
    return [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding]
        ?: [[NSString alloc] initWithData:data encoding:NSISOLatin1StringEncoding];
}

static void finish(NSString *status, const char *summary) {
    set_field(@"status", status);
    set_summary(summary);
    atomic_store(&g_state, 2);
}

// With keep_existing, names already resolvable in destination win (the
// session architecture's modules); stale links from an old install are replaced.
static int link_folder_mode(NSString *source, NSString *destination, bool keep_existing) {
    NSFileManager *files = [NSFileManager defaultManager];
    [files createDirectoryAtPath:destination withIntermediateDirectories:YES attributes:nil error:nil];
    int linked = 0;
    for (NSString *name in [files contentsOfDirectoryAtPath:source error:nil]) {
        NSString *target = [destination stringByAppendingPathComponent:name];
        if (keep_existing && [files fileExistsAtPath:target]) continue;
        [files removeItemAtPath:target error:nil];
        if ([files createSymbolicLinkAtPath:target withDestinationPath:[source stringByAppendingPathComponent:name] error:nil])
            linked++;
    }
    return linked;
}

static int link_folder(NSString *source, NSString *destination) {
    return link_folder_mode(source, destination, false);
}

static NSString *experiment_game_digest(NSString *path) {
    int fd = open(path.fileSystemRepresentation, O_RDONLY);
    if (fd < 0) return nil;
    CC_SHA256_CTX sha; CC_SHA256_Init(&sha);
    unsigned char buffer[65536], digest[CC_SHA256_DIGEST_LENGTH];
    ssize_t count;
    while ((count = read(fd, buffer, sizeof(buffer))) > 0) CC_SHA256_Update(&sha, buffer, (CC_LONG)count);
    close(fd);
    if (count < 0) return nil;
    CC_SHA256_Final(digest, &sha);
    NSMutableString *value = [NSMutableString stringWithCapacity:64];
    for (size_t i = 0; i < sizeof(digest); ++i) [value appendFormat:@"%02x", digest[i]];
    return value;
}

static void *run_thread(void *unused) {
    (void)unused;
    @autoreleasepool {
        mach_port_t task = mach_task_self();
        uintptr_t rx = pc_probe_debugger_rx_address;
        size_t bytes = pc_probe_debugger_rx_bytes;
        bool overlaps_window = g_window && rx < g_window + kExeWindowBytes && rx + bytes > g_window;
        bool in_guest_band = rx < kGuestBandHigh && rx + bytes > kGuestBandLow;
        set_field(@"pool", @{@"rx": hex(rx), @"bytes": @(bytes)});
        NSMutableArray *plugs = [NSMutableArray array];
        for (int i = 0; i < g_plugs; i++) [plugs addObject:@{@"base": hex(g_plug_base[i]), @"bytes": @(g_plug_bytes[i])}];
        set_field(@"holesPluggedForPool", plugs);
        set_field(@"placeholderReleasedByDebugger", @(g_placeholder_released));
        release_plugs();
        if (!pc_probe_debugger_rx_ready || bytes != pc_wine_probe_requested_pool_bytes || rx % kPageBytes ||
            rx < kPoolFloor || overlaps_window || in_guest_band) {
            stage("poolPlacementRejected", (long long)rx, 0);
            finish(@"STOPPED — debugger pool missing, wrong size or misplaced", "STOPPED — pool placement rejected");
            return NULL;
        }
        pc_probe_debugger_rx_ready = 0;
        bool attached_diagnostic = [NSProcessInfo.processInfo.arguments containsObject:@"--wine-diagnose-exit"];
        set_field(@"debuggerAttachedAtWineStart", @(pc_probe_debugger_attached()));
        set_field(@"diagnosticAttachedRun", @(attached_diagnostic));
        if (attached_diagnostic)
            set_field(@"method", @"Diagnostic run with LLDB attached to capture native termination. This run cannot establish debugger-free launch or playable GTA.");
        if (pc_probe_debugger_attached() != 0 && !attached_diagnostic) {
            stage("debuggerStillAttached", pc_probe_debugger_attached(), 0);
            finish(@"STOPPED — debugger must detach before Wine starts", "STOPPED — debugger still attached");
            return NULL;
        }

        vm_address_t rw = 0;
        vm_prot_t current = 0, maximum = 0;
        kern_return_t kr = vm_remap(task, &rw, bytes, 0, VM_FLAGS_ANYWHERE, task, rx, FALSE,
                                    &current, &maximum, VM_INHERIT_NONE);
        if (kr == KERN_SUCCESS) kr = vm_protect(task, rw, bytes, FALSE, VM_PROT_READ | VM_PROT_WRITE);
        if (kr != KERN_SUCCESS) {
            stage("poolAliasFailed", 0, kr);
            finish(@"FAILED — RW alias of the pool", "FAILED — RW alias");
            return NULL;
        }
        volatile uint64_t *probe_rw = (volatile uint64_t *)(rw + bytes - 8);
        *probe_rw = 0x5043475752554e45ull;
        bool coherent = *(volatile uint64_t *)(rx + bytes - 8) == 0x5043475752554e45ull;
        *probe_rw = 0;
        set_field(@"poolAlias", @{@"rw": hex(rw), @"coherent": @(coherent)});
        if (!coherent) {
            stage("poolAliasIncoherent", 0, 0);
            finish(@"FAILED — RW alias does not share the RX pages", "FAILED — alias incoherent");
            return NULL;
        }

        char value[64];
        snprintf(value, sizeof(value), "%lx", (unsigned long)rx);  setenv("WINE_IOS_JIT_RX", value, 1);
        snprintf(value, sizeof(value), "%lx", (unsigned long)rw);  setenv("WINE_IOS_JIT_RW", value, 1);
        snprintf(value, sizeof(value), "%lx", (unsigned long)bytes); setenv("WINE_IOS_JIT_SIZE", value, 1);

        NSFileManager *files = [NSFileManager defaultManager];
        NSString *bundle = NSBundle.mainBundle.bundlePath;
        NSString *prefix = [g_root stringByAppendingPathComponent:@"prefix"];
        bool experiment = [NSProcessInfo.processInfo.arguments containsObject:@"--wine-gta-nullwrite-experiment"];
        if (experiment) {
            NSString *digest = !g_fixture->resource ? experiment_game_digest(
                [@(g_game_folder) stringByAppendingPathComponent:@"GTA5.exe"]) : nil;
            bool accepted = [digest isEqual:@PC_GTA_EXPERIMENT_SHA256];
            set_field(@"gtaNullWriteExperiment", @{@"requested": @YES, @"enabled": @(accepted),
                @"gameSHA256": digest ?: @"unreadable", @"maximumSuppressions": @1,
                @"guestRVA": @"0x12e3ef8", @"gameplayVerified": @NO});
            if (!accepted) {
                finish(@"STOPPED — experimental bypass requires the exact inspected GTA5.exe", "STOPPED — game hash mismatch");
                return NULL;
            }
            pc_gta_nullwrite_experiment_enabled = 1;
        }
        stage("prefixPending", 0, 0);
        if (![files fileExistsAtPath:[prefix stringByAppendingPathComponent:@".update-timestamp"]]) {
            NSString *archive = [NSBundle.mainBundle pathForResource:@"prefix-template" ofType:@"tar.gz"];
            int rc = archive ? madeira_extract_prefix_tgz(archive.fileSystemRepresentation, prefix.fileSystemRepresentation) : -1;
            if (rc != 0) {
                stage("prefixExtractionFailed", rc, errno);
                finish(@"FAILED — prefix template extraction", "FAILED — prefix");
                return NULL;
            }
        }
        NSString *dosdevices = [prefix stringByAppendingPathComponent:@"dosdevices"];
        [files createDirectoryAtPath:dosdevices withIntermediateDirectories:YES attributes:nil error:nil];
        NSString *drive = [dosdevices stringByAppendingPathComponent:@"c:"];
        [files removeItemAtPath:drive error:nil];
        [files createSymbolicLinkAtPath:drive withDestinationPath:@"../drive_c" error:nil];
        NSString *modules = [bundle stringByAppendingPathComponent:@"arm64ec-windows"];
        NSString *native = [bundle stringByAppendingPathComponent:@"aarch64-windows"];
        NSString *system32 = [prefix stringByAppendingPathComponent:@"drive_c/windows/system32"];
        int linked;
        if (!g_fixture->resource && [files fileExistsAtPath:[native stringByAppendingPathComponent:@"explorer.exe"]]) {
            // Game mode runs an ARM64 explorer session, as Madeira does for
            // launcher titles: every x64 program is then a cross-arch child
            // with its own ntdll image instead of sharing the session's.
            g_game_explorer_session = true;
            linked = link_folder(native, system32);
            linked += link_folder_mode(modules, system32, true);
            link_folder(modules, [prefix stringByAppendingPathComponent:@"drive_c/windows/sysx64"]);
            link_folder(native, [prefix stringByAppendingPathComponent:@"drive_c/windows/sysaa64"]);
            set_field(@"sessionArchitecture", @"aarch64 explorer");
        } else {
            linked = link_folder(modules, system32);
            link_folder(modules, [prefix stringByAppendingPathComponent:@"drive_c/windows/sysx64"]);
        }
        if (g_game_explorer_session) {
            NSString *guestDir = [prefix stringByAppendingPathComponent:@"drive_c/pcg"];
            [files createDirectoryAtPath:guestDir withIntermediateDirectories:YES attributes:nil error:nil];
            for (NSString *name in @[@"runtime-bootstrap", @"services-wmi"]) {
                NSString *source = [NSBundle.mainBundle pathForResource:name ofType:@"exe"];
                NSString *destination = [guestDir stringByAppendingPathComponent:[name stringByAppendingPathExtension:@"exe"]];
                [files removeItemAtPath:destination error:nil];
                if (!source || ![files copyItemAtPath:source toPath:destination error:nil]) {
                    finish(@"FAILED — session bootstrap missing", "FAILED — bootstrap"); return NULL;
                }
            }
            // Wine's resource-registration helper loads atl100 dynamically;
            // it is absent from wbemprox's static PE import table.
            for (NSString *name in @[@"wbemprox", @"atl100"]) {
                NSString *module = [NSBundle.mainBundle pathForResource:name ofType:@"dll"];
                for (NSString *directory in @[system32, [prefix stringByAppendingPathComponent:@"drive_c/windows/sysx64"]]) {
                    NSString *destination = [directory stringByAppendingPathComponent:[name stringByAppendingPathExtension:@"dll"]];
                    [files removeItemAtPath:destination error:nil];
                    if (!module || ![files createSymbolicLinkAtPath:destination withDestinationPath:module error:nil]) {
                        finish(@"FAILED — WMI module missing", "FAILED — WMI"); return NULL;
                    }
                }
            }
            bool servicesOnly = [NSProcessInfo.processInfo.arguments containsObject:@"--wine-services-only"];
            NSString *target = servicesOnly ? @"--probe-only" : @(g_fixture->guestPath);
            if (![target writeToFile:[guestDir stringByAppendingPathComponent:@"launch-target.txt"] atomically:YES
                           encoding:NSUTF8StringEncoding error:nil]) {
                finish(@"FAILED — session target", "FAILED — target"); return NULL;
            }
            for (NSString *name in @[@"runtime-bootstrap.jsonl", @"services-wmi.jsonl"]) {
                [files removeItemAtPath:[guestDir stringByAppendingPathComponent:name] error:nil];
                // A normal game run does not produce the optional WMI log.
                // Remove its old published snapshot as well as the guest file.
                [files removeItemAtPath:[g_root stringByAppendingPathComponent:name] error:nil];
            }
            set_field(@"servicesDiagnosticOnly", @(servicesOnly));
            set_field(@"sessionBootstrap", servicesOnly
                ? @"ARM64 services readiness, then x64 SCM/RpcSs/WMI diagnostic"
                : @"ARM64 services readiness, then game");
        }
        NSString *fontDirectory = [prefix stringByAppendingPathComponent:@"drive_c/windows/Fonts"];
        [files createDirectoryAtPath:fontDirectory withIntermediateDirectories:YES attributes:nil error:nil];
        for (NSString *fontName in @[@"tahoma", @"tahomabd", @"marlett"]) {
            NSString *font = [NSBundle.mainBundle pathForResource:fontName ofType:@"ttf"];
            NSString *destination = [fontDirectory stringByAppendingPathComponent:[fontName stringByAppendingPathExtension:@"ttf"]];
            // Refresh our bundle link after app replacement; preserve user fonts.
            NSDictionary *attributes = [files attributesOfItemAtPath:destination error:nil];
            if ([attributes[NSFileType] isEqual:NSFileTypeSymbolicLink]) [files removeItemAtPath:destination error:nil];
            if (![files fileExistsAtPath:destination] && (!font || ![files createSymbolicLinkAtPath:destination withDestinationPath:font error:nil])) {
                stage("fontInstallFailed", 0, errno);
                finish(@"FAILED — Windows UI font installation", "FAILED — fonts");
                return NULL;
            }
        }
        if (g_fixture->resource) {
            NSString *guestDir = [prefix stringByAppendingPathComponent:@"drive_c/pcg"];
            NSString *guest = [guestDir stringByAppendingPathComponent:@(g_fixture->guestName)];
            [files createDirectoryAtPath:guestDir withIntermediateDirectories:YES attributes:nil error:nil];
            [files removeItemAtPath:guest error:nil];
            NSString *fixture = [NSBundle.mainBundle pathForResource:@(g_fixture->resource) ofType:@"exe"];
            if (!fixture || ![files copyItemAtPath:fixture toPath:guest error:nil]) {
                stage("fixtureCopyFailed", 0, errno);
                finish(@"FAILED — fixture copy", "FAILED — fixture copy");
                return NULL;
            }
        } else {
            install_existing_completed_save(prefix);
            NSString *gameDrive = [dosdevices stringByAppendingPathComponent:@"d:"];
            [files removeItemAtPath:gameDrive error:nil];
            if (![files createSymbolicLinkAtPath:gameDrive withDestinationPath:@(g_game_folder) error:nil] ||
                chdir(g_game_folder) != 0) {
                stage("gameDriveFailed", 0, errno);
                finish(@"FAILED — the game folder could not be mapped as drive D:", "FAILED — game folder");
                return NULL;
            }
            set_field(@"gameFolderMapped", @"D:");
        }
        stage("prefixReady", linked, 0);

        setenv("WINEPREFIX", prefix.fileSystemRepresentation, 1);
        setenv("WINELOADERNOEXEC", "1", 1);
        setenv("WINEDLLPATH", bundle.fileSystemRepresentation, 1);
        // UIKit/GameController publishes through our host-aware Wine XInput
        // modules. A Windows DLL beside a game cannot read that native slot.
        // Use Wine's supported load-order setting for just these transports.
        const char *priorOverrides = getenv("WINEDLLOVERRIDES");
        NSString *inputOverrides = priorOverrides && *priorOverrides
            ? [NSString stringWithFormat:@"%s;xinput1_3,xinput1_4=b", priorOverrides]
            : @"xinput1_3,xinput1_4=b";
        setenv("WINEDLLOVERRIDES", inputOverrides.UTF8String, 1);
        set_field(@"controllerTransport", @{@"xinput1_3": @"builtin", @"xinput1_4": @"builtin",
                   @"source": @"UIKit/GameController shared native slot"});
        // The iOS crypto backend cannot enumerate the system root store.
        // Supply its existing Mozilla CA resource; keep certificate checks on.
        NSString *caBundle = [NSBundle.mainBundle pathForResource:@"cacert" ofType:@"pem"];
        NSNumber *caBytes = caBundle ? [files attributesOfItemAtPath:caBundle error:nil][NSFileSize] : nil;
        if (!caBundle || !caBytes.unsignedLongLongValue) {
            stage("tlsTrustBundleMissing", 0, ENOENT);
            finish(@"FAILED — TLS trust bundle missing", "FAILED — TLS trust bundle missing");
            return NULL;
        }
        setenv("MADEIRA_CA_BUNDLE", caBundle.fileSystemRepresentation, 1);
        set_field(@"tlsTrustBundle", @{@"resource": @"cacert.pem", @"bytes": caBytes});
        bool startupDiagnostics = [NSProcessInfo.processInfo.arguments containsObject:@"--wine-startup-diagnostics"];
        bool serviceTrace = [NSProcessInfo.processInfo.arguments containsObject:@"--wine-services-only"];
        bool networkTrace = [NSProcessInfo.processInfo.arguments containsObject:@"--wine-network-diagnostics"];
        bool game = !g_fixture->resource;
        bool cooperativeContext = game || [NSProcessInfo.processInfo.arguments containsObject:@"--wine-cooperative-context"];
        // Preserve the recipe that reached Story Mode on this phone even
        // when launched from its Home Screen without injected Mac variables.
        if (game) {
            setenv("MADEIRA_CTX_FRAME", "1", 1);
            if (!getenv("FEX_MAXINST")) setenv("FEX_MAXINST", "64", 1);
        }
        bool singleInstructionContext = cooperativeContext &&
            [NSProcessInfo.processInfo.arguments containsObject:@"--wine-context-single-instruction"];
        if (cooperativeContext) {
            setenv("PC_WINE_COOPERATIVE_CONTEXT", "1", 1);
            // Conditional internal back edges in multiblock code can skip
            // FEX's existing doorbell check. Keep each guest block separate
            // for this explicit suspension experiment.
            setenv("FEX_MULTIBLOCK", "0", 1);
            // Diagnostic comparison only: force existing FEX block boundaries
            // between guest instructions so tight loops cannot skip the check.
            if (singleInstructionContext) setenv("FEX_MAXINST", "1", 1);
        }
        else unsetenv("PC_WINE_COOPERATIVE_CONTEXT");
        if (networkTrace) setenv("PC_WINE_NETWORK_DIAGNOSTICS", "1", 1);
        else unsetenv("PC_WINE_NETWORK_DIAGNOSTICS");
        // Sampling suspends guest threads and changes their startup timing.
        // Keep it explicit, including on Debug builds used for JIT preparation.
        if (startupDiagnostics) unsetenv("MADEIRA_QUIET");
        else setenv("MADEIRA_QUIET", "1", 1);
        setenv("WINEDEBUG", serviceTrace ? "err+all,err-virtual,+rpc,+service,+ole,+loaddll" :
               startupDiagnostics ? "err+all,err-virtual,+loaddll" :
               networkTrace ? "-all,warn+wininet,err+wininet,warn+winhttp,err+winhttp,warn+crypt,err+crypt,"
                              "warn+secur32,err+secur32,warn+winsock,err+winsock,warn+nsi,err+nsi" : "-all", 1);
        set_field(@"runtimeDiagnostics", @{@"suspendingSamplersEnabled": @(startupDiagnostics),
                  @"serviceTraceEnabled": @(serviceTrace),
                  @"networkTraceEnabled": @(networkTrace),
                  @"cooperativeContextEnabled": @(cooperativeContext),
                  @"cooperativeSingleBlockRequested": @(cooperativeContext),
                  @"cooperativeSingleInstructionRequested": @(singleInstructionContext),
                  @"syscallFrameContextEnabled": @(getenv("MADEIRA_CTX_FRAME") &&
                      strcmp(getenv("MADEIRA_CTX_FRAME"), "1") == 0),
                  @"wineDebugChannels": @(getenv("WINEDEBUG"))});
        setenv("MADEIRA_INITIAL_CWD", g_fixture->resource ? "C:\\pcg\\" : "D:\\", 1);
        // Without this the pinned virtual_ios.c leaves win32u's Unix side
        // dormant (stub call table), so windows and messages do not work.
        setenv("MADEIRA_WIN32U", "1", 1);
        // Without this the in-process wineserver never publishes
        // KUSER_SHARED_DATA's clock, so GetTickCount() stays frozen and any
        // time-gated wait (a 2 s splash, a game's timers) never ends.
        setenv("MADEIRA_USD_TIME", "1", 1);

        // The console fixture is fixed-base, only 16 KiB and has no relocation
        // table. Upstream's EXE-window claim ignores images below 64 MiB, so
        // keeping our early placement reservation would block this fixture.
        // Release it only after the executable pool has its final address.
        if (g_window) {
            kr = vm_deallocate(task, g_window, kExeWindowBytes);
            stage("fixtureImageWindowReleased", (long long)g_window, kr);
            if (kr != KERN_SUCCESS) {
                finish(@"FAILED — fixed-base fixture window could not be released", "FAILED — fixture address space");
                return NULL;
            }
            g_window = 0;
        }
        unsetenv("WINE_IOS_EXE_WINDOW");

        NSString *stdoutPath = [g_root stringByAppendingPathComponent:@"guest-stdout.txt"];
        NSString *stderrPath = [g_root stringByAppendingPathComponent:@"wine-stderr.log"];
        int out = open(stdoutPath.fileSystemRepresentation, O_WRONLY | O_CREAT | O_TRUNC, 0644);
        int err = open(stderrPath.fileSystemRepresentation, O_WRONLY | O_CREAT | O_TRUNC, 0644);
        unlink([g_root stringByAppendingPathComponent:@"wine-stderr-key.log"].fileSystemRepresentation);
        unlink([g_root stringByAppendingPathComponent:@"wine-stderr-tail.log"].fileSystemRepresentation);
        if (out < 0 || err < 0 || dup2(out, STDOUT_FILENO) < 0 || dup2(err, STDERR_FILENO) < 0) {
            stage("outputRedirectFailed", 0, errno);
            finish(@"FAILED — output capture", "FAILED — output capture");
            return NULL;
        }
        close(out);
        close(err);

        stage("wineserverPending", 0, 0);
        pthread_t server, wine;
        int thread_status = start_thread(&server, server_thread, 0);
        if (thread_status != 0) {
            stage("wineserverThreadFailed", 0, thread_status);
            finish(@"FAILED — wineserver thread", "FAILED — wineserver thread");
            return NULL;
        }
        int pair[2];
        if (socketpair(AF_UNIX, SOCK_STREAM, 0, pair) != 0) {
            stage("socketpairFailed", 0, errno);
            finish(@"FAILED — server socket", "FAILED — server socket");
            return NULL;
        }
        snprintf(value, sizeof(value), "%d", pair[1]);
        setenv("WINESERVERSOCKET", value, 1);
        wineserver_inject_client_fd(pair[0]);

        set_summary(g_fixture->resource ? "RUNNING WINDOWS FIXTURE THROUGH WINE" : "RUNNING GAME THROUGH WINE");
        stage("wineMainPending", 0, 0);
        thread_status = start_thread(&wine, wine_thread, 8u << 20);
        if (thread_status != 0) {
            stage("wineThreadFailed", 0, thread_status);
            finish(@"FAILED — Wine thread", "FAILED — Wine thread");
            return NULL;
        }
        int waited = 0, server_exited_ticks = 0;
        bool game_mode = !g_fixture->expected;
        bool initial_exit_reported = false;
        // A game's initial process can hand off to a launcher and exit. The
        // in-process wineserver is intentionally persistent. Keep the game
        // session alive until app termination or server failure; the initial
        // process returning does not establish that its children have exited.
        while ((game_mode ? !atomic_load(&g_server_done) : !atomic_load(&g_wine_done)) &&
               (!g_fixture->timeoutSeconds || waited < g_fixture->timeoutSeconds * 10)) {
            if (game_mode && !initial_exit_reported && atomic_load(&g_wine_done)) {
                initial_exit_reported = true;
                set_field(@"initialProcessResult", @{
                    @"exitCode": @(g_invocation.exitCode), @"invokeStatus": @(g_invoke_status),
                    @"wineEntered": @(g_invocation.entered != 0),
                    @"returnedNormally": @(g_invocation.returnedNormally != 0),
                    @"sessionRetainedForPossibleChildren": @YES,
                    @"childGameplayVerified": @NO
                });
                stage("initialGuestExitedSessionRetained", g_invocation.exitCode, g_invoke_status);
                set_summary("Initial process exited; Wine session retained for child processes");
            }
            usleep(100000);
            if (++waited % 150 == 0) {
                if (game_mode) {
                    if (experiment) set_field(@"gtaNullWriteSuppressionCount", @(pc_gta_nullwrite_experiment_used));
                    publish_stderr_digest(stderrPath);
                    for (NSString *name in @[@"runtime-bootstrap.jsonl", @"services-wmi.jsonl"]) {
                        NSString *source = [[prefix stringByAppendingPathComponent:@"drive_c/pcg"] stringByAppendingPathComponent:name];
                        NSData *data = [NSData dataWithContentsOfFile:source];
                        if (data) [data writeToFile:[g_root stringByAppendingPathComponent:name] atomically:YES];
                    }
                }
                stage(game_mode ? "wineSessionAlive" : "wineStillRunning", waited / 10, 0);
            }
            // Allow a final second for Wine to publish a disconnect/exit
            // result. Do not wait three minutes after server init failed.
            if (atomic_load(&g_server_done) && ++server_exited_ticks >= 10) break;
        }
        bool completed = atomic_load(&g_wine_done);
        // Only read worker-owned output after its release/acquire completion
        // handshake. A timed-out worker can still be writing these fields.
        PCWineInvocation invocation = {0};
        int invoke_status = 0;
        if (completed) {
            invocation = g_invocation;
            invoke_status = g_invoke_status;
        }
        bool server_exited_early = !completed && server_exited_ticks >= 10;
        stage(completed ? "wineReturned" : (server_exited_early ? "wineServerExitedBeforeCompletion" : "wineTimedOut"),
              invocation.exitCode, invoke_status);

        g_wineserver_should_stop = 1;
        for (int i = 0; i < 100 && !atomic_load(&g_server_done); i++) usleep(100000);
        bool server_stopped = atomic_load(&g_server_done);
        fflush(stdout);
        fflush(stderr);

        NSData *guestOutput = [NSData dataWithContentsOfFile:stdoutPath] ?: [NSData data];
        NSString *guestText = [[NSString alloc] initWithData:guestOutput encoding:NSUTF8StringEncoding] ?: @"";
        bool matched = false;
        if (!g_fixture->expected) {
            // Game mode has no expected output.
        } else if (g_fixture->exactMatch) {
            matched = [guestOutput isEqualToData:[NSData dataWithBytes:g_fixture->expected length:strlen(g_fixture->expected)]];
        } else {
            // The D3D11 fixtures request feature level 11_0 only (0xb000) and
            // print one JSON verdict; a substring match could pass a partial line.
            for (NSString *line in [guestText componentsSeparatedByCharactersInSet:NSCharacterSet.newlineCharacterSet]) {
                NSData *json = [line dataUsingEncoding:NSUTF8StringEncoding];
                id record = json.length ? [NSJSONSerialization JSONObjectWithData:json options:0 error:nil] : nil;
                if (![record isKindOfClass:NSDictionary.class]) continue;
                if (strcmp(g_fixture->expected, "api-hooks") == 0) {
                    if (![record[@"workload"] isEqual:@"api-hooks"]) continue;
                    matched = [record[@"cleanupStatus"] isEqual:@0];
                    for (NSString *key in @[@"ownHookVerified", @"fileHookVerified",
                                           @"processHookVerified", @"passed"]) {
                        id value = record[key];
                        matched = matched && value &&
                            CFGetTypeID((__bridge CFTypeRef)value) == CFBooleanGetTypeID() && [value boolValue];
                    }
                    continue;
                }
                if (strcmp(g_fixture->expected, "thread-context") == 0) {
                    matched = [record[@"workload"] isEqual:@"thread-context"] &&
                        [record[@"samples"] isEqual:@24] && [record[@"blockedSamples"] isEqual:@4];
                    for (NSString *key in @[@"guestRegistersVerified", @"guestAddressesVerified",
                                           @"suspendCountsVerified", @"contextWritesVerified", @"workerValueVerified",
                                           @"blockedGuestAddressesVerified"]) {
                        id value = record[key];
                        matched = matched && value &&
                            CFGetTypeID((__bridge CFTypeRef)value) == CFBooleanGetTypeID() && [value boolValue];
                    }
                    continue;
                }
                if (strcmp(g_fixture->expected, "network") == 0) {
                    id connected = record[@"connected"], https = record[@"httpsVerified"], passed = record[@"passed"];
                    id rejected = record[@"certificateRejectionVerified"];
                    matched = [record[@"workload"] isEqual:@"network"] && [record[@"adapterError"] isEqual:@0] &&
                        [record[@"activeAdapters"] unsignedIntegerValue] > 0 &&
                        [record[@"gateways"] unsignedIntegerValue] > 0 && [record[@"internetError"] isEqual:@0] &&
                        [record[@"httpStatus"] isEqual:@200] && [record[@"bodyBytes"] unsignedIntegerValue] > 0 &&
                        [record[@"badHostError"] isEqual:@12038] && [record[@"untrustedRootError"] isEqual:@12045] &&
                        connected && https && passed && rejected &&
                        CFGetTypeID((__bridge CFTypeRef)connected) == CFBooleanGetTypeID() && [connected boolValue] &&
                        CFGetTypeID((__bridge CFTypeRef)https) == CFBooleanGetTypeID() && [https boolValue] &&
                        CFGetTypeID((__bridge CFTypeRef)rejected) == CFBooleanGetTypeID() && [rejected boolValue] &&
                        CFGetTypeID((__bridge CFTypeRef)passed) == CFBooleanGetTypeID() && [passed boolValue];
                    continue;
                }
                if (strcmp(g_fixture->expected, "exec-memory") == 0) {
                    id values = record[@"valuesVerified"], protections = record[@"protectionVerified"];
                    id written = record[@"writtenBytesVerified"];
                    if ([record[@"workload"] isEqual:@"exec-memory"] &&
                        [record[@"heapRewrites"] isEqual:@64] && [record[@"imageRewrites"] isEqual:@64] &&
                        [record[@"heapRWXAtomicRewrites"] isEqual:@64] &&
                        [record[@"imageRWXAtomicRewrites"] isEqual:@64] &&
                        [record[@"heapRWXByteRewrites"] isEqual:@64] &&
                        [record[@"imageRWXByteRewrites"] isEqual:@64] &&
                        [record[@"heapRWXAtomicByteRewrites"] isEqual:@64] &&
                        [record[@"imageRWXAtomicByteRewrites"] isEqual:@64] &&
                        [record[@"workerCalls"] isEqual:@512] && values && protections && written &&
                        CFGetTypeID((__bridge CFTypeRef)written) == CFBooleanGetTypeID() && [written boolValue] &&
                        CFGetTypeID((__bridge CFTypeRef)values) == CFBooleanGetTypeID() && [values boolValue] &&
                        CFGetTypeID((__bridge CFTypeRef)protections) == CFBooleanGetTypeID() && [protections boolValue])
                        matched = true;
                    continue;
                }
                id verified = record[@"pixelsVerified"];
                bool presented = strcmp(g_fixture->expected, "d3d11-present") != 0 ||
                    ([record[@"presentFailures"] isEqual:@0] && [record[@"frames"] isEqual:@300]);
                if ([record[@"workload"] isEqual:@(g_fixture->expected)] && [record[@"featureLevel"] isEqual:@0xb000] &&
                    verified && CFGetTypeID((__bridge CFTypeRef)verified) == CFBooleanGetTypeID() && [verified boolValue] &&
                    presented)
                    matched = true;
            }
        }
        set_field(@"result", @{
            @"completedWithinTimeout": @(completed), @"invokeStatus": completed ? @(invoke_status) : NSNull.null,
            @"wineEntered": completed ? @(invocation.entered != 0) : NSNull.null,
            @"returnedNormally": completed ? @(invocation.returnedNormally != 0) : NSNull.null,
            @"exitCode": completed ? @(invocation.exitCode) : NSNull.null, @"guestStdout": guestText,
            @"guestStdoutMatched": @(matched), @"wineserverStopped": @(server_stopped),
            @"wineserverStatus": server_stopped ? @(g_server_status) : NSNull.null,
            @"wineserverInvokeStatus": server_stopped ? @(g_server_invoke_status) : NSNull.null,
            @"wineserverReturnedNormally": server_stopped ? @(g_server_invocation.returnedNormally != 0) : NSNull.null,
            @"poolRetainedForProcessLifetime": @YES,
        });
        set_field(@"availableMemoryBytesAfterRun", @(os_proc_available_memory()));
        set_field(@"wineStderrTail", tail_of(stderrPath, 12000));
        set_field(@"wineserverLogTail", tail_of([g_root stringByAppendingPathComponent:@"wineserver.log"], 4000));
        if (!g_fixture->expected && (!completed || invoke_status != 0 || !invocation.entered)) {
            finish(@"FAILED — game invocation did not complete; inspect the Wine/server trace",
                   "FAILED — game invocation");
        } else if (!g_fixture->expected) {
            char exited[96];
            snprintf(exited, sizeof(exited), "SESSION STOPPED — initial process code 0x%x", (unsigned)invocation.exitCode);
            finish([NSString stringWithFormat:@"SESSION STOPPED — initial %s returned 0x%x", g_fixture->guestPath,
                    (unsigned)invocation.exitCode], exited);
        } else if (completed && invoke_status == 0 && invocation.entered && invocation.exitCode == 0 && matched)
            finish([NSString stringWithFormat:@"PASS — original x86-64 %s fixture ran through Wine and FEX on this device",
                    g_fixture->argument], "PASS — Windows fixture ran through Wine");
        else
            finish(completed ? @"FAILED — fixture output or exit code did not match"
                             : (server_exited_early ? @"FAILED — wineserver exited before the fixture completed"
                                                    : @"FAILED — Wine did not finish before the timeout"),
                   completed ? "FAILED — inspect the report"
                             : (server_exited_early ? "FAILED — wineserver exited" : "FAILED — timed out"));
    }
    return NULL;
}

int pc_wine_probe_start(void) {
    int expected = 0;
    if (!atomic_compare_exchange_strong(&g_state, &expected, 1)) return 1;
    if (!g_report) init_report();
    pthread_t thread;
    int status = start_thread(&thread, run_thread, 1u << 20);
    if (status != 0) {
        stage("runThreadFailed", 0, status);
        finish(@"FAILED — run thread", "FAILED — run thread");
        return status;
    }
    pthread_detach(thread);
    return 0;
}
