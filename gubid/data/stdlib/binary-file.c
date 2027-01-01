#ifndef _WIN32
#define _POSIX_C_SOURCE 200809L
#define _FILE_OFFSET_BITS 64
#endif
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <fcntl.h>
#include <sys/stat.h>
#ifdef _WIN32
#include <windows.h>
#include <io.h>
#include <wchar.h>
#else
#include <unistd.h>
#include <sys/types.h>
#endif
#ifdef __wasi__
#define getpid() 1 /* WASI has no process numbers; O_EXCL still keeps names apart */
#endif

typedef struct { const unsigned char *data; size_t length; } gubid_text;
typedef struct { const unsigned char *data; size_t length; } gubid_bytes;
enum { INVALID_UTF8 = 9, NOT_FOUND = 10, EXISTS = 11, IO_ERROR = 12,
       ALLOCATION = 13, INVALID_PATH = 14, BOUNDS = 16, RANGE = 18 };

typedef struct allocation {
    void *data;
    struct allocation *next;
} allocation;
/* Each thread of a program with tasks has its own. */
#ifndef GUBID_THREAD
#ifdef _MSC_VER
#define GUBID_THREAD __declspec(thread)
#else
#define GUBID_THREAD __thread
#endif
#endif
#if defined(__MINGW32__) && !defined(__clang__)
/* MinGW GCC keeps __thread data through libwinpthread-1.dll, so Windows keeps it here. */
static void WINAPI gubid_thread_free(void *block) { free(block); }
static void *gubid_thread_block(volatile LONG *slot, size_t size, const void *initial) {
    DWORD last = GetLastError();
    LONG index = InterlockedCompareExchange(slot, 0, 0);
    if (!index) {
        DWORD made = FlsAlloc(gubid_thread_free);
        if (made == FLS_OUT_OF_INDEXES) abort();
        index = InterlockedCompareExchange(slot, (LONG)made + 1, 0);
        if (index) FlsFree(made);
        else index = (LONG)made + 1;
    }
    void *block = FlsGetValue((DWORD)index - 1);
    if (!block) {
        block = calloc(1, size);
        if (!block || !FlsSetValue((DWORD)index - 1, block)) abort();
        if (initial) memcpy(block, initial, size);
    }
    SetLastError(last);
    return block;
}
static volatile LONG allocations_slot;
#define allocations (*(allocation **)gubid_thread_block(&allocations_slot, sizeof(allocation *), NULL))
#else
static GUBID_THREAD allocation *allocations;
#endif

void gubid_binary_file_cleanup(void) {
    while (allocations) {
        allocation *next = allocations->next;
        free(allocations->data);
        free(allocations);
        allocations = next;
    }
}

static int remember(unsigned char *data, size_t length, gubid_bytes *result) {
    allocation *item = malloc(sizeof(*item));
    if (!item) { free(data); return ALLOCATION; }
    item->data = data;
    item->next = allocations;
    allocations = item;
    result->data = data;
    result->length = length;
    return 0;
}

static int io_error(void) {
    if (errno == ENOENT) return NOT_FOUND;
    if (errno == EEXIST) return EXISTS;
    if (errno == ENOMEM) return ALLOCATION;
    return IO_ERROR;
}

