/* Read-only host helper for inspecting the user's game in Android Downloads.
 * clang -Wall -Wextra -O2 -I/usr/local/include -L/usr/local/lib \
 *   Scripts/inspect_android_mtp.c -lmtp -o Reports/local/inspect-android-mtp
 * No send, delete, rename, edit, reset, or format operations are used.
 */
#include <libmtp.h>
#include <ctype.h>
#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void json_string(const char *s) {
    putchar('"');
    for (const unsigned char *p = (const unsigned char *)(s ? s : ""); *p; p++) {
        if (*p == '"' || *p == '\\') printf("\\%c", *p);
        else if (*p < 32) printf("\\u%04x", *p);
        else putchar(*p);
    }
    putchar('"');
}

static void emit(const LIBMTP_file_t *f, const char *kind) {
    printf("{\"kind\":\"%s\",\"id\":%u,\"parent\":%u,\"storage\":%u,\"bytes\":%" PRIu64 ",\"folder\":%s,\"name\":",
           kind, f->item_id, f->parent_id, f->storage_id, f->filesize,
           f->filetype == LIBMTP_FILETYPE_FOLDER ? "true" : "false");
    json_string(f->filename);
    puts("}");
}

static void release_files(LIBMTP_file_t *f) {
    while (f) { LIBMTP_file_t *next = f->next; f->next = NULL; LIBMTP_destroy_file_t(f); f = next; }
}

static int downloads(const char *name) {
    return name && (!strcasecmp(name, "Download") || !strcasecmp(name, "Downloads"));
}

static int gta(const char *name) {
    char normalized[1024]; size_t n = 0;
    for (const unsigned char *p = (const unsigned char *)name; *p && n < sizeof(normalized)-1; p++)
        if (isalnum(*p)) normalized[n++] = (char)tolower(*p);
    normalized[n] = 0;
    return strstr(normalized, "gta") || strstr(normalized, "grandtheftauto");
}

/* Resolve only an explicit GTA-named path beneath Downloads. Filemetadata
 * deliberately excludes folders in libmtp, so resolve via shallow listings. */
static LIBMTP_file_t *resolve(LIBMTP_mtpdevice_t *dev, const char *path) {
    uint32_t storage = 0, parent = 0; unsigned found = 0;
    for (LIBMTP_devicestorage_t *s = dev->storage; s; s = s->next) {
        LIBMTP_file_t *roots = LIBMTP_Get_Files_And_Folders(dev, s->id, LIBMTP_FILES_AND_FOLDERS_ROOT);
        for (LIBMTP_file_t *f = roots; f; f = f->next) if (f->filetype == LIBMTP_FILETYPE_FOLDER && downloads(f->filename)) {
            storage = s->id; parent = f->item_id; found++;
        }
        release_files(roots);
    }
    if (found != 1 || !*path || *path == '/') return NULL;
    char *copy = strdup(path), *save = NULL;
    if (!copy) return NULL;
    char *part = strtok_r(copy, "/", &save);
    LIBMTP_file_t *selected = NULL;
    for (unsigned depth = 0; part; depth++) {
        if (depth >= 32 || !strcmp(part, ".") || !strcmp(part, "..") || (depth == 0 && !gta(part))) break;
        LIBMTP_file_t *files = LIBMTP_Get_Files_And_Folders(dev, storage, parent), *rest = NULL;
        unsigned matches = 0;
        while (files) {
            LIBMTP_file_t *next = files->next;
            if (!strcasecmp(files->filename, part) && !selected) { selected = files; selected->next = NULL; matches++; }
            else {
                if (!strcasecmp(files->filename, part)) matches++;
                files->next = rest; rest = files;
            }
            files = next;
        }
        release_files(rest);
        if (matches != 1) break;
        part = strtok_r(NULL, "/", &save);
        if (!part) { free(copy); return selected; }
        if (selected->filetype != LIBMTP_FILETYPE_FOLDER) break;
        parent = selected->item_id;
        release_files(selected); selected = NULL;
    }
    release_files(selected); free(copy); return NULL;
}

static uint64_t number(const char *s) {
    char *end; errno = 0;
    unsigned long long value = strtoull(s, &end, 0);
    if (errno || !*s || *s == '-' || *end) { fprintf(stderr, "Invalid integer\n"); exit(2); }
    return value;
}

