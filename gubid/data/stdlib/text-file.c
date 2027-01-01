#ifndef _WIN32
#define _POSIX_C_SOURCE 200809L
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
#endif
#ifdef __wasi__
#define getpid() 1 /* WASI has no process numbers; O_EXCL still keeps names apart */
#endif

typedef struct { const unsigned char *data; size_t length; } gubid_text;
enum {
    INVALID_UTF8 = 9, NOT_FOUND = 10, EXISTS = 11,
    IO_ERROR = 12, ALLOCATION = 13, INVALID_PATH = 14
};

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

void gubid_io_cleanup(void) {
    while (allocations) {
        allocation *next = allocations->next;
        free(allocations->data);
        free(allocations);
        allocations = next;
    }
}

static int valid_utf8(const unsigned char *s, size_t n) {
    size_t i = 0;
    while (i < n) {
        unsigned char c = s[i++];
        if (c < 0x80) continue;
        if (c >= 0xc2 && c <= 0xdf) {
            if (i >= n || s[i] < 0x80 || s[i] > 0xbf) return 0;
            i++;
        } else if (c >= 0xe0 && c <= 0xef) {
            if (n - i < 2 || s[i] < 0x80 || s[i] > 0xbf ||
                s[i + 1] < 0x80 || s[i + 1] > 0xbf ||
                (c == 0xe0 && s[i] < 0xa0) || (c == 0xed && s[i] >= 0xa0)) return 0;
            i += 2;
        } else if (c >= 0xf0 && c <= 0xf4) {
            if (n - i < 3 || s[i] < 0x80 || s[i] > 0xbf ||
                s[i + 1] < 0x80 || s[i + 1] > 0xbf ||
                s[i + 2] < 0x80 || s[i + 2] > 0xbf ||
                (c == 0xf0 && s[i] < 0x90) || (c == 0xf4 && s[i] >= 0x90)) return 0;
            i += 3;
        } else return 0;
    }
    return 1;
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
    if (!valid_utf8(text.data, text.length)) return INVALID_UTF8;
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
static void remove_path(const path_char *path) { _wremove(path); }
static int replace_path(const path_char *from, const path_char *to) {
    if (MoveFileExW(from, to, MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) return 0;
    return IO_ERROR;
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
#else
typedef char path_char;
static int path_from_text(gubid_text text, path_char **out) {
    if (!text.length || memchr(text.data, 0, text.length)) return INVALID_PATH;
    if (!valid_utf8(text.data, text.length)) return INVALID_UTF8;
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
static void remove_path(const path_char *path) { unlink(path); }
static int replace_path(const path_char *from, const path_char *to) {
    if (rename(from, to) == 0) return 0;
    return io_error();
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
#endif

int64_t gubid_lib_2_fn_1(gubid_text path_text, gubid_text *result) {
    path_char *path;
    int error = path_from_text(path_text, &path);
    if (error) return error;
    FILE *file = open_read(path);
    if (!file) { error = io_error(); free(path); return error; }
    free(path);
    size_t used = 0, capacity = 4096;
    unsigned char *data = malloc(capacity);
    if (!data) { fclose(file); return ALLOCATION; }
    for (;;) {
        if (used == capacity) {
            if (capacity > SIZE_MAX / 2) { error = ALLOCATION; break; }
            capacity *= 2;
            unsigned char *grown = realloc(data, capacity);
            if (!grown) { error = ALLOCATION; break; }
            data = grown;
        }
        size_t count = fread(data + used, 1, capacity - used, file);
        used += count;
        if (ferror(file)) { error = IO_ERROR; break; }
        if (feof(file)) break;
    }
    if (fclose(file) != 0 && !error) error = IO_ERROR;
    if (!error && !valid_utf8(data, used)) error = INVALID_UTF8;
    if (error) { free(data); return error; }
    allocation *item = malloc(sizeof(*item));
    if (!item) { free(data); return ALLOCATION; }
    item->data = data;
    item->next = allocations;
    allocations = item;
    result->data = data;
    result->length = used;
    return 0;
}

static int64_t write_text(gubid_text path_text, gubid_text text, int replace, int64_t *result) {
    if (!valid_utf8(text.data, text.length)) return INVALID_UTF8;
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
    while (offset < text.length) {
        size_t count = fwrite(text.data + offset, 1, text.length - offset, file);
        if (!count) { error = IO_ERROR; break; }
        offset += count;
    }
    if (fclose(file) != 0 && !error) error = IO_ERROR;
    if (!error && replace) error = replace_path(temporary, path);
    if (temporary && error) remove_path(temporary);
    free(temporary);
    free(path);
    if (!error) *result = 0;
    return error;
}

int64_t gubid_lib_2_fn_2(gubid_text path, gubid_text text, int64_t *result) {
    return write_text(path, text, 0, result);
}
int64_t gubid_lib_2_fn_3(gubid_text path, gubid_text text, int64_t *result) {
    return write_text(path, text, 1, result);
}
