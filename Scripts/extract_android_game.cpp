// Host-only, read-only Android MTP -> RAR5 decoder -> new local staging folder.
// Never stores a complete archive, executes game code, or writes to Android.
// Dependencies and build command: Docs/TRANSFER-AND-DEVICE-TARGETS.md.
#include <archive.h>
#include <archive_entry.h>
#include <libmtp.h>
#include <CommonCrypto/CommonDigest.h>
#include <algorithm>
#include <cerrno>
#include <cctype>
#include <chrono>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fcntl.h>
#include <map>
#include <stdexcept>
#include <string>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <unistd.h>
#include <vector>

namespace fs = std::filesystem;
constexpr uint64_t GB = 1000000000ULL;
constexpr uint64_t reserveBytes = 20 * GB;
constexpr size_t chunkSize = 1024 * 1024;
static volatile sig_atomic_t cancelled = 0;
static void stop(int) { cancelled = 1; }
static void require(bool ok, const char *message) { if (!ok) throw std::runtime_error(message); }

struct FD {
    int value = -1;
    explicit FD(int n = -1) : value(n) {}
    ~FD() { if (value >= 0) close(value); }
    FD(const FD&) = delete;
    FD& operator=(const FD&) = delete;
};

static uint64_t available(int fd) {
    struct statvfs info{};
    require(fstatvfs(fd, &info) == 0, "Cannot measure destination free space");
    return static_cast<uint64_t>(info.f_bavail) * info.f_frsize;
}

static void writeAll(int fd, const void *buffer, size_t length) {
    auto p = static_cast<const unsigned char *>(buffer);
    while (length) {
        require(!cancelled, "Transfer cancelled; incomplete staging retained");
        ssize_t n = write(fd, p, length);
        if (n < 0 && errno == EINTR) continue;
        require(n > 0, "Destination write failed");
        p += n; length -= static_cast<size_t>(n);
    }
}

struct Source {
    LIBMTP_mtpdevice_t *device = nullptr;
    uint32_t object = 0;
    int localFD = -1;
    uint64_t size = 0, offset = 0, fetched = 0;
    time_t modified = 0;
    std::vector<unsigned char> buffer = std::vector<unsigned char>(chunkSize);
    ~Source() { if (device) LIBMTP_Release_Device(device); if (localFD >= 0) close(localFD); }
};

static void freeFiles(LIBMTP_file_t *f) {
    while (f) { auto next = f->next; f->next = nullptr; LIBMTP_destroy_file_t(f); f = next; }
}

static void openAndroid(Source& source, const char *name) {
    require(!strchr(name, '/') && !strchr(name, '\\') && strstr(name, "GTA"), "Expected a GTA archive filename in Downloads");
    LIBMTP_Init();
    LIBMTP_raw_device_t *raw = nullptr;
    int count = 0;
    auto detection = LIBMTP_Detect_Raw_Devices(&raw, &count);
    if (detection != LIBMTP_ERROR_NONE) { free(raw); throw std::runtime_error("MTP unavailable: unlock Android and enable USB File Transfer"); }
    int selected = -1, matches = 0;
    for (int i = 0; i < count; i++) if (raw[i].device_entry.vendor_id == 0x22d9) { selected = i; matches++; }
    if (matches != 1) { free(raw); throw std::runtime_error("Expected exactly one connected OnePlus MTP device"); }
    source.device = LIBMTP_Open_Raw_Device_Uncached(&raw[selected]);
    free(raw);
    require(source.device != nullptr, "Cannot open Android file access");
    require(LIBMTP_Get_Storage(source.device, LIBMTP_STORAGE_SORTBY_NOTSORTED) == 0, "Cannot read Android storage metadata");
    matches = 0;
    for (auto s = source.device->storage; s; s = s->next) {
        auto roots = LIBMTP_Get_Files_And_Folders(source.device, s->id, LIBMTP_FILES_AND_FOLDERS_ROOT);
        for (auto folder = roots; folder; folder = folder->next) {
            if (folder->filetype != LIBMTP_FILETYPE_FOLDER ||
                (strcasecmp(folder->filename, "Download") && strcasecmp(folder->filename, "Downloads"))) continue;
            auto files = LIBMTP_Get_Files_And_Folders(source.device, s->id, folder->item_id);
            for (auto f = files; f; f = f->next) if (!strcmp(f->filename, name) && f->filetype != LIBMTP_FILETYPE_FOLDER) {
                matches++; source.object = f->item_id; source.size = f->filesize; source.modified = f->modificationdate;
            }
            freeFiles(files);
        }
        freeFiles(roots);
    }
    require(matches == 1 && source.size > 0 && source.size <= 256 * GB, "Archive missing, ambiguous or outside size bound");
}

