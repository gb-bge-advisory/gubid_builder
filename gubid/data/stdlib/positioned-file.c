#ifndef _WIN32
#define _POSIX_C_SOURCE 200809L
#define _FILE_OFFSET_BITS 64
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
       ALLOCATION = 13, INVALID_PATH = 14, BOUNDS = 16, RANGE = 18 };

typedef struct file_handle {
    int64_t id;
    int fd;
    int locked;
    int writable;
    struct file_handle *next;
} file_handle;

typedef struct allocation {
    void *data;
    struct allocation *next;
} allocation;

static file_handle *files;
static allocation *allocations;
static int64_t next_id = 1;

static file_handle *find(int64_t id) {
    for (file_handle *item = files; item; item = item->next)
        if (item->id == id) return item;
    return NULL;
}

static int error_code(void) {
    if (errno == ENOENT) return NOT_FOUND;
    if (errno == EEXIST) return EXISTS;
    if (errno == ENOMEM) return ALLOCATION;
    return IO_ERROR;
}

#ifdef _WIN32
static int open_path(gubid_text text, int64_t mode, int *out) {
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
    int flags = (mode == 0 ? _O_RDONLY : _O_RDWR) | _O_BINARY | _O_NOINHERIT;
    if (mode == 2) flags |= _O_CREAT | _O_EXCL;
    int fd = _wopen(path, flags, _S_IREAD | _S_IWRITE);
    int error = fd < 0 ? error_code() : 0;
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
    while (files) {
        file_handle *item = files;
        files = item->next;
        close_file(item->fd);
        free(item);
    }
    while (allocations) {
        allocation *item = allocations;
        allocations = item->next;
        free(item->data);
        free(item);
    }
}

int64_t gubid_lib_6_fn_1(gubid_text path, int64_t mode, int64_t *result) {
    if (mode < 0 || mode > 2 || !next_id) return RANGE;
    file_handle *item = malloc(sizeof(*item));
    if (!item) return ALLOCATION;
    int error = open_path(path, mode, &item->fd);
    if (error) { free(item); return error; }
    if (!regular_file(item->fd)) {
        close_file(item->fd);
        free(item);
        return IO_ERROR;
    }
    item->id = next_id;
    next_id = next_id == INT64_MAX ? 0 : next_id + 1;
    item->locked = 0;
    item->writable = mode != 0;
    item->next = files;
    files = item;
    *result = item->id;
    return 0;
}

int64_t gubid_lib_6_fn_2(int64_t id, int64_t *result) {
    file_handle **link = &files;
    while (*link && (*link)->id != id) link = &(*link)->next;
    if (!*link) return BOUNDS;
    file_handle *item = *link;
    *link = item->next;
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
    item->locked = 1;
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
