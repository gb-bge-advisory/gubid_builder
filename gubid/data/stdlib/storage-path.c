#ifndef _WIN32
#define _POSIX_C_SOURCE 200809L
#ifdef __APPLE__
#define _DARWIN_C_SOURCE 1 /* F_FULLFSYNC */
#endif
#endif
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <limits.h>
#ifdef _WIN32
#include <windows.h>
#include <wchar.h>
#else
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#endif

typedef struct { const unsigned char *data; size_t length; } gubid_text;
enum { INVALID_UTF8 = 9, NOT_FOUND = 10, EXISTS = 11, IO_ERROR = 12,
       ALLOCATION = 13, INVALID_PATH = 14 };

#ifdef _WIN32
typedef wchar_t path_char;

static int convert_path(gubid_text text, path_char **out) {
    if (!text.length || memchr(text.data, 0, text.length) || text.length > INT_MAX)
        return INVALID_PATH;
    int size = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS,
                                   (const char *)text.data, (int)text.length, NULL, 0);
    if (!size) return INVALID_UTF8;
    if ((size_t)size > SIZE_MAX / sizeof(wchar_t) - 1) return ALLOCATION;
    wchar_t *path = malloc(((size_t)size + 1) * sizeof(*path));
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

static int win_error(DWORD error) {
    if (error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND) return NOT_FOUND;
    if (error == ERROR_ALREADY_EXISTS || error == ERROR_FILE_EXISTS) return EXISTS;
    if (error == ERROR_NOT_ENOUGH_MEMORY || error == ERROR_OUTOFMEMORY) return ALLOCATION;
    return IO_ERROR;
}

static int sync_directory(const path_char *path) {
    (void)path;
    return IO_ERROR;
}

static int publish(const path_char *source, const path_char *destination) {
    DWORD attributes = GetFileAttributesW(source);
    if (attributes == INVALID_FILE_ATTRIBUTES) return win_error(GetLastError());
    if (attributes & (FILE_ATTRIBUTE_DIRECTORY | FILE_ATTRIBUTE_REPARSE_POINT)) return IO_ERROR;
    if (!MoveFileExW(source, destination, 0)) return win_error(GetLastError());
    return 0;
}

static int remove_file(const path_char *path) {
    return DeleteFileW(path) ? 0 : win_error(GetLastError());
}

static int make_directory(const path_char *path) {
    if (CreateDirectoryW(path, NULL)) return 0;
    DWORD error = GetLastError();
    DWORD attributes = GetFileAttributesW(path);
    if (attributes != INVALID_FILE_ATTRIBUTES && (attributes & FILE_ATTRIBUTE_DIRECTORY)) return 0;
    return win_error(error);
}
#else
typedef char path_char;

static int convert_path(gubid_text text, path_char **out) {
    if (!text.length || memchr(text.data, 0, text.length) || text.length == SIZE_MAX)
        return INVALID_PATH;
    char *path = malloc(text.length + 1);
    if (!path) return ALLOCATION;
    memcpy(path, text.data, text.length);
    path[text.length] = 0;
    *out = path;
    return 0;
}

static int posix_error(void) {
    if (errno == ENOENT) return NOT_FOUND;
    if (errno == EEXIST) return EXISTS;
    if (errno == ENOMEM) return ALLOCATION;
    return IO_ERROR;
}

static int sync_directory(const path_char *path) {
    int fd = open(path, O_RDONLY);
    if (fd < 0) return posix_error();
    if (fcntl(fd, F_SETFD, FD_CLOEXEC) < 0) {
        close(fd);
        return IO_ERROR;
    }
    struct stat status;
    int error = fstat(fd, &status) || !S_ISDIR(status.st_mode) ? IO_ERROR : 0;
    if (!error && fsync(fd)) error = IO_ERROR;
#ifdef __APPLE__
    /* On macOS only a full sync also empties the drive cache; some file systems lack it. */
    if (!error && fcntl(fd, F_FULLFSYNC) == -1 && errno != ENOTSUP && errno != EINVAL && errno != ENOTTY)
        error = IO_ERROR;
#endif
    if (close(fd) && !error) error = IO_ERROR;
    return error;
}

static int publish(const path_char *source, const path_char *destination) {
    struct stat status;
    if (lstat(source, &status)) return posix_error();
    if (!S_ISREG(status.st_mode)) return IO_ERROR;
    if (link(source, destination)) return posix_error();
    if (unlink(source)) return IO_ERROR;
    return 0;
}

static int remove_file(const path_char *path) {
    return unlink(path) ? posix_error() : 0;
}

static int make_directory(const path_char *path) {
    if (!mkdir(path, 0777)) return 0;
    int error = errno;
    struct stat status;
    if (error == EEXIST && !stat(path, &status) && S_ISDIR(status.st_mode)) return 0;
    errno = error;
    return posix_error();
}
#endif

int64_t gubid_lib_8_fn_1(gubid_text directory, int64_t *result) {
    path_char *path = NULL;
    int error = convert_path(directory, &path);
    if (!error) error = sync_directory(path);
    free(path);
    if (!error) *result = 0;
    return error;
}

int64_t gubid_lib_8_fn_2(gubid_text source, gubid_text destination, int64_t *result) {
    path_char *first = NULL, *second = NULL;
    int error = convert_path(source, &first);
    if (!error) error = convert_path(destination, &second);
    if (!error) error = publish(first, second);
    free(first);
    free(second);
    if (!error) *result = 0;
    return error;
}

int64_t gubid_lib_8_fn_3(gubid_text file, int64_t *result) {
    path_char *path = NULL;
    int error = convert_path(file, &path);
    if (!error) error = remove_file(path);
    free(path);
    if (!error) *result = 0;
    return error;
}

int64_t gubid_lib_8_fn_5(gubid_text directory, int64_t *result) {
    path_char *path = NULL;
    int error = convert_path(directory, &path);
    if (!error) error = make_directory(path);
    free(path);
    if (!error) *result = 0;
    return error;
}

int64_t gubid_lib_8_fn_6(gubid_text directory, int64_t *result) {
    path_char *path = NULL;
    int error = convert_path(directory, &path);
#ifdef _WIN32
    if (!error && !CreateDirectoryW(path, NULL)) error = win_error(GetLastError());
#else
    if (!error && mkdir(path, 0777)) error = posix_error();
#endif
    free(path);
    if (!error) *result = 0;
    return error;
}

int64_t gubid_lib_8_fn_4(int64_t *result) {
#ifdef _WIN32
    *result = 0;
#else
    *result = 1;
#endif
    return 0;
}
