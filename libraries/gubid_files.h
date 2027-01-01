/*
 * The C layer of the GUBID files library (libraries/files.json): folders,
 * file facts and paths. Paths are UTF-8; on Windows the wide system calls are
 * used, so names outside the local code page work.
 *
 * Functions that return int return 0 on success. Returned texts stay valid
 * until the next call of the same function. The header has static state, so
 * include it in one C file only.
 */
#ifndef GUBID_FILES_H
#define GUBID_FILES_H

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#ifdef _WIN32
#include <windows.h>
#else
#include <dirent.h>
#include <unistd.h>
#endif

#ifdef _WIN32
static inline wchar_t *gfiles_wide(const char *text) {
    int length = MultiByteToWideChar(CP_UTF8, 0, text, -1, NULL, 0);
    wchar_t *wide = length ? (wchar_t *)malloc((size_t)length * sizeof(wchar_t)) : NULL;
    if (wide) MultiByteToWideChar(CP_UTF8, 0, text, -1, wide, length);
    return wide;
}
#endif

/* 0 missing, 1 file, 2 folder, 3 something else. */
static inline int64_t gfiles_facts(const char *path, int64_t *size) {
    *size = -1;
#ifdef _WIN32
    WIN32_FILE_ATTRIBUTE_DATA data;
    wchar_t *wide = gfiles_wide(path);
    BOOL found = wide && GetFileAttributesExW(wide, GetFileExInfoStandard, &data);
    free(wide);
    if (!found) return 0;
    if (data.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) return 2;
    if (data.dwFileAttributes & FILE_ATTRIBUTE_DEVICE) return 3;
    *size = (int64_t)(((uint64_t)data.nFileSizeHigh << 32) | data.nFileSizeLow);
    return 1;
#else
    struct stat data;
    if (stat(path, &data) != 0) return 0;
    if (S_ISDIR(data.st_mode)) return 2;
    if (!S_ISREG(data.st_mode)) return 3;
    *size = (int64_t)data.st_size;
    return 1;
#endif
}

static inline int64_t gfiles_kind(const char *path) {
    int64_t size;
    return gfiles_facts(path, &size);
}

static inline int64_t gfiles_size(const char *path) {
    int64_t size;
    gfiles_facts(path, &size);
    return size;
}

/* Names that are not UTF-8 or hold a line break cannot be listed. */
static inline int gfiles_listable(const char *name) {
    const unsigned char *at = (const unsigned char *)name;
    while (*at) {
        unsigned first = *at++;
        int more = first < 0x80 ? 0 : first < 0xC2 ? -1 : first < 0xE0 ? 1 : first < 0xF0 ? 2 : first < 0xF5 ? 3 : -1;
        if (more < 0 || first == '\n' || first == '\r') return 0;
        if (more > 0) {
            unsigned low = first == 0xE0 ? 0xA0 : first == 0xF0 ? 0x90 : 0x80;
            unsigned high = first == 0xED ? 0x9F : first == 0xF4 ? 0x8F : 0xBF;
            if (*at < low || *at > high) return 0;
            at++;
            while (--more > 0) {
                if ((*at & 0xC0) != 0x80) return 0;
                at++;
            }
        }
    }
    return 1;
}

typedef struct {
    char **names;
    size_t count, room, bytes;
    int failed;
} gfiles_names;

static inline void gfiles_add(gfiles_names *list, const char *name, int folder) {
    size_t length = strlen(name);
    char *copy;
    if (!strcmp(name, ".") || !strcmp(name, "..") || !gfiles_listable(name)) return;
    if (list->count == list->room) {
        size_t room = list->room ? list->room * 2 : 32;
        char **names = (char **)realloc(list->names, room * sizeof(char *));
        if (!names) {
            list->failed = 1;
            return;
        }
        list->names = names;
        list->room = room;
    }
    copy = (char *)malloc(length + 2);
    if (!copy) {
        list->failed = 1;
        return;
    }
    memcpy(copy, name, length);
    if (folder) copy[length++] = '/';
    copy[length] = '\0';
    list->names[list->count++] = copy;
    list->bytes += length + 1;
}

/* Folders first, then files, each in byte order. */
static inline int gfiles_order(const void *first, const void *second) {
    const char *a = *(const char *const *)first, *b = *(const char *const *)second;
    int folder_a = a[strlen(a) - 1] == '/', folder_b = b[strlen(b) - 1] == '/';
    if (folder_a != folder_b) return folder_b - folder_a;
    return strcmp(a, b);
}

static char *gfiles_listed;

