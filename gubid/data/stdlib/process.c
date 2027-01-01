/* Command-line arguments, standard streams, decimal numbers and child processes (library 84). */
#define _POSIX_C_SOURCE 200809L
#define _DARWIN_C_SOURCE 1 /* _NSGetArgc and _NSGetEnviron */
#define _CRT_RAND_S /* rand_s */
#include <stdint.h>
#include <stddef.h>
#include <inttypes.h>
#include <limits.h>
#include <math.h> /* isfinite and signbit are macros; no libm needed */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <windows.h>
#include <shellapi.h>
#include <fcntl.h>
#include <io.h>
#elif defined(__wasi__)
/* WebAssembly has no processes, signals or terminal modes: those operations fail. */
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include <wasi/api.h>
#else
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>
#ifdef __APPLE__
#include <crt_externs.h>
#include <mach-o/dyld.h>
#else
extern char **environ;
#endif
#endif

#ifdef __MINGW32__
/* MinGW's own strtod can round wrongly; the C runtime's does not (UCRT). */
#define strtod(text, end) _strtod_l(text, end, NULL)
#endif

typedef struct { const unsigned char *data; size_t length; } gubid_text;
typedef struct { const unsigned char *data; size_t length; } gubid_bytes;
enum { INVALID_UTF8 = 9, IO_ERROR = 12, ALLOCATION = 13, BOUNDS = 16, NUMERIC_RANGE = 18 };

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

void gubid_process_cleanup(void) {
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
        size_t extra;
        unsigned char low = 0x80, high = 0xbf;
        if (c < 0x80) continue;
        if (c >= 0xc2 && c <= 0xdf) extra = 1;
        else if (c >= 0xe0 && c <= 0xef) {
            extra = 2;
            if (c == 0xe0) low = 0xa0;
            if (c == 0xed) high = 0x9f;
        } else if (c >= 0xf0 && c <= 0xf4) {
            extra = 3;
            if (c == 0xf0) low = 0x90;
            if (c == 0xf4) high = 0x8f;
        } else return 0;
        if (n - i < extra || s[i] < low || s[i] > high) return 0;
        for (i++; --extra; i++)
            if (s[i] < 0x80 || s[i] > 0xbf) return 0;
    }
    return 1;
}

/* Keep a heap block as a text result until cleanup; frees it on failure. */
static int64_t keep(unsigned char *data, size_t length, gubid_text *result) {
    if (!valid_utf8(data, length)) {
        free(data);
        return INVALID_UTF8;
    }
    allocation *item = malloc(sizeof(*item));
    if (!item) {
        free(data);
        return ALLOCATION;
    }
    item->data = data;
    item->next = allocations;
    allocations = item;
    result->data = data;
    result->length = length;
    return 0;
}

/* Read a stream to its end into a new block. */
static int64_t read_all(FILE *file, unsigned char **out, size_t *length) {
    size_t used = 0, capacity = 4096;
    unsigned char *data = malloc(capacity);
    if (!data) return ALLOCATION;
    for (;;) {
        used += fread(data + used, 1, capacity - used, file);
        if (used < capacity) break;
        unsigned char *larger = capacity > SIZE_MAX / 2 ? NULL : realloc(data, capacity * 2);
        if (!larger) {
            free(data);
            return ALLOCATION;
        }
        data = larger;
        capacity *= 2;
    }
    if (ferror(file)) {
        free(data);
        return IO_ERROR;
    }
    *out = data;
    *length = used;
    return 0;
}

/* Count the arguments after the program name; copy the one at `index` when `out` is set. */
static int64_t arguments(int64_t index, int64_t *count, unsigned char **out, size_t *length) {
#ifdef _WIN32
    int total = 0;
    wchar_t **values = CommandLineToArgvW(GetCommandLineW(), &total);
    if (!values) return ALLOCATION;
    int64_t status = 0;
    *count = total > 0 ? total - 1 : 0;
    if (out) {
        if (index < 0 || index >= *count) status = BOUNDS;
        else {
            int size = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, values[index + 1], -1,
                                           NULL, 0, NULL, NULL);
            if (!size) status = INVALID_UTF8;
            else if (!(*out = malloc((size_t)size))) status = ALLOCATION;
            else if (!WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, values[index + 1], -1,
                                          (char *)*out, size, NULL, NULL)) {
                free(*out);
                status = INVALID_UTF8;
            } else *length = (size_t)size - 1;
        }
    }
    LocalFree(values);
    return status;
#elif defined(__wasi__)
    __wasi_size_t total = 0, size = 0;
    if (__wasi_args_sizes_get(&total, &size)) return IO_ERROR;
    *count = total > 0 ? (int64_t)total - 1 : 0;
    if (!out) return 0;
    if (index < 0 || index >= *count) return BOUNDS;
    uint8_t **values = malloc((size_t)total * sizeof(*values));
    uint8_t *line = malloc(size);
    int64_t status = !values || !line ? ALLOCATION
        : __wasi_args_get(values, line) ? IO_ERROR : 0;
    if (!status) {
        const char *value = (const char *)values[index + 1];
        *length = strlen(value);
        if (!(*out = malloc(*length + 1))) status = ALLOCATION;
        else memcpy(*out, value, *length + 1);
    }
    free(values);
    free(line);
    return status;
#else
    const char *value = NULL;
#ifdef __APPLE__
    int total = *_NSGetArgc();
    char **values = *_NSGetArgv();
    *count = total > 0 ? total - 1 : 0;
    if (out && index >= 0 && index < *count) value = values[index + 1];
#else
    unsigned char *line;
    size_t size;
    FILE *file = fopen("/proc/self/cmdline", "rb");
    if (!file) return IO_ERROR;
    int64_t status = read_all(file, &line, &size);
    fclose(file);
    if (status) return status;
    int64_t seen = -1;
    for (size_t start = 0; start < size;) {
        const unsigned char *end = memchr(line + start, 0, size - start);
        if (!end) break;
        if (seen == index && index >= 0) value = (const char *)line + start;
        seen++;
        start = (size_t)(end - line) + 1;
    }
    *count = seen > 0 ? seen : 0;
#endif
    int64_t result = 0;
    if (out) {
        if (!value) result = BOUNDS;
        else {
            *length = strlen(value);
            if (!(*out = malloc(*length + 1))) result = ALLOCATION;
            else memcpy(*out, value, *length + 1);
        }
    }
#ifndef __APPLE__
    free(line);
#endif
    return result;
#endif
}

static void binary_mode(FILE *file) {
#ifdef _WIN32
    _setmode(_fileno(file), _O_BINARY);
#else
    (void)file;
#endif
}