#ifdef _WIN32
typedef wchar_t path_char;
static int path_from_text(gubid_text text, path_char **out) {
    if (!text.length || memchr(text.data, 0, text.length)) return INVALID_PATH;
    if (text.length > INT32_MAX) return IO_ERROR;
    int size = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS,
                                   (const char *)text.data, (int)text.length, NULL, 0);
    if (!size) return INVALID_UTF8;
    if ((size_t)size > SIZE_MAX / sizeof(path_char) - 1) return ALLOCATION;
    path_char *path = malloc(((size_t)size + 1) * sizeof(path_char));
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
static FILE *open_read(const path_char *path) { return _wfopen(path, L"rb"); }
static int open_create(const path_char *path) {
    return _wopen(path, _O_WRONLY | _O_CREAT | _O_EXCL | _O_BINARY, _S_IREAD | _S_IWRITE);
}
static FILE *open_fd(int fd) { return _fdopen(fd, "wb"); }
static void close_fd(int fd) { _close(fd); }
static int sync_file(FILE *file) { return _commit(_fileno(file)); }
static void remove_path(const path_char *path) { _wremove(path); }
static int replace_path(const path_char *from, const path_char *to) {
    return MoveFileExW(from, to, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) ? 0 : IO_ERROR;
}
static int open_temporary(const path_char *path, path_char **name) {
    size_t len = wcslen(path);
    if (len > SIZE_MAX / sizeof(path_char) - 80) { errno = ENOMEM; return -1; }
    path_char *tmp = malloc((len + 80) * sizeof(path_char));
    if (!tmp) { errno = ENOMEM; return -1; }
    for (unsigned int i = 0; i < 1000; i++) {
        swprintf(tmp, len + 80, L"%ls.gubid-%lu-%u", path,
                 (unsigned long)GetCurrentProcessId(), i);
        int fd = open_create(tmp);
        if (fd >= 0) { *name = tmp; return fd; }
        if (errno != EEXIST) break;
    }
    free(tmp);
    return -1;
}
static int seek_file(FILE *file, int64_t offset, int origin) {
    return _fseeki64(file, offset, origin);
}
static int64_t tell_file(FILE *file) { return _ftelli64(file); }
#else
typedef char path_char;
static int path_from_text(gubid_text text, path_char **out) {
    if (!text.length || memchr(text.data, 0, text.length)) return INVALID_PATH;
    if (text.length == SIZE_MAX) return ALLOCATION;
    path_char *path = malloc(text.length + 1);
    if (!path) return ALLOCATION;
    memcpy(path, text.data, text.length);
    path[text.length] = 0;
    *out = path;
    return 0;
}
static FILE *open_read(const path_char *path) { return fopen(path, "rb"); }
static int open_create(const path_char *path) {
    return open(path, O_WRONLY | O_CREAT | O_EXCL, 0666);
}
static FILE *open_fd(int fd) { return fdopen(fd, "wb"); }
static void close_fd(int fd) { close(fd); }
static int sync_file(FILE *file) { return fsync(fileno(file)); }
static void remove_path(const path_char *path) { unlink(path); }
static int replace_path(const path_char *from, const path_char *to) {
    return rename(from, to) == 0 ? 0 : io_error();
}
/* A new file gets the usual permissions and a replacement keeps those of the old file. */
static int open_temporary(const path_char *path, path_char **name) {
    size_t len = strlen(path);
    if (len > SIZE_MAX - 80) { errno = ENOMEM; return -1; }
    path_char *tmp = malloc(len + 80);
    if (!tmp) { errno = ENOMEM; return -1; }
    struct stat status;
    int old = stat(path, &status) == 0;
    for (unsigned int i = 0; i < 1000; i++) {
        snprintf(tmp, len + 80, "%s.gubid-%lu-%u", path, (unsigned long)getpid(), i);
        int fd = open(tmp, O_WRONLY | O_CREAT | O_EXCL, old ? 0600 : 0666);
        if (fd >= 0) {
            if (old) (void)fchmod(fd, status.st_mode & 0777);
            *name = tmp;
            return fd;
        }
        if (errno != EEXIST) break;
    }
    free(tmp);
    return -1;
}
static int seek_file(FILE *file, int64_t offset, int origin) {
    off_t value = (off_t)offset;
    if ((int64_t)value != offset) return -1;
    return fseeko(file, value, origin);
}
static int64_t tell_file(FILE *file) {
    off_t value = ftello(file);
    if (value < 0 || (uintmax_t)value > INT64_MAX) return -1;
    return (int64_t)value;
}
#endif

static int open_input(gubid_text text, FILE **out) {
    path_char *path;
    int error = path_from_text(text, &path);
    if (error) return error;
    FILE *file = open_read(path);
    if (!file) { error = io_error(); free(path); return error; }
    free(path);
    *out = file;
    return 0;
}

