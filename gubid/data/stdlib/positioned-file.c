#ifndef _WIN32
#define _POSIX_C_SOURCE 200809L
#define _FILE_OFFSET_BITS 64
#elif !defined(_WIN32_WINNT)
#define _WIN32_WINNT 0x0602
#endif
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <limits.h>
#include <fcntl.h>
#include <sys/stat.h>
#ifdef _WIN32
#include <windows.h>
#include <io.h>
#include <wchar.h>
#else
#include <unistd.h>
#include <sys/file.h>
#include <sys/types.h>
#endif

typedef struct { const unsigned char *data; size_t length; } gubid_text;
typedef struct { const unsigned char *data; size_t length; } gubid_bytes;
enum { INVALID_UTF8 = 9, NOT_FOUND = 10, EXISTS = 11, IO_ERROR = 12,
       ALLOCATION = 13, INVALID_PATH = 14, BOUNDS = 16, BINARY_FORMAT = 17, RANGE = 18 };

typedef struct handle {
    int64_t id;
    struct handle *next;
} handle;

/* Chained hash table giving constant-time lookup of never-reused ids. */
typedef struct {
    handle **slots;
    size_t size;
    size_t count;
} handle_table;

typedef struct file_handle {
    handle link;
    int fd;
    int locked;
    int writable;
} file_handle;

typedef struct allocation {
    void *data;
    struct allocation *next;
} allocation;

#define BUFFER_NOTES 4

typedef struct byte_buffer {
    handle link;
    size_t length;
    unsigned char *data;
    /* Caller values derived from the content; every write clears them. */
    int64_t notes[BUFFER_NOTES];
} byte_buffer;

static handle_table files;
static allocation *allocations;
static handle_table buffers;
static int64_t next_id = 1;

/* Call before insertion. A failed growth only lengthens the chains. */
static int handle_reserve(handle_table *table) {
    if (table->count < table->size) return 1;
    size_t size = table->size ? table->size * 2 : 64;
    handle **slots = size <= SIZE_MAX / sizeof(*slots) ? calloc(size, sizeof(*slots)) : NULL;
    if (!slots) return table->size != 0;
    for (size_t index = 0; index < table->size; index++) {
        while (table->slots[index]) {
            handle *item = table->slots[index];
            table->slots[index] = item->next;
            item->next = slots[(uint64_t)item->id & (size - 1)];
            slots[(uint64_t)item->id & (size - 1)] = item;
        }
    }
    free(table->slots);
    table->slots = slots;
    table->size = size;
    return 1;
}

static void handle_insert(handle_table *table, handle *item) {
    handle **slot = &table->slots[(uint64_t)item->id & (table->size - 1)];
    item->next = *slot;
    *slot = item;
    table->count++;
}

static handle *handle_find(const handle_table *table, int64_t id) {
    if (!table->size) return NULL;
    handle *item = table->slots[(uint64_t)id & (table->size - 1)];
    while (item && item->id != id) item = item->next;
    return item;
}

static handle *handle_take(handle_table *table, int64_t id) {
    if (!table->size) return NULL;
    handle **link = &table->slots[(uint64_t)id & (table->size - 1)];
    while (*link && (*link)->id != id) link = &(*link)->next;
    handle *item = *link;
    if (item) {
        *link = item->next;
        table->count--;
    }
    return item;
}

/*
 * Notes are also remembered for page contents, so a page copied through larger
 * buffers is recognized again. Only an exact content match returns them.
 */
#define NOTED_PAGE 4096
#define NOTED_PAGES 1024

typedef struct noted_page {
    int64_t notes[BUFFER_NOTES];
    unsigned char data[NOTED_PAGE];
} noted_page;

static noted_page *noted_pages[NOTED_PAGES];

static size_t noted_slot(const unsigned char *data) {
    uint64_t hash = 0;
    for (size_t at = 0; at < NOTED_PAGE; at += sizeof(uint64_t)) {
        uint64_t word;
        memcpy(&word, data + at, sizeof(word));
        hash = (hash ^ word) * UINT64_C(0x9E3779B97F4A7C15);
        hash ^= hash >> 29;
    }
    return (size_t)(hash % NOTED_PAGES);
}

static void recall_notes(byte_buffer *item) {
    if (item->length != NOTED_PAGE) return;
    const noted_page *entry = noted_pages[noted_slot(item->data)];
    if (entry && !memcmp(entry->data, item->data, NOTED_PAGE))
        memcpy(item->notes, entry->notes, sizeof(item->notes));
}