#ifdef _WIN32
/* A console takes UTF-16; bytes written to it would be read in its code page. */
static int console_write(HANDLE console, gubid_text text) {
    if (text.length > INT_MAX) return 0;
    int count = MultiByteToWideChar(CP_UTF8, 0, (const char *)text.data, (int)text.length, NULL, 0);
    WCHAR *wide = count > 0 ? malloc((size_t)count * sizeof(WCHAR)) : NULL;
    if (!wide) return 0;
    MultiByteToWideChar(CP_UTF8, 0, (const char *)text.data, (int)text.length, wide, count);
    DWORD written = 0, total = 0;
    while (total < (DWORD)count && WriteConsoleW(console, wide + total, (DWORD)count - total, &written, NULL))
        total += written;
    free(wide);
    return total == (DWORD)count;
}

/* A line typed at a console, as UTF-8; Ctrl-Z at its start ends the input. */
static int64_t console_line(HANDLE console, gubid_text *result) {
    WCHAR *wide = NULL, unit = 0;
    size_t used = 0, capacity = 0;
    DWORD read = 0;
    while (unit != L'\n') {
        if (!ReadConsoleW(console, &unit, 1, &read, NULL)) {
            free(wide);
            return IO_ERROR;
        }
        if (!read || (!used && unit == 26)) break;
        if (unit == L'\r') continue;
        if (used == capacity) {
            capacity = capacity ? capacity * 2 : 128;
            WCHAR *larger = capacity > INT_MAX / 4 ? NULL : realloc(wide, capacity * sizeof(WCHAR));
            if (!larger) {
                free(wide);
                return ALLOCATION;
            }
            wide = larger;
        }
        wide[used++] = unit;
    }
    if (!used) {
        free(wide);
        unsigned char *empty = malloc(1);
        return empty ? keep(empty, 0, result) : ALLOCATION;
    }
    int length = WideCharToMultiByte(CP_UTF8, 0, wide, (int)used, NULL, 0, NULL, NULL);
    unsigned char *data = length > 0 ? malloc((size_t)length) : NULL;
    if (data) WideCharToMultiByte(CP_UTF8, 0, wide, (int)used, (char *)data, length, NULL, NULL);
    free(wide);
    return data ? keep(data, (size_t)length, result) : ALLOCATION;
}
#endif

static int64_t write_stream(FILE *file, gubid_text text, int64_t *result) {
#ifdef _WIN32
    HANDLE handle = (HANDLE)_get_osfhandle(_fileno(file));
    DWORD mode;
    if (text.length && GetConsoleMode(handle, &mode)) {
        if (fflush(file) || !console_write(handle, text)) return IO_ERROR;
        *result = (int64_t)text.length;
        return 0;
    }
#endif
    binary_mode(file);
    if (text.length && fwrite(text.data, 1, text.length, file) != text.length) return IO_ERROR;
    if (fflush(file)) return IO_ERROR;
    *result = (int64_t)text.length;
    return 0;
}

int64_t gubid_lib_84_fn_1(int64_t *result) {
    return arguments(0, result, NULL, NULL);
}

int64_t gubid_lib_84_fn_2(int64_t index, gubid_text *result) {
    unsigned char *data = NULL;
    size_t length = 0;
    int64_t count;
    int64_t status = arguments(index, &count, &data, &length);
    return status ? status : keep(data, length, result);
}

int64_t gubid_lib_84_fn_3(gubid_text text, int64_t *result) {
    return write_stream(stdout, text, result);
}

int64_t gubid_lib_84_fn_4(gubid_text text, int64_t *result) {
    return write_stream(stderr, text, result);
}

int64_t gubid_lib_84_fn_5(gubid_text *result) {
    unsigned char *data;
    size_t length;
    binary_mode(stdin);
    int64_t status = read_all(stdin, &data, &length);
    return status ? status : keep(data, length, result);
}

int64_t gubid_lib_84_fn_6(int64_t value, gubid_text *result) {
    char digits[24];
    int length = snprintf(digits, sizeof(digits), "%" PRId64, value);
    unsigned char *data = length > 0 ? malloc((size_t)length) : NULL;
    if (!data) return ALLOCATION;
    memcpy(data, digits, (size_t)length);
    return keep(data, (size_t)length, result);
}

int64_t gubid_lib_84_fn_7(gubid_text text, int64_t *result) {
    size_t i = text.length && text.data[0] == '-';
    int negative = (int)i;
    int64_t value = 0;
    if (i == text.length) return NUMERIC_RANGE;
    /* Accumulate downwards: the negative range is the larger one. */
    for (; i < text.length; i++) {
        if (text.data[i] < '0' || text.data[i] > '9') return NUMERIC_RANGE;
        int digit = text.data[i] - '0';
        if (value < (INT64_MIN + digit) / 10) return NUMERIC_RANGE;
        value = value * 10 - digit;
    }
    if (!negative && value == INT64_MIN) return NUMERIC_RANGE;
    *result = negative ? value : -value;
    return 0;
}

/* Find the fewest significant digits that read back as `value`, then lay them out as Python's repr does. */
static int format_float64(double value, char *out) {
    char scientific[40], digits[24];
    int count = 0, exponent = 0;
    if (value == 0) return sprintf(out, signbit(value) ? "-0.0" : "0.0");
    if (signbit(value)) *out++ = '-';
    double magnitude = fabs(value);
    for (int precision = 1; precision <= 17; precision++) {
        uint64_t mantissa = 0;
        snprintf(scientific, sizeof(scientific), "%.*e", precision - 1, magnitude);
        const char *c = scientific;
        for (; *c != 'e'; c++)
            if (*c >= '0' && *c <= '9') mantissa = mantissa * 10 + (uint64_t)(*c - '0');
        exponent = atoi(c + 1) - (precision - 1);
        /* Next to a power of two, only a neighbour of the rounded digits may read back. */
        static const int steps[] = {0, 1, -1};
        int found = 0;
        for (int i = 0; i < 3 && !found; i++) {
            char candidate[48];
            snprintf(candidate, sizeof(candidate), "%" PRIu64 "e%d", mantissa + (uint64_t)steps[i], exponent);
            if (strtod(candidate, NULL) == magnitude) {
                mantissa += (uint64_t)steps[i];
                found = 1;
            }
        }
        if (found || precision == 17) {
            count = snprintf(digits, sizeof(digits), "%" PRIu64, mantissa);
            break;
        }
    }
    exponent += count - 1; /* now of the first digit */
    while (count > 1 && digits[count - 1] == '0') count--;
    char *start = out;
    if (exponent < -4 || exponent >= 16) {
        *out++ = digits[0];
        if (count > 1) {
            *out++ = '.';
            memcpy(out, digits + 1, (size_t)count - 1);
            out += count - 1;
        }
        out += sprintf(out, "e%c%02d", exponent < 0 ? '-' : '+', abs(exponent));
    } else if (exponent < 0) {
        *out++ = '0';
        *out++ = '.';
        for (int i = -1; i > exponent; i--) *out++ = '0';
        memcpy(out, digits, (size_t)count);
        out += count;
    } else {
        for (int i = 0; i <= exponent; i++) *out++ = i < count ? digits[i] : '0';
        *out++ = '.';
        if (count <= exponent + 1) *out++ = '0';
        for (int i = exponent + 1; i < count; i++) *out++ = digits[i];
    }
    *out = 0;
    return (int)(out - start) + (signbit(value) != 0);
}