static la_ssize_t readSource(archive *reader, void *opaque, const void **out) {
    auto& s = *static_cast<Source *>(opaque);
    if (cancelled) { archive_set_error(reader, ECANCELED, "Cancelled"); return -1; }
    size_t length = static_cast<size_t>(std::min<uint64_t>(chunkSize, s.size - s.offset));
    if (!length) return 0;
    bool ok;
    if (s.device) {
        unsigned char *data = nullptr; unsigned received = 0;
        ok = LIBMTP_GetPartialObject(s.device, s.object, s.offset, static_cast<uint32_t>(length), &data, &received) == 0 && received == length;
        if (ok && data) memcpy(s.buffer.data(), data, length); else ok = false;
        free(data);
    } else {
        ssize_t n;
        do { n = pread(s.localFD, s.buffer.data(), length, static_cast<off_t>(s.offset)); } while (n < 0 && errno == EINTR && !cancelled);
        ok = n >= 0 && static_cast<size_t>(n) == length;
    }
    if (!ok) { archive_set_error(reader, EIO, "Source range read failed or was short"); return -1; }
    s.offset += length; s.fetched += length; *out = s.buffer.data();
    return static_cast<la_ssize_t>(length);
}

static la_int64_t seekSource(archive *reader, void *opaque, la_int64_t delta, int whence) {
    auto& s = *static_cast<Source *>(opaque);
    int64_t base = whence == SEEK_SET ? 0 : whence == SEEK_CUR ? static_cast<int64_t>(s.offset) : whence == SEEK_END ? static_cast<int64_t>(s.size) : -1;
    // Source is capped at 256 GB, so the signed arithmetic below is bounded.
    if (base < 0 || delta < -base || delta > static_cast<int64_t>(s.size) - base) {
        archive_set_error(reader, EINVAL, "Archive seek outside source"); return -1;
    }
    s.offset = static_cast<uint64_t>(base + delta);
    return static_cast<la_int64_t>(s.offset);
}

static std::vector<std::string> components(const char *raw) {
    require(raw && *raw && strlen(raw) <= 4096, "Missing or oversized archive path");
    std::string path(raw);
    std::replace(path.begin(), path.end(), '\\', '/');
    while (!path.empty() && path.back() == '/') path.pop_back();
    require(!path.empty() && path.front() != '/', "Absolute or empty archive path rejected");
    std::vector<std::string> result;
    for (size_t start = 0; start <= path.size();) {
        size_t end = path.find('/', start);
        if (end == std::string::npos) end = path.size();
        std::string part = path.substr(start, end - start);
        require(!part.empty() && part != "." && part != ".." && part.size() <= 255 && part.back() != '.' && part.back() != ' ', "Unsafe Windows path component");
        for (unsigned char ch : part) require(ch >= 32 && ch < 127 && !strchr(":*?\"<>|", ch), "Unsupported filename; no lossy renaming is performed");
        std::string stem = part.substr(0, part.find('.'));
        std::transform(stem.begin(), stem.end(), stem.begin(), [](unsigned char c) { return static_cast<char>(toupper(c)); });
        bool reserved = stem == "CON" || stem == "PRN" || stem == "AUX" || stem == "NUL" ||
            (stem.size() == 4 && (stem.substr(0, 3) == "COM" || stem.substr(0, 3) == "LPT") && stem[3] >= '1' && stem[3] <= '9');
        require(!reserved, "Windows device filename rejected");
        result.push_back(part);
        if (end == path.size()) break;
        start = end + 1;
    }
    require(result.size() <= 64, "Archive path too deep");
    return result;
}

struct ArchiveReader { archive *p = archive_read_new(); ~ArchiveReader() { if (p) archive_read_free(p); } };