static void remember_notes(const byte_buffer *item) {
    if (item->length != NOTED_PAGE) return;
    noted_page **entry = &noted_pages[noted_slot(item->data)];
    /* Remembering is optional: without memory the page is validated again. */
    if (!*entry && !(*entry = malloc(sizeof(**entry)))) return;
    memcpy((*entry)->notes, item->notes, sizeof(item->notes));
    memcpy((*entry)->data, item->data, NOTED_PAGE);
}

static file_handle *find(int64_t id) {
    return (file_handle *)handle_find(&files, id);
}

static byte_buffer *find_buffer(int64_t id) {
    return (byte_buffer *)handle_find(&buffers, id);
}

static void clear_notes(byte_buffer *item) {
    memset(item->notes, 0, sizeof(item->notes));
}

static int buffer_range(byte_buffer *item, int64_t start, int64_t count) {
    return item && start >= 0 && count >= 0 && (uint64_t)start <= item->length &&
           (uint64_t)count <= item->length - (size_t)start;
}

static int error_code(void) {
    if (errno == ENOENT) return NOT_FOUND;
    if (errno == EEXIST) return EXISTS;
    if (errno == ENOMEM) return ALLOCATION;
    return IO_ERROR;
}

#ifdef _WIN32
static int wide_path(gubid_text text, wchar_t **out) {
    if (!text.length || memchr(text.data, 0, text.length)) return INVALID_PATH;
    if (text.length > INT_MAX) return INVALID_PATH;
    int size = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS,
                                   (const char *)text.data, (int)text.length, NULL, 0);
    if (!size) return INVALID_UTF8;
    if ((size_t)size > SIZE_MAX / sizeof(wchar_t) - 1) return ALLOCATION;
    wchar_t *path = malloc(((size_t)size + 1) * sizeof(wchar_t));
    if (!path) return ALLOCATION;
    if (!MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS,
                             (const char *)text.data, (int)text.length, path, size)) {
        free(path);
        return INVALID_UTF8;
    }
    path[size] = 0;
    *out = path;
    return 0;
}
static int open_path(gubid_text text, int64_t mode, int *out) {
    wchar_t *path;
    int error = wide_path(text, &path);
    if (error) return error;
    int flags = (mode == 0 ? _O_RDONLY : _O_RDWR) | _O_BINARY | _O_NOINHERIT;
    if (mode == 2) flags |= _O_CREAT | _O_EXCL;
    int fd = _wopen(path, flags, _S_IREAD | _S_IWRITE);
    error = fd < 0 ? error_code() : 0;
    free(path);
    if (!error) *out = fd;
    return error;
}
static int close_file(int fd) { return _close(fd); }
static int regular_file(int fd) {
    struct _stat64 info;
    return _fstat64(fd, &info) == 0 && (info.st_mode & _S_IFMT) == _S_IFREG;
}
static int sync_file(int fd) { return _commit(fd); }
static int truncate_file(int fd, int64_t length) { return _chsize_s(fd, length) != 0; }
static int64_t file_size(int fd) {
    struct _stat64 info;
    return _fstat64(fd, &info) == 0 ? info.st_size : -1;
}
static int read_file(int fd, void *data, size_t count, int64_t offset) {
    unsigned int amount = count > INT_MAX ? INT_MAX : (unsigned int)count;
    if (_lseeki64(fd, offset, SEEK_SET) < 0) return -1;
    return _read(fd, data, amount);
}
static int write_file(int fd, const void *data, size_t count, int64_t offset) {
    unsigned int amount = count > INT_MAX ? INT_MAX : (unsigned int)count;
    if (_lseeki64(fd, offset, SEEK_SET) < 0) return -1;
    return _write(fd, data, amount);
}
static int lock_file(int fd, int mode) {
    OVERLAPPED offset = {0};
    DWORD flags = LOCKFILE_FAIL_IMMEDIATELY | (mode == 2 ? LOCKFILE_EXCLUSIVE_LOCK : 0);
    return !LockFileEx((HANDLE)_get_osfhandle(fd), flags, 0, MAXDWORD, MAXDWORD, &offset);
}
static int unlock_file(int fd) {
    OVERLAPPED offset = {0};
    return !UnlockFileEx((HANDLE)_get_osfhandle(fd), 0, MAXDWORD, MAXDWORD, &offset);
}
#else
static int open_path(gubid_text text, int64_t mode, int *out) {
    if (!text.length || memchr(text.data, 0, text.length)) return INVALID_PATH;
    if (text.length == SIZE_MAX) return ALLOCATION;
    char *path = malloc(text.length + 1);
    if (!path) return ALLOCATION;
    memcpy(path, text.data, text.length);
    path[text.length] = 0;
    int flags = mode == 0 ? O_RDONLY : O_RDWR;
    if (mode == 2) flags |= O_CREAT | O_EXCL;
    int fd = open(path, flags, 0666);
    int error = fd < 0 ? error_code() : 0;
    if (!error && fcntl(fd, F_SETFD, FD_CLOEXEC) < 0) {
        close(fd);
        error = IO_ERROR;
    }
    free(path);
    if (!error) *out = fd;
    return error;
}
static int close_file(int fd) { return close(fd); }
static int regular_file(int fd) {
    struct stat info;
    return fstat(fd, &info) == 0 && S_ISREG(info.st_mode);
}
static int sync_file(int fd) { return fsync(fd); }
static int truncate_file(int fd, int64_t length) {
    off_t value = (off_t)length;
    return (int64_t)value != length || ftruncate(fd, value);
}
static int64_t file_size(int fd) {
    struct stat info;
    if (fstat(fd, &info) || info.st_size < 0 || (uintmax_t)info.st_size > INT64_MAX) return -1;
    return (int64_t)info.st_size;
}
static int read_file(int fd, void *data, size_t count, int64_t offset) {
    size_t amount = count > INT_MAX ? INT_MAX : count;
    off_t position = (off_t)offset;
    if ((int64_t)position != offset) return -1;
    ssize_t value;
    do { value = pread(fd, data, amount, position); } while (value < 0 && errno == EINTR);
    return (int)value;
}
static int write_file(int fd, const void *data, size_t count, int64_t offset) {
    size_t amount = count > INT_MAX ? INT_MAX : count;
    off_t position = (off_t)offset;
    if ((int64_t)position != offset) return -1;
    ssize_t value;
    do { value = pwrite(fd, data, amount, position); } while (value < 0 && errno == EINTR);
    return (int)value;
}
static int lock_file(int fd, int mode) {
    return flock(fd, (mode == 2 ? LOCK_EX : LOCK_SH) | LOCK_NB);
}
static int unlock_file(int fd) { return flock(fd, LOCK_UN); }
#endif