int64_t gubid_lib_84_fn_13(double value, gubid_text *result) {
    char text[40];
    if (!isfinite(value)) return NUMERIC_RANGE;
    int length = format_float64(value, text);
    unsigned char *data = malloc((size_t)length);
    if (!data) return ALLOCATION;
    memcpy(data, text, (size_t)length);
    return keep(data, (size_t)length, result);
}

static size_t digits_at(gubid_text text, size_t i) {
    while (i < text.length && text.data[i] >= '0' && text.data[i] <= '9') i++;
    return i;
}

int64_t gubid_lib_84_fn_14(gubid_text text, double *result) {
    size_t i = text.length && (text.data[0] == '-' || text.data[0] == '+');
    size_t after = digits_at(text, i), mantissa = after - i;
    if (after < text.length && text.data[after] == '.') {
        size_t fraction = digits_at(text, after + 1);
        mantissa += fraction - after - 1;
        after = fraction;
    }
    if (!mantissa) return NUMERIC_RANGE;
    if (after < text.length && (text.data[after] == 'e' || text.data[after] == 'E')) {
        size_t sign = after + 1;
        if (sign < text.length && (text.data[sign] == '-' || text.data[sign] == '+')) sign++;
        after = digits_at(text, sign);
        if (after == sign) return NUMERIC_RANGE;
    }
    if (after != text.length) return NUMERIC_RANGE;
    char *copy = malloc(text.length + 1);
    if (!copy) return ALLOCATION;
    memcpy(copy, text.data, text.length);
    copy[text.length] = 0;
    double value = strtod(copy, NULL);
    free(copy);
    if (!isfinite(value)) return NUMERIC_RANGE;
    *result = value;
    return 0;
}

#ifdef _WIN32
/* Append one argument so that the Microsoft C runtime reads it back unchanged. */
static char *quoted(char *out, const char *value) {
    size_t slashes = 0;
    *out++ = '"';
    for (; *value; value++) {
        if (*value == '"') {
            for (size_t i = 0; i <= slashes; i++) *out++ = '\\';
        }
        slashes = *value == '\\' ? slashes + 1 : 0;
        *out++ = *value;
    }
    for (size_t i = 0; i < slashes; i++) *out++ = '\\';
    *out++ = '"';
    return out;
}

/* The wide form of NUL-terminated UTF-8, or NULL. */
static wchar_t *widened(const char *text) {
    int size = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, text, -1, NULL, 0);
    wchar_t *wide = size > 0 ? malloc((size_t)size * sizeof(wchar_t)) : NULL;
    if (wide) MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, text, -1, wide, size);
    return wide;
}

/* With `out` set, also collect the standard output of the program; with `log` set, write its
   standard output and standard error to that file, and with `input` also set, read its standard
   input from that file. */
static int64_t spawn(char **values, size_t count, size_t length, int64_t *result,
                     unsigned char **out, size_t *out_length, const char *log, const char *input) {
    char *line = malloc(2 * length + 3 * count);
    if (!line) return ALLOCATION;
    char *end = line;
    for (size_t i = 0; i < count; i++) {
        if (i) *end++ = ' ';
        end = quoted(end, values[i]);
    }
    *end = 0;
    wchar_t *wide = widened(line);
    free(line);
    if (!wide) return ALLOCATION;
    STARTUPINFOW startup;
    PROCESS_INFORMATION process;
    memset(&startup, 0, sizeof(startup));
    startup.cb = sizeof(startup);
    HANDLE source = NULL, sink = NULL, fed = NULL;
    if (out) {
        SECURITY_ATTRIBUTES inherited = {sizeof(inherited), NULL, TRUE};
        if (!CreatePipe(&source, &sink, &inherited, 0) ||
            !SetHandleInformation(source, HANDLE_FLAG_INHERIT, 0)) {
            free(wide);
            return IO_ERROR;
        }
        startup.dwFlags = STARTF_USESTDHANDLES;
        startup.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
        startup.hStdOutput = sink;
        startup.hStdError = GetStdHandle(STD_ERROR_HANDLE);
    } else if (log) {
        SECURITY_ATTRIBUTES inherited = {sizeof(inherited), NULL, TRUE};
        wchar_t *path = widened(log);
        sink = path ? CreateFileW(path, GENERIC_WRITE, FILE_SHARE_READ, &inherited, CREATE_ALWAYS,
                                  FILE_ATTRIBUTE_NORMAL, NULL) : INVALID_HANDLE_VALUE;
        free(path);
        if (sink == INVALID_HANDLE_VALUE) {
            free(wide);
            return IO_ERROR;
        }
        startup.dwFlags = STARTF_USESTDHANDLES;
        startup.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
        startup.hStdOutput = sink;
        startup.hStdError = sink;
        if (input) {
            wchar_t *from = widened(input);
            fed = from ? CreateFileW(from, GENERIC_READ, FILE_SHARE_READ, &inherited, OPEN_EXISTING,
                                     FILE_ATTRIBUTE_NORMAL, NULL) : INVALID_HANDLE_VALUE;
            free(from);
            if (fed == INVALID_HANDLE_VALUE) {
                CloseHandle(sink);
                free(wide);
                return IO_ERROR;
            }
            startup.hStdInput = fed;
        }
    }
    BOOL started = CreateProcessW(NULL, wide, NULL, NULL, TRUE, 0, NULL, NULL, &startup, &process);
    free(wide);
    if (fed) CloseHandle(fed);
    if (sink) CloseHandle(sink);
    if (!started) {
        if (source) CloseHandle(source);
        return IO_ERROR;
    }
    int64_t status = 0;
    if (out) {
        int descriptor = _open_osfhandle((intptr_t)source, _O_RDONLY | _O_BINARY);
        FILE *stream = descriptor < 0 ? NULL : _fdopen(descriptor, "rb");
        if (stream) {
            status = read_all(stream, out, out_length);
            fclose(stream);
        } else {
            if (descriptor < 0) CloseHandle(source);
            else _close(descriptor);
            status = IO_ERROR;
        }
    }
    DWORD code = 0;
    int ok = WaitForSingleObject(process.hProcess, INFINITE) == WAIT_OBJECT_0 &&
             GetExitCodeProcess(process.hProcess, &code);
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    if (status) return status;
    if (!ok) return IO_ERROR;
    *result = (int64_t)code;
    return 0;
}
#elif defined(__wasi__)
static int64_t spawn(char **values, size_t count, size_t length, int64_t *result,
                     unsigned char **out, size_t *out_length, const char *log, const char *input) {
    (void)values, (void)count, (void)length, (void)result, (void)out, (void)out_length, (void)log,
        (void)input;
    return IO_ERROR;
}
#else
static int64_t spawn(char **values, size_t count, size_t length, int64_t *result,
                     unsigned char **out, size_t *out_length, const char *log, const char *input) {
    (void)count;
    (void)length;
#ifdef __APPLE__
    char **environment = *_NSGetEnviron();
#else
    char **environment = environ;
#endif
    int ends[2] = {-1, -1};
    posix_spawn_file_actions_t actions;
    if (out) {
        if (pipe(ends)) return IO_ERROR;
        if (posix_spawn_file_actions_init(&actions)) {
            close(ends[0]);
            close(ends[1]);
            return ALLOCATION;
        }
        posix_spawn_file_actions_adddup2(&actions, ends[1], 1);
        posix_spawn_file_actions_addclose(&actions, ends[0]);
        posix_spawn_file_actions_addclose(&actions, ends[1]);
    } else if (log) {
        if (posix_spawn_file_actions_init(&actions)) return ALLOCATION;
        if (posix_spawn_file_actions_addopen(&actions, 1, log, O_WRONLY | O_CREAT | O_TRUNC, 0644) ||
            posix_spawn_file_actions_adddup2(&actions, 1, 2) ||
            (input && posix_spawn_file_actions_addopen(&actions, 0, input, O_RDONLY, 0))) {
            posix_spawn_file_actions_destroy(&actions);
            return ALLOCATION;
        }
    }
    pid_t child;
    int error = posix_spawnp(&child, values[0], out || log ? &actions : NULL, NULL, values, environment);
    int64_t status = 0;
    if (out || log) posix_spawn_file_actions_destroy(&actions);
    if (out) {
        close(ends[1]);
        FILE *stream = error ? NULL : fdopen(ends[0], "rb");
        if (stream) {
            status = read_all(stream, out, out_length);
            fclose(stream);
        } else {
            close(ends[0]);
            status = IO_ERROR;
        }
    }
    if (error) return error == ENOMEM ? ALLOCATION : IO_ERROR;
    int state;
    while (waitpid(child, &state, 0) < 0)
        if (errno != EINTR) return IO_ERROR;
    if (status) return status;
    *result = WIFEXITED(state) ? WEXITSTATUS(state) : 128 + WTERMSIG(state);
    return 0;
}
#endif