static void extract(Source& source, int parent, const fs::path& parentPath, const std::string& leaf, bool localTest) {
    ArchiveReader reader;
    require(reader.p && archive_read_support_format_rar5(reader.p) == ARCHIVE_OK, "RAR5 decoder unavailable");
    require(archive_read_support_filter_none(reader.p) == ARCHIVE_OK, "Archive filter setup failed");
    require(archive_read_set_seek_callback(reader.p, seekSource) == ARCHIVE_OK, "Seek callback setup failed");
    require(archive_read_open(reader.p, &source, nullptr, readSource, nullptr) == ARCHIVE_OK, "Cannot open source as RAR5");
    std::string pattern = (parentPath / ".gta-extract-XXXXXX").string();
    std::vector<char> temp(pattern.begin(), pattern.end()); temp.push_back(0);
    require(mkdtemp(temp.data()) != nullptr, "Cannot create staging directory");
    std::string staging = fs::path(temp.data()).filename().string();
    fprintf(stderr, "Staging: %s (retained on failure; destination committed only on success)\n", temp.data());
    FD root(openat(parent, staging.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW));
    require(root.value >= 0, "Cannot open staging directory");
    FD manifest(openat(root.value, ".transfer-manifest.jsonl", O_CREAT | O_EXCL | O_WRONLY | O_NOFOLLOW, 0600));
    require(manifest.value >= 0, "Cannot create transfer manifest");
    std::map<std::string, std::pair<std::string, bool>> names;
    names[".transfer-manifest.jsonl"] = {".transfer-manifest.jsonl", false};
    uint64_t total = 0, declared = 0, entries = 0, files = 0, spaceCheckpoint = 0;
    uint64_t limit = localTest ? 64 * 1024 * 1024ULL : 140 * GB;
    auto lastProgress = std::chrono::steady_clock::now();
    std::vector<unsigned char> block(chunkSize);
    archive_entry *entry = nullptr;
    int next;
    while ((next = archive_read_next_header(reader.p, &entry)) == ARCHIVE_OK) {
        require(!cancelled && ++entries <= 100000, "Cancelled or too many entries");
        require(!archive_entry_is_encrypted(entry) && !archive_entry_symlink(entry) && !archive_entry_hardlink(entry), "Encrypted or linked entry rejected");
        bool directory = archive_entry_filetype(entry) == AE_IFDIR;
        require(directory || archive_entry_filetype(entry) == AE_IFREG, "Special filesystem entry rejected");
        require(archive_entry_size_is_set(entry) && archive_entry_size(entry) >= 0 && !archive_entry_sparse_count(entry), "Unknown-size or sparse entry rejected");
        uint64_t size = static_cast<uint64_t>(archive_entry_size(entry));
        require(size <= limit - declared && (!directory || size == 0), "Declared output exceeds extraction bound");
        declared += size;
        require(available(root.value) >= size + reserveBytes, "Insufficient space for this entry plus 20 GB reserve");
        auto parts = components(archive_entry_pathname(entry));
        FD current(dup(root.value));
        require(current.value >= 0, "Cannot duplicate directory descriptor");
        std::string relative;
        int fileFD = -1;
        for (size_t i = 0; i < parts.size(); i++) {
            bool isDirectory = i + 1 < parts.size() || directory;
            if (!relative.empty()) relative += '/';
            relative += parts[i];
            std::string key = relative;
            std::transform(key.begin(), key.end(), key.begin(), [](unsigned char c) { return static_cast<char>(tolower(c)); });
            auto found = names.find(key);
            if (found != names.end()) require(isDirectory && found->second.second && found->second.first == relative, "Duplicate or case-colliding archive path");
            else names[key] = {relative, isDirectory};
            if (isDirectory) {
                require(mkdirat(current.value, parts[i].c_str(), 0700) == 0 || errno == EEXIST, "Cannot create directory");
                int child = openat(current.value, parts[i].c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW);
                require(child >= 0, "Unsafe or inaccessible output directory");
                close(current.value); current.value = child;
            } else {
                fileFD = openat(current.value, parts[i].c_str(), O_CREAT | O_EXCL | O_WRONLY | O_NOFOLLOW, 0600);
                require(fileFD >= 0, "Cannot exclusively create output file");
            }
        }
        if (directory) continue;
        FD output(fileFD);
        CC_SHA256_CTX hash; CC_SHA256_Init(&hash);
        uint64_t written = 0;
        while (true) {
            la_ssize_t n = archive_read_data(reader.p, block.data(), block.size());
            if (n < 0) throw std::runtime_error(archive_error_string(reader.p) ? archive_error_string(reader.p) : "RAR decoding failed");
            if (!n) break;
            require(static_cast<uint64_t>(n) <= size - written, "Decoder exceeded declared file size");
            if (total >= spaceCheckpoint) {
                require(available(root.value) >= reserveBytes + static_cast<uint64_t>(n), "Storage reserve reached");
                spaceCheckpoint = total + 64 * 1024 * 1024ULL;
            }
            writeAll(output.value, block.data(), static_cast<size_t>(n));
            CC_SHA256_Update(&hash, block.data(), static_cast<CC_LONG>(n));
            written += static_cast<uint64_t>(n); total += static_cast<uint64_t>(n);
            auto now = std::chrono::steady_clock::now();
            if (now - lastProgress >= std::chrono::seconds(10)) {
                fprintf(stderr, "Extracted %.2f GB; fetched %.2f GB over source; completed files %llu\n", static_cast<double>(total) / GB, static_cast<double>(source.fetched) / GB, files);
                fflush(stderr); lastProgress = now;
            }
        }
        require(written == size && fsync(output.value) == 0, "File size or synchronization check failed");
        unsigned char digest[CC_SHA256_DIGEST_LENGTH]; CC_SHA256_Final(digest, &hash);
        char hex[CC_SHA256_DIGEST_LENGTH * 2 + 1];
        for (size_t i = 0; i < sizeof(digest); i++) snprintf(hex + i * 2, 3, "%02x", digest[i]);
        // The validated path is printable ASCII without JSON quotes/backslashes.
        std::string row = "{\"path\":\"" + relative + "\",\"bytes\":" + std::to_string(written) + ",\"sha256\":\"" + hex + "\"}\n";
        writeAll(manifest.value, row.data(), row.size());
        require(fsync(manifest.value) == 0, "Cannot persist manifest");
        files++;
    }
    if (next != ARCHIVE_EOF) throw std::runtime_error(archive_error_string(reader.p) ? archive_error_string(reader.p) : "Archive ended with error");
    require(files > 0 && total == declared && !cancelled && archive_read_has_encrypted_entries(reader.p) == 0, "Archive completion check failed");
    if (source.device) {
        auto metadata = LIBMTP_Get_Filemetadata(source.device, source.object);
        bool stable = metadata && metadata->filesize == source.size && metadata->modificationdate == source.modified;
        if (metadata) LIBMTP_destroy_file_t(metadata);
        require(stable, "Source archive metadata changed during extraction");
    }
    require(archive_read_close(reader.p) == ARCHIVE_OK && fsync(root.value) == 0, "Final decoder/directory check failed");
    require(renameatx_np(parent, staging.c_str(), parent, leaf.c_str(), RENAME_EXCL) == 0, "Cannot commit extraction without replacing existing data");
    printf("{\"extractionCompleted\":true,\"files\":%llu,\"bytes\":%llu,\"sourceBytesFetched\":%llu,\"archiveStoredLocally\":false,\"gameExecuted\":false,\"localFixtureTest\":%s}\n", files, total, source.fetched, localTest ? "true" : "false");
}

