#ifndef PC_WINE_IOS_WRITABLE_GAME_H
#define PC_WINE_IOS_WRITABLE_GAME_H
#import <Foundation/Foundation.h>
#include <CommonCrypto/CommonDigest.h>
#include <sys/clonefile.h>
#include <sys/stat.h>
#include <unistd.h>

// USB copies can belong to root. Clone regular files individually with new
// ownership; APFS shares their data blocks until a write. Never fall back to
// copying an installation whose size may exceed the device's free storage.
static NSString *pc_writable_game(NSString *source, NSString *cache,
                                 NSDictionary **report, NSError **error) {
    NSFileManager *fm = NSFileManager.defaultManager;
    NSMutableArray *inventory = [NSMutableArray array];
    NSError *enumerationError = nil;
    source = source.stringByStandardizingPath.stringByResolvingSymlinksInPath;
    NSDirectoryEnumerator *items = [fm enumeratorAtPath:source];
    for (NSString *relative in items) {
        NSString *path = [source stringByAppendingPathComponent:relative];
        struct stat info;
        if (lstat(path.fileSystemRepresentation, &info) ||
            (!S_ISREG(info.st_mode) && !S_ISDIR(info.st_mode)) ||
            (S_ISDIR(info.st_mode) && access(path.fileSystemRepresentation, R_OK | X_OK))) {
            enumerationError = [NSError errorWithDomain:NSPOSIXErrorDomain code:EINVAL
                userInfo:@{NSFilePathErrorKey: path}]; break;
        }
        [inventory addObject:@{@"path": relative, @"directory": @(S_ISDIR(info.st_mode)),
            @"bytes": @((long long)info.st_size), @"inode": @((unsigned long long)info.st_ino),
            @"modifiedSeconds": @((long long)info.st_mtimespec.tv_sec),
            @"modifiedNanoseconds": @(info.st_mtimespec.tv_nsec), @"mode": @(info.st_mode & 0777)}];
    }
    if (enumerationError || !inventory.count) {
        if (error) *error = enumerationError ?: [NSError errorWithDomain:NSPOSIXErrorDomain code:ENOENT userInfo:nil];
        return nil;
    }
    [inventory sortUsingComparator:^NSComparisonResult(NSDictionary *a, NSDictionary *b) {
        return [a[@"path"] compare:b[@"path"]];
    }];
    NSData *data = [NSJSONSerialization dataWithJSONObject:inventory options:NSJSONWritingSortedKeys error:error];
    if (!data || data.length > UINT32_MAX) return nil;
    unsigned char hash[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256(data.bytes, (CC_LONG)data.length, hash);
    NSMutableString *signature = [NSMutableString string];
    for (unsigned i = 0; i < sizeof(hash); ++i) [signature appendFormat:@"%02x", hash[i]];
    NSString *game = [cache stringByAppendingPathComponent:@"game"];
    NSString *marker = [cache stringByAppendingPathComponent:@"source.json"];
    NSDictionary *prior = [NSJSONSerialization JSONObjectWithData:[NSData dataWithContentsOfFile:marker] ?: NSData.data
        options:0 error:nil];
    bool reusable = [prior[@"signature"] isEqual:signature] && access(game.fileSystemRepresentation, W_OK) == 0;
    if (reusable) {
        for (NSDictionary *entry in inventory) {
            NSString *path = [game stringByAppendingPathComponent:entry[@"path"]];
            struct stat info;
            if (lstat(path.fileSystemRepresentation, &info) || info.st_uid != getuid() ||
                ([entry[@"directory"] boolValue] ? !S_ISDIR(info.st_mode) : !S_ISREG(info.st_mode))) {
                reusable = false; break;
            }
        }
    }
    if (reusable) {
        if (report) *report = @{@"method": @"APFS clones with app ownership", @"reused": @YES,
            @"sourceSignature": signature, @"entries": @(inventory.count), @"path": game};
        return game;
    }
    NSString *staging = [cache stringByAppendingString:[@".staging-" stringByAppendingString:NSUUID.UUID.UUIDString]];
    NSString *stagedGame = [staging stringByAppendingPathComponent:@"game"];
    if (![fm createDirectoryAtPath:stagedGame withIntermediateDirectories:YES
        attributes:@{NSFilePosixPermissions: @0700} error:error]) return nil;
    unsigned files = 0;
    unsigned long long logicalBytes = 0;
    bool ok = true;
    for (NSDictionary *entry in inventory) {
        NSString *relative = entry[@"path"];
        NSString *destination = [stagedGame stringByAppendingPathComponent:relative];
        if ([entry[@"directory"] boolValue]) {
            if (![fm createDirectoryAtPath:destination withIntermediateDirectories:YES
                attributes:@{NSFilePosixPermissions: @0700} error:error]) { ok = false; break; }
        } else {
            NSString *original = [source stringByAppendingPathComponent:relative];
            if (clonefile(original.fileSystemRepresentation, destination.fileSystemRepresentation,
                          CLONE_NOOWNERCOPY | CLONE_NOFOLLOW) ||
                chmod(destination.fileSystemRepresentation, [entry[@"mode"] unsignedIntValue] | 0600)) {
                if (error) *error = [NSError errorWithDomain:NSPOSIXErrorDomain code:errno
                    userInfo:@{NSFilePathErrorKey: original}]; ok = false; break;
            }
            ++files; logicalBytes += [entry[@"bytes"] unsignedLongLongValue];
        }
    }
    if (ok) {
        NSData *metadata = [NSJSONSerialization dataWithJSONObject:@{@"signature": signature,
            @"files": @(files), @"logicalBytes": @(logicalBytes)} options:0 error:error];
        ok = metadata && [metadata writeToFile:[staging stringByAppendingPathComponent:@"source.json"]
                                               options:NSDataWritingAtomic error:error];
    }
    if (ok && [fm fileExistsAtPath:cache]) {
        // Preserve saves/settings if a different installation replaces this one.
        NSString *retired = [cache stringByAppendingString:[@".previous-" stringByAppendingString:NSUUID.UUID.UUIDString]];
        ok = [fm moveItemAtPath:cache toPath:retired error:error];
    }
    if (ok) ok = [fm moveItemAtPath:staging toPath:cache error:error];
    if (!ok) { [fm removeItemAtPath:staging error:nil]; return nil; }
    if (report) *report = @{@"method": @"APFS clones with app ownership", @"reused": @NO,
        @"sourceSignature": signature, @"files": @(files), @"logicalBytes": @(logicalBytes), @"path": game};
    return game;
}
#endif