/* A positive number below 2^62 from the system's random source, to tell apart new things. */
int64_t gubid_lib_84_fn_10(int64_t *result) {
    uint64_t value = 0;
#ifdef _WIN32
    unsigned int low, high;
    if (rand_s(&low) || rand_s(&high)) return IO_ERROR;
    value = (uint64_t)high << 32 | low;
#elif defined(__wasi__)
    if (__wasi_random_get((uint8_t *)&value, sizeof(value))) return IO_ERROR;
#else
    FILE *source = fopen("/dev/urandom", "rb");
    if (!source) return IO_ERROR;
    size_t read = fread(&value, sizeof(value), 1, source);
    fclose(source);
    if (read != 1) return IO_ERROR;
#endif
    *result = (int64_t)(value % (UINT64_C(1) << 62)) + 1;
    return 0;
}

/* An unset variable reads as empty. */
int64_t gubid_lib_84_fn_9(gubid_text name, gubid_text *result) {
    if (!name.length || memchr(name.data, 0, name.length) || memchr(name.data, '=', name.length))
        return BOUNDS;
    if (!valid_utf8(name.data, name.length)) return INVALID_UTF8;
    char *key = malloc(name.length + 1);
    if (!key) return ALLOCATION;
    memcpy(key, name.data, name.length);
    key[name.length] = 0;
    char *value = NULL;
    size_t length = 0;
#ifdef _WIN32
    int64_t status = 0;
    int size = MultiByteToWideChar(CP_UTF8, 0, key, -1, NULL, 0);
    wchar_t *wide = size > 0 ? malloc((size_t)size * sizeof(wchar_t)) : NULL;
    if (!wide) status = ALLOCATION;
    else MultiByteToWideChar(CP_UTF8, 0, key, -1, wide, size);
    DWORD needed = wide ? GetEnvironmentVariableW(wide, NULL, 0) : 0;
    if (needed) {
        wchar_t *found = malloc(needed * sizeof(wchar_t));
        DWORD used = found ? GetEnvironmentVariableW(wide, found, needed) : 0;
        int bytes = used && used < needed
            ? WideCharToMultiByte(CP_UTF8, 0, found, (int)used, NULL, 0, NULL, NULL) : 0;
        value = bytes > 0 ? malloc((size_t)bytes) : NULL;
        if (value) {
            WideCharToMultiByte(CP_UTF8, 0, found, (int)used, value, bytes, NULL, NULL);
            length = (size_t)bytes;
        } else if (!found || used) status = ALLOCATION;
        free(found);
    }
    free(wide);
    free(key);
    if (status) return status;
#else
    const char *found = getenv(key);
    free(key);
    if (found && *found) {
        length = strlen(found);
        value = malloc(length);
        if (!value) return ALLOCATION;
        memcpy(value, found, length);
    }
#endif
    if (!value) value = malloc(1);
    return value ? keep((unsigned char *)value, length, result) : ALLOCATION;
}

/* Run a program without a shell. `command` is its name and arguments, each ending with NUL. */
static int64_t run(gubid_bytes command, int64_t *result, unsigned char **out, size_t *out_length,
                   const char *log, const char *input) {
    if (!command.length || !command.data[0] || command.data[command.length - 1]) return BOUNDS;
    if (!valid_utf8(command.data, command.length)) return INVALID_UTF8;
    char *text = malloc(command.length);
    if (!text) return ALLOCATION;
    memcpy(text, command.data, command.length);
    size_t count = 0;
    for (size_t i = 0; i < command.length; i++) count += !text[i];
    char **values = count < SIZE_MAX / sizeof(char *) ? malloc((count + 1) * sizeof(char *)) : NULL;
    int64_t status = ALLOCATION;
    if (values) {
        char *next = text;
        for (size_t i = 0; i < count; i++) {
            values[i] = next;
            next += strlen(next) + 1;
        }
        values[count] = NULL;
        fflush(NULL);
        status = spawn(values, count, command.length, result, out, out_length, log, input);
        free(values);
    }
    free(text);
    return status;
}

int64_t gubid_lib_84_fn_8(gubid_bytes command, int64_t *result) {
    return run(command, result, NULL, NULL, NULL, NULL);
}