void gubid_positioned_file_cleanup(void) {
    for (size_t index = 0; index < files.size; index++) {
        while (files.slots[index]) {
            file_handle *item = (file_handle *)files.slots[index];
            files.slots[index] = item->link.next;
            close_file(item->fd);
            free(item);
        }
    }
    free(files.slots);
    files = (handle_table){0};
    while (allocations) {
        allocation *item = allocations;
        allocations = item->next;
        free(item->data);
        free(item);
    }
    for (size_t index = 0; index < buffers.size; index++) {
        while (buffers.slots[index]) {
            byte_buffer *item = (byte_buffer *)buffers.slots[index];
            buffers.slots[index] = item->link.next;
            free(item->data);
            free(item);
        }
    }
    free(buffers.slots);
    buffers = (handle_table){0};
}

int64_t gubid_lib_6_fn_1(gubid_text path, int64_t mode, int64_t *result) {
    if (mode < 0 || mode > 2 || !next_id) return RANGE;
    if (!handle_reserve(&files)) return ALLOCATION;
    file_handle *item = malloc(sizeof(*item));
    if (!item) return ALLOCATION;
    int error = open_path(path, mode, &item->fd);
    if (error) { free(item); return error; }
    if (!regular_file(item->fd)) {
        close_file(item->fd);
        free(item);
        return IO_ERROR;
    }
    item->link.id = next_id;
    next_id = next_id == INT64_MAX ? 0 : next_id + 1;
    item->locked = 0;
    item->writable = mode != 0;
    handle_insert(&files, &item->link);
    *result = item->link.id;
    return 0;
}

int64_t gubid_lib_6_fn_2(int64_t id, int64_t *result) {
    file_handle *item = (file_handle *)handle_take(&files, id);
    if (!item) return BOUNDS;
    int error = close_file(item->fd) ? IO_ERROR : 0;
    free(item);
    if (!error) *result = 0;
    return error;
}

int64_t gubid_lib_6_fn_3(int64_t id, int64_t offset, int64_t count, gubid_bytes *result) {
    file_handle *item = find(id);
    if (!item || offset < 0 || count < 0 || (uint64_t)count > SIZE_MAX ||
        count > INT64_MAX - offset) return BOUNDS;
    allocation *allocation = malloc(sizeof(*allocation));
    if (!allocation) return ALLOCATION;
    unsigned char *data = malloc(count ? (size_t)count : 1);
    if (!data) { free(allocation); return ALLOCATION; }
    int error = 0;
    size_t used = 0;
    while (!error && used < (size_t)count) {
        int n = read_file(item->fd, data + used, (size_t)count - used, offset + (int64_t)used);
        if (n < 0) error = IO_ERROR;
        else if (!n) error = BOUNDS;
        else used += (size_t)n;
    }
    if (error) { free(data); free(allocation); return error; }
    allocation->data = data;
    allocation->next = allocations;
    allocations = allocation;
    result->data = data;
    result->length = (size_t)count;
    return 0;
}