int main(int argc, char **argv) {
    setbuf(stdout, NULL);
    if (argc != 1 && !(argc == 3 && !strcmp(argv[1], "list"))
        && !(argc == 6 && !strcmp(argv[1], "read"))) {
        fprintf(stderr, "Usage: %s [list GTA_PATH_IN_DOWNLOADS | read GTA_PATH_IN_DOWNLOADS OFFSET LENGTH NEW_LOCAL_FILE]\n", argv[0]);
        return 2;
    }
    LIBMTP_Init();
    LIBMTP_raw_device_t *raw = NULL; int count = 0;
    if (LIBMTP_Detect_Raw_Devices(&raw, &count) != LIBMTP_ERROR_NONE) {
        fprintf(stderr, "MTP detection failed\n"); free(raw); return 1;
    }
    int selected = -1;
    for (int i = 0; i < count; i++) if (raw[i].device_entry.vendor_id == 0x22d9) {
        if (selected >= 0) { fprintf(stderr, "Multiple OnePlus devices; refusing ambiguous access\n"); free(raw); return 1; }
        selected = i;
    }
    if (selected < 0) { fprintf(stderr, "No OnePlus MTP device found\n"); free(raw); return 1; }
    LIBMTP_mtpdevice_t *dev = LIBMTP_Open_Raw_Device_Uncached(&raw[selected]);
    free(raw);
    if (!dev) { fprintf(stderr, "Could not open phone; unlock and allow USB file access\n"); return 1; }
    int result = 0;
    if (LIBMTP_Get_Storage(dev, LIBMTP_STORAGE_SORTBY_NOTSORTED) != 0) { result = 1; goto done; }
    if (argc == 1) {
        unsigned matches = 0, folders = 0;
        for (LIBMTP_devicestorage_t *s = dev->storage; s; s = s->next) {
            LIBMTP_file_t *roots = LIBMTP_Get_Files_And_Folders(dev, s->id, LIBMTP_FILES_AND_FOLDERS_ROOT);
            for (LIBMTP_file_t *f = roots; f; f = f->next) if (f->filetype == LIBMTP_FILETYPE_FOLDER && downloads(f->filename)) {
                folders++; emit(f, "downloads");
                LIBMTP_file_t *files = LIBMTP_Get_Files_And_Folders(dev, s->id, f->item_id);
                for (LIBMTP_file_t *g = files; g; g = g->next) if (gta(g->filename)) { matches++; emit(g, "match"); }
                release_files(files);
            }
            release_files(roots);
        }
        printf("{\"kind\":\"summary\",\"downloadsFolders\":%u,\"matches\":%u}\n", folders, matches);
    } else {
        LIBMTP_file_t *f = resolve(dev, argv[2]);
        if (!f) { fprintf(stderr, "GTA path not resolved uniquely inside Downloads\n"); result = 1; goto done; }
        uint32_t id = f->item_id;
        if (!strcmp(argv[1], "list")) {
            if (f->filetype != LIBMTP_FILETYPE_FOLDER) { fprintf(stderr, "Not a folder\n"); result = 1; }
            else {
                LIBMTP_file_t *files = LIBMTP_Get_Files_And_Folders(dev, f->storage_id, id);
                for (LIBMTP_file_t *g = files; g; g = g->next) emit(g, "entry");
                release_files(files);
            }
        } else {
            uint64_t offset = number(argv[3]), length = number(argv[4]);
            if (f->filetype == LIBMTP_FILETYPE_FOLDER || !length || length > 64 * 1024 * 1024
                || offset > f->filesize || length > f->filesize - offset) {
                fprintf(stderr, "Invalid range (64 MiB maximum)\n"); result = 1;
            } else {
                unsigned char *data = NULL; unsigned int received = 0;
                if (LIBMTP_GetPartialObject(dev, id, offset, (uint32_t)length, &data, &received) != 0 || received != length) {
                    fprintf(stderr, "Partial read failed or incomplete: %u bytes\n", received); result = 1;
                } else {
                    FILE *out = fopen(argv[5], "wbx");
                    if (!out) { perror("Create new local file"); result = 1; }
                    else {
                        size_t written = fwrite(data, 1, received, out);
                        int closed = fclose(out);
                        if (written != received || closed) result = 1;
                        else printf("{\"kind\":\"read\",\"id\":%u,\"offset\":%" PRIu64 ",\"bytes\":%u}\n", id, offset, received);
                    }
                }
                free(data);
            }
        }
        release_files(f);
    }
done:
    LIBMTP_Dump_Errorstack(dev);
    LIBMTP_Release_Device(dev);
    return result;
}