/* Enter `directory`, remembering the working directory in `back`. */
#ifdef _WIN32
typedef wchar_t *place;
static int enter(const char *directory, place *back) {
    DWORD needed = GetCurrentDirectoryW(0, NULL);
    wchar_t *wide = widened(directory);
    *back = needed ? malloc((size_t)needed * sizeof(wchar_t)) : NULL;
    int ok = wide && *back && GetCurrentDirectoryW(needed, *back) && SetCurrentDirectoryW(wide);
    free(wide);
    if (!ok) free(*back);
    return ok;
}
static int leave(place back) {
    int ok = SetCurrentDirectoryW(back) != 0;
    free(back);
    return ok;
}
#elif defined(__wasi__)
typedef int place;
static int enter(const char *directory, place *back) {
    (void)directory, (void)back;
    return 0;
}
static int leave(place back) {
    (void)back;
    return 0;
}
#else
typedef int place;
static int enter(const char *directory, place *back) {
    *back = open(".", O_RDONLY);
    if (*back < 0) return 0;
    if (!chdir(directory)) return 1;
    close(*back);
    return 0;
}
static int leave(place back) {
    int ok = !fchdir(back);
    close(back);
    return ok;
}
#endif

/* A NUL-terminated copy of a path, or NULL when it is empty, holds NUL or memory runs out. */
static char *path_copy(gubid_text path, int64_t *status) {
    *status = BOUNDS;
    if (!path.length || memchr(path.data, 0, path.length)) return NULL;
    char *name = malloc(path.length + 1);
    *status = name ? 0 : ALLOCATION;
    if (!name) return NULL;
    memcpy(name, path.data, path.length);
    name[path.length] = 0;
    return name;
}

/* Run a program like operation 8 inside a directory, with its standard output and standard error
   written to a file and, when `input` is given, its standard input read from one. */
static int64_t run_in(gubid_bytes command, gubid_text directory, gubid_text log, const gubid_text *input,
                      int64_t *result) {
    int64_t status;
    char *folder = path_copy(directory, &status);
    if (!folder) return status;
    char *name = path_copy(log, &status);
    char *source = name && input ? path_copy(*input, &status) : NULL;
    if (name && (source || !input)) {
        place back;
        if (!enter(folder, &back)) status = IO_ERROR;
        else {
            status = run(command, result, NULL, NULL, name, source);
            if (!leave(back)) status = IO_ERROR;
        }
    }
    free(folder);
    free(name);
    free(source);
    return status;
}

/* Relative paths are resolved in the directory. */
int64_t gubid_lib_84_fn_15(gubid_bytes command, gubid_text directory, gubid_text log, int64_t *result) {
    return run_in(command, directory, log, NULL, result);
}

int64_t gubid_lib_84_fn_25(gubid_bytes command, gubid_text directory, gubid_text log, gubid_text input,
                           int64_t *result) {
    return run_in(command, directory, log, &input, result);
}

/* The absolute path of the running program. */
int64_t gubid_lib_84_fn_16(gubid_text *result) {
#ifdef _WIN32
    wchar_t wide[32768];
    DWORD used = GetModuleFileNameW(NULL, wide, 32768);
    if (!used || used >= 32768) return IO_ERROR;
    int size = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, wide, (int)used, NULL, 0, NULL, NULL);
    if (!size) return INVALID_UTF8;
    unsigned char *data = malloc((size_t)size);
    if (!data) return ALLOCATION;
    WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, wide, (int)used, (char *)data, size, NULL, NULL);
    return keep(data, (size_t)size, result);
#elif defined(__APPLE__)
    uint32_t size = 0;
    _NSGetExecutablePath(NULL, &size);
    char *data = malloc(size);
    if (!data) return ALLOCATION;
    if (_NSGetExecutablePath(data, &size)) {
        free(data);
        return IO_ERROR;
    }
    return keep((unsigned char *)data, strlen(data), result);
#else
    for (size_t capacity = 4096; capacity <= SIZE_MAX / 2; capacity *= 2) {
        char *data = malloc(capacity);
        if (!data) return ALLOCATION;
        ssize_t used = readlink("/proc/self/exe", data, capacity);
        if (used >= 0 && (size_t)used < capacity)
            return keep((unsigned char *)data, (size_t)used, result);
        free(data);
        if (used < 0) return IO_ERROR;
    }
    return ALLOCATION;
#endif
}

/* The working directory as an absolute path. */
int64_t gubid_lib_84_fn_12(gubid_text *result) {
#ifdef _WIN32
    DWORD needed = GetCurrentDirectoryW(0, NULL);
    wchar_t *wide = needed ? malloc((size_t)needed * sizeof(*wide)) : NULL;
    if (!wide) return needed ? ALLOCATION : IO_ERROR;
    DWORD written = GetCurrentDirectoryW(needed, wide);
    if (!written || written >= needed) {
        free(wide);
        return IO_ERROR;
    }
    int size = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, wide, -1, NULL, 0, NULL, NULL);
    unsigned char *data = size ? malloc((size_t)size) : NULL;
    int64_t status = !size ? INVALID_UTF8 : !data ? ALLOCATION : 0;
    if (!status && !WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, wide, -1, (char *)data, size,
                                        NULL, NULL)) status = INVALID_UTF8;
    free(wide);
    if (status) {
        free(data);
        return status;
    }
    return keep(data, (size_t)size - 1, result);
#else
    for (size_t capacity = 4096; capacity; capacity *= 2) {
        char *data = malloc(capacity);
        if (!data) return ALLOCATION;
        if (getcwd(data, capacity)) return keep((unsigned char *)data, strlen(data), result);
        free(data);
        if (errno != ERANGE) return IO_ERROR;
    }
    return ALLOCATION;
#endif
}

/* The standard output of a program that must end with status 0. */
int64_t gubid_lib_84_fn_11(gubid_bytes command, gubid_text *result) {
    unsigned char *data = NULL;
    size_t length = 0;
    int64_t code = 0;
    int64_t status = run(command, &code, &data, &length, NULL, NULL);
    if (!status && code) status = IO_ERROR;
    if (status) {
        free(data);
        return status;
    }
    return keep(data, length, result);
}

/* The next line of standard input with its "\n"; empty text at the end of the input. */
int64_t gubid_lib_84_fn_17(gubid_text *result) {
#ifdef _WIN32
    DWORD mode;
    HANDLE input = (HANDLE)_get_osfhandle(_fileno(stdin));
    if (GetConsoleMode(input, &mode)) return console_line(input, result);
#endif
    binary_mode(stdin);
    size_t used = 0, capacity = 128;
    unsigned char *data = malloc(capacity);
    if (!data) return ALLOCATION;
    int next;
    while ((next = getc(stdin)) != EOF) {
        if (used == capacity) {
            unsigned char *larger = capacity > SIZE_MAX / 2 ? NULL : realloc(data, capacity * 2);
            if (!larger) {
                free(data);
                return ALLOCATION;
            }
            data = larger;
            capacity *= 2;
        }
        if (next == '\n' && used && data[used - 1] == '\r') used--;
        data[used++] = (unsigned char)next;
        if (next == '\n') break;
    }
    if (ferror(stdin)) {
        free(data);
        return IO_ERROR;
    }
    return keep(data, used, result);
}

/* Full-screen mode: single keys without echo, on the terminal's second screen. */
static int full_screen_on;
#ifdef _WIN32
static DWORD saved_input, saved_output;
static int saved_modes;