int64_t gubid_lib_6_fn_4(int64_t id, int64_t offset, gubid_bytes data, int64_t *result) {
    file_handle *item = find(id);
    if (!item || offset < 0 || data.length > (uint64_t)(INT64_MAX - offset)) return BOUNDS;
    if (!item->writable) return IO_ERROR;
    size_t used = 0;
    while (used < data.length) {
        int n = write_file(item->fd, data.data + used, data.length - used, offset + (int64_t)used);
        if (n <= 0) return IO_ERROR;
        used += (size_t)n;
    }
    *result = 0;
    return 0;
}

int64_t gubid_lib_6_fn_5(int64_t id, int64_t *result) {
    file_handle *item = find(id);
    if (!item) return BOUNDS;
    int64_t size = file_size(item->fd);
    if (size < 0) return IO_ERROR;
    *result = size;
    return 0;
}

int64_t gubid_lib_6_fn_6(int64_t id, int64_t length, int64_t *result) {
    file_handle *item = find(id);
    if (!item || length < 0) return BOUNDS;
    if (truncate_file(item->fd, length)) return IO_ERROR;
    *result = 0;
    return 0;
}

int64_t gubid_lib_6_fn_7(int64_t id, int64_t *result) {
    file_handle *item = find(id);
    if (!item) return BOUNDS;
    if (sync_file(item->fd)) return IO_ERROR;
    *result = 0;
    return 0;
}

int64_t gubid_lib_6_fn_8(int64_t id, int64_t mode, int64_t *result) {
    file_handle *item = find(id);
    if (!item) return BOUNDS;
    if (mode != 1 && mode != 2) return RANGE;
    if (item->locked || lock_file(item->fd, (int)mode)) return IO_ERROR;
    item->locked = (int)mode;
    *result = 0;
    return 0;
}

int64_t gubid_lib_6_fn_9(int64_t id, int64_t *result) {
    file_handle *item = find(id);
    if (!item) return BOUNDS;
    if (!item->locked || unlock_file(item->fd)) return IO_ERROR;
    item->locked = 0;
    *result = 0;
    return 0;
}

int64_t gubid_lib_6_fn_10(int64_t length, int64_t *result) {
    if (length < 0 || (uint64_t)length > SIZE_MAX || !next_id) return RANGE;
    if (!handle_reserve(&buffers)) return ALLOCATION;
    byte_buffer *item = malloc(sizeof(*item));
    if (!item) return ALLOCATION;
    item->length = (size_t)length;
    item->data = calloc(item->length ? item->length : 1, 1);
    if (!item->data) { free(item); return ALLOCATION; }
    clear_notes(item);
    item->link.id = next_id;
    next_id = next_id == INT64_MAX ? 0 : next_id + 1;
    handle_insert(&buffers, &item->link);
    *result = item->link.id;
    return 0;
}

int64_t gubid_lib_6_fn_11(int64_t id, int64_t *result) {
    byte_buffer *item = find_buffer(id);
    if (!item) return BOUNDS;
    *result = (int64_t)item->length;
    return 0;
}

int64_t gubid_lib_6_fn_12(int64_t id, int64_t index, int64_t *result) {
    byte_buffer *item = find_buffer(id);
    if (!buffer_range(item, index, 1)) return BOUNDS;
    *result = item->data[(size_t)index];
    return 0;
}

int64_t gubid_positioned_buffer_read(int64_t id, int64_t start, int64_t count,
                                     unsigned char *destination) {
    byte_buffer *item = find_buffer(id);
    if (!buffer_range(item, start, count) || (count && !destination)) return BOUNDS;
    if (count) memcpy(destination, item->data + (size_t)start, (size_t)count);
    return 0;
}

int64_t gubid_lib_6_fn_13(int64_t id, int64_t index, int64_t value, int64_t *result) {
    byte_buffer *item = find_buffer(id);
    if (!buffer_range(item, index, 1)) return BOUNDS;
    if (value < 0 || value > 255) return RANGE;
    clear_notes(item);
    item->data[(size_t)index] = (unsigned char)value;
    *result = 0;
    return 0;
}

int64_t gubid_lib_6_fn_14(int64_t id, int64_t start, int64_t count,
                          int64_t value, int64_t *result) {
    byte_buffer *item = find_buffer(id);
    if (!buffer_range(item, start, count)) return BOUNDS;
    if (value < 0 || value > 255) return RANGE;
    clear_notes(item);
    if (count) memset(item->data + (size_t)start, (int)value, (size_t)count);
    *result = 0;
    return 0;
}