int main(int argc, char **argv) {
    std::signal(SIGINT, stop); std::signal(SIGTERM, stop);
    try {
        require(argc == 4 && (!strcmp(argv[1], "--android") || !strcmp(argv[1], "--local-test")), "Usage: extract-android-game --android GTA_ARCHIVE_NAME NEW_DESTINATION | --local-test SMALL_RAR5 NEW_DESTINATION");
        require(archive_version_number() == 3008001, "Requires the inspected libarchive 3.8.1; review other versions before use");
        bool localTest = !strcmp(argv[1], "--local-test");
        // Conformance found that this decoder accepted incorrect stored-file
        // CRCs. Do not expose a full Android transfer until independent entry
        // checksum validation has been implemented and its tests pass.
        require(localTest, "Full Android extraction is disabled: independent checksum validation is not ready");
        fs::path destination = fs::absolute(argv[3]);
        auto parentPath = fs::canonical(destination.parent_path());
        auto leaf = destination.filename().string();
        require(!leaf.empty() && leaf != "." && leaf != "..", "Invalid destination");
        FD parent(open(parentPath.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW));
        require(parent.value >= 0, "Destination parent must already exist");
        struct stat status{};
        require(fstatat(parent.value, leaf.c_str(), &status, AT_SYMLINK_NOFOLLOW) == -1 && errno == ENOENT, "Destination already exists or cannot be checked");
        require(available(parent.value) >= (localTest ? reserveBytes + 64 * 1024 * 1024ULL : 160 * GB), "Free space gate: Android extraction needs 160 GB available; local fixtures need 20 GB reserve");
        Source source;
        if (localTest) {
            source.localFD = open(argv[2], O_RDONLY | O_NOFOLLOW);
            require(source.localFD >= 0 && fstat(source.localFD, &status) == 0 && S_ISREG(status.st_mode) && status.st_size > 0 && status.st_size <= 64 * 1024 * 1024, "Local test input must be a regular RAR5 file no larger than 64 MiB");
            source.size = static_cast<uint64_t>(status.st_size);
        } else openAndroid(source, argv[2]);
        extract(source, parent.value, parentPath, leaf, localTest);
        return 0;
    } catch (const std::exception& error) {
        fprintf(stderr, "TRANSFER STOPPED: %s\n", error.what());
        return 1;
    }
}