static void restore_terminal(void) {
    if (!full_screen_on) return;
    full_screen_on = 0;
    DWORD mode;
    HANDLE output = (HANDLE)_get_osfhandle(_fileno(stdout));
    if (GetConsoleMode(output, &mode)) {
        console_write(output, (gubid_text){(const unsigned char *)"\x1b[?25h\x1b[?1049l", 14});
        SetConsoleMode(output, saved_output);
    }
    if (saved_modes) SetConsoleMode((HANDLE)_get_osfhandle(_fileno(stdin)), saved_input);
}
#elif defined(__wasi__)
static void restore_terminal(void) { full_screen_on = 0; }
#else
static struct termios saved_terminal;

/* Only async-signal-safe calls: this also runs on Ctrl-C. */
static void restore_terminal(void) {
    if (!full_screen_on) return;
    full_screen_on = 0;
    if (isatty(1) && write(1, "\x1b[?25h\x1b[?1049l", 14) < 0) { /* nothing left to do */ }
    tcsetattr(0, TCSANOW, &saved_terminal);
}

static void restore_and_stop(int number) {
    restore_terminal();
    signal(number, SIG_DFL);
    raise(number);
}
#endif

/* Turn full-screen mode on (1) or off (0); 1 when standard input is a terminal. */
int64_t gubid_lib_84_fn_18(int64_t on, int64_t *result) {
    static int registered;
    if (on != 0 && on != 1) return BOUNDS;
    if (!registered && atexit(restore_terminal)) return IO_ERROR;
    registered = 1;
    if (fflush(stdout)) return IO_ERROR;
#ifdef _WIN32
    DWORD input_mode, output_mode;
    HANDLE input = (HANDLE)_get_osfhandle(_fileno(stdin));
    HANDLE output = (HANDLE)_get_osfhandle(_fileno(stdout));
    *result = GetConsoleMode(input, &input_mode) != 0;
    if (!on) {
        restore_terminal();
    } else if (!full_screen_on) {
        saved_modes = (int)*result;
        if (saved_modes) {
            saved_input = input_mode;
            if (!SetConsoleMode(input, input_mode & ~(DWORD)(ENABLE_LINE_INPUT | ENABLE_ECHO_INPUT)))
                return IO_ERROR;
        }
        full_screen_on = 1;
        if (GetConsoleMode(output, &output_mode)) {
            saved_output = output_mode;
            /* ENABLE_PROCESSED_OUTPUT | ENABLE_VIRTUAL_TERMINAL_PROCESSING */
            if (!SetConsoleMode(output, output_mode | 0x0001 | 0x0004) ||
                !console_write(output, (gubid_text){(const unsigned char *)"\x1b[?1049h\x1b[?25l", 14}))
                return IO_ERROR;
        }
    }
#elif defined(__wasi__)
    *result = 0;
    if (!on) restore_terminal();
#else
    *result = isatty(0) != 0;
    if (!on) {
        restore_terminal();
    } else if (!full_screen_on && *result) {
        if (tcgetattr(0, &saved_terminal)) return IO_ERROR;
        struct termios raw = saved_terminal;
        raw.c_lflag &= ~(tcflag_t)(ICANON | ECHO | IEXTEN);
        raw.c_iflag &= ~(tcflag_t)IXON;
        raw.c_cc[VMIN] = 1;
        raw.c_cc[VTIME] = 0;
        signal(SIGINT, restore_and_stop);
        signal(SIGTERM, restore_and_stop);
        signal(SIGHUP, restore_and_stop);
        if (tcsetattr(0, TCSANOW, &raw)) return IO_ERROR;
        full_screen_on = 1;
        if (isatty(1) && write(1, "\x1b[?1049h\x1b[?25l", 14) != 14) return IO_ERROR;
    }
#endif
    return 0;
}

static int64_t named_key(const char *name, size_t length, gubid_text *result) {
    unsigned char *data = malloc(length ? length : 1);
    if (!data) return ALLOCATION;
    memcpy(data, name, length);
    return keep(data, length, result);
}
#define KEY(name) named_key(name, sizeof(name) - 1, result)

/* The next byte of an escape sequence; a terminal is given a tenth of a second. */
static int sequence_byte(void) {
#if !defined(_WIN32) && !defined(__wasi__)
    struct termios current, timed;
    if (!tcgetattr(0, &current)) {
        timed = current;
        timed.c_lflag &= ~(tcflag_t)ICANON;
        timed.c_cc[VMIN] = 0;
        timed.c_cc[VTIME] = 1;
        tcsetattr(0, TCSANOW, &timed);
        int next = getc(stdin);
        tcsetattr(0, TCSANOW, &current);
        if (next == EOF) clearerr(stdin);
        return next;
    }
#endif
    return getc(stdin);
}

/* A key from the bytes a terminal sends, which is also how piped input is read. */
static int64_t stream_key(gubid_text *result) {
    int first = getc(stdin);
    if (first == EOF) return ferror(stdin) ? IO_ERROR : KEY("");
    if (first == 27) {
        int next = sequence_byte();
        if (next != '[' && next != 'O') {
            if (next != EOF) ungetc(next, stdin);
            return KEY("escape");
        }
        char code[8];
        size_t length = 0;
        while (length < sizeof(code) && (next = sequence_byte()) != EOF) {
            code[length++] = (char)next;
            if (next >= 0x40 && next <= 0x7e) break;
        }
        static const char *const sequences[][2] = {
            {"A", "up"}, {"B", "down"}, {"C", "right"}, {"D", "left"}, {"H", "home"}, {"F", "end"},
            {"1~", "home"}, {"7~", "home"}, {"4~", "end"}, {"8~", "end"}, {"3~", "delete"},
            {"5~", "page_up"}, {"6~", "page_down"}};
        for (size_t i = 0; i < sizeof(sequences) / sizeof(*sequences); i++)
            if (length == strlen(sequences[i][0]) && !memcmp(code, sequences[i][0], length))
                return named_key(sequences[i][1], strlen(sequences[i][1]), result);
        return KEY("unknown");
    }
    if (first == '\r' || first == '\n') return KEY("enter");
    if (first == 8 || first == 127) return KEY("backspace");
    if (first == '\t') return KEY("tab");
    if (first > 0 && first <= 26) {
        char name[] = "ctrl-a";
        name[5] = (char)('a' + first - 1);
        return named_key(name, 6, result);
    }
    char bytes[4] = {(char)first};
    size_t length = 1, expected = first >= 0xf0 ? 4 : first >= 0xe0 ? 3 : first >= 0xc0 ? 2 : 1;
    while (length < expected) {
        int next = getc(stdin);
        if (next == EOF) break;
        bytes[length++] = (char)next;
    }
    return named_key(bytes, length, result);
}