int64_t gubid_lib_6_fn_15(int64_t source, int64_t source_start, int64_t destination,
                          int64_t destination_start, int64_t count, int64_t *result) {
    byte_buffer *src = find_buffer(source), *dst = find_buffer(destination);
    if (!buffer_range(src, source_start, count) || !buffer_range(dst, destination_start, count))
        return BOUNDS;
    int whole = source_start == 0 && destination_start == 0 &&
                (size_t)count == src->length && (size_t)count == dst->length;
    if (dst != src || !whole) clear_notes(dst);
    if (count) memmove(dst->data + (size_t)destination_start, src->data + (size_t)source_start,
                       (size_t)count);
    if (whole && dst != src) memcpy(dst->notes, src->notes, sizeof(dst->notes));
    *result = 0;
    return 0;
}

int64_t gubid_lib_6_fn_16(int64_t id, int64_t length, int64_t *result) {
    byte_buffer *item = find_buffer(id);
    if (!item) return BOUNDS;
    if (length < 0 || (uint64_t)length > SIZE_MAX) return RANGE;
    size_t size = (size_t)length;
    unsigned char *data = realloc(item->data, size ? size : 1);
    if (!data) return ALLOCATION;
    if (size > item->length) memset(data + item->length, 0, size - item->length);
    clear_notes(item);
    item->data = data;
    item->length = size;
    *result = 0;
    return 0;
}

int64_t gubid_lib_6_fn_17(int64_t id, int64_t *result) {
    byte_buffer *item = (byte_buffer *)handle_take(&buffers, id);
    if (!item) return BOUNDS;
    free(item->data);
    free(item);
    *result = 0;
    return 0;
}

int64_t gubid_lib_6_fn_18(int64_t file, int64_t offset, int64_t buffer,
                          int64_t start, int64_t count, int64_t *result) {
    file_handle *file_item = find(file);
    byte_buffer *item = find_buffer(buffer);
    if (!file_item || !buffer_range(item, start, count) ||
        offset < 0 || count > INT64_MAX - offset) return BOUNDS;
    clear_notes(item);
    size_t used = 0;
    while (used < (size_t)count) {
        int n = read_file(file_item->fd, item->data + (size_t)start + used,
                          (size_t)count - used, offset + (int64_t)used);
        if (n < 0) return IO_ERROR;
        if (!n) return BOUNDS;
        used += (size_t)n;
    }
    *result = 0;
    return 0;
}

int64_t gubid_lib_6_fn_19(int64_t file, int64_t offset, int64_t buffer,
                          int64_t start, int64_t count, int64_t *result) {
    file_handle *file_item = find(file);
    byte_buffer *item = find_buffer(buffer);
    if (!file_item || !buffer_range(item, start, count) ||
        offset < 0 || count > INT64_MAX - offset) return BOUNDS;
    if (!file_item->writable) return IO_ERROR;
    size_t used = 0;
    while (used < (size_t)count) {
        int n = write_file(file_item->fd, item->data + (size_t)start + used,
                           (size_t)count - used, offset + (int64_t)used);
        if (n <= 0) return IO_ERROR;
        used += (size_t)n;
    }
    *result = 0;
    return 0;
}

int64_t gubid_lib_6_fn_20(int64_t buffer, int64_t start, gubid_bytes data, int64_t *result) {
    byte_buffer *item = find_buffer(buffer);
    if (data.length > INT64_MAX || !buffer_range(item, start, (int64_t)data.length)) return BOUNDS;
    clear_notes(item);
    if (data.length) memcpy(item->data + (size_t)start, data.data, data.length);
    *result = 0;
    return 0;
}

int64_t gubid_lib_6_fn_26(int64_t buffer, int64_t kind, int64_t *result) {
    byte_buffer *item = find_buffer(buffer);
    if (!item || kind < 0 || kind >= BUFFER_NOTES) return BOUNDS;
    if (!item->notes[(size_t)kind]) recall_notes(item);
    *result = item->notes[(size_t)kind];
    return 0;
}

int64_t gubid_lib_6_fn_27(int64_t buffer, int64_t kind, int64_t value, int64_t *result) {
    byte_buffer *item = find_buffer(buffer);
    if (!item || kind < 0 || kind >= BUFFER_NOTES) return BOUNDS;
    if (value < 0) return RANGE;
    item->notes[(size_t)kind] = value;
    remember_notes(item);
    *result = 0;
    return 0;
}

int64_t gubid_lib_6_fn_28(int64_t buffer, int64_t offset, int64_t *result) {
    byte_buffer *item = find_buffer(buffer);
    if (!buffer_range(item, offset, 8)) return BOUNDS;
    const unsigned char *bytes = item->data + (size_t)offset;
    if (bytes[7] >= 128) return BINARY_FORMAT;
    uint64_t value = 0;
    for (int index = 7; index >= 0; index--) value = value << 8 | bytes[index];
    *result = (int64_t)value;
    return 0;
}