int64_t gubid_lib_4_fn_1(gubid_text path, gubid_bytes *result) {
    FILE *file;
    int error = open_input(path, &file);
    if (error) return error;
    size_t length = 0, capacity = 4096;
    unsigned char *data = malloc(capacity);
    if (!data) { fclose(file); return ALLOCATION; }
    for (;;) {
        if (length == capacity) {
            if (capacity > SIZE_MAX / 2) { error = ALLOCATION; break; }
            capacity *= 2;
            unsigned char *grown = realloc(data, capacity);
            if (!grown) { error = ALLOCATION; break; }
            data = grown;
        }
        size_t count = fread(data + length, 1, capacity - length, file);
        length += count;
        if (ferror(file)) { error = IO_ERROR; break; }
        if (feof(file)) break;
    }
    if (fclose(file) != 0 && !error) error = IO_ERROR;
    if (error) { free(data); return error; }
    return remember(data, length, result);
}

static int64_t write_bytes(gubid_text path_text, gubid_bytes bytes, int replace, int64_t *result) {
    path_char *path, *temporary = NULL;
    int error = path_from_text(path_text, &path);
    if (error) return error;
    int fd = replace ? open_temporary(path, &temporary) : open_create(path);
    if (fd < 0) { error = io_error(); free(path); return error; }
    FILE *file = open_fd(fd);
    if (!file) {
        error = io_error();
        close_fd(fd);
        if (temporary) remove_path(temporary);
        free(temporary);
        free(path);
        return error;
    }
    size_t offset = 0;
    while (offset < bytes.length) {
        size_t count = fwrite(bytes.data + offset, 1, bytes.length - offset, file);
        if (!count) { error = IO_ERROR; break; }
        offset += count;
    }
    /* A replacement must reach the disk before it takes the place of the old file. */
    if (!error && replace && (fflush(file) != 0 || sync_file(file) != 0)) error = IO_ERROR;
    if (fclose(file) != 0 && !error) error = IO_ERROR;
    if (!error && replace) error = replace_path(temporary, path);
    if (temporary && error) remove_path(temporary);
    free(temporary);
    free(path);
    if (!error) *result = 0;
    return error;
}

int64_t gubid_lib_4_fn_2(gubid_text path, gubid_bytes bytes, int64_t *result) {
    return write_bytes(path, bytes, 0, result);
}
int64_t gubid_lib_4_fn_3(gubid_text path, gubid_bytes bytes, int64_t *result) {
    return write_bytes(path, bytes, 1, result);
}

int64_t gubid_lib_4_fn_4(gubid_text path, int64_t offset, int64_t count, gubid_bytes *result) {
    if (offset < 0 || count < 0 || (uint64_t)count > SIZE_MAX) return BOUNDS;
    FILE *file;
    int error = open_input(path, &file);
    if (error) return error;
    if (seek_file(file, 0, SEEK_END) != 0) { fclose(file); return IO_ERROR; }
    int64_t file_size = tell_file(file);
    if (file_size < 0) { fclose(file); return IO_ERROR; }
    if (offset > file_size || count > file_size - offset) {
        fclose(file);
        return BOUNDS;
    }
    if (seek_file(file, offset, SEEK_SET) != 0) { fclose(file); return IO_ERROR; }
    size_t length = (size_t)count;
    unsigned char *data = malloc(length ? length : 1);
    if (!data) { fclose(file); return ALLOCATION; }
    size_t used = 0;
    while (used < length) {
        size_t amount = fread(data + used, 1, length - used, file);
        used += amount;
        if (ferror(file)) { error = IO_ERROR; break; }
        if (feof(file)) { error = BOUNDS; break; }
    }
    if (fclose(file) != 0 && !error) error = IO_ERROR;
    if (error) { free(data); return error; }
    return remember(data, length, result);
}

int64_t gubid_lib_4_fn_5(gubid_text path, int64_t *result) {
    FILE *file;
    int error = open_input(path, &file);
    if (error) return error;
    if (seek_file(file, 0, SEEK_END) != 0) error = IO_ERROR;
    int64_t size = error ? -1 : tell_file(file);
    if (size < 0 && !error) error = IO_ERROR;
    if (fclose(file) != 0 && !error) error = IO_ERROR;
    if (!error) *result = size;
    return error;
}