/* One key press: a character, or a name such as "up" or "enter"; empty at the end of the input. */
int64_t gubid_lib_84_fn_19(gubid_text *result) {
#ifdef _WIN32
    DWORD mode, count;
    HANDLE input = (HANDLE)_get_osfhandle(_fileno(stdin));
    if (GetConsoleMode(input, &mode)) {
        WCHAR high = 0;
        for (;;) {
            INPUT_RECORD record;
            if (!ReadConsoleInputW(input, &record, 1, &count)) return IO_ERROR;
            if (!count || record.EventType != KEY_EVENT || !record.Event.KeyEvent.bKeyDown) continue;
            switch (record.Event.KeyEvent.wVirtualKeyCode) {
            case VK_UP: return KEY("up");
            case VK_DOWN: return KEY("down");
            case VK_LEFT: return KEY("left");
            case VK_RIGHT: return KEY("right");
            case VK_HOME: return KEY("home");
            case VK_END: return KEY("end");
            case VK_PRIOR: return KEY("page_up");
            case VK_NEXT: return KEY("page_down");
            case VK_DELETE: return KEY("delete");
            case VK_ESCAPE: return KEY("escape");
            case VK_RETURN: return KEY("enter");
            case VK_BACK: return KEY("backspace");
            case VK_TAB: return KEY("tab");
            default: break;
            }
            WCHAR unit = record.Event.KeyEvent.uChar.UnicodeChar;
            if (!unit) continue;
            if (unit >= 0xd800 && unit <= 0xdbff) {
                high = unit;
                continue;
            }
            if (unit <= 26) {
                char name[] = "ctrl-a";
                name[5] = (char)('a' + unit - 1);
                return named_key(name, 6, result);
            }
            WCHAR wide[2] = {high, unit};
            int paired = high && unit >= 0xdc00 && unit <= 0xdfff;
            char bytes[8];
            int length = WideCharToMultiByte(CP_UTF8, 0, paired ? wide : wide + 1, paired ? 2 : 1,
                                             bytes, sizeof(bytes), NULL, NULL);
            return length > 0 ? named_key(bytes, (size_t)length, result) : IO_ERROR;
        }
    }
#endif
    binary_mode(stdin);
    return stream_key(result);
}

/* The rows (axis 0) or columns (axis 1) of the terminal; 24 and 80 without one. */
int64_t gubid_lib_84_fn_20(int64_t axis, int64_t *result) {
    if (axis != 0 && axis != 1) return BOUNDS;
    *result = axis ? 80 : 24;
#ifdef _WIN32
    CONSOLE_SCREEN_BUFFER_INFO info;
    if (GetConsoleScreenBufferInfo((HANDLE)_get_osfhandle(_fileno(stdout)), &info))
        *result = axis ? info.srWindow.Right - info.srWindow.Left + 1
                       : info.srWindow.Bottom - info.srWindow.Top + 1;
#elif !defined(__wasi__)
    struct winsize size;
    if (!ioctl(1, TIOCGWINSZ, &size) && (axis ? size.ws_col : size.ws_row))
        *result = axis ? size.ws_col : size.ws_row;
#endif
    return 0;
}

/* A running program whose standard input and output are pipes of this program. */
typedef struct child {
    int64_t id;
#ifdef _WIN32
    HANDLE process, to, from;
#elif defined(__wasi__)
    int to;
#else
    pid_t process;
    int to, from;
#endif
    unsigned char *unread;
    size_t length, capacity;
    struct child *next;
} child;
/* A handle belongs to the thread that started the program. */
#if defined(__MINGW32__) && !defined(__clang__)
static volatile LONG children_slot;
#define children (*(child **)gubid_thread_block(&children_slot, sizeof(child *), NULL))
#else
static GUBID_THREAD child *children;
#endif

static child *found_child(int64_t id) {
    child *item = children;
    while (item && item->id != id) item = item->next;
    return item;
}

#ifdef _WIN32
static int64_t open_child(char **values, size_t count, size_t length, child *item) {
    char *line = malloc(2 * length + 3 * count);
    if (!line) return ALLOCATION;
    char *end = line;
    for (size_t i = 0; i < count; i++) {
        if (i) *end++ = ' ';
        end = quoted(end, values[i]);
    }
    *end = 0;
    wchar_t *wide = widened(line);
    free(line);
    if (!wide) return ALLOCATION;
    SECURITY_ATTRIBUTES inherited = {sizeof(inherited), NULL, TRUE};
    HANDLE source = NULL, sink = NULL;
    if (!CreatePipe(&source, &item->to, &inherited, 0) ||
        !SetHandleInformation(item->to, HANDLE_FLAG_INHERIT, 0) ||
        !CreatePipe(&item->from, &sink, &inherited, 0) ||
        !SetHandleInformation(item->from, HANDLE_FLAG_INHERIT, 0)) {
        if (source) CloseHandle(source);
        if (item->to) CloseHandle(item->to);
        if (sink) CloseHandle(sink);
        if (item->from) CloseHandle(item->from);
        free(wide);
        return IO_ERROR;
    }
    STARTUPINFOW startup;
    PROCESS_INFORMATION process;
    memset(&startup, 0, sizeof(startup));
    startup.cb = sizeof(startup);
    startup.dwFlags = STARTF_USESTDHANDLES;
    startup.hStdInput = source;
    startup.hStdOutput = sink;
    startup.hStdError = GetStdHandle(STD_ERROR_HANDLE);
    BOOL started = CreateProcessW(NULL, wide, NULL, NULL, TRUE, 0, NULL, NULL, &startup, &process);
    free(wide);
    CloseHandle(source);
    CloseHandle(sink);
    if (!started) {
        CloseHandle(item->to);
        CloseHandle(item->from);
        return IO_ERROR;
    }
    CloseHandle(process.hThread);
    item->process = process.hProcess;
    return 0;
}

static int send_bytes(child *item, const unsigned char *data, size_t length) {
    while (length) {
        DWORD written = 0, part = length > 1 << 20 ? 1 << 20 : (DWORD)length;
        if (!WriteFile(item->to, data, part, &written, NULL) || !written) return 0;
        data += written;
        length -= written;
    }
    return 1;
}

/* The bytes read, 0 at the end of the output, -1 on failure. */
static long receive_bytes(child *item, unsigned char *data, size_t length) {
    DWORD got = 0;
    if (ReadFile(item->from, data, (DWORD)length, &got, NULL)) return (long)got;
    return GetLastError() == ERROR_BROKEN_PIPE ? 0 : -1;
}

static void close_input(child *item) { CloseHandle(item->to); }