int64_t gubid_lib_6_fn_21(int64_t id, int64_t *result) {
    file_handle *item = find(id);
    if (!item) return BOUNDS;
    *result = item->locked;
    return 0;
}

#ifndef _WIN32
static int copy_publication_path(gubid_text text, int name, char **out) {
    if (!text.length || memchr(text.data, 0, text.length)) return INVALID_PATH;
    if (text.length == SIZE_MAX) return ALLOCATION;
    if (name && (memchr(text.data, '/', text.length) || memchr(text.data, '\\', text.length) ||
                 (text.length == 1 && text.data[0] == '.') ||
                 (text.length == 2 && text.data[0] == '.' && text.data[1] == '.')))
        return INVALID_PATH;
    char *copy = malloc(text.length + 1);
    if (!copy) return ALLOCATION;
    memcpy(copy, text.data, text.length);
    copy[text.length] = 0;
    *out = copy;
    return 0;
}

static int checked_journal_names(file_handle *db, file_handle *item, gubid_text directory,
                                 gubid_text database_name, gubid_text journal_name,
                                 int *directory_fd, char **name) {
    char *dir = NULL, *db_name = NULL, *src = NULL;
    int error = copy_publication_path(directory, 0, &dir);
    if (!error) error = copy_publication_path(database_name, 1, &db_name);
    if (!error) error = copy_publication_path(journal_name, 1, &src);
    int fd = -1;
    if (!error) {
        fd = open(dir, O_RDONLY);
        if (fd < 0) error = error_code();
    }
    struct stat folder, opened, named, db_opened, db_named;
    if (!error && (fcntl(fd, F_SETFD, FD_CLOEXEC) || fstat(fd, &folder) ||
                   !S_ISDIR(folder.st_mode) || fstat(item->fd, &opened) ||
                   fstat(db->fd, &db_opened)))
        error = IO_ERROR;
    if (!error && fstatat(fd, db_name, &db_named, AT_SYMLINK_NOFOLLOW)) error = error_code();
    if (!error && (!S_ISREG(db_named.st_mode) || db_opened.st_dev != db_named.st_dev ||
                   db_opened.st_ino != db_named.st_ino ||
                   (db_opened.st_dev == opened.st_dev && db_opened.st_ino == opened.st_ino)))
        error = IO_ERROR;
    if (!error && fstatat(fd, src, &named, AT_SYMLINK_NOFOLLOW)) error = error_code();
    if (!error && (!S_ISREG(named.st_mode) || opened.st_dev != named.st_dev ||
                   opened.st_ino != named.st_ino))
        error = IO_ERROR;
    free(dir);
    free(db_name);
    if (error) {
        if (fd >= 0) close(fd);
        free(src);
        return error;
    }
    *directory_fd = fd;
    *name = src;
    return 0;
}
#endif

#if defined(_WIN32) || defined(GUBID_TEST_WINDOWS_COMPONENT)
static int safe_windows_component(gubid_text name) {
    if (!name.length || name.data[name.length - 1] == '.') return 0;
    size_t start = name.data[0] == '.' ? 1 : 0;
    if (start == name.length || name.data[start] == '.') return 0;
    size_t base = start;
    while (base < name.length && name.data[base] != '.') base++;
    for (size_t i = 0; i < name.length; i++) {
        unsigned char c = name.data[i];
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
              (c >= '0' && c <= '9') || c == '-' || c == '_' || c == '.'))
            return 0;
    }
    char prefix[5] = {0};
    if (base - start <= 4) {
        for (size_t i = 0; i < base - start; i++) {
            unsigned char c = name.data[start + i];
            prefix[i] = (char)(c >= 'a' && c <= 'z' ? c - 'a' + 'A' : c);
        }
        if (!strcmp(prefix, "CON") || !strcmp(prefix, "PRN") ||
            !strcmp(prefix, "AUX") || !strcmp(prefix, "NUL") ||
            (base - start == 4 && (!strncmp(prefix, "COM", 3) || !strncmp(prefix, "LPT", 3)) &&
             prefix[3] >= '1' && prefix[3] <= '9'))
            return 0;
    }
    return 1;
}
#endif

#ifdef _WIN32
static int windows_join(const wchar_t *directory, gubid_text name, wchar_t **out) {
    if (!safe_windows_component(name)) return INVALID_PATH;
    size_t length = wcslen(directory);
    if (!length || directory[length - 1] == L':') return INVALID_PATH;
    int separator = directory[length - 1] != L'\\' && directory[length - 1] != L'/';
    if (name.length > SIZE_MAX / sizeof(wchar_t) - 2 ||
        length > SIZE_MAX / sizeof(wchar_t) - name.length - 2) return ALLOCATION;
    wchar_t *path = malloc((length + separator + name.length + 1) * sizeof(wchar_t));
    if (!path) return ALLOCATION;
    memcpy(path, directory, length * sizeof(wchar_t));
    if (separator) path[length++] = L'\\';
    for (size_t i = 0; i < name.length; i++) path[length + i] = name.data[i];
    path[length + name.length] = 0;
    *out = path;
    return 0;
}

