#!/usr/bin/env python3
"""Exercise the actual APFS clone helper with original temporary files."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HARNESS = r'''
#include "WineIOSWritableGame.h"
#include <assert.h>
#include <fcntl.h>
int main(int argc, char **argv) {
    assert(argc == 2);
    @autoreleasepool {
        NSString *root = @(argv[1]);
        NSString *source = [root stringByAppendingPathComponent:@"source"];
        NSString *cache = [root stringByAppendingPathComponent:@"cache"];
        NSFileManager *fm = NSFileManager.defaultManager;
        assert([fm createDirectoryAtPath:[source stringByAppendingPathComponent:@"nested"]
            withIntermediateDirectories:YES attributes:nil error:nil]);
        NSString *asset = [source stringByAppendingPathComponent:@"nested/asset.dat"];
        int fd = open(asset.fileSystemRepresentation, O_CREAT | O_RDWR, 0600);
        assert(fd >= 0 && ftruncate(fd, 32 * 1024 * 1024) == 0);
        assert(pwrite(fd, "original", 8, 0) == 8); close(fd);
        assert(chmod(asset.fileSystemRepresentation, 0444) == 0);
        NSDictionary *report = nil; NSError *error = nil;
        NSString *game = pc_writable_game(source, cache, &report, &error);
        if (!game) NSLog(@"Clone failed: %@", error);
        assert(game && !error && ![report[@"reused"] boolValue]);
        NSString *copy = [game stringByAppendingPathComponent:@"nested/asset.dat"];
        struct stat original, cloned;
        assert(!stat(asset.fileSystemRepresentation, &original));
        assert(!stat(copy.fileSystemRepresentation, &cloned));
        assert(original.st_ino != cloned.st_ino && cloned.st_uid == getuid());
        assert(original.st_size == cloned.st_size && (cloned.st_mode & S_IWUSR));
        fd = open(copy.fileSystemRepresentation, O_WRONLY); assert(fd >= 0);
        assert(write(fd, "modified", 8) == 8); close(fd);
        char bytes[8]; fd = open(asset.fileSystemRepresentation, O_RDONLY);
        assert(read(fd, bytes, 8) == 8 && !memcmp(bytes, "original", 8)); close(fd);
        NSString *save = [game stringByAppendingPathComponent:@"user-save.dat"];
        assert([@"save" writeToFile:save atomically:YES encoding:NSUTF8StringEncoding error:nil]);
        assert(pc_writable_game(source, cache, &report, &error));
        assert([report[@"reused"] boolValue] && [fm fileExistsAtPath:save]);
        assert([@"new" writeToFile:[source stringByAppendingPathComponent:@"new.dat"]
            atomically:YES encoding:NSUTF8StringEncoding error:nil]);
        assert(pc_writable_game(source, cache, &report, &error) && ![report[@"reused"] boolValue]);
        bool oldSavePreserved = false;
        for (NSString *name in [fm contentsOfDirectoryAtPath:root error:nil]) {
            if ([name hasPrefix:@"cache.previous-"])
                oldSavePreserved = [fm fileExistsAtPath:[[root stringByAppendingPathComponent:name]
                    stringByAppendingPathComponent:@"game/user-save.dat"]];
        }
        assert(oldSavePreserved);
        assert(!symlink("nested/asset.dat", [source stringByAppendingPathComponent:@"link"].fileSystemRepresentation));
        assert(!pc_writable_game(source, cache, &report, &error) && error);
        puts("PASS: ownership, writable clones, copy-on-write isolation, cache reuse, source updates, save preservation, link rejection");
    }
}
'''

with tempfile.TemporaryDirectory(prefix="pcg-clone-test-") as directory:
    work = Path(directory)
    source = work / "test.m"
    source.write_text(HARNESS)
    binary = work / "test"
    subprocess.run(["xcrun", "clang", "-fobjc-arc", "-fblocks", "-Wall", "-Wextra", "-Werror",
                    "-I", str(ROOT / "ThirdParty/Compat"), str(source), "-framework", "Foundation",
                    "-o", str(binary)], check=True)
    subprocess.run([str(binary), directory], check=True)