static int wait_child(child *item, int64_t *status) {
    DWORD code = 0;
    int ok = WaitForSingleObject(item->process, INFINITE) == WAIT_OBJECT_0 &&
             GetExitCodeProcess(item->process, &code);
    CloseHandle(item->from);
    CloseHandle(item->process);
    *status = (int64_t)code;
    return ok;
}
#elif defined(__wasi__)
static int64_t open_child(char **values, size_t count, size_t length, child *item) {
    (void)values, (void)count, (void)length, (void)item;
    return IO_ERROR;
}
static int send_bytes(child *item, const unsigned char *data, size_t length) {
    (void)item, (void)data, (void)length;
    return 0;
}
static long receive_bytes(child *item, unsigned char *data, size_t length) {
    (void)item, (void)data, (void)length;
    return -1;
}
static void close_input(child *item) { (void)item; }
static int wait_child(child *item, int64_t *status) {
    (void)item, (void)status;
    return 0;
}
#else
static int64_t open_child(char **values, size_t count, size_t length, child *item) {
    (void)count;
    (void)length;
#ifdef __APPLE__
    char **environment = *_NSGetEnviron();
#else
    char **environment = environ;
#endif
    int input[2], output[2];
    if (pipe(input)) return IO_ERROR;
    if (pipe(output)) {
        close(input[0]);
        close(input[1]);
        return IO_ERROR;
    }
    /* Later programs must not keep these ends open, or this one would never see its input end. */
    fcntl(input[1], F_SETFD, FD_CLOEXEC);
    fcntl(output[0], F_SETFD, FD_CLOEXEC);
    posix_spawn_file_actions_t actions;
    int error = posix_spawn_file_actions_init(&actions);
    if (!error) {
        posix_spawn_file_actions_adddup2(&actions, input[0], 0);
        posix_spawn_file_actions_adddup2(&actions, output[1], 1);
        posix_spawn_file_actions_addclose(&actions, input[0]);
        posix_spawn_file_actions_addclose(&actions, output[1]);
        error = posix_spawnp(&item->process, values[0], &actions, NULL, values, environment);
        posix_spawn_file_actions_destroy(&actions);
    }
    close(input[0]);
    close(output[1]);
    if (error) {
        close(input[1]);
        close(output[0]);
        return error == ENOMEM ? ALLOCATION : IO_ERROR;
    }
    item->to = input[1];
    item->from = output[0];
    return 0;
}

static int send_bytes(child *item, const unsigned char *data, size_t length) {
    /* A program that has ended must give an error here, not stop this one. */
    void (*previous)(int) = signal(SIGPIPE, SIG_IGN);
    while (length) {
        ssize_t written = write(item->to, data, length);
        if (written < 0 && errno == EINTR) continue;
        if (written <= 0) break;
        data += written;
        length -= (size_t)written;
    }
    signal(SIGPIPE, previous);
    return !length;
}

static long receive_bytes(child *item, unsigned char *data, size_t length) {
    ssize_t got;
    do got = read(item->from, data, length);
    while (got < 0 && errno == EINTR);
    return (long)got;
}

static void close_input(child *item) { close(item->to); }

static int wait_child(child *item, int64_t *status) {
    int state;
    close(item->from);
    while (waitpid(item->process, &state, 0) < 0)
        if (errno != EINTR) return 0;
    *status = WIFEXITED(state) ? WEXITSTATUS(state) : 128 + WTERMSIG(state);
    return 1;
}
#endif

/* Start a program without a shell. `command` is its name and arguments, one on each line. */
int64_t gubid_lib_84_fn_21(gubid_text command, int64_t *result) {
    size_t length = command.length;
    if (length && command.data[length - 1] == '\n') length--;
    if (!length || command.data[0] == '\n' || memchr(command.data, 0, length)) return BOUNDS;
    if (!valid_utf8(command.data, length)) return INVALID_UTF8;
    char *text = malloc(length + 1);
    if (!text) return ALLOCATION;
    memcpy(text, command.data, length);
    text[length] = 0;
    size_t count = 1;
    for (size_t i = 0; i < length; i++) count += text[i] == '\n';
    char **values = count < SIZE_MAX / sizeof(char *) ? malloc((count + 1) * sizeof(char *)) : NULL;
    child *item = calloc(1, sizeof(*item));
    int64_t status = values && item ? gubid_lib_84_fn_10(&item->id) : ALLOCATION;
    if (!status) {
        size_t made = 0;
        values[made++] = text;
        for (size_t i = 0; i < length; i++)
            if (text[i] == '\n') {
                text[i] = 0;
                values[made++] = text + i + 1;
            }
        values[made] = NULL;
        fflush(NULL);
        status = open_child(values, count, length + 1, item);
    }
    if (!status) {
        item->next = children;
        children = item;
        *result = item->id;
    } else free(item);
    free(values);
    free(text);
    return status;
}

/* Send a text to the standard input of a started program. */
int64_t gubid_lib_84_fn_22(gubid_text text, int64_t id, int64_t *result) {
    child *item = found_child(id);
    if (!item) return BOUNDS;
    if (!send_bytes(item, text.data, text.length)) return IO_ERROR;
    *result = 0;
    return 0;
}

/* The next line a started program writes, with its "\n"; empty text at the end of its output. */
int64_t gubid_lib_84_fn_23(int64_t id, gubid_text *result) {
    child *item = found_child(id);
    if (!item) return BOUNDS;
    size_t searched = 0, end;
    for (;;) {
        const unsigned char *found = item->length > searched
            ? memchr(item->unread + searched, '\n', item->length - searched) : NULL;
        if (found) {
            end = (size_t)(found - item->unread) + 1;
            break;
        }
        searched = item->length;
        if (item->capacity - item->length < 4096) {
            size_t capacity = item->capacity ? item->capacity * 2 : 8192;
            unsigned char *larger = item->capacity > SIZE_MAX / 2 ? NULL : realloc(item->unread, capacity);
            if (!larger) return ALLOCATION;
            item->unread = larger;
            item->capacity = capacity;
        }
        long got = receive_bytes(item, item->unread + item->length, 4096);
        if (got < 0) return IO_ERROR;
        if (!got) {
            end = item->length;
            break;
        }
        item->length += (size_t)got;
    }
    unsigned char *line = malloc(end ? end : 1);
    if (!line) return ALLOCATION;
    size_t used = end;
    if (end) memcpy(line, item->unread, end);
    if (end >= 2 && line[end - 2] == '\r' && line[end - 1] == '\n') {
        line[end - 2] = '\n';
        used--;
    }
    if (end) memmove(item->unread, item->unread + end, item->length - end);
    item->length -= end;
    return keep(line, used, result);
}

/* Close the input of a started program, wait for it and give its exit status. */
int64_t gubid_lib_84_fn_24(int64_t id, int64_t *result) {
    child *item = found_child(id);
    if (!item) return BOUNDS;
    child *first = children;
    if (first == item) children = item->next;
    else {
        while (first->next != item) first = first->next;
        first->next = item->next;
    }
    close_input(item);
    /* Read what is left, so that the program is not stopped by a full pipe. */
    unsigned char rest[4096];
    while (receive_bytes(item, rest, sizeof(rest)) > 0) {}
    int ok = wait_child(item, result);
    free(item->unread);
    free(item);
    return ok ? 0 : IO_ERROR;
}