static int windows_absent_journal(file_handle *db, gubid_text directory,
                                  gubid_text database_name, gubid_text journal_name) {
    wchar_t *dir = NULL, *db_path = NULL, *journal_path = NULL;
    HANDLE folder = INVALID_HANDLE_VALUE, named = INVALID_HANDLE_VALUE;
    int error = wide_path(directory, &dir);
    if (!error) error = windows_join(dir, database_name, &db_path);
    if (!error) error = windows_join(dir, journal_name, &journal_path);
    if (!error) {
        folder = CreateFileW(dir, 0, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                             NULL, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, NULL);
        if (folder == INVALID_HANDLE_VALUE) error = IO_ERROR;
    }
    BY_HANDLE_FILE_INFORMATION folder_info, named_info;
    FILE_ID_INFO opened_id, named_id;
    if (!error && (!GetFileInformationByHandle(folder, &folder_info) ||
                   !(folder_info.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) ||
                   !GetFileInformationByHandleEx((HANDLE)_get_osfhandle(db->fd), FileIdInfo,
                                                 &opened_id, sizeof(opened_id))))
        error = IO_ERROR;
    if (!error) {
        named = CreateFileW(db_path, 0, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                            NULL, OPEN_EXISTING,
                            FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS, NULL);
        if (named == INVALID_HANDLE_VALUE)
            error = GetLastError() == ERROR_FILE_NOT_FOUND ? NOT_FOUND : IO_ERROR;
    }
    if (!error && (!GetFileInformationByHandle(named, &named_info) ||
                   !GetFileInformationByHandleEx(named, FileIdInfo, &named_id, sizeof(named_id)) ||
                   (named_info.dwFileAttributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT)) ||
                   named_id.VolumeSerialNumber != opened_id.VolumeSerialNumber ||
                   memcmp(named_id.FileId.Identifier, opened_id.FileId.Identifier,
                          sizeof(named_id.FileId.Identifier))))
        error = IO_ERROR;
    if (!error) {
        DWORD attributes = GetFileAttributesW(journal_path);
        if (attributes != INVALID_FILE_ATTRIBUTES || GetLastError() != ERROR_FILE_NOT_FOUND)
            error = IO_ERROR;
    }
    if (named != INVALID_HANDLE_VALUE && !CloseHandle(named) && !error) error = IO_ERROR;
    if (folder != INVALID_HANDLE_VALUE && !CloseHandle(folder) && !error) error = IO_ERROR;
    free(dir);
    free(db_path);
    free(journal_path);
    return error;
}
#endif

static int checked_journal_handles(int64_t database, int64_t journal,
                                   file_handle **db, file_handle **item) {
    *db = find(database);
    *item = find(journal);
    if (!*db || !*item) return BOUNDS;
    if (!(*db)->writable || (*db)->locked != 2 ||
        !(*item)->writable || (*item)->locked != 2 || *db == *item)
        return IO_ERROR;
    return 0;
}

int64_t gubid_lib_6_fn_22(int64_t database, int64_t journal, gubid_text directory,
                          gubid_text database_name, gubid_text temporary,
                          gubid_text published, int64_t *result) {
    file_handle *db, *item;
    int error = checked_journal_handles(database, journal, &db, &item);
    if (error) return error;
#ifdef _WIN32
    (void)directory;
    (void)database_name;
    (void)temporary;
    (void)published;
    (void)result;
    return IO_ERROR;
#else
    char *src = NULL, *dst = NULL;
    int fd = -1;
    error = copy_publication_path(published, 1, &dst);
    if (!error) error = checked_journal_names(db, item, directory, database_name, temporary, &fd, &src);
    if (!error && fsync(item->fd)) error = IO_ERROR;
    if (!error && linkat(fd, src, fd, dst, 0)) error = error_code();
    if (!error && unlinkat(fd, src, 0)) error = IO_ERROR;
    if (!error && fsync(fd)) error = IO_ERROR;
    if (fd >= 0 && close(fd) && !error) error = IO_ERROR;
    free(src);
    free(dst);
    if (!error) *result = 0;
    return error;
#endif
}