static inline int gfiles_scan(const char *path) {
    gfiles_names list = {0};
    size_t index, at = 0;
    char *text;
#ifdef _WIN32
    WIN32_FIND_DATAW entry;
    HANDLE search;
    size_t length = strlen(path);
    char *pattern = (char *)malloc(length + 3);
    wchar_t *wide;
    if (!pattern || gfiles_kind(path) != 2) {
        free(pattern);
        return 1;
    }
    sprintf(pattern, "%s/*", path);
    wide = gfiles_wide(pattern);
    free(pattern);
    if (!wide) return 1;
    search = FindFirstFileW(wide, &entry);
    free(wide);
    if (search == INVALID_HANDLE_VALUE) {
        if (GetLastError() != ERROR_FILE_NOT_FOUND) return 1;
    } else {
        do {
            char name[1024];
            if (WideCharToMultiByte(CP_UTF8, 0, entry.cFileName, -1, name, sizeof(name), NULL, NULL))
                gfiles_add(&list, name, (entry.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) != 0);
        } while (FindNextFileW(search, &entry));
        FindClose(search);
    }
#else
    struct dirent *entry;
    DIR *folder = opendir(path);
    if (!folder) return 1;
    while ((entry = readdir(folder)) != NULL) {
        size_t length = strlen(path) + strlen(entry->d_name) + 2;
        char *full = (char *)malloc(length);
        if (!full) {
            list.failed = 1;
            break;
        }
        snprintf(full, length, "%s/%s", path, entry->d_name);
        gfiles_add(&list, entry->d_name, gfiles_kind(full) == 2);
        free(full);
    }
    closedir(folder);
#endif
    if (list.count) qsort(list.names, list.count, sizeof(char *), gfiles_order);
    text = (char *)malloc(list.bytes + 1);
    for (index = 0; index < list.count; index++) {
        if (text) {
            size_t length = strlen(list.names[index]);
            memcpy(text + at, list.names[index], length);
            at += length;
            text[at++] = '\n';
        }
        free(list.names[index]);
    }
    free(list.names);
    if (!text || list.failed) {
        free(text);
        return 1;
    }
    text[at] = '\0';
    free(gfiles_listed);
    gfiles_listed = text;
    return 0;
}

static inline const char *gfiles_listing(void) { return gfiles_listed ? gfiles_listed : ""; }

static inline int gfiles_make_folder(const char *path) {
#ifdef _WIN32
    wchar_t *wide = gfiles_wide(path);
    int failed = !wide || !CreateDirectoryW(wide, NULL);
    free(wide);
    return failed;
#else
    return mkdir(path, 0777) != 0;
#endif
}

/* A file or an empty folder. */
static inline int gfiles_remove(const char *path) {
#ifdef _WIN32
    int64_t kind = gfiles_kind(path);
    wchar_t *wide = gfiles_wide(path);
    int failed = !wide || !(kind == 2 ? RemoveDirectoryW(wide) : DeleteFileW(wide));
    free(wide);
    return failed;
#else
    return remove(path) != 0;
#endif
}

/* Never replaces: fails when the new path exists. */
static inline int gfiles_rename(const char *from, const char *to) {
#ifdef _WIN32
    wchar_t *old = gfiles_wide(from), *new_name = gfiles_wide(to);
    int failed = !old || !new_name || !MoveFileW(old, new_name);
    free(old);
    free(new_name);
    return failed;
#else
    if (gfiles_kind(to) != 0) return 1;
    return rename(from, to) != 0;
#endif
}

static inline const char *gfiles_current(void) {
    static char text[32768];
#ifdef _WIN32
    wchar_t *wide = (wchar_t *)malloc(sizeof(text) / 3 * sizeof(wchar_t));
    size_t at;
    text[0] = '\0';
    if (wide && GetCurrentDirectoryW(sizeof(text) / 3, wide))
        WideCharToMultiByte(CP_UTF8, 0, wide, -1, text, sizeof(text), NULL, NULL);
    free(wide);
    for (at = 0; text[at]; at++)
        if (text[at] == '\\') text[at] = '/';
#else
    if (!getcwd(text, sizeof(text))) text[0] = '\0';
#endif
    return text;
}

static inline int gfiles_separator(char c) {
#ifdef _WIN32
    return c == '/' || c == '\\';
#else
    return c == '/';
#endif
}

static inline int gfiles_rooted(const char *path) {
#ifdef _WIN32
    if (path[0] && path[1] == ':') return 1;
#endif
    return gfiles_separator(path[0]);
}

/* The name inside the folder; a rooted name stands for itself. */
static inline const char *gfiles_join(const char *folder, const char *name) {
    static char *held;
    size_t length = strlen(folder), rest = strlen(name);
    char *text = (char *)malloc(length + rest + 2);
    if (!text) return "";
    if (gfiles_rooted(name) || !length) {
        memcpy(text, name, rest + 1);
    } else {
        memcpy(text, folder, length);
        if (!gfiles_separator(folder[length - 1])) text[length++] = '/';
        memcpy(text + length, name, rest + 1);
    }
    free(held);
    held = text;
    return held;
}

/* The folder holding a path; a root is its own parent, a bare name is in ".". */
static inline const char *gfiles_parent(const char *path) {
    static char *held;
    size_t length = strlen(path), root = 0;
    char *text = (char *)malloc(length + 2);
    if (!text) return "";
    memcpy(text, path, length + 1);
#ifdef _WIN32
    if (length >= 2 && path[1] == ':') root = 2;
#endif
    if (root < length && gfiles_separator(text[root])) root++;
    while (length > root && gfiles_separator(text[length - 1])) length--;
    while (length > root && !gfiles_separator(text[length - 1])) length--;
    while (length > root && gfiles_separator(text[length - 1])) length--;
    text[length] = '\0';
    if (!length) memcpy(text, ".", 2);
    free(held);
    held = text;
    return held;
}

#endif