static int64_t checked_journal_operation(int64_t database, int64_t journal, gubid_text directory,
                                         gubid_text database_name, gubid_text journal_name,
                                         int remove, int64_t *result) {
    file_handle *db, *item;
    int error = checked_journal_handles(database, journal, &db, &item);
    if (error) return error;
#ifdef _WIN32
    (void)directory;
    (void)database_name;
    (void)journal_name;
    (void)remove;
    (void)result;
    return IO_ERROR;
#else
    char *name = NULL;
    int fd = -1;
    error = checked_journal_names(db, item, directory, database_name, journal_name, &fd, &name);
    if (!error && remove && unlinkat(fd, name, 0)) error = error_code();
    if (!error && remove && fsync(fd)) error = IO_ERROR;
    if (fd >= 0 && close(fd) && !error) error = IO_ERROR;
    free(name);
    if (!error) *result = 0;
    return error;
#endif
}

int64_t gubid_lib_6_fn_23(int64_t database, int64_t journal, gubid_text directory,
                          gubid_text database_name, gubid_text journal_name, int64_t *result) {
    return checked_journal_operation(database, journal, directory, database_name, journal_name, 0, result);
}

int64_t gubid_lib_6_fn_24(int64_t database, int64_t journal, gubid_text directory,
                          gubid_text database_name, gubid_text journal_name, int64_t *result) {
    return checked_journal_operation(database, journal, directory, database_name, journal_name, 1, result);
}

int64_t gubid_lib_6_fn_25(int64_t database, gubid_text directory, gubid_text database_name,
                          gubid_text journal_name, int64_t *result) {
    file_handle *db = find(database);
    if (!db) return BOUNDS;
    if (!db->writable || db->locked != 2) return IO_ERROR;
#ifdef _WIN32
    int error = windows_absent_journal(db, directory, database_name, journal_name);
    if (!error) *result = 0;
    return error;
#elif !defined(O_NOFOLLOW)
    (void)directory;
    (void)database_name;
    (void)journal_name;
    (void)result;
    return IO_ERROR;
#else
    char *dir = NULL, *db_name = NULL, *name = NULL;
    int error = copy_publication_path(directory, 0, &dir);
    if (!error) error = copy_publication_path(database_name, 1, &db_name);
    if (!error) error = copy_publication_path(journal_name, 1, &name);
    int dir_fd = -1, fd = -1, absent = 0;
    if (!error) {
        dir_fd = open(dir, O_RDONLY);
        if (dir_fd < 0) error = error_code();
    }
    struct stat folder, db_opened, db_named, journal_named, journal_opened;
    if (!error && (fcntl(dir_fd, F_SETFD, FD_CLOEXEC) || fstat(dir_fd, &folder) ||
                   !S_ISDIR(folder.st_mode) || fstat(db->fd, &db_opened)))
        error = IO_ERROR;
    if (!error && fstatat(dir_fd, db_name, &db_named, AT_SYMLINK_NOFOLLOW)) error = error_code();
    if (!error && (!S_ISREG(db_named.st_mode) || db_opened.st_dev != db_named.st_dev ||
                   db_opened.st_ino != db_named.st_ino))
        error = IO_ERROR;
    if (!error && fstatat(dir_fd, name, &journal_named, AT_SYMLINK_NOFOLLOW)) {
        if (errno == ENOENT) absent = 1;
        else error = error_code();
    }
    if (!error && !absent && !S_ISREG(journal_named.st_mode)) error = IO_ERROR;
    if (!error && !absent) {
        fd = openat(dir_fd, name, O_RDWR | O_NONBLOCK | O_NOFOLLOW);
        if (fd < 0) error = error_code();
    }
    if (!error && !absent &&
        (fcntl(fd, F_SETFD, FD_CLOEXEC) || fstat(fd, &journal_opened) ||
         !S_ISREG(journal_opened.st_mode) ||
         journal_opened.st_dev != journal_named.st_dev ||
         journal_opened.st_ino != journal_named.st_ino ||
         (journal_opened.st_dev == db_opened.st_dev && journal_opened.st_ino == db_opened.st_ino) ||
         lock_file(fd, 2)))
        error = IO_ERROR;
    if (dir_fd >= 0 && close(dir_fd) && !error) error = IO_ERROR;
    free(dir);
    free(db_name);
    free(name);
    file_handle *item = NULL;
    if (!error && !absent) {
        if (!next_id) error = RANGE;
        else if (!handle_reserve(&files) || !(item = malloc(sizeof(*item)))) error = ALLOCATION;
    }
    if (error) {
        if (fd >= 0) close_file(fd);
        return error;
    }
    if (absent) {
        *result = 0;
        return 0;
    }
    item->link.id = next_id;
    next_id = next_id == INT64_MAX ? 0 : next_id + 1;
    item->fd = fd;
    item->locked = 2;
    item->writable = 1;
    handle_insert(&files, &item->link);
    *result = item->link.id;
    return 0;
#endif
}
