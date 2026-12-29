extern void gubid_numeric_buffer_cleanup(void);
#include <stdint.h>
#include <stddef.h>
#include <inttypes.h>
#include <stdio.h>
typedef struct { const unsigned char *data; size_t length; } gubid_text;
typedef struct { const unsigned char *data; size_t length; } gubid_bytes;

static int gubid_add(int64_t a, int64_t b, int64_t *result) {
    if ((b > 0 && a > INT64_MAX - b) || (b < 0 && a < INT64_MIN - b)) return 1;
    *result = a + b;
    return 0;
}

static int gubid_divide(int64_t a, int64_t b, int64_t *result) {
    if (!b) return 49;
    if (a == INT64_MIN && b == -1) return 1;
    *result = a / b;
    return 0;
}

static int gubid_multiply(int64_t a, int64_t b, int64_t *result) {
    if ((a > 0 && b > 0 && a > INT64_MAX / b) ||
        (a > 0 && b < 0 && b < INT64_MIN / a) ||
        (a < 0 && b > 0 && a < INT64_MIN / b) ||
        (a < 0 && b < 0 && a < INT64_MAX / b)) return 1;
    *result = a * b;
    return 0;
}

static int gubid_remainder(int64_t a, int64_t b, int64_t *result) {
    if (!b) return 49;
    *result = (a == INT64_MIN && b == -1) ? 0 : a % b;
    return 0;
}

static int gubid_subtract(int64_t a, int64_t b, int64_t *result) {
    if ((b > 0 && a < INT64_MIN + b) || (b < 0 && a > INT64_MAX + b)) return 1;
    *result = a - b;
    return 0;
}

extern int64_t gubid_lib_3_fn_3(gubid_bytes, int64_t *result);
extern int64_t gubid_lib_3_fn_4(gubid_bytes, int64_t, int64_t *result);
extern int64_t gubid_lib_3_fn_5(gubid_bytes, int64_t, int64_t, gubid_bytes *result);
extern int64_t gubid_lib_3_fn_6(gubid_bytes, gubid_bytes, gubid_bytes *result);
extern int64_t gubid_lib_3_fn_8(gubid_bytes, gubid_bytes, int64_t *result);
extern int64_t gubid_lib_3_fn_10(gubid_text, gubid_bytes *result);
extern int64_t gubid_lib_3_fn_11(gubid_bytes, gubid_text *result);
extern int64_t gubid_lib_4_fn_1(gubid_text, gubid_bytes *result);
extern int64_t gubid_lib_6_fn_1(gubid_text, int64_t, int64_t *result);
extern int64_t gubid_lib_6_fn_2(int64_t, int64_t *result);
extern int64_t gubid_lib_6_fn_8(int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_6_fn_10(int64_t, int64_t *result);
extern int64_t gubid_lib_6_fn_11(int64_t, int64_t *result);
extern int64_t gubid_lib_6_fn_12(int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_6_fn_13(int64_t, int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_6_fn_15(int64_t, int64_t, int64_t, int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_6_fn_16(int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_6_fn_17(int64_t, int64_t *result);
extern int64_t gubid_lib_6_fn_19(int64_t, int64_t, int64_t, int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_6_fn_20(int64_t, int64_t, gubid_bytes, int64_t *result);
extern int64_t gubid_lib_6_fn_25(int64_t, gubid_text, gubid_text, gubid_text, int64_t *result);
extern int64_t gubid_lib_6_fn_28(int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_7_fn_1(int64_t, int64_t *result);
extern int64_t gubid_lib_7_fn_2(int64_t, int64_t *result);
extern int64_t gubid_lib_7_fn_3(int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_7_fn_5(int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_7_fn_7(int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_7_fn_10(int64_t, int64_t *result);
extern int64_t gubid_lib_7_fn_12(int64_t, int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_7_fn_19(int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_7_fn_21(int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_9_fn_15(int64_t, int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_11_fn_1(int64_t, int64_t, int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_18_fn_1(int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_81_fn_7(int64_t, int64_t, int64_t, int64_t, int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_82_fn_4(int64_t, int64_t, int64_t, int64_t, int64_t *result);
extern int64_t gubid_lib_84_fn_1(int64_t *result);
extern int64_t gubid_lib_84_fn_2(int64_t, gubid_text *result);
extern int64_t gubid_lib_84_fn_4(gubid_text, int64_t *result);
extern int64_t gubid_lib_84_fn_6(int64_t, gubid_text *result);
extern void gubid_bytes_cleanup(void);
extern void gubid_binary_file_cleanup(void);
extern void gubid_positioned_file_cleanup(void);
extern void gubid_process_cleanup(void);
static int64_t gubid_fn_1000303(gubid_bytes p0, gubid_bytes p1, int64_t *result);
static int64_t gubid_fn_1000399(gubid_bytes p0, gubid_bytes p1, int64_t *result);
static int64_t gubid_fn_1000521(gubid_bytes p0, gubid_bytes p1, gubid_text *result);
static int64_t gubid_fn_1000600(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1000824(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1000888(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1000936(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1001036(int64_t p0, gubid_text p1, int64_t *result);
static int64_t gubid_fn_1001076(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1001154(int64_t p0, gubid_bytes p1, int64_t *result);
static int64_t gubid_fn_1001195(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1001245(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1001299(int64_t *result);
static int64_t gubid_fn_1001317(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1001596(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1001623(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1001665(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1001703(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1001773(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1001820(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1002429(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1002503(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1002624(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1002764(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1002839(int64_t p0, int64_t *result);
static int64_t gubid_fn_1003179(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1003527(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1003551(int64_t p0, int64_t *result);
static int64_t gubid_fn_1003615(int64_t p0, int64_t *result);
static int64_t gubid_fn_1003694(int64_t p0, int64_t *result);
static int64_t gubid_fn_1003715(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1003850(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1004317(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1004412(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1004445(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1004482(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1004526(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1004557(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1004596(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1004734(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1004827(int64_t p0, int64_t *result);
static int64_t gubid_fn_1004864(int64_t p0, gubid_text p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1004903(gubid_text p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1004932(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1005160(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1005204(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1005238(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1005364(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result);
static int64_t gubid_fn_1005456(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result);
static int64_t gubid_fn_1005501(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, gubid_text p5, int64_t p6, int64_t p7, int64_t p8, int64_t p9, int64_t p10, int64_t *result);
static int64_t gubid_fn_1005667(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, gubid_text p5, int64_t p6, int64_t p7, int64_t p8, int64_t p9, int64_t *result);
static int64_t gubid_fn_1005833(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, gubid_text p5, int64_t p6, int64_t p7, int64_t p8, int64_t p9, int64_t p10, int64_t *result);
static int64_t gubid_fn_1006081(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1006179(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, gubid_text p5, int64_t p6, int64_t p7, int64_t p8, int64_t p9, int64_t *result);
static int64_t gubid_fn_1006390(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t p9, int64_t *result);
static int64_t gubid_fn_1007016(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t *result);
static int64_t gubid_fn_1008048(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1008242(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1008324(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result);
static int64_t gubid_fn_1008523(int64_t p0, int64_t *result);
static int64_t gubid_fn_1009877(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1009946(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1010019(int64_t p0, int64_t *result);
static int64_t gubid_fn_1011493(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t *result);
static int64_t gubid_fn_1012025(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result);
static int64_t gubid_fn_1012191(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t *result);
static int64_t gubid_fn_1012557(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1012779(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1012942(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t *result);
static int64_t gubid_fn_1012986(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result);
static int64_t gubid_fn_1013096(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1013585(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1013977(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1014409(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result);
static int64_t gubid_fn_1014949(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result);
static int64_t gubid_fn_1015210(int64_t p0, int64_t *result);
static int64_t gubid_fn_1015724(int64_t p0, int64_t *result);
static int64_t gubid_fn_1015848(int64_t p0, int64_t *result);
static int64_t gubid_fn_1015972(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result);
static int64_t gubid_fn_1016209(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1016289(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1017365(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1017714(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1017898(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1018103(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1018897(int64_t p0, int64_t p1, gubid_text p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1018981(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1019084(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1019332(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1019646(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1019688(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1019755(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result);
static int64_t gubid_fn_1020002(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result);
static int64_t gubid_fn_1020173(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t p9, int64_t *result);
static int64_t gubid_fn_1020422(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1020512(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1020571(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result);
static int64_t gubid_fn_1020777(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1020931(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result);
static int64_t gubid_fn_1021015(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result);
static int64_t gubid_fn_1021365(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result);
static int64_t gubid_fn_1021849(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result);
static int64_t gubid_fn_1022364(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result);
static int64_t gubid_fn_1023152(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result);
static int64_t gubid_fn_1023879(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1024049(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1024879(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1024943(int64_t p0, int64_t p1, gubid_text p2, int64_t *result);
static int64_t gubid_fn_1025147(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1025325(int64_t p0, int64_t *result);
static int64_t gubid_fn_1026036(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1026201(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1026239(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1026414(int64_t p0, int64_t *result);
static int64_t gubid_fn_1026683(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1026984(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1027084(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1027397(int64_t p0, int64_t *result);
static int64_t gubid_fn_1027591(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1028563(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1028920(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1029047(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result);
static int64_t gubid_fn_1029296(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1029448(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1029921(gubid_text p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1029967(int64_t *result);

static int64_t gubid_fn_1000303(gubid_bytes p0, gubid_bytes p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1000303;
    (void)p0;
    (void)p1;
    int64_t v13;
    if ((gubid_error = gubid_lib_3_fn_3(p1, &v13))) goto function_error_1000303;
    int64_t local_1000320 = v13;
    (void)local_1000320;
    int64_t local_1000323 = INT64_C(0);
    (void)local_1000323;
    if (0) goto loop_continue_14;
    if (0) goto loop_break_14;
    for (;;) {
    loop_continue_14: ;
    int64_t v15;
    if ((gubid_error = gubid_lib_3_fn_3(p0, &v15))) goto function_error_1000303;
    int64_t v16;
    if ((gubid_error = gubid_subtract(v15, local_1000320, &v16))) goto function_error_1000303;
    int64_t v17;
    if ((gubid_error = gubid_add(v16, INT64_C(1), &v17))) goto function_error_1000303;
    int64_t v18 = (local_1000323 < v17);
    if (v18 == 0) break;
    gubid_bytes v19;
    if ((gubid_error = gubid_lib_3_fn_5(p0, local_1000323, local_1000320, &v19))) goto function_error_1000303;
    int64_t v20;
    if ((gubid_error = gubid_lib_3_fn_8(v19, p1, &v20))) goto function_error_1000303;
    if (v20 != 0) {
    int64_t v21;
    if ((gubid_error = gubid_add(local_1000323, local_1000320, &v21))) goto function_error_1000303;
    *result = v21;
    return 0;
    } else {
    }
    int64_t v22;
    if ((gubid_error = gubid_add(local_1000323, INT64_C(1), &v22))) goto function_error_1000303;
    local_1000323 = v22;
    (void)local_1000323;
    }
    loop_break_14: ;
    gubid_error = INT64_C(10); goto function_error_1000303;
    *result = INT64_C(0);
    return 0;
    function_error_1000303: return gubid_error;
}

static int64_t gubid_fn_1000399(gubid_bytes p0, gubid_bytes p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1000399;
    (void)p0;
    (void)p1;
    int64_t v23;
    if ((gubid_error = gubid_fn_1000303(p0, p1, &v23))) goto function_error_1000399;
    int64_t local_1000418 = v23;
    (void)local_1000418;
    int64_t local_1000421 = INT64_C(0);
    (void)local_1000421;
    int64_t local_1000424 = INT64_C(1);
    (void)local_1000424;
    if (0) goto loop_continue_24;
    if (0) goto loop_break_24;
    for (;;) {
    loop_continue_24: ;
    if (local_1000424 == 0) break;
    int64_t v25;
    if ((gubid_error = gubid_lib_3_fn_3(p0, &v25))) goto function_error_1000399;
    int64_t v26 = (local_1000418 < v25);
    if (v26 != 0) {
    int64_t v27;
    if ((gubid_error = gubid_lib_3_fn_4(p0, local_1000418, &v27))) goto function_error_1000399;
    int64_t v28;
    if ((gubid_error = gubid_subtract(v27, INT64_C(48), &v28))) goto function_error_1000399;
    int64_t local_1000471 = v28;
    (void)local_1000471;
    int64_t v29 = ((-INT64_C(1)) < local_1000471);
    int64_t v30 = (v29 != 0);
    if (v30) {
    int64_t v31 = (local_1000471 < INT64_C(10));
    v30 = (v31 != 0);
    }
    if (v30 != 0) {
    int64_t v32;
    if ((gubid_error = gubid_multiply(local_1000421, INT64_C(10), &v32))) goto function_error_1000399;
    int64_t v33;
    if ((gubid_error = gubid_add(v32, local_1000471, &v33))) goto function_error_1000399;
    local_1000421 = v33;
    (void)local_1000421;
    int64_t v34;
    if ((gubid_error = gubid_add(local_1000418, INT64_C(1), &v34))) goto function_error_1000399;
    local_1000418 = v34;
    (void)local_1000418;
    } else {
    local_1000424 = INT64_C(0);
    (void)local_1000424;
    }
    } else {
    local_1000424 = INT64_C(0);
    (void)local_1000424;
    }
    }
    loop_break_24: ;
    *result = local_1000421;
    return 0;
    function_error_1000399: return gubid_error;
}

static int64_t gubid_fn_1000521(gubid_bytes p0, gubid_bytes p1, gubid_text *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1000521;
    (void)p0;
    (void)p1;
    int64_t v37;
    if ((gubid_error = gubid_fn_1000303(p0, p1, &v37))) goto function_error_1000521;
    int64_t local_1000540 = v37;
    (void)local_1000540;
    int64_t local_1000543 = local_1000540;
    (void)local_1000543;
    if (0) goto loop_continue_38;
    if (0) goto loop_break_38;
    for (;;) {
    loop_continue_38: ;
    int64_t v39;
    if ((gubid_error = gubid_lib_3_fn_4(p0, local_1000543, &v39))) goto function_error_1000521;
    int64_t v40 = (v39 == INT64_C(34));
    int64_t v41 = (v40 == 0);
    if (v41 == 0) break;
    int64_t v42;
    if ((gubid_error = gubid_add(local_1000543, INT64_C(1), &v42))) goto function_error_1000521;
    local_1000543 = v42;
    (void)local_1000543;
    }
    loop_break_38: ;
    int64_t v43;
    if ((gubid_error = gubid_subtract(local_1000543, local_1000540, &v43))) goto function_error_1000521;
    gubid_bytes v44;
    if ((gubid_error = gubid_lib_3_fn_5(p0, local_1000540, v43, &v44))) goto function_error_1000521;
    gubid_text v45;
    if ((gubid_error = gubid_lib_3_fn_11(v44, &v45))) goto function_error_1000521;
    *result = v45;
    return 0;
    function_error_1000521: return gubid_error;
}

static int64_t gubid_fn_1000600(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1000600;
    (void)p0;
    (void)p1;
    int64_t v59;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(152), &v59))) goto function_error_1000600;
    int64_t local_1000617 = v59;
    (void)local_1000617;
    int64_t v60;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(0), p0, &v60))) goto function_error_1000600;
    (void)(v60);
    int64_t v61;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v61))) goto function_error_1000600;
    int64_t v62;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(8), v61, &v62))) goto function_error_1000600;
    (void)(v62);
    int64_t v63;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v63))) goto function_error_1000600;
    int64_t v64;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(16), v63, &v64))) goto function_error_1000600;
    (void)(v64);
    int64_t v65;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v65))) goto function_error_1000600;
    int64_t v66;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(24), v65, &v66))) goto function_error_1000600;
    (void)(v66);
    int64_t v67;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v67))) goto function_error_1000600;
    int64_t v68;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(32), v67, &v68))) goto function_error_1000600;
    (void)(v68);
    int64_t v69;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v69))) goto function_error_1000600;
    int64_t v70;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(40), v69, &v70))) goto function_error_1000600;
    (void)(v70);
    int64_t v71;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v71))) goto function_error_1000600;
    int64_t v72;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(48), v71, &v72))) goto function_error_1000600;
    (void)(v72);
    int64_t v73;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(16), &v73))) goto function_error_1000600;
    int64_t v74;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(56), v73, &v74))) goto function_error_1000600;
    (void)(v74);
    int64_t v75;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(8192), &v75))) goto function_error_1000600;
    int64_t v76;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(64), v75, &v76))) goto function_error_1000600;
    (void)(v76);
    int64_t v77;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(16), &v77))) goto function_error_1000600;
    int64_t v78;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(72), v77, &v78))) goto function_error_1000600;
    (void)(v78);
    int64_t v79;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v79))) goto function_error_1000600;
    int64_t v80;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(80), v79, &v80))) goto function_error_1000600;
    (void)(v80);
    int64_t v81;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v81))) goto function_error_1000600;
    int64_t v82;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(88), v81, &v82))) goto function_error_1000600;
    (void)(v82);
    int64_t v83;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v83))) goto function_error_1000600;
    int64_t v84;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(96), v83, &v84))) goto function_error_1000600;
    (void)(v84);
    int64_t v85;
    if ((gubid_error = gubid_multiply(p1, INT64_C(8), &v85))) goto function_error_1000600;
    int64_t v86;
    if ((gubid_error = gubid_add(v85, INT64_C(8), &v86))) goto function_error_1000600;
    int64_t v87;
    if ((gubid_error = gubid_lib_6_fn_10(v86, &v87))) goto function_error_1000600;
    int64_t v88;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(104), v87, &v88))) goto function_error_1000600;
    (void)(v88);
    int64_t v89;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(112), p1, &v89))) goto function_error_1000600;
    (void)(v89);
    int64_t v90;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(120), INT64_C(32480), &v90))) goto function_error_1000600;
    (void)(v90);
    int64_t v91;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(128), INT64_C(0), &v91))) goto function_error_1000600;
    (void)(v91);
    int64_t v92;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(136), INT64_C(0), &v92))) goto function_error_1000600;
    (void)(v92);
    int64_t v93;
    if ((gubid_error = gubid_lib_9_fn_15(local_1000617, INT64_C(144), INT64_C(0), &v93))) goto function_error_1000600;
    (void)(v93);
    *result = local_1000617;
    return 0;
    function_error_1000600: return gubid_error;
}

static int64_t gubid_fn_1000824(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1000824;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v191;
    if ((gubid_error = gubid_lib_82_fn_4(p0, p2, p3, p1, &v191))) goto function_error_1000824;
    int64_t local_1000849 = v191;
    (void)local_1000849;
    int64_t v192;
    if ((gubid_error = gubid_lib_6_fn_11(p1, &v192))) goto function_error_1000824;
    int64_t v193 = (v192 < local_1000849);
    if (v193 != 0) {
    int64_t v194;
    if ((gubid_error = gubid_lib_6_fn_16(p1, local_1000849, &v194))) goto function_error_1000824;
    (void)(v194);
    int64_t v195;
    if ((gubid_error = gubid_lib_82_fn_4(p0, p2, p3, p1, &v195))) goto function_error_1000824;
    local_1000849 = v195;
    (void)local_1000849;
    } else {
    }
    *result = local_1000849;
    return 0;
    function_error_1000824: return gubid_error;
}

static int64_t gubid_fn_1000888(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1000888;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v252;
    if ((gubid_error = gubid_lib_6_fn_28(p0, p2, &v252))) goto function_error_1000888;
    int64_t local_1000908 = v252;
    (void)local_1000908;
    int64_t v253;
    if ((gubid_error = gubid_lib_6_fn_12(p0, p1, &v253))) goto function_error_1000888;
    if (v253 != 0) {
    int64_t v254;
    if ((gubid_error = gubid_subtract((-INT64_C(1)), local_1000908, &v254))) goto function_error_1000888;
    *result = v254;
    return 0;
    } else {
    }
    *result = local_1000908;
    return 0;
    function_error_1000888: return gubid_error;
}

static int64_t gubid_fn_1000936(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1000936;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v219;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v219))) goto function_error_1000936;
    int64_t local_1000954 = v219;
    (void)local_1000954;
    int64_t v220;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(16), &v220))) goto function_error_1000936;
    int64_t local_1000960 = v220;
    (void)local_1000960;
    int64_t v221;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v221))) goto function_error_1000936;
    int64_t local_1000966 = v221;
    (void)local_1000966;
    int64_t v222;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v222))) goto function_error_1000936;
    int64_t local_1000974 = v222;
    (void)local_1000974;
    int64_t v223;
    if ((gubid_error = gubid_add(p1, INT64_C(2), &v223))) goto function_error_1000936;
    int64_t v224;
    if ((gubid_error = gubid_lib_81_fn_7(local_1000974, v223, p2, local_1000954, local_1000960, local_1000966, &v224))) goto function_error_1000936;
    int64_t local_1000995 = v224;
    (void)local_1000995;
    int64_t local_1000998 = INT64_C(0);
    (void)local_1000998;
    int64_t v225 = (INT64_C(0) < local_1000995);
    if (v225 != 0) {
    int64_t v226;
    if ((gubid_error = gubid_lib_6_fn_28(local_1000966, INT64_C(0), &v226))) goto function_error_1000936;
    local_1000998 = v226;
    (void)local_1000998;
    } else {
    }
    int64_t v227;
    if ((gubid_error = gubid_lib_6_fn_17(local_1000954, &v227))) goto function_error_1000936;
    (void)(v227);
    int64_t v228;
    if ((gubid_error = gubid_lib_6_fn_17(local_1000960, &v228))) goto function_error_1000936;
    (void)(v228);
    int64_t v229;
    if ((gubid_error = gubid_lib_6_fn_17(local_1000966, &v229))) goto function_error_1000936;
    (void)(v229);
    *result = local_1000998;
    return 0;
    function_error_1000936: return gubid_error;
}

static int64_t gubid_fn_1001036(int64_t p0, gubid_text p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1001036;
    (void)p0;
    (void)p1;
    int64_t v198;
    if ((gubid_error = gubid_lib_84_fn_4(((gubid_text){(const unsigned char *)"\147\165\142\151\144\055\143\157\155\160\151\154\145\072\040\156\157\144\145\040", 20}), &v198))) goto function_error_1001036;
    (void)(v198);
    gubid_text v199;
    if ((gubid_error = gubid_lib_84_fn_6(p0, &v199))) goto function_error_1001036;
    int64_t v200;
    if ((gubid_error = gubid_lib_84_fn_4(v199, &v200))) goto function_error_1001036;
    (void)(v200);
    int64_t v201;
    if ((gubid_error = gubid_lib_84_fn_4(((gubid_text){(const unsigned char *)"\072\040", 2}), &v201))) goto function_error_1001036;
    (void)(v201);
    int64_t v202;
    if ((gubid_error = gubid_lib_84_fn_4(p1, &v202))) goto function_error_1001036;
    (void)(v202);
    int64_t v203;
    if ((gubid_error = gubid_lib_84_fn_4(((gubid_text){(const unsigned char *)"\012", 1}), &v203))) goto function_error_1001036;
    (void)(v203);
    gubid_error = INT64_C(10); goto function_error_1001036;
    *result = INT64_C(0);
    return 0;
    function_error_1001036: return gubid_error;
}

static int64_t gubid_fn_1001076(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1001076;
    (void)p0;
    (void)p1;
    int64_t v669;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v669))) goto function_error_1001076;
    int64_t local_1001095 = v669;
    (void)local_1001095;
    int64_t v670;
    if ((gubid_error = gubid_add(local_1001095, p1, &v670))) goto function_error_1001076;
    int64_t v671;
    if ((gubid_error = gubid_add(v670, INT64_C(8), &v671))) goto function_error_1001076;
    int64_t local_1001108 = v671;
    (void)local_1001108;
    int64_t v672;
    if ((gubid_error = gubid_lib_6_fn_11(p0, &v672))) goto function_error_1001076;
    int64_t v673 = (v672 < local_1001108);
    if (v673 != 0) {
    int64_t v674;
    if ((gubid_error = gubid_add(local_1001108, local_1001108, &v674))) goto function_error_1001076;
    int64_t v675;
    if ((gubid_error = gubid_lib_6_fn_16(p0, v674, &v675))) goto function_error_1001076;
    (void)(v675);
    } else {
    }
    int64_t v676;
    if ((gubid_error = gubid_add(local_1001095, p1, &v676))) goto function_error_1001076;
    int64_t v677;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(0), v676, &v677))) goto function_error_1001076;
    (void)(v677);
    *result = local_1001095;
    return 0;
    function_error_1001076: return gubid_error;
}

static int64_t gubid_fn_1001154(int64_t p0, gubid_bytes p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1001154;
    (void)p0;
    (void)p1;
    int64_t v678;
    if ((gubid_error = gubid_lib_3_fn_3(p1, &v678))) goto function_error_1001154;
    int64_t v679;
    if ((gubid_error = gubid_fn_1001076(p0, v678, &v679))) goto function_error_1001154;
    int64_t local_1001176 = v679;
    (void)local_1001176;
    int64_t v680;
    if ((gubid_error = gubid_add(local_1001176, INT64_C(8), &v680))) goto function_error_1001154;
    int64_t v681;
    if ((gubid_error = gubid_lib_6_fn_20(p0, v680, p1, &v681))) goto function_error_1001154;
    (void)(v681);
    *result = INT64_C(0);
    return 0;
    function_error_1001154: return gubid_error;
}

static int64_t gubid_fn_1001195(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1001195;
    (void)p0;
    (void)p1;
    int64_t v1690;
    if ((gubid_error = gubid_lib_6_fn_28(p1, INT64_C(0), &v1690))) goto function_error_1001195;
    int64_t local_1001214 = v1690;
    (void)local_1001214;
    int64_t v1691;
    if ((gubid_error = gubid_fn_1001076(p0, local_1001214, &v1691))) goto function_error_1001195;
    int64_t local_1001222 = v1691;
    (void)local_1001222;
    int64_t v1692;
    if ((gubid_error = gubid_add(local_1001222, INT64_C(8), &v1692))) goto function_error_1001195;
    int64_t v1693;
    if ((gubid_error = gubid_lib_6_fn_15(p1, INT64_C(8), p0, v1692, local_1001214, &v1693))) goto function_error_1001195;
    (void)(v1693);
    *result = INT64_C(0);
    return 0;
    function_error_1001195: return gubid_error;
}

static int64_t gubid_fn_1001245(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1001245;
    (void)p0;
    (void)p1;
    int64_t v944;
    if ((gubid_error = gubid_lib_6_fn_28(p1, INT64_C(0), &v944))) goto function_error_1001245;
    int64_t local_1001264 = v944;
    (void)local_1001264;
    int64_t v945;
    if ((gubid_error = gubid_fn_1001076(p0, local_1001264, &v945))) goto function_error_1001245;
    int64_t local_1001272 = v945;
    (void)local_1001272;
    int64_t v946;
    if ((gubid_error = gubid_add(local_1001272, INT64_C(8), &v946))) goto function_error_1001245;
    int64_t v947;
    if ((gubid_error = gubid_lib_6_fn_15(p1, INT64_C(8), p0, v946, local_1001264, &v947))) goto function_error_1001245;
    (void)(v947);
    int64_t v948;
    if ((gubid_error = gubid_lib_6_fn_17(p1, &v948))) goto function_error_1001245;
    (void)(v948);
    *result = INT64_C(0);
    return 0;
    function_error_1001245: return gubid_error;
}

static int64_t gubid_fn_1001299(int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1001299;
    int64_t v633;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(64), &v633))) goto function_error_1001299;
    *result = v633;
    return 0;
    function_error_1001299: return gubid_error;
}

static int64_t gubid_fn_1001317(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1001317;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v248;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v248))) goto function_error_1001317;
    int64_t local_1001337 = v248;
    (void)local_1001337;
    int64_t v249;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v249))) goto function_error_1001317;
    int64_t v250;
    if ((gubid_error = gubid_fn_1000824(v249, local_1001337, p1, p2, &v250))) goto function_error_1001317;
    (void)(v250);
    int64_t v251;
    if ((gubid_error = gubid_lib_6_fn_28(local_1001337, INT64_C(24), &v251))) goto function_error_1001317;
    int64_t local_1001360 = v251;
    (void)local_1001360;
    int64_t v255;
    if ((gubid_error = gubid_fn_1000888(local_1001337, INT64_C(9), INT64_C(48), &v255))) goto function_error_1001317;
    int64_t local_1001370 = v255;
    (void)local_1001370;
    int64_t v256;
    if ((gubid_error = gubid_fn_1000888(local_1001337, INT64_C(8), INT64_C(16), &v256))) goto function_error_1001317;
    int64_t local_1001380 = v256;
    (void)local_1001380;
    int64_t v257;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(16), &v257))) goto function_error_1001317;
    int64_t local_1001388 = v257;
    (void)local_1001388;
    int64_t v258;
    if ((gubid_error = gubid_lib_7_fn_21(local_1001388, local_1001360, &v258))) goto function_error_1001317;
    int64_t local_1001396 = v258;
    (void)local_1001396;
    int64_t local_1001399 = INT64_C(1);
    (void)local_1001399;
    if (0) goto loop_continue_259;
    if (0) goto loop_break_259;
    for (;;) {
    loop_continue_259: ;
    if (local_1001399 == 0) break;
    int64_t v260;
    if ((gubid_error = gubid_lib_7_fn_2(local_1001388, &v260))) goto function_error_1001317;
    int64_t v261 = (local_1001396 < v260);
    if (v261 != 0) {
    int64_t v262;
    if ((gubid_error = gubid_lib_7_fn_3(local_1001388, local_1001396, &v262))) goto function_error_1001317;
    int64_t v263 = (v262 == local_1001360);
    int64_t v264 = (v263 != 0);
    if (v264) {
    int64_t v265;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(40), &v265))) goto function_error_1001317;
    int64_t v266;
    if ((gubid_error = gubid_lib_7_fn_3(v265, local_1001396, &v266))) goto function_error_1001317;
    int64_t v267 = (v266 < local_1001370);
    int64_t v268 = (v267 != 0);
    if (!v268) {
    int64_t v269;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(40), &v269))) goto function_error_1001317;
    int64_t v270;
    if ((gubid_error = gubid_lib_7_fn_3(v269, local_1001396, &v270))) goto function_error_1001317;
    int64_t v271 = (v270 == local_1001370);
    int64_t v272 = (v271 != 0);
    if (v272) {
    int64_t v273;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(256), &v273))) goto function_error_1001317;
    int64_t v274;
    if ((gubid_error = gubid_lib_7_fn_3(v273, local_1001396, &v274))) goto function_error_1001317;
    int64_t v275 = (v274 < local_1001380);
    v272 = (v275 != 0);
    }
    v268 = (v272 != 0);
    }
    v264 = (v268 != 0);
    }
    if (v264 != 0) {
    int64_t v276;
    if ((gubid_error = gubid_add(local_1001396, INT64_C(1), &v276))) goto function_error_1001317;
    local_1001396 = v276;
    (void)local_1001396;
    } else {
    local_1001399 = INT64_C(0);
    (void)local_1001399;
    }
    } else {
    local_1001399 = INT64_C(0);
    (void)local_1001399;
    }
    }
    loop_break_259: ;
    int64_t v277;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(256), &v277))) goto function_error_1001317;
    int64_t v278;
    if ((gubid_error = gubid_lib_7_fn_12(v277, local_1001396, local_1001380, &v278))) goto function_error_1001317;
    (void)(v278);
    int64_t v279;
    if ((gubid_error = gubid_lib_7_fn_12(local_1001388, local_1001396, local_1001360, &v279))) goto function_error_1001317;
    (void)(v279);
    int64_t v280;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(24), &v280))) goto function_error_1001317;
    int64_t v281;
    if ((gubid_error = gubid_lib_6_fn_28(local_1001337, INT64_C(32), &v281))) goto function_error_1001317;
    int64_t v282;
    if ((gubid_error = gubid_lib_7_fn_12(v280, local_1001396, v281, &v282))) goto function_error_1001317;
    (void)(v282);
    int64_t v283;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(32), &v283))) goto function_error_1001317;
    int64_t v284;
    if ((gubid_error = gubid_lib_6_fn_28(local_1001337, INT64_C(40), &v284))) goto function_error_1001317;
    int64_t v285;
    if ((gubid_error = gubid_lib_7_fn_12(v283, local_1001396, v284, &v285))) goto function_error_1001317;
    (void)(v285);
    int64_t v286;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(40), &v286))) goto function_error_1001317;
    int64_t v287;
    if ((gubid_error = gubid_lib_7_fn_12(v286, local_1001396, local_1001370, &v287))) goto function_error_1001317;
    (void)(v287);
    *result = INT64_C(0);
    return 0;
    function_error_1001317: return gubid_error;
}

static int64_t gubid_fn_1001596(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1001596;
    (void)p0;
    (void)p1;
    int64_t v366;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(16), &v366))) goto function_error_1001596;
    int64_t v367;
    if ((gubid_error = gubid_lib_7_fn_21(v366, p1, &v367))) goto function_error_1001596;
    *result = v367;
    return 0;
    function_error_1001596: return gubid_error;
}

static int64_t gubid_fn_1001623(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1001623;
    (void)p0;
    (void)p1;
    int64_t v486;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(16), &v486))) goto function_error_1001623;
    int64_t v487;
    if ((gubid_error = gubid_add(p1, INT64_C(1), &v487))) goto function_error_1001623;
    int64_t v488;
    if ((gubid_error = gubid_lib_7_fn_21(v486, v487, &v488))) goto function_error_1001623;
    int64_t v489;
    if ((gubid_error = gubid_fn_1001596(p0, p1, &v489))) goto function_error_1001623;
    int64_t v490;
    if ((gubid_error = gubid_subtract(v488, v489, &v490))) goto function_error_1001623;
    *result = v490;
    return 0;
    function_error_1001623: return gubid_error;
}

static int64_t gubid_fn_1001665(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1001665;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v513;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(24), &v513))) goto function_error_1001665;
    int64_t v514;
    if ((gubid_error = gubid_fn_1001596(p0, p1, &v514))) goto function_error_1001665;
    int64_t v515;
    if ((gubid_error = gubid_add(v514, p2, &v515))) goto function_error_1001665;
    int64_t v516;
    if ((gubid_error = gubid_lib_7_fn_3(v513, v515, &v516))) goto function_error_1001665;
    *result = v516;
    return 0;
    function_error_1001665: return gubid_error;
}

static int64_t gubid_fn_1001703(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1001703;
    (void)p0;
    (void)p1;
    int64_t v306;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v306))) goto function_error_1001703;
    int64_t v307;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v307))) goto function_error_1001703;
    int64_t v308;
    if ((gubid_error = gubid_fn_1000824(v306, v307, INT64_C(2), p1, &v308))) goto function_error_1001703;
    int64_t local_1001736 = v308;
    (void)local_1001736;
    int64_t v309 = (INT64_C(0) < local_1001736);
    if (v309 != 0) {
    } else {
    int64_t v310;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\156\157\144\145\040\144\157\145\163\040\156\157\164\040\145\170\151\163\164", 23}), &v310))) goto function_error_1001703;
    (void)(v310);
    }
    int64_t v311;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v311))) goto function_error_1001703;
    int64_t v312;
    if ((gubid_error = gubid_fn_1000888(v311, INT64_C(8), INT64_C(16), &v312))) goto function_error_1001703;
    *result = v312;
    return 0;
    function_error_1001703: return gubid_error;
}

static int64_t gubid_fn_1001773(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1001773;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v301;
    if ((gubid_error = gubid_subtract(p2, INT64_C(1), &v301))) goto function_error_1001773;
    int64_t v302;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(304), &v302))) goto function_error_1001773;
    int64_t v303 = (v301 < v302);
    if (v303 != 0) {
    } else {
    int64_t v304;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\146\145\141\164\165\162\145\040\162\145\161\165\151\162\145\163\040\141\040\156\145\167\145\162\040\154\141\156\147\165\141\147\145\040\166\145\162\163\151\157\156", 46}), &v304))) goto function_error_1001773;
    (void)(v304);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1001773: return gubid_error;
}

static int64_t gubid_fn_1001820(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1001820;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v425;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(304), &v425))) goto function_error_1001820;
    int64_t v426 = (INT64_C(22) < v425);
    if (v426 != 0) {
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t local_1001857 = INT64_C(0);
    (void)local_1001857;
    int64_t v427 = (p2 == INT64_C(17));
    if (v427 != 0) {
    local_1001857 = INT64_C(3);
    (void)local_1001857;
    } else {
    }
    int64_t v428 = (p2 == INT64_C(18));
    if (v428 != 0) {
    local_1001857 = INT64_C(3);
    (void)local_1001857;
    } else {
    }
    int64_t v429 = (p2 == INT64_C(20));
    if (v429 != 0) {
    local_1001857 = INT64_C(3);
    (void)local_1001857;
    } else {
    }
    int64_t v430 = (p2 == INT64_C(21));
    if (v430 != 0) {
    local_1001857 = INT64_C(3);
    (void)local_1001857;
    } else {
    }
    int64_t v431 = (p2 == INT64_C(24));
    if (v431 != 0) {
    local_1001857 = INT64_C(5);
    (void)local_1001857;
    } else {
    }
    int64_t v432 = (p2 == INT64_C(25));
    if (v432 != 0) {
    local_1001857 = INT64_C(5);
    (void)local_1001857;
    } else {
    }
    int64_t v433 = (p2 == INT64_C(26));
    if (v433 != 0) {
    local_1001857 = INT64_C(5);
    (void)local_1001857;
    } else {
    }
    int64_t v434 = (p2 == INT64_C(27));
    if (v434 != 0) {
    local_1001857 = INT64_C(5);
    (void)local_1001857;
    } else {
    }
    int64_t v435 = (p2 == INT64_C(28));
    if (v435 != 0) {
    local_1001857 = INT64_C(8);
    (void)local_1001857;
    } else {
    }
    int64_t v436 = (p2 == INT64_C(29));
    if (v436 != 0) {
    local_1001857 = INT64_C(14);
    (void)local_1001857;
    } else {
    }
    int64_t v437 = (p2 == INT64_C(30));
    if (v437 != 0) {
    local_1001857 = INT64_C(14);
    (void)local_1001857;
    } else {
    }
    int64_t v438 = (p2 == INT64_C(31));
    if (v438 != 0) {
    local_1001857 = INT64_C(16);
    (void)local_1001857;
    } else {
    }
    int64_t v439 = (p2 == INT64_C(32));
    if (v439 != 0) {
    local_1001857 = INT64_C(23);
    (void)local_1001857;
    } else {
    }
    int64_t v440 = (p1 < INT64_C(1000000));
    if (v440 != 0) {
    int64_t v441 = (INT64_C(4) < p1);
    int64_t v442 = (v441 != 0);
    if (v442) {
    int64_t v443 = (p1 < INT64_C(6));
    v442 = (v443 != 0);
    }
    if (v442 != 0) {
    local_1001857 = INT64_C(3);
    (void)local_1001857;
    } else {
    }
    int64_t v444 = (INT64_C(14) < p1);
    int64_t v445 = (v444 != 0);
    if (v445) {
    int64_t v446 = (p1 < INT64_C(19));
    v445 = (v446 != 0);
    }
    if (v445 != 0) {
    local_1001857 = INT64_C(4);
    (void)local_1001857;
    } else {
    }
    int64_t v447 = (INT64_C(18) < p1);
    int64_t v448 = (v447 != 0);
    if (v448) {
    int64_t v449 = (p1 < INT64_C(46));
    v448 = (v449 != 0);
    }
    if (v448 != 0) {
    local_1001857 = INT64_C(5);
    (void)local_1001857;
    } else {
    }
    int64_t v450 = (INT64_C(45) < p1);
    int64_t v451 = (v450 != 0);
    if (v451) {
    int64_t v452 = (p1 < INT64_C(49));
    v451 = (v452 != 0);
    }
    if (v451 != 0) {
    local_1001857 = INT64_C(6);
    (void)local_1001857;
    } else {
    }
    int64_t v453 = (INT64_C(48) < p1);
    int64_t v454 = (v453 != 0);
    if (v454) {
    int64_t v455 = (p1 < INT64_C(66));
    v454 = (v455 != 0);
    }
    if (v454 != 0) {
    local_1001857 = INT64_C(7);
    (void)local_1001857;
    } else {
    }
    int64_t v456 = (INT64_C(65) < p1);
    int64_t v457 = (v456 != 0);
    if (v457) {
    int64_t v458 = (p1 < INT64_C(73));
    v457 = (v458 != 0);
    }
    if (v457 != 0) {
    local_1001857 = INT64_C(9);
    (void)local_1001857;
    } else {
    }
    int64_t v459 = (INT64_C(72) < p1);
    int64_t v460 = (v459 != 0);
    if (v460) {
    int64_t v461 = (p1 < INT64_C(83));
    v460 = (v461 != 0);
    }
    if (v460 != 0) {
    local_1001857 = INT64_C(10);
    (void)local_1001857;
    } else {
    }
    int64_t v462 = (INT64_C(82) < p1);
    int64_t v463 = (v462 != 0);
    if (v463) {
    int64_t v464 = (p1 < INT64_C(94));
    v463 = (v464 != 0);
    }
    if (v463 != 0) {
    local_1001857 = INT64_C(11);
    (void)local_1001857;
    } else {
    }
    int64_t v465 = (INT64_C(93) < p1);
    int64_t v466 = (v465 != 0);
    if (v466) {
    int64_t v467 = (p1 < INT64_C(109));
    v466 = (v467 != 0);
    }
    if (v466 != 0) {
    local_1001857 = INT64_C(12);
    (void)local_1001857;
    } else {
    }
    int64_t v468 = (INT64_C(108) < p1);
    int64_t v469 = (v468 != 0);
    if (v469) {
    int64_t v470 = (p1 < INT64_C(113));
    v469 = (v470 != 0);
    }
    if (v469 != 0) {
    local_1001857 = INT64_C(13);
    (void)local_1001857;
    } else {
    }
    int64_t v471 = (INT64_C(112) < p1);
    int64_t v472 = (v471 != 0);
    if (v472) {
    int64_t v473 = (p1 < INT64_C(120));
    v472 = (v473 != 0);
    }
    if (v472 != 0) {
    local_1001857 = INT64_C(14);
    (void)local_1001857;
    } else {
    }
    int64_t v474 = (INT64_C(119) < p1);
    int64_t v475 = (v474 != 0);
    if (v475) {
    int64_t v476 = (p1 < INT64_C(122));
    v475 = (v476 != 0);
    }
    if (v475 != 0) {
    local_1001857 = INT64_C(16);
    (void)local_1001857;
    } else {
    }
    int64_t v477 = (INT64_C(121) < p1);
    int64_t v478 = (v477 != 0);
    if (v478) {
    int64_t v479 = (p1 < INT64_C(123));
    v478 = (v479 != 0);
    }
    if (v478 != 0) {
    local_1001857 = INT64_C(19);
    (void)local_1001857;
    } else {
    }
    int64_t v480 = (INT64_C(122) < p1);
    int64_t v481 = (v480 != 0);
    if (v481) {
    int64_t v482 = (p1 < INT64_C(128));
    v481 = (v482 != 0);
    }
    if (v481 != 0) {
    local_1001857 = INT64_C(21);
    (void)local_1001857;
    } else {
    }
    } else {
    }
    int64_t v483;
    if ((gubid_error = gubid_fn_1001773(p0, p1, local_1001857, &v483))) goto function_error_1001820;
    (void)(v483);
    *result = INT64_C(0);
    return 0;
    function_error_1001820: return gubid_error;
}

static int64_t gubid_fn_1002429(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1002429;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v419;
    if ((gubid_error = gubid_fn_1001703(p0, p1, &v419))) goto function_error_1002429;
    int64_t v420 = (v419 == p2);
    if (v420 != 0) {
    } else {
    int64_t v421;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\156\157\144\145\040\151\163\040\156\157\164\040\163\165\160\160\157\162\164\145\144\040\150\145\162\145\040\171\145\164", 35}), &v421))) goto function_error_1002429;
    (void)(v421);
    }
    int64_t v422;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v422))) goto function_error_1002429;
    int64_t v423;
    if ((gubid_error = gubid_lib_6_fn_12(v422, INT64_C(9), &v423))) goto function_error_1002429;
    if (v423 != 0) {
    } else {
    int64_t v424;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\151\156\141\143\164\151\166\145\040\156\157\144\145\163\040\141\162\145\040\156\157\164\040\163\165\160\160\157\162\164\145\144", 32}), &v424))) goto function_error_1002429;
    (void)(v424);
    }
    int64_t v484;
    if ((gubid_error = gubid_fn_1001820(p0, p1, p2, &v484))) goto function_error_1002429;
    (void)(v484);
    *result = INT64_C(0);
    return 0;
    function_error_1002429: return gubid_error;
}

static int64_t gubid_fn_1002503(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1002503;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v494;
    if ((gubid_error = gubid_fn_1001596(p0, p1, &v494))) goto function_error_1002503;
    int64_t v495;
    if ((gubid_error = gubid_add(v494, p2, &v495))) goto function_error_1002503;
    int64_t local_1002529 = v495;
    (void)local_1002529;
    int64_t v496;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(32), &v496))) goto function_error_1002503;
    int64_t v497;
    if ((gubid_error = gubid_lib_7_fn_3(v496, local_1002529, &v497))) goto function_error_1002503;
    int64_t v498 = (v497 == p3);
    if (v498 != 0) {
    } else {
    int64_t v499;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\145\144\147\145\040\163\150\141\160\145", 22}), &v499))) goto function_error_1002503;
    (void)(v499);
    }
    int64_t v500 = (INT64_C(0) < p2);
    if (v500 != 0) {
    int64_t v501;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(40), &v501))) goto function_error_1002503;
    int64_t v502;
    if ((gubid_error = gubid_lib_7_fn_3(v501, local_1002529, &v502))) goto function_error_1002503;
    int64_t v503;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(40), &v503))) goto function_error_1002503;
    int64_t v504;
    if ((gubid_error = gubid_subtract(local_1002529, INT64_C(1), &v504))) goto function_error_1002503;
    int64_t v505;
    if ((gubid_error = gubid_lib_7_fn_3(v503, v504, &v505))) goto function_error_1002503;
    int64_t v506 = (v502 == v505);
    int64_t v507 = (v506 == 0);
    if (v507 != 0) {
    } else {
    int64_t v508;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\151\145\144\040\145\144\147\145\040\160\157\163\151\164\151\157\156\163", 19}), &v508))) goto function_error_1002503;
    (void)(v508);
    }
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1002503: return gubid_error;
}

static int64_t gubid_fn_1002624(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1002624;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    int64_t v485;
    if ((gubid_error = gubid_fn_1002429(p0, p1, p2, &v485))) goto function_error_1002624;
    (void)(v485);
    int64_t local_1002650 = INT64_C(0);
    (void)local_1002650;
    if (p3 != 0) {
    local_1002650 = INT64_C(1);
    (void)local_1002650;
    } else {
    }
    if (p4 != 0) {
    local_1002650 = INT64_C(2);
    (void)local_1002650;
    } else {
    }
    if (p5 != 0) {
    local_1002650 = INT64_C(3);
    (void)local_1002650;
    } else {
    }
    int64_t v491;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v491))) goto function_error_1002624;
    int64_t v492 = (v491 == local_1002650);
    if (v492 != 0) {
    } else {
    int64_t v493;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\145\144\147\145\040\163\150\141\160\145", 22}), &v493))) goto function_error_1002624;
    (void)(v493);
    }
    if (p3 != 0) {
    int64_t v509;
    if ((gubid_error = gubid_fn_1002503(p0, p1, INT64_C(0), p3, &v509))) goto function_error_1002624;
    (void)(v509);
    } else {
    }
    if (p4 != 0) {
    int64_t v510;
    if ((gubid_error = gubid_fn_1002503(p0, p1, INT64_C(1), p4, &v510))) goto function_error_1002624;
    (void)(v510);
    } else {
    }
    if (p5 != 0) {
    int64_t v511;
    if ((gubid_error = gubid_fn_1002503(p0, p1, INT64_C(2), p5, &v511))) goto function_error_1002624;
    (void)(v511);
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1002624: return gubid_error;
}

static int64_t gubid_fn_1002764(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1002764;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v523;
    if ((gubid_error = gubid_fn_1002429(p0, p1, p2, &v523))) goto function_error_1002764;
    (void)(v523);
    int64_t v524;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v524))) goto function_error_1002764;
    int64_t local_1002792 = v524;
    (void)local_1002792;
    int64_t local_1002795 = INT64_C(0);
    (void)local_1002795;
    if (0) goto loop_continue_525;
    if (0) goto loop_break_525;
    for (;;) {
    loop_continue_525: ;
    int64_t v526 = (local_1002795 < local_1002792);
    if (v526 == 0) break;
    int64_t v527;
    if ((gubid_error = gubid_fn_1002503(p0, p1, local_1002795, INT64_C(1), &v527))) goto function_error_1002764;
    (void)(v527);
    int64_t v528;
    if ((gubid_error = gubid_add(local_1002795, INT64_C(1), &v528))) goto function_error_1002764;
    local_1002795 = v528;
    (void)local_1002795;
    }
    loop_break_525: ;
    *result = local_1002792;
    return 0;
    function_error_1002764: return gubid_error;
}

static int64_t gubid_fn_1002839(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1002839;
    (void)p0;
    int64_t v348;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(16), &v348))) goto function_error_1002839;
    int64_t local_1002857 = v348;
    (void)local_1002857;
    int64_t v349;
    if ((gubid_error = gubid_lib_7_fn_2(local_1002857, &v349))) goto function_error_1002839;
    int64_t local_1002863 = v349;
    (void)local_1002863;
    int64_t v350;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v350))) goto function_error_1002839;
    int64_t local_1002869 = v350;
    (void)local_1002869;
    int64_t v351;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v351))) goto function_error_1002839;
    int64_t local_1002875 = v351;
    (void)local_1002875;
    int64_t v352;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v352))) goto function_error_1002839;
    int64_t local_1002881 = v352;
    (void)local_1002881;
    int64_t v353;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v353))) goto function_error_1002839;
    int64_t local_1002887 = v353;
    (void)local_1002887;
    int64_t local_1002890 = INT64_C(0);
    (void)local_1002890;
    if (0) goto loop_continue_354;
    if (0) goto loop_break_354;
    for (;;) {
    loop_continue_354: ;
    int64_t v355 = (local_1002890 < local_1002863);
    if (v355 == 0) break;
    int64_t v356;
    if ((gubid_error = gubid_lib_7_fn_3(local_1002857, local_1002890, &v356))) goto function_error_1002839;
    int64_t local_1002919 = v356;
    (void)local_1002919;
    int64_t v357 = (local_1002919 != 0);
    if (v357) {
    int64_t v364;
    if ((gubid_error = gubid_fn_1016209(local_1002869, local_1002919, &v364))) goto function_error_1002839;
    v357 = (v364 != 0);
    }
    if (v357 != 0) {
    int64_t v365;
    if ((gubid_error = gubid_lib_7_fn_5(local_1002881, local_1002919, &v365))) goto function_error_1002839;
    (void)(v365);
    int64_t v368;
    if ((gubid_error = gubid_fn_1001596(p0, local_1002919, &v368))) goto function_error_1002839;
    int64_t v369;
    if ((gubid_error = gubid_lib_7_fn_5(local_1002887, v368, &v369))) goto function_error_1002839;
    (void)(v369);
    if (0) goto loop_continue_370;
    if (0) goto loop_break_370;
    for (;;) {
    loop_continue_370: ;
    int64_t v371;
    if ((gubid_error = gubid_lib_7_fn_2(local_1002881, &v371))) goto function_error_1002839;
    if (v371 == 0) break;
    int64_t v372;
    if ((gubid_error = gubid_lib_7_fn_2(local_1002881, &v372))) goto function_error_1002839;
    int64_t v373;
    if ((gubid_error = gubid_subtract(v372, INT64_C(1), &v373))) goto function_error_1002839;
    int64_t local_1002984 = v373;
    (void)local_1002984;
    int64_t v374;
    if ((gubid_error = gubid_lib_7_fn_3(local_1002881, local_1002984, &v374))) goto function_error_1002839;
    int64_t local_1002992 = v374;
    (void)local_1002992;
    int64_t v375;
    if ((gubid_error = gubid_lib_7_fn_3(local_1002887, local_1002984, &v375))) goto function_error_1002839;
    int64_t local_1003000 = v375;
    (void)local_1003000;
    int64_t v376;
    if ((gubid_error = gubid_lib_7_fn_7(local_1002887, local_1002984, &v376))) goto function_error_1002839;
    (void)(v376);
    int64_t local_1003009 = INT64_C(0);
    (void)local_1003009;
    int64_t v377 = (local_1003000 < local_1002863);
    if (v377 != 0) {
    int64_t v378;
    if ((gubid_error = gubid_lib_7_fn_3(local_1002857, local_1003000, &v378))) goto function_error_1002839;
    int64_t v379 = (v378 == local_1002992);
    local_1003009 = v379;
    (void)local_1003009;
    } else {
    }
    if (local_1003009 != 0) {
    int64_t v380;
    if ((gubid_error = gubid_add(local_1003000, INT64_C(1), &v380))) goto function_error_1002839;
    int64_t v381;
    if ((gubid_error = gubid_lib_7_fn_5(local_1002887, v380, &v381))) goto function_error_1002839;
    (void)(v381);
    int64_t v382;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(32), &v382))) goto function_error_1002839;
    int64_t v383;
    if ((gubid_error = gubid_lib_7_fn_3(v382, local_1003000, &v383))) goto function_error_1002839;
    int64_t v384 = (v383 == INT64_C(1));
    if (v384 != 0) {
    int64_t v385;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(24), &v385))) goto function_error_1002839;
    int64_t v386;
    if ((gubid_error = gubid_lib_7_fn_3(v385, local_1003000, &v386))) goto function_error_1002839;
    int64_t local_1003089 = v386;
    (void)local_1003089;
    int64_t v387;
    if ((gubid_error = gubid_fn_1016209(local_1002869, local_1003089, &v387))) goto function_error_1002839;
    if (v387 != 0) {
    int64_t v388;
    if ((gubid_error = gubid_lib_7_fn_5(local_1002881, local_1003089, &v388))) goto function_error_1002839;
    (void)(v388);
    int64_t v389;
    if ((gubid_error = gubid_fn_1001596(p0, local_1003089, &v389))) goto function_error_1002839;
    int64_t v390;
    if ((gubid_error = gubid_lib_7_fn_5(local_1002887, v389, &v390))) goto function_error_1002839;
    (void)(v390);
    } else {
    int64_t v391;
    if ((gubid_error = gubid_lib_7_fn_19(local_1002875, local_1003089, &v391))) goto function_error_1002839;
    if (v391 != 0) {
    } else {
    int64_t v392;
    if ((gubid_error = gubid_fn_1001036(local_1003089, ((gubid_text){(const unsigned char *)"\143\157\156\164\141\151\156\155\145\156\164\040\145\144\147\145\163\040\146\157\162\155\040\141\040\143\171\143\154\145", 30}), &v392))) goto function_error_1002839;
    (void)(v392);
    }
    }
    } else {
    }
    } else {
    int64_t v393;
    if ((gubid_error = gubid_lib_7_fn_7(local_1002881, local_1002984, &v393))) goto function_error_1002839;
    (void)(v393);
    int64_t v394;
    if ((gubid_error = gubid_fn_1016209(local_1002875, local_1002992, &v394))) goto function_error_1002839;
    (void)(v394);
    }
    }
    loop_break_370: ;
    } else {
    }
    int64_t v395;
    if ((gubid_error = gubid_add(local_1002890, INT64_C(1), &v395))) goto function_error_1002839;
    local_1002890 = v395;
    (void)local_1002890;
    }
    loop_break_354: ;
    int64_t v396;
    if ((gubid_error = gubid_lib_7_fn_10(local_1002869, &v396))) goto function_error_1002839;
    (void)(v396);
    int64_t v397;
    if ((gubid_error = gubid_lib_7_fn_10(local_1002875, &v397))) goto function_error_1002839;
    (void)(v397);
    int64_t v398;
    if ((gubid_error = gubid_lib_7_fn_10(local_1002881, &v398))) goto function_error_1002839;
    (void)(v398);
    int64_t v399;
    if ((gubid_error = gubid_lib_7_fn_10(local_1002887, &v399))) goto function_error_1002839;
    (void)(v399);
    *result = INT64_C(0);
    return 0;
    function_error_1002839: return gubid_error;
}

static int64_t gubid_fn_1003179(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1003179;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v298;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v298))) goto function_error_1003179;
    int64_t v299;
    if ((gubid_error = gubid_fn_1000936(v298, INT64_C(7), INT64_C(0), &v299))) goto function_error_1003179;
    int64_t local_1003206 = v299;
    (void)local_1003206;
    if (0) goto loop_continue_300;
    if (0) goto loop_break_300;
    for (;;) {
    loop_continue_300: ;
    if (local_1003206 == 0) break;
    int64_t v305;
    if ((gubid_error = gubid_fn_1001773(p0, local_1003206, INT64_C(2), &v305))) goto function_error_1003179;
    (void)(v305);
    int64_t v313;
    if ((gubid_error = gubid_fn_1001703(p0, local_1003206, &v313))) goto function_error_1003179;
    int64_t v314 = (v313 == INT64_C(16));
    if (v314 != 0) {
    } else {
    int64_t v315;
    if ((gubid_error = gubid_fn_1001036(local_1003206, ((gubid_text){(const unsigned char *)"\164\150\145\040\154\151\142\162\141\162\171\040\142\151\156\144\151\156\147\040\151\163\040\156\157\164\040\157\156\040\141\156\040\145\170\164\145\162\156\141\154\040\146\165\156\143\164\151\157\156", 50}), &v315))) goto function_error_1003179;
    (void)(v315);
    }
    int64_t v316;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v316))) goto function_error_1003179;
    int64_t v317;
    if ((gubid_error = gubid_fn_1000936(v316, INT64_C(7), local_1003206, &v317))) goto function_error_1003179;
    local_1003206 = v317;
    (void)local_1003206;
    }
    loop_break_300: ;
    int64_t v318;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v318))) goto function_error_1003179;
    int64_t v319;
    if ((gubid_error = gubid_fn_1000936(v318, INT64_C(4), INT64_C(0), &v319))) goto function_error_1003179;
    int64_t local_1003283 = v319;
    (void)local_1003283;
    if (0) goto loop_continue_320;
    if (0) goto loop_break_320;
    for (;;) {
    loop_continue_320: ;
    if (local_1003283 == 0) break;
    int64_t v321;
    if ((gubid_error = gubid_fn_1001703(p0, local_1003283, &v321))) goto function_error_1003179;
    (void)(v321);
    int64_t v322;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v322))) goto function_error_1003179;
    int64_t v323;
    if ((gubid_error = gubid_fn_1000936(v322, INT64_C(4), local_1003283, &v323))) goto function_error_1003179;
    local_1003283 = v323;
    (void)local_1003283;
    }
    loop_break_320: ;
    int64_t v324;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v324))) goto function_error_1003179;
    int64_t v325;
    if ((gubid_error = gubid_fn_1000936(v324, INT64_C(5), INT64_C(0), &v325))) goto function_error_1003179;
    int64_t local_1003334 = v325;
    (void)local_1003334;
    if (0) goto loop_continue_326;
    if (0) goto loop_break_326;
    for (;;) {
    loop_continue_326: ;
    if (local_1003334 == 0) break;
    int64_t v327;
    if ((gubid_error = gubid_fn_1001703(p0, local_1003334, &v327))) goto function_error_1003179;
    (void)(v327);
    int64_t v328;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v328))) goto function_error_1003179;
    int64_t v329;
    if ((gubid_error = gubid_fn_1000936(v328, INT64_C(5), local_1003334, &v329))) goto function_error_1003179;
    local_1003334 = v329;
    (void)local_1003334;
    }
    loop_break_326: ;
    int64_t v330;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v330))) goto function_error_1003179;
    int64_t v331;
    if ((gubid_error = gubid_fn_1000936(v330, INT64_C(10), INT64_C(0), &v331))) goto function_error_1003179;
    int64_t local_1003385 = v331;
    (void)local_1003385;
    if (0) goto loop_continue_332;
    if (0) goto loop_break_332;
    for (;;) {
    loop_continue_332: ;
    if (local_1003385 == 0) break;
    int64_t v333;
    if ((gubid_error = gubid_fn_1001703(p0, local_1003385, &v333))) goto function_error_1003179;
    (void)(v333);
    int64_t v334;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v334))) goto function_error_1003179;
    int64_t v335;
    if ((gubid_error = gubid_fn_1000936(v334, INT64_C(10), local_1003385, &v335))) goto function_error_1003179;
    local_1003385 = v335;
    (void)local_1003385;
    }
    loop_break_332: ;
    if (p1 != 0) {
    int64_t v336;
    if ((gubid_error = gubid_fn_1001703(p0, p2, &v336))) goto function_error_1003179;
    (void)(v336);
    } else {
    }
    int64_t local_1003438 = INT64_C(0);
    (void)local_1003438;
    if (0) goto loop_continue_337;
    if (0) goto loop_break_337;
    for (;;) {
    loop_continue_337: ;
    int64_t v338;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(16), &v338))) goto function_error_1003179;
    int64_t v339;
    if ((gubid_error = gubid_lib_7_fn_2(v338, &v339))) goto function_error_1003179;
    int64_t v340 = (local_1003438 < v339);
    if (v340 == 0) break;
    int64_t v341;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(16), &v341))) goto function_error_1003179;
    int64_t v342;
    if ((gubid_error = gubid_lib_7_fn_3(v341, local_1003438, &v342))) goto function_error_1003179;
    int64_t local_1003480 = v342;
    (void)local_1003480;
    if (local_1003480 != 0) {
    int64_t v343;
    if ((gubid_error = gubid_fn_1001703(p0, local_1003480, &v343))) goto function_error_1003179;
    (void)(v343);
    } else {
    }
    int64_t v344;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(24), &v344))) goto function_error_1003179;
    int64_t v345;
    if ((gubid_error = gubid_lib_7_fn_3(v344, local_1003438, &v345))) goto function_error_1003179;
    int64_t v346;
    if ((gubid_error = gubid_fn_1001703(p0, v345, &v346))) goto function_error_1003179;
    (void)(v346);
    int64_t v347;
    if ((gubid_error = gubid_add(local_1003438, INT64_C(1), &v347))) goto function_error_1003179;
    local_1003438 = v347;
    (void)local_1003438;
    }
    loop_break_337: ;
    int64_t v400;
    if ((gubid_error = gubid_fn_1002839(p0, &v400))) goto function_error_1003179;
    (void)(v400);
    *result = INT64_C(0);
    return 0;
    function_error_1003179: return gubid_error;
}

static int64_t gubid_fn_1003527(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1003527;
    (void)p0;
    (void)p1;
    int64_t v534;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v534))) goto function_error_1003527;
    *result = v534;
    return 0;
    function_error_1003527: return gubid_error;
}

static int64_t gubid_fn_1003551(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1003551;
    (void)p0;
    int64_t local_1003564 = INT64_C(0);
    (void)local_1003564;
    int64_t v543 = (p0 == INT64_C(1));
    if (v543 != 0) {
    local_1003564 = INT64_C(1);
    (void)local_1003564;
    } else {
    }
    int64_t v544 = (p0 == INT64_C(5));
    if (v544 != 0) {
    local_1003564 = INT64_C(2);
    (void)local_1003564;
    } else {
    }
    int64_t v545 = (p0 == INT64_C(15));
    if (v545 != 0) {
    local_1003564 = INT64_C(3);
    (void)local_1003564;
    } else {
    }
    *result = local_1003564;
    return 0;
    function_error_1003551: return gubid_error;
}

static int64_t gubid_fn_1003615(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1003615;
    (void)p0;
    int64_t local_1003628 = INT64_C(0);
    (void)local_1003628;
    int64_t v537 = (p0 == INT64_C(120));
    if (v537 != 0) {
    local_1003628 = INT64_C(1);
    (void)local_1003628;
    } else {
    }
    int64_t v538 = (p0 == INT64_C(121));
    if (v538 != 0) {
    local_1003628 = INT64_C(1);
    (void)local_1003628;
    } else {
    }
    int64_t v539 = (p0 == INT64_C(122));
    if (v539 != 0) {
    local_1003628 = INT64_C(1);
    (void)local_1003628;
    } else {
    }
    int64_t v540 = (p0 == INT64_C(123));
    if (v540 != 0) {
    local_1003628 = INT64_C(1);
    (void)local_1003628;
    } else {
    }
    *result = local_1003628;
    return 0;
    function_error_1003615: return gubid_error;
}

static int64_t gubid_fn_1003694(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1003694;
    (void)p0;
    int64_t v578 = (INT64_C(999999) < p0);
    *result = v578;
    return 0;
    function_error_1003694: return gubid_error;
}

static int64_t gubid_fn_1003715(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1003715;
    (void)p0;
    (void)p1;
    int64_t v695 = (p1 == INT64_C(1));
    if (v695 != 0) {
    gubid_bytes v696;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\151\156\164\066\064\137\164", 7}), &v696))) goto function_error_1003715;
    int64_t v697;
    if ((gubid_error = gubid_fn_1001154(p0, v696, &v697))) goto function_error_1003715;
    (void)(v697);
    } else {
    }
    int64_t v698 = (p1 == INT64_C(5));
    if (v698 != 0) {
    gubid_bytes v699;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\164\145\170\164", 10}), &v699))) goto function_error_1003715;
    int64_t v700;
    if ((gubid_error = gubid_fn_1001154(p0, v699, &v700))) goto function_error_1003715;
    (void)(v700);
    } else {
    }
    int64_t v701 = (p1 == INT64_C(15));
    if (v701 != 0) {
    gubid_bytes v702;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\142\171\164\145\163", 11}), &v702))) goto function_error_1003715;
    int64_t v703;
    if ((gubid_error = gubid_fn_1001154(p0, v702, &v703))) goto function_error_1003715;
    (void)(v703);
    } else {
    }
    int64_t v704;
    if ((gubid_error = gubid_fn_1003615(p1, &v704))) goto function_error_1003715;
    if (v704 != 0) {
    gubid_bytes v705;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\151\156\164\066\064\137\164", 7}), &v705))) goto function_error_1003715;
    int64_t v706;
    if ((gubid_error = gubid_fn_1001154(p0, v705, &v706))) goto function_error_1003715;
    (void)(v706);
    } else {
    }
    int64_t v707;
    if ((gubid_error = gubid_fn_1003694(p1, &v707))) goto function_error_1003715;
    if (v707 != 0) {
    gubid_bytes v708;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\141\147\147\162\145\147\141\164\145\137", 16}), &v708))) goto function_error_1003715;
    int64_t v709;
    if ((gubid_error = gubid_fn_1001154(p0, v708, &v709))) goto function_error_1003715;
    (void)(v709);
    gubid_text v710;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v710))) goto function_error_1003715;
    gubid_bytes v711;
    if ((gubid_error = gubid_lib_3_fn_10(v710, &v711))) goto function_error_1003715;
    int64_t v712;
    if ((gubid_error = gubid_fn_1001154(p0, v711, &v712))) goto function_error_1003715;
    (void)(v712);
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1003715: return gubid_error;
}

static int64_t gubid_fn_1003850(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1003850;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v536 = (p2 != 0);
    if (v536) {
    int64_t v541;
    if ((gubid_error = gubid_fn_1003615(p1, &v541))) goto function_error_1003850;
    v536 = (v541 != 0);
    }
    if (v536 != 0) {
    int64_t v542;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(17), &v542))) goto function_error_1003850;
    (void)(v542);
    } else {
    }
    int64_t v546;
    if ((gubid_error = gubid_fn_1003551(p1, &v546))) goto function_error_1003850;
    int64_t v547 = (v546 != 0);
    if (!v547) {
    int64_t v548;
    if ((gubid_error = gubid_fn_1003615(p1, &v548))) goto function_error_1003850;
    v547 = (v548 != 0);
    }
    if (v547 != 0) {
    int64_t v549;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(1), INT64_C(0), INT64_C(0), INT64_C(0), &v549))) goto function_error_1003850;
    (void)(v549);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v550;
    if ((gubid_error = gubid_fn_1001703(p0, p1, &v550))) goto function_error_1003850;
    int64_t v551 = (v550 == INT64_C(29));
    if (v551 != 0) {
    } else {
    int64_t v552;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\164\171\160\145\040\151\163\040\156\157\164\040\163\165\160\160\157\162\164\145\144", 26}), &v552))) goto function_error_1003850;
    (void)(v552);
    }
    if (p2 != 0) {
    int64_t v553;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(15), &v553))) goto function_error_1003850;
    (void)(v553);
    } else {
    }
    int64_t v554;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(240), &v554))) goto function_error_1003850;
    int64_t local_1003971 = v554;
    (void)local_1003971;
    int64_t v555;
    if ((gubid_error = gubid_lib_7_fn_21(local_1003971, p1, &v555))) goto function_error_1003850;
    int64_t local_1003979 = v555;
    (void)local_1003979;
    int64_t v556;
    if ((gubid_error = gubid_lib_7_fn_2(local_1003971, &v556))) goto function_error_1003850;
    int64_t v557 = (local_1003979 < v556);
    if (v557 != 0) {
    int64_t v558;
    if ((gubid_error = gubid_lib_7_fn_3(local_1003971, local_1003979, &v558))) goto function_error_1003850;
    int64_t v559 = (v558 == p1);
    if (v559 != 0) {
    int64_t v560;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(248), &v560))) goto function_error_1003850;
    int64_t v561;
    if ((gubid_error = gubid_lib_7_fn_3(v560, local_1003979, &v561))) goto function_error_1003850;
    int64_t local_1004026 = v561;
    (void)local_1004026;
    int64_t v562;
    if ((gubid_error = gubid_divide(local_1004026, INT64_C(1000000), &v562))) goto function_error_1003850;
    int64_t v563;
    if ((gubid_error = gubid_add(p2, v562, &v563))) goto function_error_1003850;
    int64_t v564 = (v563 < INT64_C(101));
    if (v564 != 0) {
    } else {
    int64_t v565;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\147\147\162\145\147\141\164\145\040\164\171\160\145\040\156\145\163\164\151\156\147\040\145\170\143\145\145\144\163\040\164\150\145\040\154\151\155\151\164\040\157\146\040\061\060\060", 47}), &v565))) goto function_error_1003850;
    (void)(v565);
    }
    int64_t v566;
    if ((gubid_error = gubid_remainder(local_1004026, INT64_C(1000000), &v566))) goto function_error_1003850;
    *result = v566;
    return 0;
    } else {
    }
    } else {
    }
    int64_t v567 = (p2 < INT64_C(100));
    if (v567 != 0) {
    } else {
    int64_t v568;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\147\147\162\145\147\141\164\145\040\164\171\160\145\040\156\145\163\164\151\156\147\040\145\170\143\145\145\144\163\040\164\150\145\040\154\151\155\151\164\040\157\146\040\061\060\060", 47}), &v568))) goto function_error_1003850;
    (void)(v568);
    }
    int64_t v569;
    if ((gubid_error = gubid_fn_1002429(p0, p1, INT64_C(29), &v569))) goto function_error_1003850;
    (void)(v569);
    int64_t v570;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v570))) goto function_error_1003850;
    int64_t local_1004099 = v570;
    (void)local_1004099;
    int64_t local_1004102 = local_1004099;
    (void)local_1004102;
    int64_t local_1004105 = INT64_C(0);
    (void)local_1004105;
    int64_t local_1004108 = INT64_C(0);
    (void)local_1004108;
    if (0) goto loop_continue_571;
    if (0) goto loop_break_571;
    for (;;) {
    loop_continue_571: ;
    int64_t v572 = (local_1004108 < local_1004099);
    if (v572 == 0) break;
    int64_t v573;
    if ((gubid_error = gubid_fn_1002503(p0, p1, local_1004108, INT64_C(2), &v573))) goto function_error_1003850;
    (void)(v573);
    int64_t v574;
    if ((gubid_error = gubid_fn_1001665(p0, p1, local_1004108, &v574))) goto function_error_1003850;
    int64_t local_1004149 = v574;
    (void)local_1004149;
    int64_t v575;
    if ((gubid_error = gubid_add(p2, INT64_C(1), &v575))) goto function_error_1003850;
    int64_t v576;
    if ((gubid_error = gubid_fn_1003850(p0, local_1004149, v575, &v576))) goto function_error_1003850;
    int64_t local_1004164 = v576;
    (void)local_1004164;
    int64_t v577;
    if ((gubid_error = gubid_add(local_1004102, local_1004164, &v577))) goto function_error_1003850;
    local_1004102 = v577;
    (void)local_1004102;
    int64_t v579;
    if ((gubid_error = gubid_fn_1003694(local_1004149, &v579))) goto function_error_1003850;
    if (v579 != 0) {
    int64_t v580;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(248), &v580))) goto function_error_1003850;
    int64_t v581;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(240), &v581))) goto function_error_1003850;
    int64_t v582;
    if ((gubid_error = gubid_lib_7_fn_21(v581, local_1004149, &v582))) goto function_error_1003850;
    int64_t v583;
    if ((gubid_error = gubid_lib_7_fn_3(v580, v582, &v583))) goto function_error_1003850;
    int64_t local_1004205 = v583;
    (void)local_1004205;
    int64_t v584;
    if ((gubid_error = gubid_divide(local_1004205, INT64_C(1000000), &v584))) goto function_error_1003850;
    int64_t v585 = (local_1004105 < v584);
    if (v585 != 0) {
    int64_t v586;
    if ((gubid_error = gubid_divide(local_1004205, INT64_C(1000000), &v586))) goto function_error_1003850;
    local_1004105 = v586;
    (void)local_1004105;
    } else {
    }
    } else {
    }
    int64_t v587;
    if ((gubid_error = gubid_add(local_1004108, INT64_C(1), &v587))) goto function_error_1003850;
    local_1004108 = v587;
    (void)local_1004108;
    }
    loop_break_571: ;
    int64_t v588 = (local_1004102 < INT64_C(100001));
    if (v588 != 0) {
    } else {
    int64_t v589;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\141\147\147\162\145\147\141\164\145\040\164\171\160\145\040\145\170\143\145\145\144\163\040\164\150\145\040\145\170\160\141\156\144\145\144\040\146\151\145\154\144\040\154\151\155\151\164", 51}), &v589))) goto function_error_1003850;
    (void)(v589);
    }
    int64_t v590;
    if ((gubid_error = gubid_lib_7_fn_21(local_1003971, p1, &v590))) goto function_error_1003850;
    int64_t local_1004264 = v590;
    (void)local_1004264;
    int64_t v591;
    if ((gubid_error = gubid_lib_7_fn_12(local_1003971, local_1004264, p1, &v591))) goto function_error_1003850;
    (void)(v591);
    int64_t v592;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(248), &v592))) goto function_error_1003850;
    int64_t v593;
    if ((gubid_error = gubid_add(local_1004105, INT64_C(1), &v593))) goto function_error_1003850;
    int64_t v594;
    if ((gubid_error = gubid_multiply(v593, INT64_C(1000000), &v594))) goto function_error_1003850;
    int64_t v595;
    if ((gubid_error = gubid_add(v594, local_1004102, &v595))) goto function_error_1003850;
    int64_t v596;
    if ((gubid_error = gubid_lib_7_fn_12(v592, local_1004264, v595, &v596))) goto function_error_1003850;
    (void)(v596);
    int64_t v597;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(232), &v597))) goto function_error_1003850;
    int64_t v598;
    if ((gubid_error = gubid_lib_7_fn_5(v597, p1, &v598))) goto function_error_1003850;
    (void)(v598);
    *result = local_1004102;
    return 0;
    function_error_1003850: return gubid_error;
}

static int64_t gubid_fn_1004317(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1004317;
    (void)p0;
    (void)p1;
    int64_t v2047;
    if ((gubid_error = gubid_fn_1003615(p1, &v2047))) goto function_error_1004317;
    int64_t local_1004334 = v2047;
    (void)local_1004334;
    int64_t v2048;
    if ((gubid_error = gubid_fn_1003694(p1, &v2048))) goto function_error_1004317;
    if (v2048 != 0) {
    int64_t local_1004348 = INT64_C(0);
    (void)local_1004348;
    if (0) goto loop_continue_2049;
    if (0) goto loop_break_2049;
    for (;;) {
    loop_continue_2049: ;
    int64_t v2050;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v2050))) goto function_error_1004317;
    int64_t v2051 = (local_1004348 < v2050);
    if (v2051 == 0) break;
    int64_t v2052;
    if ((gubid_error = gubid_fn_1001665(p0, p1, local_1004348, &v2052))) goto function_error_1004317;
    int64_t v2053;
    if ((gubid_error = gubid_fn_1004317(p0, v2052, &v2053))) goto function_error_1004317;
    int64_t local_1004389 = v2053;
    (void)local_1004389;
    if (local_1004389 != 0) {
    local_1004334 = INT64_C(1);
    (void)local_1004334;
    } else {
    }
    int64_t v2054;
    if ((gubid_error = gubid_add(local_1004348, INT64_C(1), &v2054))) goto function_error_1004317;
    local_1004348 = v2054;
    (void)local_1004348;
    }
    loop_break_2049: ;
    } else {
    }
    *result = local_1004334;
    return 0;
    function_error_1004317: return gubid_error;
}

static int64_t gubid_fn_1004412(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1004412;
    (void)p0;
    (void)p1;
    int64_t v535;
    if ((gubid_error = gubid_fn_1003527(p0, p1, &v535))) goto function_error_1004412;
    int64_t local_1004431 = v535;
    (void)local_1004431;
    int64_t v599;
    if ((gubid_error = gubid_fn_1003850(p0, local_1004431, INT64_C(0), &v599))) goto function_error_1004412;
    (void)(v599);
    *result = local_1004431;
    return 0;
    function_error_1004412: return gubid_error;
}

static int64_t gubid_fn_1004445(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1004445;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v533;
    if ((gubid_error = gubid_fn_1002624(p0, p1, p2, INT64_C(2), INT64_C(0), INT64_C(0), &v533))) goto function_error_1004445;
    (void)(v533);
    int64_t v600;
    if ((gubid_error = gubid_fn_1004412(p0, p1, &v600))) goto function_error_1004445;
    *result = v600;
    return 0;
    function_error_1004445: return gubid_error;
}

static int64_t gubid_fn_1004482(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1004482;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v1726;
    if ((gubid_error = gubid_fn_1004445(p0, p1, p2, &v1726))) goto function_error_1004482;
    int64_t v1727 = (v1726 == INT64_C(1));
    if (v1727 != 0) {
    } else {
    int64_t v1728;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\142\165\151\154\164\055\151\156\040\157\160\145\162\141\164\151\157\156\040\145\170\160\145\143\164\163\040\151\156\164\066\064", 36}), &v1728))) goto function_error_1004482;
    (void)(v1728);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1004482: return gubid_error;
}

static int64_t gubid_fn_1004526(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1004526;
    (void)p0;
    (void)p1;
    int64_t v689;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v689))) goto function_error_1004526;
    int64_t v690;
    if ((gubid_error = gubid_fn_1001665(p0, v689, INT64_C(1), &v690))) goto function_error_1004526;
    *result = v690;
    return 0;
    function_error_1004526: return gubid_error;
}

static int64_t gubid_fn_1004557(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1004557;
    (void)p0;
    (void)p1;
    int64_t v627;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v627))) goto function_error_1004557;
    int64_t local_1004578 = v627;
    (void)local_1004578;
    int64_t v628;
    if ((gubid_error = gubid_fn_1001665(p0, local_1004578, INT64_C(0), &v628))) goto function_error_1004557;
    int64_t v629;
    if ((gubid_error = gubid_fn_1003527(p0, v628, &v629))) goto function_error_1004557;
    *result = v629;
    return 0;
    function_error_1004557: return gubid_error;
}

static int64_t gubid_fn_1004596(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1004596;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v529;
    if ((gubid_error = gubid_fn_1002764(p0, p1, p2, &v529))) goto function_error_1004596;
    int64_t local_1004619 = v529;
    (void)local_1004619;
    int64_t local_1004622 = INT64_C(0);
    (void)local_1004622;
    if (0) goto loop_continue_530;
    if (0) goto loop_break_530;
    for (;;) {
    loop_continue_530: ;
    int64_t v531 = (local_1004622 < local_1004619);
    if (v531 == 0) break;
    int64_t v532;
    if ((gubid_error = gubid_fn_1001665(p0, p1, local_1004622, &v532))) goto function_error_1004596;
    int64_t local_1004653 = v532;
    (void)local_1004653;
    int64_t v601;
    if ((gubid_error = gubid_fn_1004445(p0, local_1004653, p3, &v601))) goto function_error_1004596;
    (void)(v601);
    int64_t local_1004664 = INT64_C(0);
    (void)local_1004664;
    if (0) goto loop_continue_602;
    if (0) goto loop_break_602;
    for (;;) {
    loop_continue_602: ;
    int64_t v603 = (local_1004664 < local_1004622);
    if (v603 == 0) break;
    int64_t v604;
    if ((gubid_error = gubid_fn_1001665(p0, p1, local_1004664, &v604))) goto function_error_1004596;
    int64_t v605 = (v604 == local_1004653);
    int64_t v606 = (v605 == 0);
    if (v606 != 0) {
    } else {
    int64_t v607;
    if ((gubid_error = gubid_fn_1001036(local_1004653, ((gubid_text){(const unsigned char *)"\144\165\160\154\151\143\141\164\145\040\144\145\146\151\156\151\164\151\157\156", 20}), &v607))) goto function_error_1004596;
    (void)(v607);
    }
    int64_t v608;
    if ((gubid_error = gubid_add(local_1004664, INT64_C(1), &v608))) goto function_error_1004596;
    local_1004664 = v608;
    (void)local_1004664;
    }
    loop_break_602: ;
    int64_t v609;
    if ((gubid_error = gubid_add(local_1004622, INT64_C(1), &v609))) goto function_error_1004596;
    local_1004622 = v609;
    (void)local_1004622;
    }
    loop_break_530: ;
    *result = local_1004619;
    return 0;
    function_error_1004596: return gubid_error;
}

static int64_t gubid_fn_1004734(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1004734;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v520;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(11), INT64_C(1), INT64_C(1), INT64_C(0), &v520))) goto function_error_1004734;
    (void)(v520);
    int64_t v521;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v521))) goto function_error_1004734;
    int64_t local_1004770 = v521;
    (void)local_1004770;
    int64_t v522;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v522))) goto function_error_1004734;
    int64_t local_1004780 = v522;
    (void)local_1004780;
    int64_t v610;
    if ((gubid_error = gubid_fn_1004596(p0, local_1004770, INT64_C(10), INT64_C(9), &v610))) goto function_error_1004734;
    int64_t local_1004792 = v610;
    (void)local_1004792;
    int64_t v611 = (local_1004792 == p2);
    if (v611 != 0) {
    } else {
    int64_t v612;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\163\151\147\156\141\164\165\162\145", 21}), &v612))) goto function_error_1004734;
    (void)(v612);
    }
    int64_t v613;
    if ((gubid_error = gubid_fn_1004596(p0, local_1004780, INT64_C(7), INT64_C(5), &v613))) goto function_error_1004734;
    (void)(v613);
    *result = local_1004780;
    return 0;
    function_error_1004734: return gubid_error;
}

static int64_t gubid_fn_1004827(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1004827;
    (void)p0;
    int64_t v1039;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(64), &v1039))) goto function_error_1004827;
    int64_t local_1004845 = v1039;
    (void)local_1004845;
    int64_t v1040;
    if ((gubid_error = gubid_add(local_1004845, INT64_C(1), &v1040))) goto function_error_1004827;
    int64_t v1041;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(64), v1040, &v1041))) goto function_error_1004827;
    (void)(v1041);
    *result = local_1004845;
    return 0;
    function_error_1004827: return gubid_error;
}

static int64_t gubid_fn_1004864(int64_t p0, gubid_text p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1004864;
    (void)p0;
    (void)p1;
    (void)p2;
    gubid_bytes v886;
    if ((gubid_error = gubid_lib_3_fn_10(p1, &v886))) goto function_error_1004864;
    int64_t v887;
    if ((gubid_error = gubid_fn_1001154(p0, v886, &v887))) goto function_error_1004864;
    (void)(v887);
    gubid_text v888;
    if ((gubid_error = gubid_lib_84_fn_6(p2, &v888))) goto function_error_1004864;
    gubid_bytes v889;
    if ((gubid_error = gubid_lib_3_fn_10(v888, &v889))) goto function_error_1004864;
    int64_t v890;
    if ((gubid_error = gubid_fn_1001154(p0, v889, &v890))) goto function_error_1004864;
    (void)(v890);
    *result = INT64_C(0);
    return 0;
    function_error_1004864: return gubid_error;
}

static int64_t gubid_fn_1004903(gubid_text p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1004903;
    (void)p0;
    (void)p1;
    int64_t v885;
    if ((gubid_error = gubid_fn_1001299(&v885))) goto function_error_1004903;
    int64_t local_1004918 = v885;
    (void)local_1004918;
    int64_t v891;
    if ((gubid_error = gubid_fn_1004864(local_1004918, p0, p1, &v891))) goto function_error_1004903;
    (void)(v891);
    *result = local_1004918;
    return 0;
    function_error_1004903: return gubid_error;
}

static int64_t gubid_fn_1004932(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1004932;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v959 = (p1 == INT64_C(0));
    if (v959 != 0) {
    gubid_bytes v960;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\146\165\156\143\164\151\157\156\137\145\162\162\157\162\137", 15}), &v960))) goto function_error_1004932;
    int64_t v961;
    if ((gubid_error = gubid_fn_1001154(p0, v960, &v961))) goto function_error_1004932;
    (void)(v961);
    } else {
    }
    int64_t v962 = (p1 == INT64_C(1));
    if (v962 != 0) {
    gubid_bytes v963;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\143\141\164\143\150\137", 6}), &v963))) goto function_error_1004932;
    int64_t v964;
    if ((gubid_error = gubid_fn_1001154(p0, v963, &v964))) goto function_error_1004932;
    (void)(v964);
    } else {
    }
    int64_t v965 = (p1 == INT64_C(2));
    if (v965 != 0) {
    gubid_bytes v966;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\146\151\156\141\154\154\171\137", 8}), &v966))) goto function_error_1004932;
    int64_t v967;
    if ((gubid_error = gubid_fn_1001154(p0, v966, &v967))) goto function_error_1004932;
    (void)(v967);
    } else {
    }
    int64_t v968 = (p1 == INT64_C(3));
    if (v968 != 0) {
    gubid_bytes v969;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\141\146\164\145\162\137\146\151\156\141\154\154\171\137", 14}), &v969))) goto function_error_1004932;
    int64_t v970;
    if ((gubid_error = gubid_fn_1001154(p0, v969, &v970))) goto function_error_1004932;
    (void)(v970);
    } else {
    }
    int64_t v971 = (p1 == INT64_C(4));
    if (v971 != 0) {
    gubid_bytes v972;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\163\143\157\160\145\137\142\157\144\171\137\145\162\162\157\162\137", 17}), &v972))) goto function_error_1004932;
    int64_t v973;
    if ((gubid_error = gubid_fn_1001154(p0, v972, &v973))) goto function_error_1004932;
    (void)(v973);
    } else {
    }
    int64_t v974 = (p1 == INT64_C(5));
    if (v974 != 0) {
    gubid_bytes v975;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\163\143\157\160\145\137\143\154\145\141\156\165\160\137\145\162\162\157\162\137", 20}), &v975))) goto function_error_1004932;
    int64_t v976;
    if ((gubid_error = gubid_fn_1001154(p0, v975, &v976))) goto function_error_1004932;
    (void)(v976);
    } else {
    }
    int64_t v977 = (p1 == INT64_C(6));
    if (v977 != 0) {
    gubid_bytes v978;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\163\164\141\164\145\155\145\156\164\137\143\141\164\143\150\137", 16}), &v978))) goto function_error_1004932;
    int64_t v979;
    if ((gubid_error = gubid_fn_1001154(p0, v978, &v979))) goto function_error_1004932;
    (void)(v979);
    } else {
    }
    int64_t v980 = (p1 == INT64_C(7));
    if (v980 != 0) {
    gubid_bytes v981;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\163\164\141\164\145\155\145\156\164\137\143\141\164\143\150\137\145\162\162\157\162\137", 22}), &v981))) goto function_error_1004932;
    int64_t v982;
    if ((gubid_error = gubid_fn_1001154(p0, v981, &v982))) goto function_error_1004932;
    (void)(v982);
    } else {
    }
    int64_t v983 = (p1 == INT64_C(8));
    if (v983 != 0) {
    gubid_bytes v984;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\163\164\141\164\145\155\145\156\164\137\146\151\156\141\154\154\171\137\145\162\162\157\162\137", 24}), &v984))) goto function_error_1004932;
    int64_t v985;
    if ((gubid_error = gubid_fn_1001154(p0, v984, &v985))) goto function_error_1004932;
    (void)(v985);
    } else {
    }
    gubid_text v986;
    if ((gubid_error = gubid_lib_84_fn_6(p2, &v986))) goto function_error_1004932;
    gubid_bytes v987;
    if ((gubid_error = gubid_lib_3_fn_10(v986, &v987))) goto function_error_1004932;
    int64_t v988;
    if ((gubid_error = gubid_fn_1001154(p0, v987, &v988))) goto function_error_1004932;
    (void)(v988);
    *result = INT64_C(0);
    return 0;
    function_error_1004932: return gubid_error;
}

static int64_t gubid_fn_1005160(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1005160;
    (void)p0;
    (void)p1;
    gubid_bytes v957;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\157\164\157\040", 5}), &v957))) goto function_error_1005160;
    int64_t v958;
    if ((gubid_error = gubid_fn_1001154(p1, v957, &v958))) goto function_error_1005160;
    (void)(v958);
    int64_t v989;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(128), &v989))) goto function_error_1005160;
    int64_t v990;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(136), &v990))) goto function_error_1005160;
    int64_t v991;
    if ((gubid_error = gubid_fn_1004932(p1, v989, v990, &v991))) goto function_error_1005160;
    (void)(v991);
    *result = INT64_C(0);
    return 0;
    function_error_1005160: return gubid_error;
}

static int64_t gubid_fn_1005204(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1005204;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v666;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(128), p1, &v666))) goto function_error_1005204;
    (void)(v666);
    int64_t v667;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(136), p2, &v667))) goto function_error_1005204;
    (void)(v667);
    *result = INT64_C(0);
    return 0;
    function_error_1005204: return gubid_error;
}

static int64_t gubid_fn_1005238(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1005238;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v1491;
    if ((gubid_error = gubid_fn_1004827(p0, &v1491))) goto function_error_1005238;
    int64_t local_1005257 = v1491;
    (void)local_1005257;
    gubid_bytes v1492;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v1492))) goto function_error_1005238;
    int64_t v1493;
    if ((gubid_error = gubid_fn_1001154(p2, v1492, &v1493))) goto function_error_1005238;
    (void)(v1493);
    int64_t v1494;
    if ((gubid_error = gubid_fn_1003715(p2, p3, &v1494))) goto function_error_1005238;
    (void)(v1494);
    gubid_bytes v1495;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\166", 2}), &v1495))) goto function_error_1005238;
    int64_t v1496;
    if ((gubid_error = gubid_fn_1001154(p2, v1495, &v1496))) goto function_error_1005238;
    (void)(v1496);
    gubid_text v1497;
    if ((gubid_error = gubid_lib_84_fn_6(local_1005257, &v1497))) goto function_error_1005238;
    gubid_bytes v1498;
    if ((gubid_error = gubid_lib_3_fn_10(v1497, &v1498))) goto function_error_1005238;
    int64_t v1499;
    if ((gubid_error = gubid_fn_1001154(p2, v1498, &v1499))) goto function_error_1005238;
    (void)(v1499);
    gubid_bytes v1500;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\050\147\165\142\151\144\137\145\162\162\157\162\040\075\040", 25}), &v1500))) goto function_error_1005238;
    int64_t v1501;
    if ((gubid_error = gubid_fn_1001154(p2, v1500, &v1501))) goto function_error_1005238;
    (void)(v1501);
    int64_t v1502;
    if ((gubid_error = gubid_fn_1001245(p2, p1, &v1502))) goto function_error_1005238;
    (void)(v1502);
    gubid_bytes v1503;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\046\166", 2}), &v1503))) goto function_error_1005238;
    int64_t v1504;
    if ((gubid_error = gubid_fn_1001154(p2, v1503, &v1504))) goto function_error_1005238;
    (void)(v1504);
    gubid_text v1505;
    if ((gubid_error = gubid_lib_84_fn_6(local_1005257, &v1505))) goto function_error_1005238;
    gubid_bytes v1506;
    if ((gubid_error = gubid_lib_3_fn_10(v1505, &v1506))) goto function_error_1005238;
    int64_t v1507;
    if ((gubid_error = gubid_fn_1001154(p2, v1506, &v1507))) goto function_error_1005238;
    (void)(v1507);
    gubid_bytes v1508;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051\051\040", 4}), &v1508))) goto function_error_1005238;
    int64_t v1509;
    if ((gubid_error = gubid_fn_1001154(p2, v1508, &v1509))) goto function_error_1005238;
    (void)(v1509);
    int64_t v1510;
    if ((gubid_error = gubid_fn_1005160(p0, p2, &v1510))) goto function_error_1005238;
    (void)(v1510);
    gubid_bytes v1511;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1511))) goto function_error_1005238;
    int64_t v1512;
    if ((gubid_error = gubid_fn_1001154(p2, v1511, &v1512))) goto function_error_1005238;
    (void)(v1512);
    int64_t v1513;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1005257, &v1513))) goto function_error_1005238;
    *result = v1513;
    return 0;
    function_error_1005238: return gubid_error;
}

static int64_t gubid_fn_1005364(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1005364;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    int64_t v1725;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(2), INT64_C(0), INT64_C(0), INT64_C(0), &v1725))) goto function_error_1005364;
    (void)(v1725);
    int64_t v1729;
    if ((gubid_error = gubid_fn_1004482(p0, p3, INT64_C(5), &v1729))) goto function_error_1005364;
    (void)(v1729);
    int64_t local_1005403 = INT64_C(1);
    (void)local_1005403;
    if (p4 != 0) {
    int64_t v1730;
    if ((gubid_error = gubid_fn_1004482(p0, p4, INT64_C(5), &v1730))) goto function_error_1005364;
    (void)(v1730);
    local_1005403 = INT64_C(2);
    (void)local_1005403;
    } else {
    }
    int64_t v1731;
    if ((gubid_error = gubid_fn_1002764(p0, p2, INT64_C(8), &v1731))) goto function_error_1005364;
    int64_t local_1005431 = v1731;
    (void)local_1005431;
    int64_t v1732 = (local_1005431 == local_1005403);
    if (v1732 != 0) {
    } else {
    int64_t v1733;
    if ((gubid_error = gubid_fn_1001036(p2, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\141\162\147\165\155\145\156\164\040\143\157\165\156\164", 24}), &v1733))) goto function_error_1005364;
    (void)(v1733);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1005364: return gubid_error;
}

static int64_t gubid_fn_1005456(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1005456;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    int64_t v1737;
    if ((gubid_error = gubid_fn_1001665(p0, p1, p2, &v1737))) goto function_error_1005456;
    int64_t v1738;
    if ((gubid_error = gubid_fn_1012942(p0, v1737, p3, p4, p5, p6, p7, &v1738))) goto function_error_1005456;
    *result = v1738;
    return 0;
    function_error_1005456: return gubid_error;
}

static int64_t gubid_fn_1005501(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, gubid_text p5, int64_t p6, int64_t p7, int64_t p8, int64_t p9, int64_t p10, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1005501;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    (void)p9;
    (void)p10;
    int64_t v1734;
    if ((gubid_error = gubid_fn_1005364(p0, p1, p2, p3, p4, &v1734))) goto function_error_1005501;
    (void)(v1734);
    int64_t v1739;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(0), p3, p7, p8, p9, p10, &v1739))) goto function_error_1005501;
    int64_t local_1005553 = v1739;
    (void)local_1005553;
    int64_t v1740;
    if ((gubid_error = gubid_fn_1001299(&v1740))) goto function_error_1005501;
    int64_t local_1005557 = v1740;
    (void)local_1005557;
    gubid_bytes v1741;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137", 6}), &v1741))) goto function_error_1005501;
    int64_t v1742;
    if ((gubid_error = gubid_fn_1001154(local_1005557, v1741, &v1742))) goto function_error_1005501;
    (void)(v1742);
    gubid_bytes v1743;
    if ((gubid_error = gubid_lib_3_fn_10(p5, &v1743))) goto function_error_1005501;
    int64_t v1744;
    if ((gubid_error = gubid_fn_1001154(local_1005557, v1743, &v1744))) goto function_error_1005501;
    (void)(v1744);
    gubid_bytes v1745;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v1745))) goto function_error_1005501;
    int64_t v1746;
    if ((gubid_error = gubid_fn_1001154(local_1005557, v1745, &v1746))) goto function_error_1005501;
    (void)(v1746);
    int64_t v1747;
    if ((gubid_error = gubid_fn_1001245(local_1005557, local_1005553, &v1747))) goto function_error_1005501;
    (void)(v1747);
    gubid_bytes v1748;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v1748))) goto function_error_1005501;
    int64_t v1749;
    if ((gubid_error = gubid_fn_1001154(local_1005557, v1748, &v1749))) goto function_error_1005501;
    (void)(v1749);
    if (p4 != 0) {
    int64_t v1750;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(1), p4, p7, p8, p9, p10, &v1750))) goto function_error_1005501;
    int64_t v1751;
    if ((gubid_error = gubid_fn_1001245(local_1005557, v1750, &v1751))) goto function_error_1005501;
    (void)(v1751);
    gubid_bytes v1752;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v1752))) goto function_error_1005501;
    int64_t v1753;
    if ((gubid_error = gubid_fn_1001154(local_1005557, v1752, &v1753))) goto function_error_1005501;
    (void)(v1753);
    } else {
    }
    int64_t v1754;
    if ((gubid_error = gubid_multiply(p6, INT64_C(8), &v1754))) goto function_error_1005501;
    int64_t v1755;
    if ((gubid_error = gubid_lib_9_fn_15(p0, v1754, INT64_C(1), &v1755))) goto function_error_1005501;
    (void)(v1755);
    int64_t v1756;
    if ((gubid_error = gubid_fn_1005238(p0, local_1005557, p8, INT64_C(1), &v1756))) goto function_error_1005501;
    *result = v1756;
    return 0;
    function_error_1005501: return gubid_error;
}

static int64_t gubid_fn_1005667(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, gubid_text p5, int64_t p6, int64_t p7, int64_t p8, int64_t p9, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1005667;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    (void)p9;
    int64_t v1771;
    if ((gubid_error = gubid_fn_1005364(p0, p1, p2, p3, p4, &v1771))) goto function_error_1005667;
    (void)(v1771);
    int64_t v1772;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(0), p3, p6, p7, p8, p9, &v1772))) goto function_error_1005667;
    int64_t local_1005718 = v1772;
    (void)local_1005718;
    int64_t v1773;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(1), p4, p6, p7, p8, p9, &v1773))) goto function_error_1005667;
    int64_t local_1005738 = v1773;
    (void)local_1005738;
    int64_t v1774;
    if ((gubid_error = gubid_fn_1004827(p0, &v1774))) goto function_error_1005667;
    int64_t local_1005744 = v1774;
    (void)local_1005744;
    gubid_bytes v1775;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\156\164\066\064\137\164\040\166", 13}), &v1775))) goto function_error_1005667;
    int64_t v1776;
    if ((gubid_error = gubid_fn_1001154(p7, v1775, &v1776))) goto function_error_1005667;
    (void)(v1776);
    gubid_text v1777;
    if ((gubid_error = gubid_lib_84_fn_6(local_1005744, &v1777))) goto function_error_1005667;
    gubid_bytes v1778;
    if ((gubid_error = gubid_lib_3_fn_10(v1777, &v1778))) goto function_error_1005667;
    int64_t v1779;
    if ((gubid_error = gubid_fn_1001154(p7, v1778, &v1779))) goto function_error_1005667;
    (void)(v1779);
    gubid_bytes v1780;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\050", 4}), &v1780))) goto function_error_1005667;
    int64_t v1781;
    if ((gubid_error = gubid_fn_1001154(p7, v1780, &v1781))) goto function_error_1005667;
    (void)(v1781);
    int64_t v1782;
    if ((gubid_error = gubid_fn_1001245(p7, local_1005718, &v1782))) goto function_error_1005667;
    (void)(v1782);
    gubid_bytes v1783;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040", 1}), &v1783))) goto function_error_1005667;
    int64_t v1784;
    if ((gubid_error = gubid_fn_1001154(p7, v1783, &v1784))) goto function_error_1005667;
    (void)(v1784);
    gubid_bytes v1785;
    if ((gubid_error = gubid_lib_3_fn_10(p5, &v1785))) goto function_error_1005667;
    int64_t v1786;
    if ((gubid_error = gubid_fn_1001154(p7, v1785, &v1786))) goto function_error_1005667;
    (void)(v1786);
    gubid_bytes v1787;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040", 1}), &v1787))) goto function_error_1005667;
    int64_t v1788;
    if ((gubid_error = gubid_fn_1001154(p7, v1787, &v1788))) goto function_error_1005667;
    (void)(v1788);
    int64_t v1789;
    if ((gubid_error = gubid_fn_1001245(p7, local_1005738, &v1789))) goto function_error_1005667;
    (void)(v1789);
    gubid_bytes v1790;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\012", 3}), &v1790))) goto function_error_1005667;
    int64_t v1791;
    if ((gubid_error = gubid_fn_1001154(p7, v1790, &v1791))) goto function_error_1005667;
    (void)(v1791);
    int64_t v1792;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1005744, &v1792))) goto function_error_1005667;
    *result = v1792;
    return 0;
    function_error_1005667: return gubid_error;
}

static int64_t gubid_fn_1005833(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, gubid_text p5, int64_t p6, int64_t p7, int64_t p8, int64_t p9, int64_t p10, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1005833;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    (void)p9;
    (void)p10;
    int64_t v1805;
    if ((gubid_error = gubid_fn_1005364(p0, p1, p2, p3, p4, &v1805))) goto function_error_1005833;
    (void)(v1805);
    int64_t v1806;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(0), p3, p7, p8, p9, p10, &v1806))) goto function_error_1005833;
    int64_t local_1005885 = v1806;
    (void)local_1005885;
    int64_t v1807;
    if ((gubid_error = gubid_fn_1004827(p0, &v1807))) goto function_error_1005833;
    int64_t local_1005891 = v1807;
    (void)local_1005891;
    gubid_bytes v1808;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\156\164\066\064\137\164\040\166", 13}), &v1808))) goto function_error_1005833;
    int64_t v1809;
    if ((gubid_error = gubid_fn_1001154(p8, v1808, &v1809))) goto function_error_1005833;
    (void)(v1809);
    gubid_text v1810;
    if ((gubid_error = gubid_lib_84_fn_6(local_1005891, &v1810))) goto function_error_1005833;
    gubid_bytes v1811;
    if ((gubid_error = gubid_lib_3_fn_10(v1810, &v1811))) goto function_error_1005833;
    int64_t v1812;
    if ((gubid_error = gubid_fn_1001154(p8, v1811, &v1812))) goto function_error_1005833;
    (void)(v1812);
    gubid_bytes v1813;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\050", 4}), &v1813))) goto function_error_1005833;
    int64_t v1814;
    if ((gubid_error = gubid_fn_1001154(p8, v1813, &v1814))) goto function_error_1005833;
    (void)(v1814);
    int64_t v1815;
    if ((gubid_error = gubid_fn_1001245(p8, local_1005885, &v1815))) goto function_error_1005833;
    (void)(v1815);
    gubid_bytes v1816;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040", 1}), &v1816))) goto function_error_1005833;
    int64_t v1817;
    if ((gubid_error = gubid_fn_1001154(p8, v1816, &v1817))) goto function_error_1005833;
    (void)(v1817);
    gubid_bytes v1818;
    if ((gubid_error = gubid_lib_3_fn_10(p5, &v1818))) goto function_error_1005833;
    int64_t v1819;
    if ((gubid_error = gubid_fn_1001154(p8, v1818, &v1819))) goto function_error_1005833;
    (void)(v1819);
    gubid_bytes v1820;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\060\051\073\012", 5}), &v1820))) goto function_error_1005833;
    int64_t v1821;
    if ((gubid_error = gubid_fn_1001154(p8, v1820, &v1821))) goto function_error_1005833;
    (void)(v1821);
    if (p4 != 0) {
    gubid_bytes v1822;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050", 8}), &v1822))) goto function_error_1005833;
    int64_t v1823;
    if ((gubid_error = gubid_fn_1001154(p8, v1822, &v1823))) goto function_error_1005833;
    (void)(v1823);
    if (p6 != 0) {
    gubid_bytes v1824;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\041", 1}), &v1824))) goto function_error_1005833;
    int64_t v1825;
    if ((gubid_error = gubid_fn_1001154(p8, v1824, &v1825))) goto function_error_1005833;
    (void)(v1825);
    } else {
    }
    int64_t v1826;
    if ((gubid_error = gubid_fn_1004864(p8, ((gubid_text){(const unsigned char *)"\166", 1}), local_1005891, &v1826))) goto function_error_1005833;
    (void)(v1826);
    gubid_bytes v1827;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\040\173\012", 4}), &v1827))) goto function_error_1005833;
    int64_t v1828;
    if ((gubid_error = gubid_fn_1001154(p8, v1827, &v1828))) goto function_error_1005833;
    (void)(v1828);
    int64_t v1829;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(1), p4, p7, p8, p9, p10, &v1829))) goto function_error_1005833;
    int64_t local_1006025 = v1829;
    (void)local_1006025;
    gubid_bytes v1830;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\166", 5}), &v1830))) goto function_error_1005833;
    int64_t v1831;
    if ((gubid_error = gubid_fn_1001154(p8, v1830, &v1831))) goto function_error_1005833;
    (void)(v1831);
    gubid_text v1832;
    if ((gubid_error = gubid_lib_84_fn_6(local_1005891, &v1832))) goto function_error_1005833;
    gubid_bytes v1833;
    if ((gubid_error = gubid_lib_3_fn_10(v1832, &v1833))) goto function_error_1005833;
    int64_t v1834;
    if ((gubid_error = gubid_fn_1001154(p8, v1833, &v1834))) goto function_error_1005833;
    (void)(v1834);
    gubid_bytes v1835;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\050", 4}), &v1835))) goto function_error_1005833;
    int64_t v1836;
    if ((gubid_error = gubid_fn_1001154(p8, v1835, &v1836))) goto function_error_1005833;
    (void)(v1836);
    int64_t v1837;
    if ((gubid_error = gubid_fn_1001245(p8, local_1006025, &v1837))) goto function_error_1005833;
    (void)(v1837);
    gubid_bytes v1838;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\041\075\040\060\051\073\012\040\040\040\040\175\012", 14}), &v1838))) goto function_error_1005833;
    int64_t v1839;
    if ((gubid_error = gubid_fn_1001154(p8, v1838, &v1839))) goto function_error_1005833;
    (void)(v1839);
    } else {
    }
    int64_t v1840;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1005891, &v1840))) goto function_error_1005833;
    *result = v1840;
    return 0;
    function_error_1005833: return gubid_error;
}

static int64_t gubid_fn_1006081(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1006081;
    (void)p0;
    (void)p1;
    gubid_bytes v1877;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\156\164\066\064\137\164\040\166", 13}), &v1877))) goto function_error_1006081;
    int64_t v1878;
    if ((gubid_error = gubid_fn_1001154(p0, v1877, &v1878))) goto function_error_1006081;
    (void)(v1878);
    gubid_text v1879;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v1879))) goto function_error_1006081;
    gubid_bytes v1880;
    if ((gubid_error = gubid_lib_3_fn_10(v1879, &v1880))) goto function_error_1006081;
    int64_t v1881;
    if ((gubid_error = gubid_fn_1001154(p0, v1880, &v1881))) goto function_error_1006081;
    (void)(v1881);
    gubid_bytes v1882;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1882))) goto function_error_1006081;
    int64_t v1883;
    if ((gubid_error = gubid_fn_1001154(p0, v1882, &v1883))) goto function_error_1006081;
    (void)(v1883);
    int64_t v1884;
    if ((gubid_error = gubid_fn_1004864(p0, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), p1, &v1884))) goto function_error_1006081;
    (void)(v1884);
    gubid_bytes v1885;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\074\075\040\050\165\151\156\164\066\064\137\164\051\111\116\124\066\064\137\115\101\130\040\077\040\050\151\156\164\066\064\137\164\051", 35}), &v1885))) goto function_error_1006081;
    int64_t v1886;
    if ((gubid_error = gubid_fn_1001154(p0, v1885, &v1886))) goto function_error_1006081;
    (void)(v1886);
    int64_t v1887;
    if ((gubid_error = gubid_fn_1004864(p0, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), p1, &v1887))) goto function_error_1006081;
    (void)(v1887);
    gubid_bytes v1888;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\072\040\111\116\124\066\064\137\115\111\116\040\053\040\050\151\156\164\066\064\137\164\051\050", 25}), &v1888))) goto function_error_1006081;
    int64_t v1889;
    if ((gubid_error = gubid_fn_1001154(p0, v1888, &v1889))) goto function_error_1006081;
    (void)(v1889);
    int64_t v1890;
    if ((gubid_error = gubid_fn_1004864(p0, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), p1, &v1890))) goto function_error_1006081;
    (void)(v1890);
    gubid_bytes v1891;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\055\040\050\125\111\116\124\066\064\137\103\050\061\051\040\074\074\040\066\063\051\051\073\012", 25}), &v1891))) goto function_error_1006081;
    int64_t v1892;
    if ((gubid_error = gubid_fn_1001154(p0, v1891, &v1892))) goto function_error_1006081;
    (void)(v1892);
    *result = INT64_C(0);
    return 0;
    function_error_1006081: return gubid_error;
}

static int64_t gubid_fn_1006179(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, gubid_text p5, int64_t p6, int64_t p7, int64_t p8, int64_t p9, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1006179;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    (void)p9;
    int64_t v1849;
    if ((gubid_error = gubid_fn_1005364(p0, p1, p2, p3, p4, &v1849))) goto function_error_1006179;
    (void)(v1849);
    int64_t v1850;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(0), p3, p6, p7, p8, p9, &v1850))) goto function_error_1006179;
    int64_t local_1006230 = v1850;
    (void)local_1006230;
    int64_t v1851;
    if ((gubid_error = gubid_fn_1001299(&v1851))) goto function_error_1006179;
    int64_t local_1006234 = v1851;
    (void)local_1006234;
    if (p4 != 0) {
    gubid_bytes v1852;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050\165\151\156\164\066\064\137\164\051", 10}), &v1852))) goto function_error_1006179;
    int64_t v1853;
    if ((gubid_error = gubid_fn_1001154(local_1006234, v1852, &v1853))) goto function_error_1006179;
    (void)(v1853);
    int64_t v1854;
    if ((gubid_error = gubid_fn_1001245(local_1006234, local_1006230, &v1854))) goto function_error_1006179;
    (void)(v1854);
    gubid_bytes v1855;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040", 1}), &v1855))) goto function_error_1006179;
    int64_t v1856;
    if ((gubid_error = gubid_fn_1001154(local_1006234, v1855, &v1856))) goto function_error_1006179;
    (void)(v1856);
    gubid_bytes v1857;
    if ((gubid_error = gubid_lib_3_fn_10(p5, &v1857))) goto function_error_1006179;
    int64_t v1858;
    if ((gubid_error = gubid_fn_1001154(local_1006234, v1857, &v1858))) goto function_error_1006179;
    (void)(v1858);
    gubid_bytes v1859;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\050\165\151\156\164\066\064\137\164\051", 11}), &v1859))) goto function_error_1006179;
    int64_t v1860;
    if ((gubid_error = gubid_fn_1001154(local_1006234, v1859, &v1860))) goto function_error_1006179;
    (void)(v1860);
    int64_t v1861;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(1), p4, p6, p7, p8, p9, &v1861))) goto function_error_1006179;
    int64_t v1862;
    if ((gubid_error = gubid_fn_1001245(local_1006234, v1861, &v1862))) goto function_error_1006179;
    (void)(v1862);
    } else {
    gubid_bytes v1863;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\176\050\165\151\156\164\066\064\137\164\051", 11}), &v1863))) goto function_error_1006179;
    int64_t v1864;
    if ((gubid_error = gubid_fn_1001154(local_1006234, v1863, &v1864))) goto function_error_1006179;
    (void)(v1864);
    int64_t v1865;
    if ((gubid_error = gubid_fn_1001245(local_1006234, local_1006230, &v1865))) goto function_error_1006179;
    (void)(v1865);
    }
    int64_t v1866;
    if ((gubid_error = gubid_fn_1004827(p0, &v1866))) goto function_error_1006179;
    int64_t local_1006328 = v1866;
    (void)local_1006328;
    gubid_bytes v1867;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\165\151\156\164\066\064\137\164\040\142\151\164\163", 17}), &v1867))) goto function_error_1006179;
    int64_t v1868;
    if ((gubid_error = gubid_fn_1001154(p7, v1867, &v1868))) goto function_error_1006179;
    (void)(v1868);
    gubid_text v1869;
    if ((gubid_error = gubid_lib_84_fn_6(local_1006328, &v1869))) goto function_error_1006179;
    gubid_bytes v1870;
    if ((gubid_error = gubid_lib_3_fn_10(v1869, &v1870))) goto function_error_1006179;
    int64_t v1871;
    if ((gubid_error = gubid_fn_1001154(p7, v1870, &v1871))) goto function_error_1006179;
    (void)(v1871);
    gubid_bytes v1872;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1872))) goto function_error_1006179;
    int64_t v1873;
    if ((gubid_error = gubid_fn_1001154(p7, v1872, &v1873))) goto function_error_1006179;
    (void)(v1873);
    int64_t v1874;
    if ((gubid_error = gubid_fn_1001245(p7, local_1006234, &v1874))) goto function_error_1006179;
    (void)(v1874);
    gubid_bytes v1875;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1875))) goto function_error_1006179;
    int64_t v1876;
    if ((gubid_error = gubid_fn_1001154(p7, v1875, &v1876))) goto function_error_1006179;
    (void)(v1876);
    int64_t v1893;
    if ((gubid_error = gubid_fn_1006081(p7, local_1006328, &v1893))) goto function_error_1006179;
    (void)(v1893);
    int64_t v1894;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1006328, &v1894))) goto function_error_1006179;
    *result = v1894;
    return 0;
    function_error_1006179: return gubid_error;
}

static int64_t gubid_fn_1006390(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t p9, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1006390;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    (void)p9;
    int64_t v1903;
    if ((gubid_error = gubid_fn_1005364(p0, p1, p2, p3, p4, &v1903))) goto function_error_1006390;
    (void)(v1903);
    int64_t v1904;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(0), p3, p6, p7, p8, p9, &v1904))) goto function_error_1006390;
    int64_t local_1006441 = v1904;
    (void)local_1006441;
    int64_t v1905;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(1), p4, p6, p7, p8, p9, &v1905))) goto function_error_1006390;
    int64_t local_1006461 = v1905;
    (void)local_1006461;
    int64_t v1906;
    if ((gubid_error = gubid_fn_1004827(p0, &v1906))) goto function_error_1006390;
    int64_t local_1006467 = v1906;
    (void)local_1006467;
    gubid_bytes v1907;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\165\151\156\164\066\064\137\164\040", 13}), &v1907))) goto function_error_1006390;
    int64_t v1908;
    if ((gubid_error = gubid_fn_1001154(p7, v1907, &v1908))) goto function_error_1006390;
    (void)(v1908);
    int64_t v1909;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1909))) goto function_error_1006390;
    (void)(v1909);
    gubid_bytes v1910;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\050\165\151\156\164\066\064\137\164\051", 13}), &v1910))) goto function_error_1006390;
    int64_t v1911;
    if ((gubid_error = gubid_fn_1001154(p7, v1910, &v1911))) goto function_error_1006390;
    (void)(v1911);
    int64_t v1912;
    if ((gubid_error = gubid_fn_1001245(p7, local_1006441, &v1912))) goto function_error_1006390;
    (void)(v1912);
    gubid_bytes v1913;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\156\164\066\064\137\164\040", 14}), &v1913))) goto function_error_1006390;
    int64_t v1914;
    if ((gubid_error = gubid_fn_1001154(p7, v1913, &v1914))) goto function_error_1006390;
    (void)(v1914);
    int64_t v1915;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1915))) goto function_error_1006390;
    (void)(v1915);
    gubid_bytes v1916;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1916))) goto function_error_1006390;
    int64_t v1917;
    if ((gubid_error = gubid_fn_1001154(p7, v1916, &v1917))) goto function_error_1006390;
    (void)(v1917);
    int64_t v1918;
    if ((gubid_error = gubid_fn_1001245(p7, local_1006461, &v1918))) goto function_error_1006390;
    (void)(v1918);
    gubid_bytes v1919;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050", 10}), &v1919))) goto function_error_1006390;
    int64_t v1920;
    if ((gubid_error = gubid_fn_1001154(p7, v1919, &v1920))) goto function_error_1006390;
    (void)(v1920);
    int64_t v1921;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1921))) goto function_error_1006390;
    (void)(v1921);
    gubid_bytes v1922;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\074\040\060\040\174\174\040", 8}), &v1922))) goto function_error_1006390;
    int64_t v1923;
    if ((gubid_error = gubid_fn_1001154(p7, v1922, &v1923))) goto function_error_1006390;
    (void)(v1923);
    int64_t v1924;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1924))) goto function_error_1006390;
    (void)(v1924);
    gubid_bytes v1925;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\076\040\066\063\051\040\173\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\111\116\124\066\064\137\103\050", 31}), &v1925))) goto function_error_1006390;
    int64_t v1926;
    if ((gubid_error = gubid_fn_1001154(p7, v1925, &v1926))) goto function_error_1006390;
    (void)(v1926);
    gubid_text v1927;
    if ((gubid_error = gubid_lib_84_fn_6(INT64_C(18), &v1927))) goto function_error_1006390;
    gubid_bytes v1928;
    if ((gubid_error = gubid_lib_3_fn_10(v1927, &v1928))) goto function_error_1006390;
    int64_t v1929;
    if ((gubid_error = gubid_fn_1001154(p7, v1928, &v1929))) goto function_error_1006390;
    (void)(v1929);
    gubid_bytes v1930;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\040", 3}), &v1930))) goto function_error_1006390;
    int64_t v1931;
    if ((gubid_error = gubid_fn_1001154(p7, v1930, &v1931))) goto function_error_1006390;
    (void)(v1931);
    int64_t v1932;
    if ((gubid_error = gubid_fn_1005160(p0, p7, &v1932))) goto function_error_1006390;
    (void)(v1932);
    gubid_bytes v1933;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040\175\012\040\040\040\040\151\146\040\050", 12}), &v1933))) goto function_error_1006390;
    int64_t v1934;
    if ((gubid_error = gubid_fn_1001154(p7, v1933, &v1934))) goto function_error_1006390;
    (void)(v1934);
    int64_t v1935;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1935))) goto function_error_1006390;
    (void)(v1935);
    gubid_bytes v1936;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\041\075\040\060\051\040", 7}), &v1936))) goto function_error_1006390;
    int64_t v1937;
    if ((gubid_error = gubid_fn_1001154(p7, v1936, &v1937))) goto function_error_1006390;
    (void)(v1937);
    int64_t v1938;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1938))) goto function_error_1006390;
    (void)(v1938);
    gubid_bytes v1939;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1939))) goto function_error_1006390;
    int64_t v1940;
    if ((gubid_error = gubid_fn_1001154(p7, v1939, &v1940))) goto function_error_1006390;
    (void)(v1940);
    int64_t v1941 = (p5 == INT64_C(0));
    if (v1941 != 0) {
    int64_t v1942;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1942))) goto function_error_1006390;
    (void)(v1942);
    gubid_bytes v1943;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\074\074\040", 4}), &v1943))) goto function_error_1006390;
    int64_t v1944;
    if ((gubid_error = gubid_fn_1001154(p7, v1943, &v1944))) goto function_error_1006390;
    (void)(v1944);
    int64_t v1945;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1945))) goto function_error_1006390;
    (void)(v1945);
    } else {
    }
    int64_t v1946 = (p5 == INT64_C(1));
    if (v1946 != 0) {
    int64_t v1947;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1947))) goto function_error_1006390;
    (void)(v1947);
    gubid_bytes v1948;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\076\076\040", 4}), &v1948))) goto function_error_1006390;
    int64_t v1949;
    if ((gubid_error = gubid_fn_1001154(p7, v1948, &v1949))) goto function_error_1006390;
    (void)(v1949);
    int64_t v1950;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1950))) goto function_error_1006390;
    (void)(v1950);
    } else {
    }
    int64_t v1951 = (p5 == INT64_C(2));
    if (v1951 != 0) {
    gubid_bytes v1952;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v1952))) goto function_error_1006390;
    int64_t v1953;
    if ((gubid_error = gubid_fn_1001154(p7, v1952, &v1953))) goto function_error_1006390;
    (void)(v1953);
    int64_t v1954;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1954))) goto function_error_1006390;
    (void)(v1954);
    gubid_bytes v1955;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\076\076\040", 4}), &v1955))) goto function_error_1006390;
    int64_t v1956;
    if ((gubid_error = gubid_fn_1001154(p7, v1955, &v1956))) goto function_error_1006390;
    (void)(v1956);
    int64_t v1957;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1957))) goto function_error_1006390;
    (void)(v1957);
    gubid_bytes v1958;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\040\174\040\050\050", 6}), &v1958))) goto function_error_1006390;
    int64_t v1959;
    if ((gubid_error = gubid_fn_1001154(p7, v1958, &v1959))) goto function_error_1006390;
    (void)(v1959);
    int64_t v1960;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1960))) goto function_error_1006390;
    (void)(v1960);
    gubid_bytes v1961;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\046\040\050\125\111\116\124\066\064\137\103\050\061\051\040\074\074\040\066\063\051\051\040\077\040\050\125\111\116\124\066\064\137\115\101\130\040\074\074\040\050\066\064\040\055\040", 47}), &v1961))) goto function_error_1006390;
    int64_t v1962;
    if ((gubid_error = gubid_fn_1001154(p7, v1961, &v1962))) goto function_error_1006390;
    (void)(v1962);
    int64_t v1963;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1963))) goto function_error_1006390;
    (void)(v1963);
    gubid_bytes v1964;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051\040\072\040\125\111\116\124\066\064\137\103\050\060\051\051", 17}), &v1964))) goto function_error_1006390;
    int64_t v1965;
    if ((gubid_error = gubid_fn_1001154(p7, v1964, &v1965))) goto function_error_1006390;
    (void)(v1965);
    } else {
    }
    int64_t v1966 = (p5 == INT64_C(3));
    if (v1966 != 0) {
    gubid_bytes v1967;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v1967))) goto function_error_1006390;
    int64_t v1968;
    if ((gubid_error = gubid_fn_1001154(p7, v1967, &v1968))) goto function_error_1006390;
    (void)(v1968);
    int64_t v1969;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1969))) goto function_error_1006390;
    (void)(v1969);
    gubid_bytes v1970;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\074\074\040", 4}), &v1970))) goto function_error_1006390;
    int64_t v1971;
    if ((gubid_error = gubid_fn_1001154(p7, v1970, &v1971))) goto function_error_1006390;
    (void)(v1971);
    int64_t v1972;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1972))) goto function_error_1006390;
    (void)(v1972);
    gubid_bytes v1973;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\040\174\040\050", 5}), &v1973))) goto function_error_1006390;
    int64_t v1974;
    if ((gubid_error = gubid_fn_1001154(p7, v1973, &v1974))) goto function_error_1006390;
    (void)(v1974);
    int64_t v1975;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1975))) goto function_error_1006390;
    (void)(v1975);
    gubid_bytes v1976;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\076\076\040\050\066\064\040\055\040", 10}), &v1976))) goto function_error_1006390;
    int64_t v1977;
    if ((gubid_error = gubid_fn_1001154(p7, v1976, &v1977))) goto function_error_1006390;
    (void)(v1977);
    int64_t v1978;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1978))) goto function_error_1006390;
    (void)(v1978);
    gubid_bytes v1979;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051", 2}), &v1979))) goto function_error_1006390;
    int64_t v1980;
    if ((gubid_error = gubid_fn_1001154(p7, v1979, &v1980))) goto function_error_1006390;
    (void)(v1980);
    } else {
    }
    int64_t v1981 = (p5 == INT64_C(4));
    if (v1981 != 0) {
    gubid_bytes v1982;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v1982))) goto function_error_1006390;
    int64_t v1983;
    if ((gubid_error = gubid_fn_1001154(p7, v1982, &v1983))) goto function_error_1006390;
    (void)(v1983);
    int64_t v1984;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1984))) goto function_error_1006390;
    (void)(v1984);
    gubid_bytes v1985;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\076\076\040", 4}), &v1985))) goto function_error_1006390;
    int64_t v1986;
    if ((gubid_error = gubid_fn_1001154(p7, v1985, &v1986))) goto function_error_1006390;
    (void)(v1986);
    int64_t v1987;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1987))) goto function_error_1006390;
    (void)(v1987);
    gubid_bytes v1988;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\040\174\040\050", 5}), &v1988))) goto function_error_1006390;
    int64_t v1989;
    if ((gubid_error = gubid_fn_1001154(p7, v1988, &v1989))) goto function_error_1006390;
    (void)(v1989);
    int64_t v1990;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1990))) goto function_error_1006390;
    (void)(v1990);
    gubid_bytes v1991;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\074\074\040\050\066\064\040\055\040", 10}), &v1991))) goto function_error_1006390;
    int64_t v1992;
    if ((gubid_error = gubid_fn_1001154(p7, v1991, &v1992))) goto function_error_1006390;
    (void)(v1992);
    int64_t v1993;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1993))) goto function_error_1006390;
    (void)(v1993);
    gubid_bytes v1994;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051", 2}), &v1994))) goto function_error_1006390;
    int64_t v1995;
    if ((gubid_error = gubid_fn_1001154(p7, v1994, &v1995))) goto function_error_1006390;
    (void)(v1995);
    } else {
    }
    gubid_bytes v1996;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1996))) goto function_error_1006390;
    int64_t v1997;
    if ((gubid_error = gubid_fn_1001154(p7, v1996, &v1997))) goto function_error_1006390;
    (void)(v1997);
    int64_t v1998;
    if ((gubid_error = gubid_fn_1006081(p7, local_1006467, &v1998))) goto function_error_1006390;
    (void)(v1998);
    int64_t v1999;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1006467, &v1999))) goto function_error_1006390;
    *result = v1999;
    return 0;
    function_error_1006390: return gubid_error;
}

static int64_t gubid_fn_1007016(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1007016;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    int64_t v1724 = (p1 == INT64_C(2));
    if (v1724 != 0) {
    int64_t v1757;
    if ((gubid_error = gubid_fn_1005501(p0, p1, p2, INT64_C(3), INT64_C(4), ((gubid_text){(const unsigned char *)"\141\144\144", 3}), INT64_C(41), p3, p4, p5, p6, &v1757))) goto function_error_1007016;
    *result = v1757;
    return 0;
    } else {
    }
    int64_t v1758 = (p1 == INT64_C(64));
    if (v1758 != 0) {
    int64_t v1759;
    if ((gubid_error = gubid_fn_1005501(p0, p1, p2, INT64_C(65), INT64_C(0), ((gubid_text){(const unsigned char *)"\141\142\163\157\154\165\164\145", 8}), INT64_C(42), p3, p4, p5, p6, &v1759))) goto function_error_1007016;
    *result = v1759;
    return 0;
    } else {
    }
    int64_t v1760 = (p1 == INT64_C(56));
    if (v1760 != 0) {
    int64_t v1761;
    if ((gubid_error = gubid_fn_1005501(p0, p1, p2, INT64_C(57), INT64_C(58), ((gubid_text){(const unsigned char *)"\144\151\166\151\144\145", 6}), INT64_C(43), p3, p4, p5, p6, &v1761))) goto function_error_1007016;
    *result = v1761;
    return 0;
    } else {
    }
    int64_t v1762 = (p1 == INT64_C(53));
    if (v1762 != 0) {
    int64_t v1763;
    if ((gubid_error = gubid_fn_1005501(p0, p1, p2, INT64_C(54), INT64_C(55), ((gubid_text){(const unsigned char *)"\155\165\154\164\151\160\154\171", 8}), INT64_C(44), p3, p4, p5, p6, &v1763))) goto function_error_1007016;
    *result = v1763;
    return 0;
    } else {
    }
    int64_t v1764 = (p1 == INT64_C(62));
    if (v1764 != 0) {
    int64_t v1765;
    if ((gubid_error = gubid_fn_1005501(p0, p1, p2, INT64_C(63), INT64_C(0), ((gubid_text){(const unsigned char *)"\156\145\147\141\164\145", 6}), INT64_C(45), p3, p4, p5, p6, &v1765))) goto function_error_1007016;
    *result = v1765;
    return 0;
    } else {
    }
    int64_t v1766 = (p1 == INT64_C(59));
    if (v1766 != 0) {
    int64_t v1767;
    if ((gubid_error = gubid_fn_1005501(p0, p1, p2, INT64_C(60), INT64_C(61), ((gubid_text){(const unsigned char *)"\162\145\155\141\151\156\144\145\162", 9}), INT64_C(46), p3, p4, p5, p6, &v1767))) goto function_error_1007016;
    *result = v1767;
    return 0;
    } else {
    }
    int64_t v1768 = (p1 == INT64_C(50));
    if (v1768 != 0) {
    int64_t v1769;
    if ((gubid_error = gubid_fn_1005501(p0, p1, p2, INT64_C(51), INT64_C(52), ((gubid_text){(const unsigned char *)"\163\165\142\164\162\141\143\164", 8}), INT64_C(47), p3, p4, p5, p6, &v1769))) goto function_error_1007016;
    *result = v1769;
    return 0;
    } else {
    }
    int64_t v1770 = (p1 == INT64_C(26));
    if (v1770 != 0) {
    int64_t v1793;
    if ((gubid_error = gubid_fn_1005667(p0, p1, p2, INT64_C(27), INT64_C(28), ((gubid_text){(const unsigned char *)"\074", 1}), p3, p4, p5, p6, &v1793))) goto function_error_1007016;
    *result = v1793;
    return 0;
    } else {
    }
    int64_t v1794 = (p1 == INT64_C(29));
    if (v1794 != 0) {
    int64_t v1795;
    if ((gubid_error = gubid_fn_1005667(p0, p1, p2, INT64_C(30), INT64_C(31), ((gubid_text){(const unsigned char *)"\075\075", 2}), p3, p4, p5, p6, &v1795))) goto function_error_1007016;
    *result = v1795;
    return 0;
    } else {
    }
    int64_t v1796 = (p1 == INT64_C(34));
    if (v1796 != 0) {
    int64_t v1797;
    if ((gubid_error = gubid_fn_1005667(p0, p1, p2, INT64_C(35), INT64_C(36), ((gubid_text){(const unsigned char *)"\041\075", 2}), p3, p4, p5, p6, &v1797))) goto function_error_1007016;
    *result = v1797;
    return 0;
    } else {
    }
    int64_t v1798 = (p1 == INT64_C(37));
    if (v1798 != 0) {
    int64_t v1799;
    if ((gubid_error = gubid_fn_1005667(p0, p1, p2, INT64_C(38), INT64_C(39), ((gubid_text){(const unsigned char *)"\074\075", 2}), p3, p4, p5, p6, &v1799))) goto function_error_1007016;
    *result = v1799;
    return 0;
    } else {
    }
    int64_t v1800 = (p1 == INT64_C(40));
    if (v1800 != 0) {
    int64_t v1801;
    if ((gubid_error = gubid_fn_1005667(p0, p1, p2, INT64_C(41), INT64_C(42), ((gubid_text){(const unsigned char *)"\076", 1}), p3, p4, p5, p6, &v1801))) goto function_error_1007016;
    *result = v1801;
    return 0;
    } else {
    }
    int64_t v1802 = (p1 == INT64_C(43));
    if (v1802 != 0) {
    int64_t v1803;
    if ((gubid_error = gubid_fn_1005667(p0, p1, p2, INT64_C(44), INT64_C(45), ((gubid_text){(const unsigned char *)"\076\075", 2}), p3, p4, p5, p6, &v1803))) goto function_error_1007016;
    *result = v1803;
    return 0;
    } else {
    }
    int64_t v1804 = (p1 == INT64_C(73));
    if (v1804 != 0) {
    int64_t v1841;
    if ((gubid_error = gubid_fn_1005833(p0, p1, p2, INT64_C(74), INT64_C(75), ((gubid_text){(const unsigned char *)"\041\075", 2}), INT64_C(0), p3, p4, p5, p6, &v1841))) goto function_error_1007016;
    *result = v1841;
    return 0;
    } else {
    }
    int64_t v1842 = (p1 == INT64_C(76));
    if (v1842 != 0) {
    int64_t v1843;
    if ((gubid_error = gubid_fn_1005833(p0, p1, p2, INT64_C(77), INT64_C(78), ((gubid_text){(const unsigned char *)"\041\075", 2}), INT64_C(1), p3, p4, p5, p6, &v1843))) goto function_error_1007016;
    *result = v1843;
    return 0;
    } else {
    }
    int64_t v1844 = (p1 == INT64_C(79));
    if (v1844 != 0) {
    int64_t v1845;
    if ((gubid_error = gubid_fn_1005833(p0, p1, p2, INT64_C(80), INT64_C(0), ((gubid_text){(const unsigned char *)"\075\075", 2}), INT64_C(0), p3, p4, p5, p6, &v1845))) goto function_error_1007016;
    *result = v1845;
    return 0;
    } else {
    }
    int64_t v1846 = (p1 == INT64_C(81));
    if (v1846 != 0) {
    int64_t v1847;
    if ((gubid_error = gubid_fn_1005833(p0, p1, p2, INT64_C(82), INT64_C(0), ((gubid_text){(const unsigned char *)"\041\075", 2}), INT64_C(0), p3, p4, p5, p6, &v1847))) goto function_error_1007016;
    *result = v1847;
    return 0;
    } else {
    }
    int64_t v1848 = (p1 == INT64_C(83));
    if (v1848 != 0) {
    int64_t v1895;
    if ((gubid_error = gubid_fn_1006179(p0, p1, p2, INT64_C(84), INT64_C(85), ((gubid_text){(const unsigned char *)"\046", 1}), p3, p4, p5, p6, &v1895))) goto function_error_1007016;
    *result = v1895;
    return 0;
    } else {
    }
    int64_t v1896 = (p1 == INT64_C(86));
    if (v1896 != 0) {
    int64_t v1897;
    if ((gubid_error = gubid_fn_1006179(p0, p1, p2, INT64_C(87), INT64_C(88), ((gubid_text){(const unsigned char *)"\174", 1}), p3, p4, p5, p6, &v1897))) goto function_error_1007016;
    *result = v1897;
    return 0;
    } else {
    }
    int64_t v1898 = (p1 == INT64_C(89));
    if (v1898 != 0) {
    int64_t v1899;
    if ((gubid_error = gubid_fn_1006179(p0, p1, p2, INT64_C(90), INT64_C(91), ((gubid_text){(const unsigned char *)"\136", 1}), p3, p4, p5, p6, &v1899))) goto function_error_1007016;
    *result = v1899;
    return 0;
    } else {
    }
    int64_t v1900 = (p1 == INT64_C(92));
    if (v1900 != 0) {
    int64_t v1901;
    if ((gubid_error = gubid_fn_1006179(p0, p1, p2, INT64_C(93), INT64_C(0), ((gubid_text){(const unsigned char *)"\176", 1}), p3, p4, p5, p6, &v1901))) goto function_error_1007016;
    *result = v1901;
    return 0;
    } else {
    }
    int64_t v1902 = (p1 == INT64_C(94));
    if (v1902 != 0) {
    int64_t v2000;
    if ((gubid_error = gubid_fn_1006390(p0, p1, p2, INT64_C(95), INT64_C(96), INT64_C(0), p3, p4, p5, p6, &v2000))) goto function_error_1007016;
    *result = v2000;
    return 0;
    } else {
    }
    int64_t v2001 = (p1 == INT64_C(97));
    if (v2001 != 0) {
    int64_t v2002;
    if ((gubid_error = gubid_fn_1006390(p0, p1, p2, INT64_C(98), INT64_C(99), INT64_C(1), p3, p4, p5, p6, &v2002))) goto function_error_1007016;
    *result = v2002;
    return 0;
    } else {
    }
    int64_t v2003 = (p1 == INT64_C(100));
    if (v2003 != 0) {
    int64_t v2004;
    if ((gubid_error = gubid_fn_1006390(p0, p1, p2, INT64_C(101), INT64_C(102), INT64_C(2), p3, p4, p5, p6, &v2004))) goto function_error_1007016;
    *result = v2004;
    return 0;
    } else {
    }
    int64_t v2005 = (p1 == INT64_C(103));
    if (v2005 != 0) {
    int64_t v2006;
    if ((gubid_error = gubid_fn_1006390(p0, p1, p2, INT64_C(104), INT64_C(105), INT64_C(3), p3, p4, p5, p6, &v2006))) goto function_error_1007016;
    *result = v2006;
    return 0;
    } else {
    }
    int64_t v2007 = (p1 == INT64_C(106));
    if (v2007 != 0) {
    int64_t v2008;
    if ((gubid_error = gubid_fn_1006390(p0, p1, p2, INT64_C(107), INT64_C(108), INT64_C(4), p3, p4, p5, p6, &v2008))) goto function_error_1007016;
    *result = v2008;
    return 0;
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1007016: return gubid_error;
}

static int64_t gubid_fn_1008048(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1008048;
    (void)p0;
    (void)p1;
    int64_t v781;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(15), INT64_C(0), INT64_C(0), INT64_C(0), &v781))) goto function_error_1008048;
    (void)(v781);
    int64_t v782;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v782))) goto function_error_1008048;
    int64_t local_1008081 = v782;
    (void)local_1008081;
    int64_t v783;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v783))) goto function_error_1008048;
    int64_t v784;
    if ((gubid_error = gubid_fn_1000824(v783, local_1008081, INT64_C(4), p1, &v784))) goto function_error_1008048;
    int64_t local_1008098 = v784;
    (void)local_1008098;
    int64_t v785 = (INT64_C(0) < local_1008098);
    if (v785 != 0) {
    } else {
    int64_t v786;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\157\156\163\164\141\156\164\040\150\141\163\040\156\157\040\166\141\154\165\145", 25}), &v786))) goto function_error_1008048;
    (void)(v786);
    }
    int64_t v787;
    if ((gubid_error = gubid_fn_1000888(local_1008081, INT64_C(8), INT64_C(16), &v787))) goto function_error_1008048;
    int64_t local_1008127 = v787;
    (void)local_1008127;
    int64_t v788;
    if ((gubid_error = gubid_fn_1001299(&v788))) goto function_error_1008048;
    int64_t local_1008131 = v788;
    (void)local_1008131;
    int64_t v789 = (local_1008127 < INT64_C(0));
    if (v789 != 0) {
    int64_t v790;
    if ((gubid_error = gubid_subtract((-INT64_C(9223372036854775807)), INT64_C(1), &v790))) goto function_error_1008048;
    int64_t v791 = (local_1008127 == v790);
    if (v791 != 0) {
    gubid_bytes v792;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\111\116\124\066\064\137\115\111\116", 9}), &v792))) goto function_error_1008048;
    int64_t v793;
    if ((gubid_error = gubid_fn_1001154(local_1008131, v792, &v793))) goto function_error_1008048;
    (void)(v793);
    } else {
    gubid_bytes v794;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050\055\111\116\124\066\064\137\103\050", 10}), &v794))) goto function_error_1008048;
    int64_t v795;
    if ((gubid_error = gubid_fn_1001154(local_1008131, v794, &v795))) goto function_error_1008048;
    (void)(v795);
    int64_t v796;
    if ((gubid_error = gubid_subtract(INT64_C(0), local_1008127, &v796))) goto function_error_1008048;
    gubid_text v797;
    if ((gubid_error = gubid_lib_84_fn_6(v796, &v797))) goto function_error_1008048;
    gubid_bytes v798;
    if ((gubid_error = gubid_lib_3_fn_10(v797, &v798))) goto function_error_1008048;
    int64_t v799;
    if ((gubid_error = gubid_fn_1001154(local_1008131, v798, &v799))) goto function_error_1008048;
    (void)(v799);
    gubid_bytes v800;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051", 2}), &v800))) goto function_error_1008048;
    int64_t v801;
    if ((gubid_error = gubid_fn_1001154(local_1008131, v800, &v801))) goto function_error_1008048;
    (void)(v801);
    }
    } else {
    gubid_bytes v802;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\111\116\124\066\064\137\103\050", 8}), &v802))) goto function_error_1008048;
    int64_t v803;
    if ((gubid_error = gubid_fn_1001154(local_1008131, v802, &v803))) goto function_error_1008048;
    (void)(v803);
    gubid_text v804;
    if ((gubid_error = gubid_lib_84_fn_6(local_1008127, &v804))) goto function_error_1008048;
    gubid_bytes v805;
    if ((gubid_error = gubid_lib_3_fn_10(v804, &v805))) goto function_error_1008048;
    int64_t v806;
    if ((gubid_error = gubid_fn_1001154(local_1008131, v805, &v806))) goto function_error_1008048;
    (void)(v806);
    gubid_bytes v807;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051", 1}), &v807))) goto function_error_1008048;
    int64_t v808;
    if ((gubid_error = gubid_fn_1001154(local_1008131, v807, &v808))) goto function_error_1008048;
    (void)(v808);
    }
    *result = local_1008131;
    return 0;
    function_error_1008048: return gubid_error;
}

static int64_t gubid_fn_1008242(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1008242;
    (void)p0;
    (void)p1;
    gubid_bytes v826;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\134", 1}), &v826))) goto function_error_1008242;
    int64_t v827;
    if ((gubid_error = gubid_fn_1001154(p0, v826, &v827))) goto function_error_1008242;
    (void)(v827);
    int64_t v828;
    if ((gubid_error = gubid_divide(p1, INT64_C(64), &v828))) goto function_error_1008242;
    gubid_text v829;
    if ((gubid_error = gubid_lib_84_fn_6(v828, &v829))) goto function_error_1008242;
    gubid_bytes v830;
    if ((gubid_error = gubid_lib_3_fn_10(v829, &v830))) goto function_error_1008242;
    int64_t v831;
    if ((gubid_error = gubid_fn_1001154(p0, v830, &v831))) goto function_error_1008242;
    (void)(v831);
    int64_t v832;
    if ((gubid_error = gubid_divide(p1, INT64_C(8), &v832))) goto function_error_1008242;
    int64_t v833;
    if ((gubid_error = gubid_remainder(v832, INT64_C(8), &v833))) goto function_error_1008242;
    gubid_text v834;
    if ((gubid_error = gubid_lib_84_fn_6(v833, &v834))) goto function_error_1008242;
    gubid_bytes v835;
    if ((gubid_error = gubid_lib_3_fn_10(v834, &v835))) goto function_error_1008242;
    int64_t v836;
    if ((gubid_error = gubid_fn_1001154(p0, v835, &v836))) goto function_error_1008242;
    (void)(v836);
    int64_t v837;
    if ((gubid_error = gubid_remainder(p1, INT64_C(8), &v837))) goto function_error_1008242;
    gubid_text v838;
    if ((gubid_error = gubid_lib_84_fn_6(v837, &v838))) goto function_error_1008242;
    gubid_bytes v839;
    if ((gubid_error = gubid_lib_3_fn_10(v838, &v839))) goto function_error_1008242;
    int64_t v840;
    if ((gubid_error = gubid_fn_1001154(p0, v839, &v840))) goto function_error_1008242;
    (void)(v840);
    *result = INT64_C(0);
    return 0;
    function_error_1008242: return gubid_error;
}

static int64_t gubid_fn_1008324(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1008324;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    int64_t v811;
    if ((gubid_error = gubid_fn_1002624(p0, p1, p2, INT64_C(0), INT64_C(0), INT64_C(0), &v811))) goto function_error_1008324;
    (void)(v811);
    int64_t v812;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v812))) goto function_error_1008324;
    int64_t local_1008360 = v812;
    (void)local_1008360;
    int64_t v813;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v813))) goto function_error_1008324;
    int64_t v814;
    if ((gubid_error = gubid_fn_1000824(v813, local_1008360, p3, p1, &v814))) goto function_error_1008324;
    int64_t local_1008377 = v814;
    (void)local_1008377;
    int64_t v815 = (INT64_C(0) < local_1008377);
    if (v815 != 0) {
    } else {
    int64_t v816;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\157\156\163\164\141\156\164\040\150\141\163\040\156\157\040\166\141\154\165\145", 25}), &v816))) goto function_error_1008324;
    (void)(v816);
    }
    int64_t v817;
    if ((gubid_error = gubid_lib_6_fn_28(local_1008360, INT64_C(8), &v817))) goto function_error_1008324;
    int64_t local_1008404 = v817;
    (void)local_1008404;
    int64_t v818;
    if ((gubid_error = gubid_fn_1001299(&v818))) goto function_error_1008324;
    int64_t local_1008408 = v818;
    (void)local_1008408;
    gubid_bytes v819;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050\050", 2}), &v819))) goto function_error_1008324;
    int64_t v820;
    if ((gubid_error = gubid_fn_1001154(local_1008408, v819, &v820))) goto function_error_1008324;
    (void)(v820);
    int64_t v821;
    if ((gubid_error = gubid_fn_1003715(local_1008408, p4, &v821))) goto function_error_1008324;
    (void)(v821);
    gubid_bytes v822;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\173\050\143\157\156\163\164\040\165\156\163\151\147\156\145\144\040\143\150\141\162\040\052\051\042", 26}), &v822))) goto function_error_1008324;
    int64_t v823;
    if ((gubid_error = gubid_fn_1001154(local_1008408, v822, &v823))) goto function_error_1008324;
    (void)(v823);
    int64_t local_1008435 = INT64_C(0);
    (void)local_1008435;
    if (0) goto loop_continue_824;
    if (0) goto loop_break_824;
    for (;;) {
    loop_continue_824: ;
    int64_t v825 = (local_1008435 < local_1008404);
    if (v825 == 0) break;
    int64_t v841;
    if ((gubid_error = gubid_add(INT64_C(16), local_1008435, &v841))) goto function_error_1008324;
    int64_t v842;
    if ((gubid_error = gubid_lib_6_fn_12(local_1008360, v841, &v842))) goto function_error_1008324;
    int64_t v843;
    if ((gubid_error = gubid_fn_1008242(local_1008408, v842, &v843))) goto function_error_1008324;
    (void)(v843);
    int64_t v844;
    if ((gubid_error = gubid_add(local_1008435, INT64_C(1), &v844))) goto function_error_1008324;
    local_1008435 = v844;
    (void)local_1008435;
    }
    loop_break_824: ;
    gubid_bytes v845;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\042\054\040", 3}), &v845))) goto function_error_1008324;
    int64_t v846;
    if ((gubid_error = gubid_fn_1001154(local_1008408, v845, &v846))) goto function_error_1008324;
    (void)(v846);
    gubid_text v847;
    if ((gubid_error = gubid_lib_84_fn_6(local_1008404, &v847))) goto function_error_1008324;
    gubid_bytes v848;
    if ((gubid_error = gubid_lib_3_fn_10(v847, &v848))) goto function_error_1008324;
    int64_t v849;
    if ((gubid_error = gubid_fn_1001154(local_1008408, v848, &v849))) goto function_error_1008324;
    (void)(v849);
    gubid_bytes v850;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\175\051", 2}), &v850))) goto function_error_1008324;
    int64_t v851;
    if ((gubid_error = gubid_fn_1001154(local_1008408, v850, &v851))) goto function_error_1008324;
    (void)(v851);
    int64_t v852;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), p4, &v852))) goto function_error_1008324;
    (void)(v852);
    *result = local_1008408;
    return 0;
    function_error_1008324: return gubid_error;
}

static int64_t gubid_fn_1008523(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1008523;
    (void)p0;
    int64_t local_1008536 = INT64_C(0);
    (void)local_1008536;
    int64_t v2136 = (p0 == INT64_C(2001));
    if (v2136 != 0) {
    local_1008536 = INT64_C(10);
    (void)local_1008536;
    } else {
    }
    int64_t v2137 = (p0 == INT64_C(2002));
    if (v2137 != 0) {
    local_1008536 = INT64_C(41);
    (void)local_1008536;
    } else {
    }
    int64_t v2138 = (p0 == INT64_C(2003));
    if (v2138 != 0) {
    local_1008536 = INT64_C(41);
    (void)local_1008536;
    } else {
    }
    int64_t v2139 = (p0 == INT64_C(3001));
    if (v2139 != 0) {
    local_1008536 = INT64_C(11);
    (void)local_1008536;
    } else {
    }
    int64_t v2140 = (p0 == INT64_C(3002));
    if (v2140 != 0) {
    local_1008536 = INT64_C(14);
    (void)local_1008536;
    } else {
    }
    int64_t v2141 = (p0 == INT64_C(3003));
    if (v2141 != 0) {
    local_1008536 = INT64_C(13);
    (void)local_1008536;
    } else {
    }
    int64_t v2142 = (p0 == INT64_C(3004));
    if (v2142 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2143 = (p0 == INT64_C(3005));
    if (v2143 != 0) {
    local_1008536 = INT64_C(95);
    (void)local_1008536;
    } else {
    }
    int64_t v2144 = (p0 == INT64_C(3006));
    if (v2144 != 0) {
    local_1008536 = INT64_C(63);
    (void)local_1008536;
    } else {
    }
    int64_t v2145 = (p0 == INT64_C(3007));
    if (v2145 != 0) {
    local_1008536 = INT64_C(95);
    (void)local_1008536;
    } else {
    }
    int64_t v2146 = (p0 == INT64_C(3008));
    if (v2146 != 0) {
    local_1008536 = INT64_C(61);
    (void)local_1008536;
    } else {
    }
    int64_t v2147 = (p0 == INT64_C(3009));
    if (v2147 != 0) {
    local_1008536 = INT64_C(61);
    (void)local_1008536;
    } else {
    }
    int64_t v2148 = (p0 == INT64_C(3010));
    if (v2148 != 0) {
    local_1008536 = INT64_C(11);
    (void)local_1008536;
    } else {
    }
    int64_t v2149 = (p0 == INT64_C(3011));
    if (v2149 != 0) {
    local_1008536 = INT64_C(14);
    (void)local_1008536;
    } else {
    }
    int64_t v2150 = (p0 == INT64_C(3012));
    if (v2150 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2151 = (p0 == INT64_C(3013));
    if (v2151 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2152 = (p0 == INT64_C(3014));
    if (v2152 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2153 = (p0 == INT64_C(3015));
    if (v2153 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2154 = (p0 == INT64_C(3016));
    if (v2154 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2155 = (p0 == INT64_C(3017));
    if (v2155 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2156 = (p0 == INT64_C(3018));
    if (v2156 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2157 = (p0 == INT64_C(3019));
    if (v2157 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2158 = (p0 == INT64_C(3020));
    if (v2158 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2159 = (p0 == INT64_C(3021));
    if (v2159 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2160 = (p0 == INT64_C(3022));
    if (v2160 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2161 = (p0 == INT64_C(3023));
    if (v2161 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2162 = (p0 == INT64_C(3024));
    if (v2162 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2163 = (p0 == INT64_C(3025));
    if (v2163 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2164 = (p0 == INT64_C(3026));
    if (v2164 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2165 = (p0 == INT64_C(3027));
    if (v2165 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2166 = (p0 == INT64_C(3028));
    if (v2166 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2167 = (p0 == INT64_C(3029));
    if (v2167 != 0) {
    local_1008536 = INT64_C(23);
    (void)local_1008536;
    } else {
    }
    int64_t v2168 = (p0 == INT64_C(3030));
    if (v2168 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2169 = (p0 == INT64_C(3031));
    if (v2169 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2170 = (p0 == INT64_C(3032));
    if (v2170 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2171 = (p0 == INT64_C(3033));
    if (v2171 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2172 = (p0 == INT64_C(3034));
    if (v2172 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2173 = (p0 == INT64_C(4001));
    if (v2173 != 0) {
    local_1008536 = INT64_C(11);
    (void)local_1008536;
    } else {
    }
    int64_t v2174 = (p0 == INT64_C(4002));
    if (v2174 != 0) {
    local_1008536 = INT64_C(57);
    (void)local_1008536;
    } else {
    }
    int64_t v2175 = (p0 == INT64_C(4003));
    if (v2175 != 0) {
    local_1008536 = INT64_C(57);
    (void)local_1008536;
    } else {
    }
    int64_t v2176 = (p0 == INT64_C(4004));
    if (v2176 != 0) {
    local_1008536 = INT64_C(91);
    (void)local_1008536;
    } else {
    }
    int64_t v2177 = (p0 == INT64_C(4005));
    if (v2177 != 0) {
    local_1008536 = INT64_C(9);
    (void)local_1008536;
    } else {
    }
    int64_t v2178 = (p0 == INT64_C(5001));
    if (v2178 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2179 = (p0 == INT64_C(5002));
    if (v2179 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2180 = (p0 == INT64_C(5003));
    if (v2180 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2181 = (p0 == INT64_C(5004));
    if (v2181 != 0) {
    local_1008536 = INT64_C(85);
    (void)local_1008536;
    } else {
    }
    int64_t v2182 = (p0 == INT64_C(5005));
    if (v2182 != 0) {
    local_1008536 = INT64_C(341);
    (void)local_1008536;
    } else {
    }
    int64_t v2183 = (p0 == INT64_C(5006));
    if (v2183 != 0) {
    local_1008536 = INT64_C(1365);
    (void)local_1008536;
    } else {
    }
    int64_t v2184 = (p0 == INT64_C(5007));
    if (v2184 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2185 = (p0 == INT64_C(5008));
    if (v2185 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2186 = (p0 == INT64_C(6001));
    if (v2186 != 0) {
    local_1008536 = INT64_C(25);
    (void)local_1008536;
    } else {
    }
    int64_t v2187 = (p0 == INT64_C(6002));
    if (v2187 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2188 = (p0 == INT64_C(6003));
    if (v2188 != 0) {
    local_1008536 = INT64_C(87);
    (void)local_1008536;
    } else {
    }
    int64_t v2189 = (p0 == INT64_C(6004));
    if (v2189 != 0) {
    local_1008536 = INT64_C(213);
    (void)local_1008536;
    } else {
    }
    int64_t v2190 = (p0 == INT64_C(6005));
    if (v2190 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2191 = (p0 == INT64_C(6006));
    if (v2191 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2192 = (p0 == INT64_C(6007));
    if (v2192 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2193 = (p0 == INT64_C(6008));
    if (v2193 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2194 = (p0 == INT64_C(6009));
    if (v2194 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2195 = (p0 == INT64_C(6010));
    if (v2195 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2196 = (p0 == INT64_C(6011));
    if (v2196 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2197 = (p0 == INT64_C(6012));
    if (v2197 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2198 = (p0 == INT64_C(6013));
    if (v2198 != 0) {
    local_1008536 = INT64_C(85);
    (void)local_1008536;
    } else {
    }
    int64_t v2199 = (p0 == INT64_C(6014));
    if (v2199 != 0) {
    local_1008536 = INT64_C(341);
    (void)local_1008536;
    } else {
    }
    int64_t v2200 = (p0 == INT64_C(6015));
    if (v2200 != 0) {
    local_1008536 = INT64_C(1365);
    (void)local_1008536;
    } else {
    }
    int64_t v2201 = (p0 == INT64_C(6016));
    if (v2201 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2202 = (p0 == INT64_C(6017));
    if (v2202 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2203 = (p0 == INT64_C(6018));
    if (v2203 != 0) {
    local_1008536 = INT64_C(1365);
    (void)local_1008536;
    } else {
    }
    int64_t v2204 = (p0 == INT64_C(6019));
    if (v2204 != 0) {
    local_1008536 = INT64_C(1365);
    (void)local_1008536;
    } else {
    }
    int64_t v2205 = (p0 == INT64_C(6020));
    if (v2205 != 0) {
    local_1008536 = INT64_C(213);
    (void)local_1008536;
    } else {
    }
    int64_t v2206 = (p0 == INT64_C(6021));
    if (v2206 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2207 = (p0 == INT64_C(6022));
    if (v2207 != 0) {
    local_1008536 = INT64_C(10901);
    (void)local_1008536;
    } else {
    }
    int64_t v2208 = (p0 == INT64_C(6023));
    if (v2208 != 0) {
    local_1008536 = INT64_C(2709);
    (void)local_1008536;
    } else {
    }
    int64_t v2209 = (p0 == INT64_C(6024));
    if (v2209 != 0) {
    local_1008536 = INT64_C(2709);
    (void)local_1008536;
    } else {
    }
    int64_t v2210 = (p0 == INT64_C(6025));
    if (v2210 != 0) {
    local_1008536 = INT64_C(677);
    (void)local_1008536;
    } else {
    }
    int64_t v2211 = (p0 == INT64_C(6026));
    if (v2211 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2212 = (p0 == INT64_C(6027));
    if (v2212 != 0) {
    local_1008536 = INT64_C(85);
    (void)local_1008536;
    } else {
    }
    int64_t v2213 = (p0 == INT64_C(6028));
    if (v2213 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2214 = (p0 == INT64_C(8001));
    if (v2214 != 0) {
    local_1008536 = INT64_C(9);
    (void)local_1008536;
    } else {
    }
    int64_t v2215 = (p0 == INT64_C(8002));
    if (v2215 != 0) {
    local_1008536 = INT64_C(41);
    (void)local_1008536;
    } else {
    }
    int64_t v2216 = (p0 == INT64_C(8003));
    if (v2216 != 0) {
    local_1008536 = INT64_C(9);
    (void)local_1008536;
    } else {
    }
    int64_t v2217 = (p0 == INT64_C(8004));
    if (v2217 != 0) {
    local_1008536 = INT64_C(1);
    (void)local_1008536;
    } else {
    }
    int64_t v2218 = (p0 == INT64_C(84001));
    if (v2218 != 0) {
    local_1008536 = INT64_C(1);
    (void)local_1008536;
    } else {
    }
    int64_t v2219 = (p0 == INT64_C(84002));
    if (v2219 != 0) {
    local_1008536 = INT64_C(6);
    (void)local_1008536;
    } else {
    }
    int64_t v2220 = (p0 == INT64_C(84003));
    if (v2220 != 0) {
    local_1008536 = INT64_C(9);
    (void)local_1008536;
    } else {
    }
    int64_t v2221 = (p0 == INT64_C(84004));
    if (v2221 != 0) {
    local_1008536 = INT64_C(9);
    (void)local_1008536;
    } else {
    }
    int64_t v2222 = (p0 == INT64_C(84005));
    if (v2222 != 0) {
    local_1008536 = INT64_C(2);
    (void)local_1008536;
    } else {
    }
    int64_t v2223 = (p0 == INT64_C(84006));
    if (v2223 != 0) {
    local_1008536 = INT64_C(6);
    (void)local_1008536;
    } else {
    }
    int64_t v2224 = (p0 == INT64_C(84007));
    if (v2224 != 0) {
    local_1008536 = INT64_C(9);
    (void)local_1008536;
    } else {
    }
    *result = local_1008536;
    return 0;
    function_error_1008523: return gubid_error;
}

static int64_t gubid_fn_1009877(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1009877;
    (void)p0;
    (void)p1;
    (void)p2;
    gubid_bytes v1376;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\154\151\142\137", 10}), &v1376))) goto function_error_1009877;
    int64_t v1377;
    if ((gubid_error = gubid_fn_1001154(p0, v1376, &v1377))) goto function_error_1009877;
    (void)(v1377);
    gubid_text v1378;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v1378))) goto function_error_1009877;
    gubid_bytes v1379;
    if ((gubid_error = gubid_lib_3_fn_10(v1378, &v1379))) goto function_error_1009877;
    int64_t v1380;
    if ((gubid_error = gubid_fn_1001154(p0, v1379, &v1380))) goto function_error_1009877;
    (void)(v1380);
    gubid_bytes v1381;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\137\146\156\137", 4}), &v1381))) goto function_error_1009877;
    int64_t v1382;
    if ((gubid_error = gubid_fn_1001154(p0, v1381, &v1382))) goto function_error_1009877;
    (void)(v1382);
    gubid_text v1383;
    if ((gubid_error = gubid_lib_84_fn_6(p2, &v1383))) goto function_error_1009877;
    gubid_bytes v1384;
    if ((gubid_error = gubid_lib_3_fn_10(v1383, &v1384))) goto function_error_1009877;
    int64_t v1385;
    if ((gubid_error = gubid_fn_1001154(p0, v1384, &v1385))) goto function_error_1009877;
    (void)(v1385);
    gubid_bytes v1386;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v1386))) goto function_error_1009877;
    int64_t v1387;
    if ((gubid_error = gubid_fn_1001154(p0, v1386, &v1387))) goto function_error_1009877;
    (void)(v1387);
    *result = INT64_C(0);
    return 0;
    function_error_1009877: return gubid_error;
}

static int64_t gubid_fn_1009946(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1009946;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v1359;
    if ((gubid_error = gubid_fn_1010019(p2, &v1359))) goto function_error_1009946;
    int64_t local_1009965 = v1359;
    (void)local_1009965;
    if (local_1009965 != 0) {
    } else {
    int64_t v1360;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\153\156\157\167\156\040\163\164\141\156\144\141\162\144\040\146\165\156\143\164\151\157\156", 25}), &v1360))) goto function_error_1009946;
    (void)(v1360);
    }
    int64_t v1361;
    if ((gubid_error = gubid_subtract(local_1009965, INT64_C(1), &v1361))) goto function_error_1009946;
    int64_t v1362 = (v1361 < p3);
    int64_t v1363 = (v1362 != 0);
    if (v1363) {
    int64_t v1364 = (p3 < INT64_C(8));
    v1363 = (v1364 != 0);
    }
    if (v1363 != 0) {
    } else {
    int64_t v1365;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\154\151\142\162\141\162\171\040\142\165\156\144\154\145\040\166\145\162\163\151\157\156\040\144\157\145\163\040\156\157\164\040\150\141\166\145\040\164\150\151\163\040\146\165\156\143\164\151\157\156", 54}), &v1365))) goto function_error_1009946;
    (void)(v1365);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1009946: return gubid_error;
}

static int64_t gubid_fn_1010019(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1010019;
    (void)p0;
    int64_t local_1010032 = INT64_C(0);
    (void)local_1010032;
    int64_t v1262 = (p0 == INT64_C(1000));
    if (v1262 != 0) {
    local_1010032 = INT64_C(1);
    (void)local_1010032;
    } else {
    }
    int64_t v1263 = (p0 == INT64_C(2000));
    if (v1263 != 0) {
    local_1010032 = INT64_C(2);
    (void)local_1010032;
    } else {
    }
    int64_t v1264 = (p0 == INT64_C(2001));
    if (v1264 != 0) {
    local_1010032 = INT64_C(2);
    (void)local_1010032;
    } else {
    }
    int64_t v1265 = (p0 == INT64_C(2002));
    if (v1265 != 0) {
    local_1010032 = INT64_C(2);
    (void)local_1010032;
    } else {
    }
    int64_t v1266 = (p0 == INT64_C(2003));
    if (v1266 != 0) {
    local_1010032 = INT64_C(2);
    (void)local_1010032;
    } else {
    }
    int64_t v1267 = (p0 == INT64_C(3000));
    if (v1267 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1268 = (p0 == INT64_C(3001));
    if (v1268 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1269 = (p0 == INT64_C(3002));
    if (v1269 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1270 = (p0 == INT64_C(3003));
    if (v1270 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1271 = (p0 == INT64_C(3004));
    if (v1271 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1272 = (p0 == INT64_C(3005));
    if (v1272 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1273 = (p0 == INT64_C(3006));
    if (v1273 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1274 = (p0 == INT64_C(3007));
    if (v1274 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1275 = (p0 == INT64_C(3008));
    if (v1275 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1276 = (p0 == INT64_C(3009));
    if (v1276 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1277 = (p0 == INT64_C(3010));
    if (v1277 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1278 = (p0 == INT64_C(3011));
    if (v1278 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1279 = (p0 == INT64_C(3012));
    if (v1279 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1280 = (p0 == INT64_C(3013));
    if (v1280 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1281 = (p0 == INT64_C(3014));
    if (v1281 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1282 = (p0 == INT64_C(3015));
    if (v1282 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1283 = (p0 == INT64_C(3016));
    if (v1283 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1284 = (p0 == INT64_C(3017));
    if (v1284 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1285 = (p0 == INT64_C(3018));
    if (v1285 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1286 = (p0 == INT64_C(3019));
    if (v1286 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1287 = (p0 == INT64_C(3020));
    if (v1287 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1288 = (p0 == INT64_C(3021));
    if (v1288 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1289 = (p0 == INT64_C(3022));
    if (v1289 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1290 = (p0 == INT64_C(3023));
    if (v1290 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1291 = (p0 == INT64_C(3024));
    if (v1291 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1292 = (p0 == INT64_C(3025));
    if (v1292 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1293 = (p0 == INT64_C(3026));
    if (v1293 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1294 = (p0 == INT64_C(3027));
    if (v1294 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1295 = (p0 == INT64_C(3028));
    if (v1295 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1296 = (p0 == INT64_C(3029));
    if (v1296 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1297 = (p0 == INT64_C(3030));
    if (v1297 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1298 = (p0 == INT64_C(3031));
    if (v1298 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1299 = (p0 == INT64_C(3032));
    if (v1299 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1300 = (p0 == INT64_C(3033));
    if (v1300 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1301 = (p0 == INT64_C(3034));
    if (v1301 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1302 = (p0 == INT64_C(4000));
    if (v1302 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1303 = (p0 == INT64_C(4001));
    if (v1303 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1304 = (p0 == INT64_C(4002));
    if (v1304 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1305 = (p0 == INT64_C(4003));
    if (v1305 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1306 = (p0 == INT64_C(4004));
    if (v1306 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1307 = (p0 == INT64_C(4005));
    if (v1307 != 0) {
    local_1010032 = INT64_C(3);
    (void)local_1010032;
    } else {
    }
    int64_t v1308 = (p0 == INT64_C(5000));
    if (v1308 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1309 = (p0 == INT64_C(5001));
    if (v1309 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1310 = (p0 == INT64_C(5002));
    if (v1310 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1311 = (p0 == INT64_C(5003));
    if (v1311 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1312 = (p0 == INT64_C(5004));
    if (v1312 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1313 = (p0 == INT64_C(5005));
    if (v1313 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1314 = (p0 == INT64_C(5006));
    if (v1314 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1315 = (p0 == INT64_C(5007));
    if (v1315 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1316 = (p0 == INT64_C(5008));
    if (v1316 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1317 = (p0 == INT64_C(6000));
    if (v1317 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1318 = (p0 == INT64_C(6001));
    if (v1318 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1319 = (p0 == INT64_C(6002));
    if (v1319 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1320 = (p0 == INT64_C(6003));
    if (v1320 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1321 = (p0 == INT64_C(6004));
    if (v1321 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1322 = (p0 == INT64_C(6005));
    if (v1322 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1323 = (p0 == INT64_C(6006));
    if (v1323 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1324 = (p0 == INT64_C(6007));
    if (v1324 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1325 = (p0 == INT64_C(6008));
    if (v1325 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1326 = (p0 == INT64_C(6009));
    if (v1326 != 0) {
    local_1010032 = INT64_C(5);
    (void)local_1010032;
    } else {
    }
    int64_t v1327 = (p0 == INT64_C(6010));
    if (v1327 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1328 = (p0 == INT64_C(6011));
    if (v1328 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1329 = (p0 == INT64_C(6012));
    if (v1329 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1330 = (p0 == INT64_C(6013));
    if (v1330 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1331 = (p0 == INT64_C(6014));
    if (v1331 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1332 = (p0 == INT64_C(6015));
    if (v1332 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1333 = (p0 == INT64_C(6016));
    if (v1333 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1334 = (p0 == INT64_C(6017));
    if (v1334 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1335 = (p0 == INT64_C(6018));
    if (v1335 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1336 = (p0 == INT64_C(6019));
    if (v1336 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1337 = (p0 == INT64_C(6020));
    if (v1337 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1338 = (p0 == INT64_C(6021));
    if (v1338 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1339 = (p0 == INT64_C(6022));
    if (v1339 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1340 = (p0 == INT64_C(6023));
    if (v1340 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1341 = (p0 == INT64_C(6024));
    if (v1341 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1342 = (p0 == INT64_C(6025));
    if (v1342 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1343 = (p0 == INT64_C(6026));
    if (v1343 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1344 = (p0 == INT64_C(6027));
    if (v1344 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1345 = (p0 == INT64_C(6028));
    if (v1345 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1346 = (p0 == INT64_C(8000));
    if (v1346 != 0) {
    local_1010032 = INT64_C(6);
    (void)local_1010032;
    } else {
    }
    int64_t v1347 = (p0 == INT64_C(8001));
    if (v1347 != 0) {
    local_1010032 = INT64_C(6);
    (void)local_1010032;
    } else {
    }
    int64_t v1348 = (p0 == INT64_C(8002));
    if (v1348 != 0) {
    local_1010032 = INT64_C(6);
    (void)local_1010032;
    } else {
    }
    int64_t v1349 = (p0 == INT64_C(8003));
    if (v1349 != 0) {
    local_1010032 = INT64_C(6);
    (void)local_1010032;
    } else {
    }
    int64_t v1350 = (p0 == INT64_C(8004));
    if (v1350 != 0) {
    local_1010032 = INT64_C(6);
    (void)local_1010032;
    } else {
    }
    int64_t v1351 = (p0 == INT64_C(84000));
    if (v1351 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1352 = (p0 == INT64_C(84001));
    if (v1352 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1353 = (p0 == INT64_C(84002));
    if (v1353 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1354 = (p0 == INT64_C(84003));
    if (v1354 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1355 = (p0 == INT64_C(84004));
    if (v1355 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1356 = (p0 == INT64_C(84005));
    if (v1356 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1357 = (p0 == INT64_C(84006));
    if (v1357 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    int64_t v1358 = (p0 == INT64_C(84007));
    if (v1358 != 0) {
    local_1010032 = INT64_C(7);
    (void)local_1010032;
    } else {
    }
    *result = local_1010032;
    return 0;
    function_error_1010019: return gubid_error;
}

static int64_t gubid_fn_1011493(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1011493;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    int64_t v2013;
    if ((gubid_error = gubid_fn_1002429(p0, p1, INT64_C(16), &v2013))) goto function_error_1011493;
    (void)(v2013);
    int64_t v2014;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v2014))) goto function_error_1011493;
    int64_t local_1011525 = v2014;
    (void)local_1011525;
    int64_t v2015;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v2015))) goto function_error_1011493;
    int64_t v2016;
    if ((gubid_error = gubid_fn_1000824(v2015, local_1011525, INT64_C(7), p1, &v2016))) goto function_error_1011493;
    int64_t local_1011542 = v2016;
    (void)local_1011542;
    int64_t v2017 = (INT64_C(0) < local_1011542);
    if (v2017 != 0) {
    } else {
    int64_t v2018;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\145\170\164\145\162\156\141\154\040\146\165\156\143\164\151\157\156\040\150\141\163\040\156\157\040\154\151\142\162\141\162\171\040\142\151\156\144\151\156\147", 44}), &v2018))) goto function_error_1011493;
    (void)(v2018);
    }
    int64_t v2019;
    if ((gubid_error = gubid_lib_6_fn_12(local_1011525, INT64_C(8), &v2019))) goto function_error_1011493;
    int64_t v2020 = (v2019 == 0);
    if (v2020 != 0) {
    int64_t v2113;
    if ((gubid_error = gubid_fn_1012191(p0, p1, p2, p3, p4, p5, p6, &v2113))) goto function_error_1011493;
    *result = v2113;
    return 0;
    } else {
    }
    int64_t v2114;
    if ((gubid_error = gubid_lib_6_fn_28(local_1011525, INT64_C(16), &v2114))) goto function_error_1011493;
    int64_t local_1011604 = v2114;
    (void)local_1011604;
    int64_t v2115;
    if ((gubid_error = gubid_lib_6_fn_28(local_1011525, INT64_C(24), &v2115))) goto function_error_1011493;
    int64_t local_1011612 = v2115;
    (void)local_1011612;
    int64_t v2116;
    if ((gubid_error = gubid_multiply(local_1011604, INT64_C(1000), &v2116))) goto function_error_1011493;
    int64_t v2117;
    if ((gubid_error = gubid_add(v2116, local_1011612, &v2117))) goto function_error_1011493;
    int64_t local_1011625 = v2117;
    (void)local_1011625;
    int64_t v2118;
    if ((gubid_error = gubid_lib_6_fn_28(local_1011525, INT64_C(32), &v2118))) goto function_error_1011493;
    int64_t local_1011633 = v2118;
    (void)local_1011633;
    int64_t v2119 = (local_1011604 < INT64_C(1000));
    if (v2119 != 0) {
    } else {
    int64_t v2120;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\153\156\157\167\156\040\163\164\141\156\144\141\162\144\040\146\165\156\143\164\151\157\156", 25}), &v2120))) goto function_error_1011493;
    (void)(v2120);
    }
    int64_t v2121;
    if ((gubid_error = gubid_fn_1001299(&v2121))) goto function_error_1011493;
    int64_t local_1011656 = v2121;
    (void)local_1011656;
    int64_t v2122;
    if ((gubid_error = gubid_fn_1009877(local_1011656, local_1011604, local_1011612, &v2122))) goto function_error_1011493;
    (void)(v2122);
    int64_t v2123;
    if ((gubid_error = gubid_fn_1001299(&v2123))) goto function_error_1011493;
    int64_t local_1011668 = v2123;
    (void)local_1011668;
    gubid_bytes v2124;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\151\156\164\066\064\137\164\040", 15}), &v2124))) goto function_error_1011493;
    int64_t v2125;
    if ((gubid_error = gubid_fn_1001154(local_1011668, v2124, &v2125))) goto function_error_1011493;
    (void)(v2125);
    int64_t v2126;
    if ((gubid_error = gubid_fn_1009877(local_1011668, local_1011604, local_1011612, &v2126))) goto function_error_1011493;
    (void)(v2126);
    int64_t local_1011688 = INT64_C(0);
    (void)local_1011688;
    int64_t local_1011691 = INT64_C(1);
    (void)local_1011691;
    int64_t local_1011694 = INT64_C(0);
    (void)local_1011694;
    int64_t v2127 = (local_1011604 == INT64_C(1));
    if (v2127 != 0) {
    int64_t v2128;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v2128))) goto function_error_1011493;
    int64_t v2129 = (v2128 == INT64_C(0));
    if (v2129 != 0) {
    } else {
    int64_t v2130;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\163\164\141\156\144\141\162\144\040\146\165\156\143\164\151\157\156\040\144\157\145\163\040\156\157\164\040\163\165\160\160\157\162\164\040\141\040\164\171\160\145\144\040\160\162\157\164\157\164\171\160\145", 57}), &v2130))) goto function_error_1011493;
    (void)(v2130);
    }
    int64_t v2131;
    if ((gubid_error = gubid_multiply(local_1011604, INT64_C(1000), &v2131))) goto function_error_1011493;
    int64_t v2132;
    if ((gubid_error = gubid_fn_1009946(p0, p1, v2131, local_1011633, &v2132))) goto function_error_1011493;
    (void)(v2132);
    } else {
    int64_t v2133 = (local_1011612 < INT64_C(1000));
    if (v2133 != 0) {
    } else {
    int64_t v2134;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\153\156\157\167\156\040\163\164\141\156\144\141\162\144\040\146\165\156\143\164\151\157\156", 25}), &v2134))) goto function_error_1011493;
    (void)(v2134);
    }
    int64_t v2135;
    if ((gubid_error = gubid_fn_1009946(p0, p1, local_1011625, local_1011633, &v2135))) goto function_error_1011493;
    (void)(v2135);
    int64_t v2225;
    if ((gubid_error = gubid_fn_1008523(local_1011625, &v2225))) goto function_error_1011493;
    int64_t local_1011781 = v2225;
    (void)local_1011781;
    if (local_1011781 != 0) {
    } else {
    int64_t v2226;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\153\156\157\167\156\040\163\164\141\156\144\141\162\144\040\146\165\156\143\164\151\157\156", 25}), &v2226))) goto function_error_1011493;
    (void)(v2226);
    }
    int64_t v2227;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v2227))) goto function_error_1011493;
    int64_t v2228 = (v2227 == INT64_C(1));
    if (v2228 != 0) {
    } else {
    int64_t v2229;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\145\144\147\145\040\163\150\141\160\145", 22}), &v2229))) goto function_error_1011493;
    (void)(v2229);
    }
    int64_t v2230;
    if ((gubid_error = gubid_fn_1002503(p0, p1, INT64_C(0), INT64_C(1), &v2230))) goto function_error_1011493;
    (void)(v2230);
    int64_t v2231;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v2231))) goto function_error_1011493;
    int64_t local_1011839 = v2231;
    (void)local_1011839;
    int64_t v2232;
    if ((gubid_error = gubid_fn_1004734(p0, local_1011839, INT64_C(1), &v2232))) goto function_error_1011493;
    local_1011688 = v2232;
    (void)local_1011688;
    int64_t v2233;
    if ((gubid_error = gubid_fn_1004557(p0, local_1011839, &v2233))) goto function_error_1011493;
    local_1011691 = v2233;
    (void)local_1011691;
    int64_t v2234;
    if ((gubid_error = gubid_fn_1001623(p0, local_1011688, &v2234))) goto function_error_1011493;
    local_1011694 = v2234;
    (void)local_1011694;
    int64_t v2235;
    if ((gubid_error = gubid_fn_1003551(local_1011691, &v2235))) goto function_error_1011493;
    int64_t local_1011868 = v2235;
    (void)local_1011868;
    int64_t local_1011871 = INT64_C(4);
    (void)local_1011871;
    int64_t local_1011874 = INT64_C(0);
    (void)local_1011874;
    if (0) goto loop_continue_2236;
    if (0) goto loop_break_2236;
    for (;;) {
    loop_continue_2236: ;
    int64_t v2237 = (local_1011874 < local_1011694);
    if (v2237 == 0) break;
    int64_t v2238;
    if ((gubid_error = gubid_fn_1001665(p0, local_1011688, local_1011874, &v2238))) goto function_error_1011493;
    int64_t v2239;
    if ((gubid_error = gubid_fn_1003527(p0, v2238, &v2239))) goto function_error_1011493;
    int64_t local_1011910 = v2239;
    (void)local_1011910;
    int64_t v2240;
    if ((gubid_error = gubid_fn_1003551(local_1011910, &v2240))) goto function_error_1011493;
    int64_t v2241;
    if ((gubid_error = gubid_multiply(v2240, local_1011871, &v2241))) goto function_error_1011493;
    int64_t v2242;
    if ((gubid_error = gubid_add(local_1011868, v2241, &v2242))) goto function_error_1011493;
    local_1011868 = v2242;
    (void)local_1011868;
    int64_t v2243;
    if ((gubid_error = gubid_multiply(local_1011871, INT64_C(4), &v2243))) goto function_error_1011493;
    local_1011871 = v2243;
    (void)local_1011871;
    int64_t v2244;
    if ((gubid_error = gubid_fn_1003715(local_1011668, local_1011910, &v2244))) goto function_error_1011493;
    (void)(v2244);
    gubid_bytes v2245;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v2245))) goto function_error_1011493;
    int64_t v2246;
    if ((gubid_error = gubid_fn_1001154(local_1011668, v2245, &v2246))) goto function_error_1011493;
    (void)(v2246);
    int64_t v2247;
    if ((gubid_error = gubid_add(local_1011874, INT64_C(1), &v2247))) goto function_error_1011493;
    local_1011874 = v2247;
    (void)local_1011874;
    }
    loop_break_2236: ;
    int64_t v2248 = (local_1011868 == local_1011781);
    if (v2248 != 0) {
    } else {
    int64_t v2249;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\145\170\164\145\162\156\141\154\040\146\165\156\143\164\151\157\156\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\163\151\147\156\141\164\165\162\145", 51}), &v2249))) goto function_error_1011493;
    (void)(v2249);
    }
    }
    int64_t v2250;
    if ((gubid_error = gubid_fn_1003715(local_1011668, local_1011691, &v2250))) goto function_error_1011493;
    (void)(v2250);
    gubid_bytes v2251;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\052\162\145\163\165\154\164\051\073\012", 11}), &v2251))) goto function_error_1011493;
    int64_t v2252;
    if ((gubid_error = gubid_fn_1001154(local_1011668, v2251, &v2252))) goto function_error_1011493;
    (void)(v2252);
    int64_t v2253;
    if ((gubid_error = gubid_fn_1015972(p0, local_1011604, local_1011612, INT64_C(1), local_1011668, &v2253))) goto function_error_1011493;
    (void)(v2253);
    int64_t v2254;
    if ((gubid_error = gubid_fn_1012025(p0, local_1011656, p2, local_1011688, local_1011691, p3, p4, p5, p6, &v2254))) goto function_error_1011493;
    *result = v2254;
    return 0;
    function_error_1011493: return gubid_error;
}

static int64_t gubid_fn_1012025(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1012025;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    int64_t local_1012046 = INT64_C(0);
    (void)local_1012046;
    if (p3 != 0) {
    int64_t v2097;
    if ((gubid_error = gubid_fn_1001623(p0, p3, &v2097))) goto function_error_1012025;
    local_1012046 = v2097;
    (void)local_1012046;
    } else {
    }
    int64_t v2098;
    if ((gubid_error = gubid_fn_1002764(p0, p2, INT64_C(8), &v2098))) goto function_error_1012025;
    int64_t local_1012071 = v2098;
    (void)local_1012071;
    int64_t v2099 = (local_1012071 == local_1012046);
    if (v2099 != 0) {
    } else {
    int64_t v2100;
    if ((gubid_error = gubid_fn_1001036(p2, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\141\162\147\165\155\145\156\164\040\143\157\165\156\164", 24}), &v2100))) goto function_error_1012025;
    (void)(v2100);
    }
    int64_t local_1012093 = INT64_C(0);
    (void)local_1012093;
    if (0) goto loop_continue_2101;
    if (0) goto loop_break_2101;
    for (;;) {
    loop_continue_2101: ;
    int64_t v2102 = (local_1012093 < local_1012046);
    if (v2102 == 0) break;
    int64_t v2103;
    if ((gubid_error = gubid_fn_1001665(p0, p2, local_1012093, &v2103))) goto function_error_1012025;
    int64_t v2104;
    if ((gubid_error = gubid_fn_1001665(p0, p3, local_1012093, &v2104))) goto function_error_1012025;
    int64_t v2105;
    if ((gubid_error = gubid_fn_1012942(p0, v2103, v2104, p5, p6, p7, p8, &v2105))) goto function_error_1012025;
    int64_t v2106;
    if ((gubid_error = gubid_fn_1001245(p1, v2105, &v2106))) goto function_error_1012025;
    (void)(v2106);
    gubid_bytes v2107;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v2107))) goto function_error_1012025;
    int64_t v2108;
    if ((gubid_error = gubid_fn_1001154(p1, v2107, &v2108))) goto function_error_1012025;
    (void)(v2108);
    int64_t v2109;
    if ((gubid_error = gubid_add(local_1012093, INT64_C(1), &v2109))) goto function_error_1012025;
    local_1012093 = v2109;
    (void)local_1012093;
    }
    loop_break_2101: ;
    int64_t v2110;
    if ((gubid_error = gubid_fn_1005238(p0, p1, p6, p4, &v2110))) goto function_error_1012025;
    int64_t local_1012177 = v2110;
    (void)local_1012177;
    int64_t v2111;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), p4, &v2111))) goto function_error_1012025;
    (void)(v2111);
    *result = local_1012177;
    return 0;
    function_error_1012025: return gubid_error;
}

static int64_t gubid_fn_1012191(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1012191;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    int64_t v2021;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v2021))) goto function_error_1012191;
    int64_t local_1012215 = v2021;
    (void)local_1012215;
    int64_t v2022;
    if ((gubid_error = gubid_lib_6_fn_28(local_1012215, INT64_C(16), &v2022))) goto function_error_1012191;
    int64_t local_1012223 = v2022;
    (void)local_1012223;
    int64_t v2023;
    if ((gubid_error = gubid_lib_6_fn_28(local_1012215, INT64_C(24), &v2023))) goto function_error_1012191;
    int64_t local_1012231 = v2023;
    (void)local_1012231;
    int64_t v2024;
    if ((gubid_error = gubid_fn_1001299(&v2024))) goto function_error_1012191;
    int64_t local_1012235 = v2024;
    (void)local_1012235;
    int64_t v2025;
    if ((gubid_error = gubid_fn_1009877(local_1012235, local_1012223, local_1012231, &v2025))) goto function_error_1012191;
    (void)(v2025);
    int64_t v2026;
    if ((gubid_error = gubid_fn_1001299(&v2026))) goto function_error_1012191;
    int64_t local_1012247 = v2026;
    (void)local_1012247;
    gubid_bytes v2027;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\151\156\164\066\064\137\164\040", 15}), &v2027))) goto function_error_1012191;
    int64_t v2028;
    if ((gubid_error = gubid_fn_1001154(local_1012247, v2027, &v2028))) goto function_error_1012191;
    (void)(v2028);
    int64_t v2029;
    if ((gubid_error = gubid_fn_1009877(local_1012247, local_1012223, local_1012231, &v2029))) goto function_error_1012191;
    (void)(v2029);
    int64_t local_1012267 = INT64_C(0);
    (void)local_1012267;
    int64_t local_1012270 = INT64_C(1);
    (void)local_1012270;
    int64_t v2030;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v2030))) goto function_error_1012191;
    int64_t local_1012276 = v2030;
    (void)local_1012276;
    int64_t v2031;
    if ((gubid_error = gubid_lib_7_fn_5(local_1012276, local_1012223, &v2031))) goto function_error_1012191;
    (void)(v2031);
    int64_t v2032;
    if ((gubid_error = gubid_lib_7_fn_5(local_1012276, local_1012231, &v2032))) goto function_error_1012191;
    (void)(v2032);
    int64_t v2033;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v2033))) goto function_error_1012191;
    if (v2033 != 0) {
    int64_t v2034;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v2034))) goto function_error_1012191;
    int64_t v2035 = (v2034 == INT64_C(1));
    if (v2035 != 0) {
    } else {
    int64_t v2036;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\145\144\147\145\040\163\150\141\160\145", 22}), &v2036))) goto function_error_1012191;
    (void)(v2036);
    }
    int64_t v2037;
    if ((gubid_error = gubid_fn_1002503(p0, p1, INT64_C(0), INT64_C(1), &v2037))) goto function_error_1012191;
    (void)(v2037);
    int64_t v2038;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v2038))) goto function_error_1012191;
    int64_t local_1012345 = v2038;
    (void)local_1012345;
    int64_t v2039;
    if ((gubid_error = gubid_fn_1004734(p0, local_1012345, INT64_C(1), &v2039))) goto function_error_1012191;
    local_1012267 = v2039;
    (void)local_1012267;
    int64_t v2040;
    if ((gubid_error = gubid_fn_1004557(p0, local_1012345, &v2040))) goto function_error_1012191;
    local_1012270 = v2040;
    (void)local_1012270;
    int64_t local_1012364 = INT64_C(0);
    (void)local_1012364;
    if (0) goto loop_continue_2041;
    if (0) goto loop_break_2041;
    for (;;) {
    loop_continue_2041: ;
    int64_t v2042;
    if ((gubid_error = gubid_fn_1001623(p0, local_1012267, &v2042))) goto function_error_1012191;
    int64_t v2043 = (local_1012364 < v2042);
    if (v2043 == 0) break;
    int64_t v2044;
    if ((gubid_error = gubid_fn_1001665(p0, local_1012267, local_1012364, &v2044))) goto function_error_1012191;
    int64_t v2045;
    if ((gubid_error = gubid_fn_1003527(p0, v2044, &v2045))) goto function_error_1012191;
    int64_t local_1012405 = v2045;
    (void)local_1012405;
    int64_t v2046;
    if ((gubid_error = gubid_fn_1003850(p0, local_1012405, INT64_C(0), &v2046))) goto function_error_1012191;
    (void)(v2046);
    int64_t v2055;
    if ((gubid_error = gubid_fn_1004317(p0, local_1012405, &v2055))) goto function_error_1012191;
    if (v2055 != 0) {
    int64_t v2056;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(22), &v2056))) goto function_error_1012191;
    (void)(v2056);
    } else {
    }
    int64_t v2057;
    if ((gubid_error = gubid_fn_1003715(local_1012247, local_1012405, &v2057))) goto function_error_1012191;
    (void)(v2057);
    gubid_bytes v2058;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v2058))) goto function_error_1012191;
    int64_t v2059;
    if ((gubid_error = gubid_fn_1001154(local_1012247, v2058, &v2059))) goto function_error_1012191;
    (void)(v2059);
    int64_t v2060;
    if ((gubid_error = gubid_lib_7_fn_5(local_1012276, local_1012405, &v2060))) goto function_error_1012191;
    (void)(v2060);
    int64_t v2061;
    if ((gubid_error = gubid_add(local_1012364, INT64_C(1), &v2061))) goto function_error_1012191;
    local_1012364 = v2061;
    (void)local_1012364;
    }
    loop_break_2041: ;
    int64_t v2062;
    if ((gubid_error = gubid_fn_1003850(p0, local_1012270, INT64_C(0), &v2062))) goto function_error_1012191;
    (void)(v2062);
    int64_t v2063;
    if ((gubid_error = gubid_fn_1004317(p0, local_1012270, &v2063))) goto function_error_1012191;
    if (v2063 != 0) {
    int64_t v2064;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(22), &v2064))) goto function_error_1012191;
    (void)(v2064);
    } else {
    }
    } else {
    }
    int64_t v2065;
    if ((gubid_error = gubid_fn_1003715(local_1012247, local_1012270, &v2065))) goto function_error_1012191;
    (void)(v2065);
    gubid_bytes v2066;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\052\162\145\163\165\154\164\051\073\012", 11}), &v2066))) goto function_error_1012191;
    int64_t v2067;
    if ((gubid_error = gubid_fn_1001154(local_1012247, v2066, &v2067))) goto function_error_1012191;
    (void)(v2067);
    int64_t v2068;
    if ((gubid_error = gubid_lib_7_fn_5(local_1012276, local_1012270, &v2068))) goto function_error_1012191;
    (void)(v2068);
    int64_t v2095;
    if ((gubid_error = gubid_fn_1012557(p0, p1, local_1012276, &v2095))) goto function_error_1012191;
    (void)(v2095);
    int64_t v2096;
    if ((gubid_error = gubid_fn_1015972(p0, local_1012223, local_1012231, INT64_C(0), local_1012247, &v2096))) goto function_error_1012191;
    (void)(v2096);
    int64_t v2112;
    if ((gubid_error = gubid_fn_1012025(p0, local_1012235, p2, local_1012267, local_1012270, p3, p4, p5, p6, &v2112))) goto function_error_1012191;
    *result = v2112;
    return 0;
    function_error_1012191: return gubid_error;
}

static int64_t gubid_fn_1012557(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1012557;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v2069;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(320), &v2069))) goto function_error_1012557;
    int64_t local_1012577 = v2069;
    (void)local_1012577;
    int64_t local_1012580 = INT64_C(1);
    (void)local_1012580;
    int64_t local_1012583 = INT64_C(0);
    (void)local_1012583;
    if (0) goto loop_continue_2070;
    if (0) goto loop_break_2070;
    for (;;) {
    loop_continue_2070: ;
    int64_t v2071;
    if ((gubid_error = gubid_lib_7_fn_2(local_1012577, &v2071))) goto function_error_1012557;
    int64_t v2072 = (local_1012583 < v2071);
    if (v2072 == 0) break;
    int64_t v2073;
    if ((gubid_error = gubid_lib_7_fn_3(local_1012577, local_1012583, &v2073))) goto function_error_1012557;
    int64_t local_1012615 = v2073;
    (void)local_1012615;
    int64_t v2074;
    if ((gubid_error = gubid_lib_7_fn_3(local_1012615, INT64_C(0), &v2074))) goto function_error_1012557;
    int64_t v2075;
    if ((gubid_error = gubid_lib_7_fn_3(p2, INT64_C(0), &v2075))) goto function_error_1012557;
    int64_t v2076 = (v2074 == v2075);
    int64_t v2077 = (v2076 != 0);
    if (v2077) {
    int64_t v2078;
    if ((gubid_error = gubid_lib_7_fn_3(local_1012615, INT64_C(1), &v2078))) goto function_error_1012557;
    int64_t v2079;
    if ((gubid_error = gubid_lib_7_fn_3(p2, INT64_C(1), &v2079))) goto function_error_1012557;
    int64_t v2080 = (v2078 == v2079);
    v2077 = (v2080 != 0);
    }
    if (v2077 != 0) {
    local_1012580 = INT64_C(0);
    (void)local_1012580;
    int64_t v2081;
    if ((gubid_error = gubid_lib_7_fn_2(local_1012615, &v2081))) goto function_error_1012557;
    int64_t local_1012666 = v2081;
    (void)local_1012666;
    int64_t v2082;
    if ((gubid_error = gubid_lib_7_fn_2(p2, &v2082))) goto function_error_1012557;
    int64_t v2083 = (v2082 == local_1012666);
    if (v2083 != 0) {
    } else {
    int64_t v2084;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\143\157\156\146\154\151\143\164\151\156\147\040\163\151\147\156\141\164\165\162\145\163\040\146\157\162\040\141\156\040\145\170\164\145\162\156\141\154\040\146\165\156\143\164\151\157\156", 47}), &v2084))) goto function_error_1012557;
    (void)(v2084);
    }
    int64_t local_1012691 = INT64_C(2);
    (void)local_1012691;
    if (0) goto loop_continue_2085;
    if (0) goto loop_break_2085;
    for (;;) {
    loop_continue_2085: ;
    int64_t v2086 = (local_1012691 < local_1012666);
    if (v2086 == 0) break;
    int64_t v2087;
    if ((gubid_error = gubid_lib_7_fn_3(local_1012615, local_1012691, &v2087))) goto function_error_1012557;
    int64_t v2088;
    if ((gubid_error = gubid_lib_7_fn_3(p2, local_1012691, &v2088))) goto function_error_1012557;
    int64_t v2089 = (v2087 == v2088);
    if (v2089 != 0) {
    } else {
    int64_t v2090;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\143\157\156\146\154\151\143\164\151\156\147\040\163\151\147\156\141\164\165\162\145\163\040\146\157\162\040\141\156\040\145\170\164\145\162\156\141\154\040\146\165\156\143\164\151\157\156", 47}), &v2090))) goto function_error_1012557;
    (void)(v2090);
    }
    int64_t v2091;
    if ((gubid_error = gubid_add(local_1012691, INT64_C(1), &v2091))) goto function_error_1012557;
    local_1012691 = v2091;
    (void)local_1012691;
    }
    loop_break_2085: ;
    } else {
    }
    int64_t v2092;
    if ((gubid_error = gubid_add(local_1012583, INT64_C(1), &v2092))) goto function_error_1012557;
    local_1012583 = v2092;
    (void)local_1012583;
    }
    loop_break_2070: ;
    if (local_1012580 != 0) {
    int64_t v2093;
    if ((gubid_error = gubid_lib_7_fn_5(local_1012577, p2, &v2093))) goto function_error_1012557;
    (void)(v2093);
    } else {
    int64_t v2094;
    if ((gubid_error = gubid_lib_7_fn_10(p2, &v2094))) goto function_error_1012557;
    (void)(v2094);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1012557: return gubid_error;
}

static int64_t gubid_fn_1012779(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1012779;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v857;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(17), INT64_C(2), INT64_C(0), INT64_C(0), &v857))) goto function_error_1012779;
    (void)(v857);
    int64_t v858;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v858))) goto function_error_1012779;
    int64_t local_1012815 = v858;
    (void)local_1012815;
    int64_t v859;
    if ((gubid_error = gubid_fn_1001623(p0, p2, &v859))) goto function_error_1012779;
    int64_t local_1012823 = v859;
    (void)local_1012823;
    int64_t local_1012826 = (-INT64_C(1));
    (void)local_1012826;
    int64_t local_1012829 = INT64_C(0);
    (void)local_1012829;
    if (0) goto loop_continue_860;
    if (0) goto loop_break_860;
    for (;;) {
    loop_continue_860: ;
    int64_t v861 = (local_1012829 < local_1012823);
    if (v861 == 0) break;
    int64_t v862;
    if ((gubid_error = gubid_fn_1001665(p0, p2, local_1012829, &v862))) goto function_error_1012779;
    int64_t v863 = (v862 == local_1012815);
    if (v863 != 0) {
    local_1012826 = local_1012829;
    (void)local_1012826;
    } else {
    }
    int64_t v864;
    if ((gubid_error = gubid_add(local_1012829, INT64_C(1), &v864))) goto function_error_1012779;
    local_1012829 = v864;
    (void)local_1012829;
    }
    loop_break_860: ;
    int64_t v865 = ((-INT64_C(1)) < local_1012826);
    if (v865 != 0) {
    } else {
    int64_t v866;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\162\147\165\155\145\156\164\040\166\141\154\165\145\040\157\165\164\040\157\146\040\163\143\157\160\145", 27}), &v866))) goto function_error_1012779;
    (void)(v866);
    }
    int64_t v867;
    if ((gubid_error = gubid_fn_1001299(&v867))) goto function_error_1012779;
    int64_t local_1012902 = v867;
    (void)local_1012902;
    gubid_bytes v868;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\160", 1}), &v868))) goto function_error_1012779;
    int64_t v869;
    if ((gubid_error = gubid_fn_1001154(local_1012902, v868, &v869))) goto function_error_1012779;
    (void)(v869);
    gubid_text v870;
    if ((gubid_error = gubid_lib_84_fn_6(local_1012826, &v870))) goto function_error_1012779;
    gubid_bytes v871;
    if ((gubid_error = gubid_lib_3_fn_10(v870, &v871))) goto function_error_1012779;
    int64_t v872;
    if ((gubid_error = gubid_fn_1001154(local_1012902, v871, &v872))) goto function_error_1012779;
    (void)(v872);
    int64_t v873;
    if ((gubid_error = gubid_fn_1003527(p0, local_1012815, &v873))) goto function_error_1012779;
    int64_t v874;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), v873, &v874))) goto function_error_1012779;
    (void)(v874);
    *result = local_1012902;
    return 0;
    function_error_1012779: return gubid_error;
}

static int64_t gubid_fn_1012942(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1012942;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    int64_t v1735;
    if ((gubid_error = gubid_fn_1003527(p0, p2, &v1735))) goto function_error_1012942;
    int64_t v1736;
    if ((gubid_error = gubid_fn_1012986(p0, p1, p2, v1735, p3, p4, p5, p6, &v1736))) goto function_error_1012942;
    *result = v1736;
    return 0;
    function_error_1012942: return gubid_error;
}

static int64_t gubid_fn_1012986(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1012986;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    int64_t v1445;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(6), INT64_C(2), INT64_C(1), INT64_C(0), &v1445))) goto function_error_1012986;
    (void)(v1445);
    int64_t v1446;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v1446))) goto function_error_1012986;
    int64_t v1447 = (v1446 == p2);
    if (v1447 != 0) {
    } else {
    int64_t v1448;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\141\162\147\165\155\145\156\164\040\162\145\146\145\162\163\040\164\157\040\164\150\145\040\167\162\157\156\147\040\144\145\146\151\156\151\164\151\157\156", 43}), &v1448))) goto function_error_1012986;
    (void)(v1448);
    }
    int64_t v1449;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v1449))) goto function_error_1012986;
    int64_t v1450;
    if ((gubid_error = gubid_fn_1013585(p0, v1449, p4, p5, p6, p7, &v1450))) goto function_error_1012986;
    int64_t local_1013066 = v1450;
    (void)local_1013066;
    int64_t v1451;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v1451))) goto function_error_1012986;
    int64_t v1452 = (v1451 == p3);
    if (v1452 != 0) {
    } else {
    int64_t v1453;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\141\162\147\165\155\145\156\164\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\164\171\160\145", 37}), &v1453))) goto function_error_1012986;
    (void)(v1453);
    }
    *result = local_1013066;
    return 0;
    function_error_1012986: return gubid_error;
}

static int64_t gubid_fn_1013096(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1013096;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    int64_t v1585;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(14), INT64_C(2), INT64_C(1), INT64_C(0), &v1585))) goto function_error_1013096;
    (void)(v1585);
    int64_t v1586;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v1586))) goto function_error_1013096;
    int64_t local_1013135 = v1586;
    (void)local_1013135;
    int64_t v1587;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v1587))) goto function_error_1013096;
    int64_t local_1013145 = v1587;
    (void)local_1013145;
    int64_t v1588 = (local_1013135 == INT64_C(113));
    if (v1588 != 0) {
    int64_t v1676;
    if ((gubid_error = gubid_fn_1014409(p0, local_1013135, local_1013145, INT64_C(0), p2, p3, p4, p5, &v1676))) goto function_error_1013096;
    *result = v1676;
    return 0;
    } else {
    }
    int64_t v1677 = (local_1013135 == INT64_C(116));
    if (v1677 != 0) {
    int64_t v1678;
    if ((gubid_error = gubid_fn_1014409(p0, local_1013135, local_1013145, INT64_C(1), p2, p3, p4, p5, &v1678))) goto function_error_1013096;
    *result = v1678;
    return 0;
    } else {
    }
    int64_t v1679 = (local_1013135 == INT64_C(124));
    if (v1679 != 0) {
    int64_t v1721;
    if ((gubid_error = gubid_fn_1014949(p0, local_1013135, local_1013145, INT64_C(0), p2, p3, p4, p5, &v1721))) goto function_error_1013096;
    *result = v1721;
    return 0;
    } else {
    }
    int64_t v1722 = (local_1013135 == INT64_C(126));
    if (v1722 != 0) {
    int64_t v1723;
    if ((gubid_error = gubid_fn_1014949(p0, local_1013135, local_1013145, INT64_C(1), p2, p3, p4, p5, &v1723))) goto function_error_1013096;
    *result = v1723;
    return 0;
    } else {
    }
    int64_t v2009;
    if ((gubid_error = gubid_fn_1007016(p0, local_1013135, local_1013145, p2, p3, p4, p5, &v2009))) goto function_error_1013096;
    int64_t local_1013299 = v2009;
    (void)local_1013299;
    if (local_1013299 != 0) {
    int64_t v2010;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), INT64_C(1), &v2010))) goto function_error_1013096;
    (void)(v2010);
    *result = local_1013299;
    return 0;
    } else {
    }
    int64_t v2011;
    if ((gubid_error = gubid_fn_1001703(p0, local_1013135, &v2011))) goto function_error_1013096;
    int64_t local_1013327 = v2011;
    (void)local_1013327;
    int64_t v2012 = (local_1013327 == INT64_C(16));
    if (v2012 != 0) {
    int64_t v2255;
    if ((gubid_error = gubid_fn_1011493(p0, local_1013135, local_1013145, p2, p3, p4, p5, &v2255))) goto function_error_1013096;
    *result = v2255;
    return 0;
    } else {
    }
    int64_t v2256 = (local_1013327 == INT64_C(13));
    if (v2256 != 0) {
    } else {
    int64_t v2257;
    if ((gubid_error = gubid_fn_1001036(local_1013135, ((gubid_text){(const unsigned char *)"\143\141\154\154\163\040\157\146\040\164\150\151\163\040\146\165\156\143\164\151\157\156\040\141\162\145\040\156\157\164\040\163\165\160\160\157\162\164\145\144\040\171\145\164", 44}), &v2257))) goto function_error_1013096;
    (void)(v2257);
    }
    int64_t v2258;
    if ((gubid_error = gubid_fn_1024049(p0, local_1013135, &v2258))) goto function_error_1013096;
    (void)(v2258);
    int64_t v2259;
    if ((gubid_error = gubid_fn_1001665(p0, local_1013135, INT64_C(0), &v2259))) goto function_error_1013096;
    int64_t v2260;
    if ((gubid_error = gubid_fn_1004734(p0, v2259, INT64_C(1), &v2260))) goto function_error_1013096;
    int64_t local_1013401 = v2260;
    (void)local_1013401;
    int64_t v2261;
    if ((gubid_error = gubid_fn_1002764(p0, local_1013145, INT64_C(8), &v2261))) goto function_error_1013096;
    int64_t local_1013411 = v2261;
    (void)local_1013411;
    int64_t v2262;
    if ((gubid_error = gubid_fn_1001623(p0, local_1013401, &v2262))) goto function_error_1013096;
    int64_t v2263 = (local_1013411 == v2262);
    if (v2263 != 0) {
    } else {
    int64_t v2264;
    if ((gubid_error = gubid_fn_1001036(local_1013145, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\141\162\147\165\155\145\156\164\040\143\157\165\156\164", 24}), &v2264))) goto function_error_1013096;
    (void)(v2264);
    }
    int64_t v2265;
    if ((gubid_error = gubid_fn_1001299(&v2265))) goto function_error_1013096;
    int64_t local_1013439 = v2265;
    (void)local_1013439;
    gubid_bytes v2266;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\146\156\137", 9}), &v2266))) goto function_error_1013096;
    int64_t v2267;
    if ((gubid_error = gubid_fn_1001154(local_1013439, v2266, &v2267))) goto function_error_1013096;
    (void)(v2267);
    gubid_text v2268;
    if ((gubid_error = gubid_lib_84_fn_6(local_1013135, &v2268))) goto function_error_1013096;
    gubid_bytes v2269;
    if ((gubid_error = gubid_lib_3_fn_10(v2268, &v2269))) goto function_error_1013096;
    int64_t v2270;
    if ((gubid_error = gubid_fn_1001154(local_1013439, v2269, &v2270))) goto function_error_1013096;
    (void)(v2270);
    gubid_bytes v2271;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v2271))) goto function_error_1013096;
    int64_t v2272;
    if ((gubid_error = gubid_fn_1001154(local_1013439, v2271, &v2272))) goto function_error_1013096;
    (void)(v2272);
    int64_t local_1013472 = INT64_C(0);
    (void)local_1013472;
    if (0) goto loop_continue_2273;
    if (0) goto loop_break_2273;
    for (;;) {
    loop_continue_2273: ;
    int64_t v2274 = (local_1013472 < local_1013411);
    if (v2274 == 0) break;
    int64_t v2275;
    if ((gubid_error = gubid_fn_1001665(p0, local_1013145, local_1013472, &v2275))) goto function_error_1013096;
    int64_t v2276;
    if ((gubid_error = gubid_fn_1001665(p0, local_1013401, local_1013472, &v2276))) goto function_error_1013096;
    int64_t v2277;
    if ((gubid_error = gubid_fn_1012942(p0, v2275, v2276, p2, p3, p4, p5, &v2277))) goto function_error_1013096;
    int64_t v2278;
    if ((gubid_error = gubid_fn_1001245(local_1013439, v2277, &v2278))) goto function_error_1013096;
    (void)(v2278);
    gubid_bytes v2279;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v2279))) goto function_error_1013096;
    int64_t v2280;
    if ((gubid_error = gubid_fn_1001154(local_1013439, v2279, &v2280))) goto function_error_1013096;
    (void)(v2280);
    int64_t v2281;
    if ((gubid_error = gubid_add(local_1013472, INT64_C(1), &v2281))) goto function_error_1013096;
    local_1013472 = v2281;
    (void)local_1013472;
    }
    loop_break_2273: ;
    int64_t v2282;
    if ((gubid_error = gubid_fn_1001665(p0, local_1013135, INT64_C(0), &v2282))) goto function_error_1013096;
    int64_t v2283;
    if ((gubid_error = gubid_fn_1004557(p0, v2282, &v2283))) goto function_error_1013096;
    int64_t local_1013559 = v2283;
    (void)local_1013559;
    int64_t v2284;
    if ((gubid_error = gubid_fn_1005238(p0, local_1013439, p3, local_1013559, &v2284))) goto function_error_1013096;
    int64_t local_1013571 = v2284;
    (void)local_1013571;
    int64_t v2285;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), local_1013559, &v2285))) goto function_error_1013096;
    (void)(v2285);
    *result = local_1013571;
    return 0;
    function_error_1013096: return gubid_error;
}

static int64_t gubid_fn_1013585(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1013585;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    int64_t v776 = (p5 < INT64_C(101));
    if (v776 != 0) {
    } else {
    int64_t v777;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\145\170\160\162\145\163\163\151\157\156\040\156\145\163\164\151\156\147\040\145\170\143\145\145\144\163\040\164\150\145\040\154\151\155\151\164\040\157\146\040\061\060\060", 43}), &v777))) goto function_error_1013585;
    (void)(v777);
    }
    int64_t v778;
    if ((gubid_error = gubid_fn_1001703(p0, p1, &v778))) goto function_error_1013585;
    int64_t local_1013627 = v778;
    (void)local_1013627;
    int64_t v779 = (local_1013627 == INT64_C(15));
    if (v779 != 0) {
    int64_t v780;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), INT64_C(1), &v780))) goto function_error_1013585;
    (void)(v780);
    int64_t v809;
    if ((gubid_error = gubid_fn_1008048(p0, p1, &v809))) goto function_error_1013585;
    *result = v809;
    return 0;
    } else {
    }
    int64_t v810 = (local_1013627 == INT64_C(18));
    if (v810 != 0) {
    int64_t v853;
    if ((gubid_error = gubid_fn_1008324(p0, p1, INT64_C(18), INT64_C(5), INT64_C(5), &v853))) goto function_error_1013585;
    *result = v853;
    return 0;
    } else {
    }
    int64_t v854 = (local_1013627 == INT64_C(28));
    if (v854 != 0) {
    int64_t v855;
    if ((gubid_error = gubid_fn_1008324(p0, p1, INT64_C(28), INT64_C(10), INT64_C(15), &v855))) goto function_error_1013585;
    *result = v855;
    return 0;
    } else {
    }
    int64_t v856 = (local_1013627 == INT64_C(17));
    if (v856 != 0) {
    int64_t v875;
    if ((gubid_error = gubid_fn_1012779(p0, p1, p2, &v875))) goto function_error_1013585;
    *result = v875;
    return 0;
    } else {
    }
    int64_t v876 = (local_1013627 == INT64_C(27));
    if (v876 != 0) {
    int64_t v893;
    if ((gubid_error = gubid_fn_1019688(p0, p1, &v893))) goto function_error_1013585;
    *result = v893;
    return 0;
    } else {
    }
    int64_t v894 = (local_1013627 == INT64_C(32));
    if (v894 != 0) {
    int64_t v999;
    if ((gubid_error = gubid_add(p5, INT64_C(1), &v999))) goto function_error_1013585;
    int64_t v1000;
    if ((gubid_error = gubid_fn_1017714(p0, p1, p2, p3, p4, v999, &v1000))) goto function_error_1013585;
    *result = v1000;
    return 0;
    } else {
    }
    int64_t v1001 = (local_1013627 == INT64_C(20));
    if (v1001 != 0) {
    int64_t v1030;
    if ((gubid_error = gubid_add(p5, INT64_C(1), &v1030))) goto function_error_1013585;
    int64_t v1031;
    if ((gubid_error = gubid_fn_1017898(p0, p1, p2, p3, p4, v1030, &v1031))) goto function_error_1013585;
    *result = v1031;
    return 0;
    } else {
    }
    int64_t v1032 = (local_1013627 == INT64_C(21));
    if (v1032 != 0) {
    int64_t v1170;
    if ((gubid_error = gubid_add(p5, INT64_C(1), &v1170))) goto function_error_1013585;
    int64_t v1171;
    if ((gubid_error = gubid_fn_1018103(p0, p1, p2, p3, p4, v1170, &v1171))) goto function_error_1013585;
    *result = v1171;
    return 0;
    } else {
    }
    int64_t v1172 = (local_1013627 == INT64_C(31));
    if (v1172 != 0) {
    int64_t v1516;
    if ((gubid_error = gubid_add(p5, INT64_C(1), &v1516))) goto function_error_1013585;
    int64_t v1517;
    if ((gubid_error = gubid_fn_1016289(p0, p1, p2, p3, p4, v1516, &v1517))) goto function_error_1013585;
    *result = v1517;
    return 0;
    } else {
    }
    int64_t v1518 = (local_1013627 == INT64_C(30));
    if (v1518 != 0) {
    int64_t v1581;
    if ((gubid_error = gubid_add(p5, INT64_C(1), &v1581))) goto function_error_1013585;
    int64_t v1582;
    if ((gubid_error = gubid_fn_1013977(p0, p1, p2, p3, p4, v1581, &v1582))) goto function_error_1013585;
    *result = v1582;
    return 0;
    } else {
    }
    int64_t v1583 = (local_1013627 == INT64_C(14));
    if (v1583 != 0) {
    } else {
    int64_t v1584;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\145\170\160\162\145\163\163\151\157\156\040\151\163\040\156\157\164\040\163\165\160\160\157\162\164\145\144\040\171\145\164", 36}), &v1584))) goto function_error_1013585;
    (void)(v1584);
    }
    int64_t v2286;
    if ((gubid_error = gubid_add(p5, INT64_C(1), &v2286))) goto function_error_1013585;
    int64_t v2287;
    if ((gubid_error = gubid_fn_1013096(p0, p1, p2, p3, p4, v2286, &v2287))) goto function_error_1013585;
    *result = v2287;
    return 0;
    function_error_1013585: return gubid_error;
}

static int64_t gubid_fn_1013977(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1013977;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    int64_t v1519;
    if ((gubid_error = gubid_fn_1002429(p0, p1, INT64_C(30), &v1519))) goto function_error_1013977;
    (void)(v1519);
    int64_t v1520;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v1520))) goto function_error_1013977;
    int64_t local_1014008 = v1520;
    (void)local_1014008;
    if (local_1014008 != 0) {
    } else {
    int64_t v1521;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\141\147\147\162\145\147\141\164\145\040\166\141\154\165\145\040\150\141\163\040\156\157\040\164\171\160\145", 31}), &v1521))) goto function_error_1013977;
    (void)(v1521);
    }
    int64_t v1522;
    if ((gubid_error = gubid_fn_1002503(p0, p1, INT64_C(0), INT64_C(2), &v1522))) goto function_error_1013977;
    (void)(v1522);
    int64_t local_1014035 = INT64_C(1);
    (void)local_1014035;
    if (0) goto loop_continue_1523;
    if (0) goto loop_break_1523;
    for (;;) {
    loop_continue_1523: ;
    int64_t v1524 = (local_1014035 < local_1014008);
    if (v1524 == 0) break;
    int64_t v1525;
    if ((gubid_error = gubid_fn_1002503(p0, p1, local_1014035, INT64_C(1), &v1525))) goto function_error_1013977;
    (void)(v1525);
    int64_t v1526;
    if ((gubid_error = gubid_add(local_1014035, INT64_C(1), &v1526))) goto function_error_1013977;
    local_1014035 = v1526;
    (void)local_1014035;
    }
    loop_break_1523: ;
    int64_t v1527;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v1527))) goto function_error_1013977;
    int64_t local_1014083 = v1527;
    (void)local_1014083;
    int64_t v1528;
    if ((gubid_error = gubid_fn_1003850(p0, local_1014083, INT64_C(0), &v1528))) goto function_error_1013977;
    (void)(v1528);
    int64_t v1529;
    if ((gubid_error = gubid_fn_1003694(local_1014083, &v1529))) goto function_error_1013977;
    if (v1529 != 0) {
    } else {
    int64_t v1530;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\156\040\141\147\147\162\145\147\141\164\145\040\164\171\160\145\040\151\163\040\162\145\161\165\151\162\145\144", 29}), &v1530))) goto function_error_1013977;
    (void)(v1530);
    }
    int64_t v1531;
    if ((gubid_error = gubid_fn_1001623(p0, local_1014083, &v1531))) goto function_error_1013977;
    int64_t local_1014116 = v1531;
    (void)local_1014116;
    int64_t v1532;
    if ((gubid_error = gubid_add(local_1014116, INT64_C(1), &v1532))) goto function_error_1013977;
    int64_t v1533 = (v1532 == local_1014008);
    if (v1533 != 0) {
    } else {
    int64_t v1534;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\146\151\145\154\144\040\143\157\165\156\164", 21}), &v1534))) goto function_error_1013977;
    (void)(v1534);
    }
    int64_t v1535;
    if ((gubid_error = gubid_fn_1004827(p0, &v1535))) goto function_error_1013977;
    int64_t local_1014146 = v1535;
    (void)local_1014146;
    gubid_bytes v1536;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v1536))) goto function_error_1013977;
    int64_t v1537;
    if ((gubid_error = gubid_fn_1001154(p3, v1536, &v1537))) goto function_error_1013977;
    (void)(v1537);
    int64_t v1538;
    if ((gubid_error = gubid_fn_1003715(p3, local_1014083, &v1538))) goto function_error_1013977;
    (void)(v1538);
    gubid_bytes v1539;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\166", 2}), &v1539))) goto function_error_1013977;
    int64_t v1540;
    if ((gubid_error = gubid_fn_1001154(p3, v1539, &v1540))) goto function_error_1013977;
    (void)(v1540);
    gubid_text v1541;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014146, &v1541))) goto function_error_1013977;
    gubid_bytes v1542;
    if ((gubid_error = gubid_lib_3_fn_10(v1541, &v1542))) goto function_error_1013977;
    int64_t v1543;
    if ((gubid_error = gubid_fn_1001154(p3, v1542, &v1543))) goto function_error_1013977;
    (void)(v1543);
    gubid_bytes v1544;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1544))) goto function_error_1013977;
    int64_t v1545;
    if ((gubid_error = gubid_fn_1001154(p3, v1544, &v1545))) goto function_error_1013977;
    (void)(v1545);
    int64_t v1546 = (local_1014116 == INT64_C(0));
    if (v1546 != 0) {
    gubid_bytes v1547;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\166", 5}), &v1547))) goto function_error_1013977;
    int64_t v1548;
    if ((gubid_error = gubid_fn_1001154(p3, v1547, &v1548))) goto function_error_1013977;
    (void)(v1548);
    gubid_text v1549;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014146, &v1549))) goto function_error_1013977;
    gubid_bytes v1550;
    if ((gubid_error = gubid_lib_3_fn_10(v1549, &v1550))) goto function_error_1013977;
    int64_t v1551;
    if ((gubid_error = gubid_fn_1001154(p3, v1550, &v1551))) goto function_error_1013977;
    (void)(v1551);
    gubid_bytes v1552;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\056\137\145\155\160\164\171\040\075\040\060\073\012", 13}), &v1552))) goto function_error_1013977;
    int64_t v1553;
    if ((gubid_error = gubid_fn_1001154(p3, v1552, &v1553))) goto function_error_1013977;
    (void)(v1553);
    } else {
    }
    int64_t local_1014237 = INT64_C(0);
    (void)local_1014237;
    if (0) goto loop_continue_1554;
    if (0) goto loop_break_1554;
    for (;;) {
    loop_continue_1554: ;
    int64_t v1555 = (local_1014237 < local_1014116);
    if (v1555 == 0) break;
    int64_t v1556;
    if ((gubid_error = gubid_add(local_1014237, INT64_C(1), &v1556))) goto function_error_1013977;
    int64_t v1557;
    if ((gubid_error = gubid_fn_1001665(p0, p1, v1556, &v1557))) goto function_error_1013977;
    int64_t v1558;
    if ((gubid_error = gubid_fn_1013585(p0, v1557, p2, p3, p4, p5, &v1558))) goto function_error_1013977;
    int64_t local_1014286 = v1558;
    (void)local_1014286;
    int64_t v1559;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v1559))) goto function_error_1013977;
    int64_t v1560;
    if ((gubid_error = gubid_fn_1001665(p0, local_1014083, local_1014237, &v1560))) goto function_error_1013977;
    int64_t v1561 = (v1559 == v1560);
    if (v1561 != 0) {
    } else {
    int64_t v1562;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\040\146\151\145\154\144\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\164\171\160\145", 32}), &v1562))) goto function_error_1013977;
    (void)(v1562);
    }
    gubid_bytes v1563;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\166", 5}), &v1563))) goto function_error_1013977;
    int64_t v1564;
    if ((gubid_error = gubid_fn_1001154(p3, v1563, &v1564))) goto function_error_1013977;
    (void)(v1564);
    gubid_text v1565;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014146, &v1565))) goto function_error_1013977;
    gubid_bytes v1566;
    if ((gubid_error = gubid_lib_3_fn_10(v1565, &v1566))) goto function_error_1013977;
    int64_t v1567;
    if ((gubid_error = gubid_fn_1001154(p3, v1566, &v1567))) goto function_error_1013977;
    (void)(v1567);
    gubid_bytes v1568;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\056\146", 2}), &v1568))) goto function_error_1013977;
    int64_t v1569;
    if ((gubid_error = gubid_fn_1001154(p3, v1568, &v1569))) goto function_error_1013977;
    (void)(v1569);
    gubid_text v1570;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014237, &v1570))) goto function_error_1013977;
    gubid_bytes v1571;
    if ((gubid_error = gubid_lib_3_fn_10(v1570, &v1571))) goto function_error_1013977;
    int64_t v1572;
    if ((gubid_error = gubid_fn_1001154(p3, v1571, &v1572))) goto function_error_1013977;
    (void)(v1572);
    gubid_bytes v1573;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1573))) goto function_error_1013977;
    int64_t v1574;
    if ((gubid_error = gubid_fn_1001154(p3, v1573, &v1574))) goto function_error_1013977;
    (void)(v1574);
    int64_t v1575;
    if ((gubid_error = gubid_fn_1001245(p3, local_1014286, &v1575))) goto function_error_1013977;
    (void)(v1575);
    gubid_bytes v1576;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1576))) goto function_error_1013977;
    int64_t v1577;
    if ((gubid_error = gubid_fn_1001154(p3, v1576, &v1577))) goto function_error_1013977;
    (void)(v1577);
    int64_t v1578;
    if ((gubid_error = gubid_add(local_1014237, INT64_C(1), &v1578))) goto function_error_1013977;
    local_1014237 = v1578;
    (void)local_1014237;
    }
    loop_break_1554: ;
    int64_t v1579;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), local_1014083, &v1579))) goto function_error_1013977;
    (void)(v1579);
    int64_t v1580;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1014146, &v1580))) goto function_error_1013977;
    *result = v1580;
    return 0;
    function_error_1013977: return gubid_error;
}

static int64_t gubid_fn_1014409(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1014409;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    int64_t v1589;
    if ((gubid_error = gubid_add(INT64_C(2), p3, &v1589))) goto function_error_1014409;
    int64_t local_1014434 = v1589;
    (void)local_1014434;
    int64_t v1594;
    if ((gubid_error = gubid_fn_1020512(p0, p1, p2, local_1014434, &v1594))) goto function_error_1014409;
    (void)(v1594);
    int64_t local_1014447 = INT64_C(114);
    (void)local_1014447;
    int64_t local_1014450 = INT64_C(115);
    (void)local_1014450;
    if (p3 != 0) {
    local_1014447 = INT64_C(117);
    (void)local_1014447;
    local_1014450 = INT64_C(118);
    (void)local_1014450;
    } else {
    }
    int64_t v1602;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(0), local_1014447, &v1602))) goto function_error_1014409;
    int64_t local_1014474 = v1602;
    (void)local_1014474;
    int64_t v1603;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(1), local_1014450, &v1603))) goto function_error_1014409;
    int64_t local_1014486 = v1603;
    (void)local_1014486;
    int64_t local_1014489 = INT64_C(0);
    (void)local_1014489;
    if (p3 != 0) {
    int64_t v1604;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(2), INT64_C(119), &v1604))) goto function_error_1014409;
    local_1014489 = v1604;
    (void)local_1014489;
    } else {
    }
    int64_t v1605;
    if ((gubid_error = gubid_fn_1013585(p0, local_1014474, p4, p5, p6, p7, &v1605))) goto function_error_1014409;
    int64_t local_1014524 = v1605;
    (void)local_1014524;
    int64_t v1606;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v1606))) goto function_error_1014409;
    int64_t local_1014532 = v1606;
    (void)local_1014532;
    int64_t v1607;
    if ((gubid_error = gubid_fn_1003694(local_1014532, &v1607))) goto function_error_1014409;
    if (v1607 != 0) {
    } else {
    int64_t v1608;
    if ((gubid_error = gubid_fn_1001036(p2, ((gubid_text){(const unsigned char *)"\141\156\040\141\147\147\162\145\147\141\164\145\040\166\141\154\165\145\040\151\163\040\162\145\161\165\151\162\145\144", 30}), &v1608))) goto function_error_1014409;
    (void)(v1608);
    }
    int64_t v1609;
    if ((gubid_error = gubid_fn_1002624(p0, local_1014486, INT64_C(15), INT64_C(0), INT64_C(0), INT64_C(0), &v1609))) goto function_error_1014409;
    (void)(v1609);
    int64_t v1610;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v1610))) goto function_error_1014409;
    int64_t local_1014571 = v1610;
    (void)local_1014571;
    int64_t v1611;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v1611))) goto function_error_1014409;
    int64_t v1612;
    if ((gubid_error = gubid_fn_1000824(v1611, local_1014571, INT64_C(4), local_1014486, &v1612))) goto function_error_1014409;
    int64_t local_1014588 = v1612;
    (void)local_1014588;
    int64_t v1613 = (INT64_C(0) < local_1014588);
    if (v1613 != 0) {
    } else {
    int64_t v1614;
    if ((gubid_error = gubid_fn_1001036(local_1014486, ((gubid_text){(const unsigned char *)"\164\150\145\040\141\147\147\162\145\147\141\164\145\040\151\156\144\145\170\040\150\141\163\040\156\157\040\166\141\154\165\145", 32}), &v1614))) goto function_error_1014409;
    (void)(v1614);
    }
    int64_t v1615;
    if ((gubid_error = gubid_fn_1000888(local_1014571, INT64_C(8), INT64_C(16), &v1615))) goto function_error_1014409;
    int64_t local_1014617 = v1615;
    (void)local_1014617;
    int64_t v1616 = ((-INT64_C(1)) < local_1014617);
    int64_t v1617 = (v1616 != 0);
    if (v1617) {
    int64_t v1618;
    if ((gubid_error = gubid_fn_1001623(p0, local_1014532, &v1618))) goto function_error_1014409;
    int64_t v1619 = (local_1014617 < v1618);
    v1617 = (v1619 != 0);
    }
    if (v1617 != 0) {
    } else {
    int64_t v1620;
    if ((gubid_error = gubid_fn_1001036(local_1014486, ((gubid_text){(const unsigned char *)"\156\157\040\146\151\145\154\144\040\141\164\040\164\150\151\163\040\151\156\144\145\170", 22}), &v1620))) goto function_error_1014409;
    (void)(v1620);
    }
    int64_t v1621;
    if ((gubid_error = gubid_fn_1001665(p0, local_1014532, local_1014617, &v1621))) goto function_error_1014409;
    int64_t local_1014661 = v1621;
    (void)local_1014661;
    int64_t v1622;
    if ((gubid_error = gubid_fn_1004827(p0, &v1622))) goto function_error_1014409;
    int64_t local_1014667 = v1622;
    (void)local_1014667;
    if (p3 != 0) {
    gubid_bytes v1623;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v1623))) goto function_error_1014409;
    int64_t v1624;
    if ((gubid_error = gubid_fn_1001154(p5, v1623, &v1624))) goto function_error_1014409;
    (void)(v1624);
    int64_t v1625;
    if ((gubid_error = gubid_fn_1003715(p5, local_1014532, &v1625))) goto function_error_1014409;
    (void)(v1625);
    gubid_bytes v1626;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\166", 2}), &v1626))) goto function_error_1014409;
    int64_t v1627;
    if ((gubid_error = gubid_fn_1001154(p5, v1626, &v1627))) goto function_error_1014409;
    (void)(v1627);
    gubid_text v1628;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014667, &v1628))) goto function_error_1014409;
    gubid_bytes v1629;
    if ((gubid_error = gubid_lib_3_fn_10(v1628, &v1629))) goto function_error_1014409;
    int64_t v1630;
    if ((gubid_error = gubid_fn_1001154(p5, v1629, &v1630))) goto function_error_1014409;
    (void)(v1630);
    gubid_bytes v1631;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1631))) goto function_error_1014409;
    int64_t v1632;
    if ((gubid_error = gubid_fn_1001154(p5, v1631, &v1632))) goto function_error_1014409;
    (void)(v1632);
    int64_t v1633;
    if ((gubid_error = gubid_fn_1001245(p5, local_1014524, &v1633))) goto function_error_1014409;
    (void)(v1633);
    gubid_bytes v1634;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1634))) goto function_error_1014409;
    int64_t v1635;
    if ((gubid_error = gubid_fn_1001154(p5, v1634, &v1635))) goto function_error_1014409;
    (void)(v1635);
    int64_t v1636;
    if ((gubid_error = gubid_fn_1013585(p0, local_1014489, p4, p5, p6, p7, &v1636))) goto function_error_1014409;
    int64_t local_1014751 = v1636;
    (void)local_1014751;
    int64_t v1637;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v1637))) goto function_error_1014409;
    int64_t v1638 = (v1637 == local_1014661);
    if (v1638 != 0) {
    } else {
    int64_t v1639;
    if ((gubid_error = gubid_fn_1001036(p2, ((gubid_text){(const unsigned char *)"\141\040\146\151\145\154\144\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\164\171\160\145", 32}), &v1639))) goto function_error_1014409;
    (void)(v1639);
    }
    gubid_bytes v1640;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\166", 5}), &v1640))) goto function_error_1014409;
    int64_t v1641;
    if ((gubid_error = gubid_fn_1001154(p5, v1640, &v1641))) goto function_error_1014409;
    (void)(v1641);
    gubid_text v1642;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014667, &v1642))) goto function_error_1014409;
    gubid_bytes v1643;
    if ((gubid_error = gubid_lib_3_fn_10(v1642, &v1643))) goto function_error_1014409;
    int64_t v1644;
    if ((gubid_error = gubid_fn_1001154(p5, v1643, &v1644))) goto function_error_1014409;
    (void)(v1644);
    gubid_bytes v1645;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\056\146", 2}), &v1645))) goto function_error_1014409;
    int64_t v1646;
    if ((gubid_error = gubid_fn_1001154(p5, v1645, &v1646))) goto function_error_1014409;
    (void)(v1646);
    gubid_text v1647;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014617, &v1647))) goto function_error_1014409;
    gubid_bytes v1648;
    if ((gubid_error = gubid_lib_3_fn_10(v1647, &v1648))) goto function_error_1014409;
    int64_t v1649;
    if ((gubid_error = gubid_fn_1001154(p5, v1648, &v1649))) goto function_error_1014409;
    (void)(v1649);
    gubid_bytes v1650;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1650))) goto function_error_1014409;
    int64_t v1651;
    if ((gubid_error = gubid_fn_1001154(p5, v1650, &v1651))) goto function_error_1014409;
    (void)(v1651);
    int64_t v1652;
    if ((gubid_error = gubid_fn_1001245(p5, local_1014751, &v1652))) goto function_error_1014409;
    (void)(v1652);
    gubid_bytes v1653;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1653))) goto function_error_1014409;
    int64_t v1654;
    if ((gubid_error = gubid_fn_1001154(p5, v1653, &v1654))) goto function_error_1014409;
    (void)(v1654);
    int64_t v1655;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), local_1014532, &v1655))) goto function_error_1014409;
    (void)(v1655);
    } else {
    gubid_bytes v1656;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v1656))) goto function_error_1014409;
    int64_t v1657;
    if ((gubid_error = gubid_fn_1001154(p5, v1656, &v1657))) goto function_error_1014409;
    (void)(v1657);
    int64_t v1658;
    if ((gubid_error = gubid_fn_1003715(p5, local_1014661, &v1658))) goto function_error_1014409;
    (void)(v1658);
    gubid_bytes v1659;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\166", 2}), &v1659))) goto function_error_1014409;
    int64_t v1660;
    if ((gubid_error = gubid_fn_1001154(p5, v1659, &v1660))) goto function_error_1014409;
    (void)(v1660);
    gubid_text v1661;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014667, &v1661))) goto function_error_1014409;
    gubid_bytes v1662;
    if ((gubid_error = gubid_lib_3_fn_10(v1661, &v1662))) goto function_error_1014409;
    int64_t v1663;
    if ((gubid_error = gubid_fn_1001154(p5, v1662, &v1663))) goto function_error_1014409;
    (void)(v1663);
    gubid_bytes v1664;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1664))) goto function_error_1014409;
    int64_t v1665;
    if ((gubid_error = gubid_fn_1001154(p5, v1664, &v1665))) goto function_error_1014409;
    (void)(v1665);
    int64_t v1666;
    if ((gubid_error = gubid_fn_1001245(p5, local_1014524, &v1666))) goto function_error_1014409;
    (void)(v1666);
    gubid_bytes v1667;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\056\146", 2}), &v1667))) goto function_error_1014409;
    int64_t v1668;
    if ((gubid_error = gubid_fn_1001154(p5, v1667, &v1668))) goto function_error_1014409;
    (void)(v1668);
    gubid_text v1669;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014617, &v1669))) goto function_error_1014409;
    gubid_bytes v1670;
    if ((gubid_error = gubid_lib_3_fn_10(v1669, &v1670))) goto function_error_1014409;
    int64_t v1671;
    if ((gubid_error = gubid_fn_1001154(p5, v1670, &v1671))) goto function_error_1014409;
    (void)(v1671);
    gubid_bytes v1672;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1672))) goto function_error_1014409;
    int64_t v1673;
    if ((gubid_error = gubid_fn_1001154(p5, v1672, &v1673))) goto function_error_1014409;
    (void)(v1673);
    int64_t v1674;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), local_1014661, &v1674))) goto function_error_1014409;
    (void)(v1674);
    }
    int64_t v1675;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1014667, &v1675))) goto function_error_1014409;
    *result = v1675;
    return 0;
    function_error_1014409: return gubid_error;
}

static int64_t gubid_fn_1014949(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1014949;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    int64_t v1680;
    if ((gubid_error = gubid_fn_1020512(p0, p1, p2, INT64_C(1), &v1680))) goto function_error_1014949;
    (void)(v1680);
    int64_t local_1014979 = INT64_C(125);
    (void)local_1014979;
    if (p3 != 0) {
    local_1014979 = INT64_C(127);
    (void)local_1014979;
    } else {
    }
    int64_t v1681;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(0), local_1014979, &v1681))) goto function_error_1014949;
    int64_t local_1015001 = v1681;
    (void)local_1015001;
    int64_t v1682;
    if ((gubid_error = gubid_fn_1013585(p0, local_1015001, p4, p5, p6, p7, &v1682))) goto function_error_1014949;
    int64_t local_1015017 = v1682;
    (void)local_1015017;
    int64_t v1683;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v1683))) goto function_error_1014949;
    int64_t v1684 = (v1683 == INT64_C(123));
    if (v1684 != 0) {
    } else {
    int64_t v1685;
    if ((gubid_error = gubid_fn_1001036(p2, ((gubid_text){(const unsigned char *)"\141\156\040\157\160\164\151\157\156\141\154\040\146\151\154\145\040\150\141\156\144\154\145\040\151\163\040\162\145\161\165\151\162\145\144", 35}), &v1685))) goto function_error_1014949;
    (void)(v1685);
    }
    int64_t v1686;
    if ((gubid_error = gubid_fn_1004827(p0, &v1686))) goto function_error_1014949;
    int64_t local_1015047 = v1686;
    (void)local_1015047;
    if (p3 != 0) {
    int64_t v1687;
    if ((gubid_error = gubid_fn_1003850(p0, INT64_C(122), INT64_C(0), &v1687))) goto function_error_1014949;
    (void)(v1687);
    gubid_bytes v1688;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050\041", 9}), &v1688))) goto function_error_1014949;
    int64_t v1689;
    if ((gubid_error = gubid_fn_1001154(p5, v1688, &v1689))) goto function_error_1014949;
    (void)(v1689);
    int64_t v1694;
    if ((gubid_error = gubid_fn_1001195(p5, local_1015017, &v1694))) goto function_error_1014949;
    (void)(v1694);
    gubid_bytes v1695;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\040\173\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\111\116\124\066\064\137\103\050\061\066\051\073\040", 31}), &v1695))) goto function_error_1014949;
    int64_t v1696;
    if ((gubid_error = gubid_fn_1001154(p5, v1695, &v1696))) goto function_error_1014949;
    (void)(v1696);
    int64_t v1697;
    if ((gubid_error = gubid_fn_1005160(p0, p5, &v1697))) goto function_error_1014949;
    (void)(v1697);
    gubid_bytes v1698;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040\175\012\040\040\040\040\151\156\164\066\064\137\164\040\166", 17}), &v1698))) goto function_error_1014949;
    int64_t v1699;
    if ((gubid_error = gubid_fn_1001154(p5, v1698, &v1699))) goto function_error_1014949;
    (void)(v1699);
    gubid_text v1700;
    if ((gubid_error = gubid_lib_84_fn_6(local_1015047, &v1700))) goto function_error_1014949;
    gubid_bytes v1701;
    if ((gubid_error = gubid_lib_3_fn_10(v1700, &v1701))) goto function_error_1014949;
    int64_t v1702;
    if ((gubid_error = gubid_fn_1001154(p5, v1701, &v1702))) goto function_error_1014949;
    (void)(v1702);
    gubid_bytes v1703;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1703))) goto function_error_1014949;
    int64_t v1704;
    if ((gubid_error = gubid_fn_1001154(p5, v1703, &v1704))) goto function_error_1014949;
    (void)(v1704);
    int64_t v1705;
    if ((gubid_error = gubid_fn_1001245(p5, local_1015017, &v1705))) goto function_error_1014949;
    (void)(v1705);
    gubid_bytes v1706;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1706))) goto function_error_1014949;
    int64_t v1707;
    if ((gubid_error = gubid_fn_1001154(p5, v1706, &v1707))) goto function_error_1014949;
    (void)(v1707);
    int64_t v1708;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), INT64_C(122), &v1708))) goto function_error_1014949;
    (void)(v1708);
    } else {
    gubid_bytes v1709;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\156\164\066\064\137\164\040\166", 13}), &v1709))) goto function_error_1014949;
    int64_t v1710;
    if ((gubid_error = gubid_fn_1001154(p5, v1709, &v1710))) goto function_error_1014949;
    (void)(v1710);
    gubid_text v1711;
    if ((gubid_error = gubid_lib_84_fn_6(local_1015047, &v1711))) goto function_error_1014949;
    gubid_bytes v1712;
    if ((gubid_error = gubid_lib_3_fn_10(v1711, &v1712))) goto function_error_1014949;
    int64_t v1713;
    if ((gubid_error = gubid_fn_1001154(p5, v1712, &v1713))) goto function_error_1014949;
    (void)(v1713);
    gubid_bytes v1714;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\050", 4}), &v1714))) goto function_error_1014949;
    int64_t v1715;
    if ((gubid_error = gubid_fn_1001154(p5, v1714, &v1715))) goto function_error_1014949;
    (void)(v1715);
    int64_t v1716;
    if ((gubid_error = gubid_fn_1001245(p5, local_1015017, &v1716))) goto function_error_1014949;
    (void)(v1716);
    gubid_bytes v1717;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\041\075\040\060\051\073\012", 8}), &v1717))) goto function_error_1014949;
    int64_t v1718;
    if ((gubid_error = gubid_fn_1001154(p5, v1717, &v1718))) goto function_error_1014949;
    (void)(v1718);
    int64_t v1719;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), INT64_C(1), &v1719))) goto function_error_1014949;
    (void)(v1719);
    }
    int64_t v1720;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1015047, &v1720))) goto function_error_1014949;
    *result = v1720;
    return 0;
    function_error_1014949: return gubid_error;
}

static int64_t gubid_fn_1015210(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1015210;
    (void)p0;
    int64_t local_1015223 = INT64_C(0);
    (void)local_1015223;
    int64_t v1193 = (p0 == INT64_C(5001));
    if (v1193 != 0) {
    local_1015223 = INT64_C(12);
    (void)local_1015223;
    } else {
    }
    int64_t v1194 = (p0 == INT64_C(5002));
    if (v1194 != 0) {
    local_1015223 = INT64_C(33);
    (void)local_1015223;
    } else {
    }
    int64_t v1195 = (p0 == INT64_C(5003));
    if (v1195 != 0) {
    local_1015223 = INT64_C(97);
    (void)local_1015223;
    } else {
    }
    int64_t v1196 = (p0 == INT64_C(5004));
    if (v1196 != 0) {
    local_1015223 = INT64_C(609);
    (void)local_1015223;
    } else {
    }
    int64_t v1197 = (p0 == INT64_C(5005));
    if (v1197 != 0) {
    local_1015223 = INT64_C(4705);
    (void)local_1015223;
    } else {
    }
    int64_t v1198 = (p0 == INT64_C(5006));
    if (v1198 != 0) {
    local_1015223 = INT64_C(39009);
    (void)local_1015223;
    } else {
    }
    int64_t v1199 = (p0 == INT64_C(5007));
    if (v1199 != 0) {
    local_1015223 = INT64_C(33);
    (void)local_1015223;
    } else {
    }
    int64_t v1200 = (p0 == INT64_C(5008));
    if (v1200 != 0) {
    local_1015223 = INT64_C(97);
    (void)local_1015223;
    } else {
    }
    int64_t v1201 = (p0 == INT64_C(6001));
    if (v1201 != 0) {
    local_1015223 = INT64_C(86);
    (void)local_1015223;
    } else {
    }
    int64_t v1202 = (p0 == INT64_C(6002));
    if (v1202 != 0) {
    local_1015223 = INT64_C(49);
    (void)local_1015223;
    } else {
    }
    int64_t v1203 = (p0 == INT64_C(6003));
    if (v1203 != 0) {
    local_1015223 = INT64_C(627);
    (void)local_1015223;
    } else {
    }
    int64_t v1204 = (p0 == INT64_C(6004));
    if (v1204 != 0) {
    local_1015223 = INT64_C(1649);
    (void)local_1015223;
    } else {
    }
    int64_t v1205 = (p0 == INT64_C(6005));
    if (v1205 != 0) {
    local_1015223 = INT64_C(49);
    (void)local_1015223;
    } else {
    }
    int64_t v1206 = (p0 == INT64_C(6006));
    if (v1206 != 0) {
    local_1015223 = INT64_C(113);
    (void)local_1015223;
    } else {
    }
    int64_t v1207 = (p0 == INT64_C(6007));
    if (v1207 != 0) {
    local_1015223 = INT64_C(49);
    (void)local_1015223;
    } else {
    }
    int64_t v1208 = (p0 == INT64_C(6008));
    if (v1208 != 0) {
    local_1015223 = INT64_C(113);
    (void)local_1015223;
    } else {
    }
    int64_t v1209 = (p0 == INT64_C(6009));
    if (v1209 != 0) {
    local_1015223 = INT64_C(49);
    (void)local_1015223;
    } else {
    }
    int64_t v1210 = (p0 == INT64_C(6010));
    if (v1210 != 0) {
    local_1015223 = INT64_C(13);
    (void)local_1015223;
    } else {
    }
    int64_t v1211 = (p0 == INT64_C(6011));
    if (v1211 != 0) {
    local_1015223 = INT64_C(41);
    (void)local_1015223;
    } else {
    }
    int64_t v1212 = (p0 == INT64_C(6012));
    if (v1212 != 0) {
    local_1015223 = INT64_C(105);
    (void)local_1015223;
    } else {
    }
    int64_t v1213 = (p0 == INT64_C(6013));
    if (v1213 != 0) {
    local_1015223 = INT64_C(617);
    (void)local_1015223;
    } else {
    }
    int64_t v1214 = (p0 == INT64_C(6014));
    if (v1214 != 0) {
    local_1015223 = INT64_C(4713);
    (void)local_1015223;
    } else {
    }
    int64_t v1215 = (p0 == INT64_C(6015));
    if (v1215 != 0) {
    local_1015223 = INT64_C(39529);
    (void)local_1015223;
    } else {
    }
    int64_t v1216 = (p0 == INT64_C(6016));
    if (v1216 != 0) {
    local_1015223 = INT64_C(105);
    (void)local_1015223;
    } else {
    }
    int64_t v1217 = (p0 == INT64_C(6017));
    if (v1217 != 0) {
    local_1015223 = INT64_C(41);
    (void)local_1015223;
    } else {
    }
    int64_t v1218 = (p0 == INT64_C(6018));
    if (v1218 != 0) {
    local_1015223 = INT64_C(39537);
    (void)local_1015223;
    } else {
    }
    int64_t v1219 = (p0 == INT64_C(6019));
    if (v1219 != 0) {
    local_1015223 = INT64_C(39537);
    (void)local_1015223;
    } else {
    }
    int64_t v1220 = (p0 == INT64_C(6020));
    if (v1220 != 0) {
    local_1015223 = INT64_C(1641);
    (void)local_1015223;
    } else {
    }
    int64_t v1221 = (p0 == INT64_C(6021));
    if (v1221 != 0) {
    local_1015223 = INT64_C(49);
    (void)local_1015223;
    } else {
    }
    int64_t v1222 = (p0 == INT64_C(6022));
    if (v1222 != 0) {
    local_1015223 = INT64_C(599473);
    (void)local_1015223;
    } else {
    }
    int64_t v1223 = (p0 == INT64_C(6023));
    if (v1223 != 0) {
    local_1015223 = INT64_C(75185);
    (void)local_1015223;
    } else {
    }
    int64_t v1224 = (p0 == INT64_C(6024));
    if (v1224 != 0) {
    local_1015223 = INT64_C(75185);
    (void)local_1015223;
    } else {
    }
    int64_t v1225 = (p0 == INT64_C(6025));
    if (v1225 != 0) {
    local_1015223 = INT64_C(9399);
    (void)local_1015223;
    } else {
    }
    *result = local_1015223;
    return 0;
    function_error_1015210: return gubid_error;
}

static int64_t gubid_fn_1015724(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1015724;
    (void)p0;
    int64_t local_1015737 = INT64_C(0);
    (void)local_1015737;
    int64_t v1424 = (p0 == INT64_C(1));
    if (v1424 != 0) {
    local_1015737 = INT64_C(1);
    (void)local_1015737;
    } else {
    }
    int64_t v1425 = (p0 == INT64_C(2));
    if (v1425 != 0) {
    local_1015737 = INT64_C(5);
    (void)local_1015737;
    } else {
    }
    int64_t v1426 = (p0 == INT64_C(3));
    if (v1426 != 0) {
    local_1015737 = INT64_C(15);
    (void)local_1015737;
    } else {
    }
    int64_t v1427 = (p0 == INT64_C(4));
    if (v1427 != 0) {
    local_1015737 = INT64_C(120);
    (void)local_1015737;
    } else {
    }
    int64_t v1428 = (p0 == INT64_C(5));
    if (v1428 != 0) {
    local_1015737 = INT64_C(121);
    (void)local_1015737;
    } else {
    }
    int64_t v1429 = (p0 == INT64_C(6));
    if (v1429 != 0) {
    local_1015737 = INT64_C(122);
    (void)local_1015737;
    } else {
    }
    int64_t v1430 = (p0 == INT64_C(7));
    if (v1430 != 0) {
    local_1015737 = INT64_C(123);
    (void)local_1015737;
    } else {
    }
    *result = local_1015737;
    return 0;
    function_error_1015724: return gubid_error;
}

static int64_t gubid_fn_1015848(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1015848;
    (void)p0;
    int64_t local_1015861 = INT64_C(0);
    (void)local_1015861;
    int64_t v1397 = (p0 == INT64_C(1));
    if (v1397 != 0) {
    local_1015861 = INT64_C(1);
    (void)local_1015861;
    } else {
    }
    int64_t v1398 = (p0 == INT64_C(2));
    if (v1398 != 0) {
    local_1015861 = INT64_C(5);
    (void)local_1015861;
    } else {
    }
    int64_t v1399 = (p0 == INT64_C(3));
    if (v1399 != 0) {
    local_1015861 = INT64_C(15);
    (void)local_1015861;
    } else {
    }
    int64_t v1400 = (p0 == INT64_C(4));
    if (v1400 != 0) {
    local_1015861 = INT64_C(1);
    (void)local_1015861;
    } else {
    }
    int64_t v1401 = (p0 == INT64_C(5));
    if (v1401 != 0) {
    local_1015861 = INT64_C(1);
    (void)local_1015861;
    } else {
    }
    int64_t v1402 = (p0 == INT64_C(6));
    if (v1402 != 0) {
    local_1015861 = INT64_C(1);
    (void)local_1015861;
    } else {
    }
    int64_t v1403 = (p0 == INT64_C(7));
    if (v1403 != 0) {
    local_1015861 = INT64_C(1);
    (void)local_1015861;
    } else {
    }
    *result = local_1015861;
    return 0;
    function_error_1015848: return gubid_error;
}

static int64_t gubid_fn_1015972(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1015972;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    int64_t v1464;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(264), &v1464))) goto function_error_1015972;
    int64_t local_1015994 = v1464;
    (void)local_1015994;
    int64_t v1465;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(192), &v1465))) goto function_error_1015972;
    int64_t local_1016002 = v1465;
    (void)local_1016002;
    int64_t v1466;
    if ((gubid_error = gubid_lib_7_fn_21(local_1015994, p1, &v1466))) goto function_error_1015972;
    int64_t local_1016010 = v1466;
    (void)local_1016010;
    int64_t local_1016013 = INT64_C(1);
    (void)local_1016013;
    if (0) goto loop_continue_1467;
    if (0) goto loop_break_1467;
    for (;;) {
    loop_continue_1467: ;
    if (local_1016013 == 0) break;
    int64_t v1468;
    if ((gubid_error = gubid_lib_7_fn_2(local_1015994, &v1468))) goto function_error_1015972;
    int64_t v1469 = (local_1016010 < v1468);
    if (v1469 != 0) {
    int64_t v1470;
    if ((gubid_error = gubid_lib_7_fn_3(local_1015994, local_1016010, &v1470))) goto function_error_1015972;
    int64_t v1471 = (v1470 == p1);
    int64_t v1472 = (v1471 != 0);
    if (v1472) {
    int64_t v1473;
    if ((gubid_error = gubid_lib_7_fn_3(local_1016002, local_1016010, &v1473))) goto function_error_1015972;
    int64_t v1474 = (v1473 < p2);
    v1472 = (v1474 != 0);
    }
    if (v1472 != 0) {
    int64_t v1475;
    if ((gubid_error = gubid_add(local_1016010, INT64_C(1), &v1475))) goto function_error_1015972;
    local_1016010 = v1475;
    (void)local_1016010;
    } else {
    local_1016013 = INT64_C(0);
    (void)local_1016013;
    }
    } else {
    local_1016013 = INT64_C(0);
    (void)local_1016013;
    }
    }
    loop_break_1467: ;
    int64_t local_1016092 = INT64_C(1);
    (void)local_1016092;
    int64_t v1476;
    if ((gubid_error = gubid_lib_7_fn_2(local_1015994, &v1476))) goto function_error_1015972;
    int64_t v1477 = (local_1016010 < v1476);
    if (v1477 != 0) {
    int64_t v1478;
    if ((gubid_error = gubid_lib_7_fn_3(local_1015994, local_1016010, &v1478))) goto function_error_1015972;
    int64_t v1479 = (v1478 == p1);
    int64_t v1480 = (v1479 != 0);
    if (v1480) {
    int64_t v1481;
    if ((gubid_error = gubid_lib_7_fn_3(local_1016002, local_1016010, &v1481))) goto function_error_1015972;
    int64_t v1482 = (v1481 == p2);
    v1480 = (v1482 != 0);
    }
    if (v1480 != 0) {
    local_1016092 = INT64_C(0);
    (void)local_1016092;
    } else {
    }
    } else {
    }
    if (local_1016092 != 0) {
    int64_t v1483;
    if ((gubid_error = gubid_lib_7_fn_12(local_1015994, local_1016010, p1, &v1483))) goto function_error_1015972;
    (void)(v1483);
    int64_t v1484;
    if ((gubid_error = gubid_lib_7_fn_12(local_1016002, local_1016010, p2, &v1484))) goto function_error_1015972;
    (void)(v1484);
    int64_t v1485;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(200), &v1485))) goto function_error_1015972;
    int64_t v1486;
    if ((gubid_error = gubid_lib_7_fn_12(v1485, local_1016010, p4, &v1486))) goto function_error_1015972;
    (void)(v1486);
    } else {
    int64_t v1487;
    if ((gubid_error = gubid_lib_6_fn_17(p4, &v1487))) goto function_error_1015972;
    (void)(v1487);
    }
    if (p3 != 0) {
    int64_t v1488;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(272), &v1488))) goto function_error_1015972;
    int64_t v1489;
    if ((gubid_error = gubid_fn_1016209(v1488, p1, &v1489))) goto function_error_1015972;
    (void)(v1489);
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1015972: return gubid_error;
}

static int64_t gubid_fn_1016209(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1016209;
    (void)p0;
    (void)p1;
    int64_t v358;
    if ((gubid_error = gubid_lib_7_fn_21(p0, p1, &v358))) goto function_error_1016209;
    int64_t local_1016228 = v358;
    (void)local_1016228;
    int64_t local_1016231 = INT64_C(1);
    (void)local_1016231;
    int64_t v359;
    if ((gubid_error = gubid_lib_7_fn_2(p0, &v359))) goto function_error_1016209;
    int64_t v360 = (local_1016228 < v359);
    if (v360 != 0) {
    int64_t v361;
    if ((gubid_error = gubid_lib_7_fn_3(p0, local_1016228, &v361))) goto function_error_1016209;
    int64_t v362 = (v361 == p1);
    if (v362 != 0) {
    local_1016231 = INT64_C(0);
    (void)local_1016231;
    } else {
    }
    } else {
    }
    if (local_1016231 != 0) {
    int64_t v363;
    if ((gubid_error = gubid_lib_7_fn_12(p0, local_1016228, p1, &v363))) goto function_error_1016209;
    (void)(v363);
    } else {
    }
    *result = local_1016231;
    return 0;
    function_error_1016209: return gubid_error;
}

static int64_t gubid_fn_1016289(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1016289;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    int64_t v1173;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(31), INT64_C(2), INT64_C(1), INT64_C(0), &v1173))) goto function_error_1016289;
    (void)(v1173);
    int64_t v1174;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v1174))) goto function_error_1016289;
    int64_t local_1016328 = v1174;
    (void)local_1016328;
    int64_t v1175;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v1175))) goto function_error_1016289;
    int64_t local_1016338 = v1175;
    (void)local_1016338;
    int64_t v1176;
    if ((gubid_error = gubid_fn_1002429(p0, local_1016328, INT64_C(16), &v1176))) goto function_error_1016289;
    (void)(v1176);
    int64_t v1177;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v1177))) goto function_error_1016289;
    int64_t local_1016354 = v1177;
    (void)local_1016354;
    int64_t v1178;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v1178))) goto function_error_1016289;
    int64_t v1179;
    if ((gubid_error = gubid_fn_1000824(v1178, local_1016354, INT64_C(7), local_1016328, &v1179))) goto function_error_1016289;
    int64_t local_1016371 = v1179;
    (void)local_1016371;
    int64_t v1180 = (INT64_C(0) < local_1016371);
    int64_t v1181 = (v1180 != 0);
    if (v1181) {
    int64_t v1182;
    if ((gubid_error = gubid_lib_6_fn_12(local_1016354, INT64_C(8), &v1182))) goto function_error_1016289;
    v1181 = (v1182 != 0);
    }
    if (v1181 != 0) {
    } else {
    int64_t v1183;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\040\143\150\145\143\153\145\144\040\143\141\154\154\040\162\145\161\165\151\162\145\163\040\141\040\163\164\141\156\144\141\162\144\040\146\165\156\143\164\151\157\156", 43}), &v1183))) goto function_error_1016289;
    (void)(v1183);
    }
    int64_t v1184;
    if ((gubid_error = gubid_lib_6_fn_28(local_1016354, INT64_C(16), &v1184))) goto function_error_1016289;
    int64_t local_1016408 = v1184;
    (void)local_1016408;
    int64_t v1185;
    if ((gubid_error = gubid_lib_6_fn_28(local_1016354, INT64_C(24), &v1185))) goto function_error_1016289;
    int64_t local_1016416 = v1185;
    (void)local_1016416;
    int64_t v1186;
    if ((gubid_error = gubid_multiply(local_1016408, INT64_C(1000), &v1186))) goto function_error_1016289;
    int64_t v1187;
    if ((gubid_error = gubid_add(v1186, local_1016416, &v1187))) goto function_error_1016289;
    int64_t local_1016429 = v1187;
    (void)local_1016429;
    int64_t v1188;
    if ((gubid_error = gubid_lib_6_fn_28(local_1016354, INT64_C(32), &v1188))) goto function_error_1016289;
    int64_t local_1016437 = v1188;
    (void)local_1016437;
    int64_t v1189 = (local_1016408 < INT64_C(1000));
    int64_t v1190 = (v1189 != 0);
    if (v1190) {
    int64_t v1191 = (local_1016416 < INT64_C(1000));
    v1190 = (v1191 != 0);
    }
    if (v1190 != 0) {
    } else {
    int64_t v1192;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\146\165\156\143\164\151\157\156\040\143\141\156\156\157\164\040\142\145\040\143\141\154\154\145\144\040\143\150\145\143\153\145\144", 38}), &v1192))) goto function_error_1016289;
    (void)(v1192);
    }
    int64_t v1226;
    if ((gubid_error = gubid_fn_1015210(local_1016429, &v1226))) goto function_error_1016289;
    int64_t local_1016472 = v1226;
    (void)local_1016472;
    if (local_1016472 != 0) {
    } else {
    int64_t v1227;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\146\165\156\143\164\151\157\156\040\143\141\156\156\157\164\040\142\145\040\143\141\154\154\145\144\040\143\150\145\143\153\145\144", 38}), &v1227))) goto function_error_1016289;
    (void)(v1227);
    }
    int64_t v1228 = (local_1016429 == INT64_C(6001));
    if (v1228 != 0) {
    int64_t v1229;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1229))) goto function_error_1016289;
    (void)(v1229);
    } else {
    }
    int64_t v1230 = (local_1016429 == INT64_C(6002));
    if (v1230 != 0) {
    int64_t v1231;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1231))) goto function_error_1016289;
    (void)(v1231);
    } else {
    }
    int64_t v1232 = (local_1016429 == INT64_C(6003));
    if (v1232 != 0) {
    int64_t v1233;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1233))) goto function_error_1016289;
    (void)(v1233);
    } else {
    }
    int64_t v1234 = (local_1016429 == INT64_C(6004));
    if (v1234 != 0) {
    int64_t v1235;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1235))) goto function_error_1016289;
    (void)(v1235);
    } else {
    }
    int64_t v1236 = (local_1016429 == INT64_C(6005));
    if (v1236 != 0) {
    int64_t v1237;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1237))) goto function_error_1016289;
    (void)(v1237);
    } else {
    }
    int64_t v1238 = (local_1016429 == INT64_C(6006));
    if (v1238 != 0) {
    int64_t v1239;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1239))) goto function_error_1016289;
    (void)(v1239);
    } else {
    }
    int64_t v1240 = (local_1016429 == INT64_C(6007));
    if (v1240 != 0) {
    int64_t v1241;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1241))) goto function_error_1016289;
    (void)(v1241);
    } else {
    }
    int64_t v1242 = (local_1016429 == INT64_C(6008));
    if (v1242 != 0) {
    int64_t v1243;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1243))) goto function_error_1016289;
    (void)(v1243);
    } else {
    }
    int64_t v1244 = (local_1016429 == INT64_C(6009));
    if (v1244 != 0) {
    int64_t v1245;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1245))) goto function_error_1016289;
    (void)(v1245);
    } else {
    }
    int64_t v1246 = (local_1016429 == INT64_C(6018));
    if (v1246 != 0) {
    int64_t v1247;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1247))) goto function_error_1016289;
    (void)(v1247);
    } else {
    }
    int64_t v1248 = (local_1016429 == INT64_C(6019));
    if (v1248 != 0) {
    int64_t v1249;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1249))) goto function_error_1016289;
    (void)(v1249);
    } else {
    }
    int64_t v1250 = (local_1016429 == INT64_C(6020));
    if (v1250 != 0) {
    int64_t v1251;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(18), &v1251))) goto function_error_1016289;
    (void)(v1251);
    } else {
    }
    int64_t v1252 = (local_1016429 == INT64_C(6021));
    if (v1252 != 0) {
    int64_t v1253;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1253))) goto function_error_1016289;
    (void)(v1253);
    } else {
    }
    int64_t v1254 = (local_1016429 == INT64_C(6022));
    if (v1254 != 0) {
    int64_t v1255;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(20), &v1255))) goto function_error_1016289;
    (void)(v1255);
    } else {
    }
    int64_t v1256 = (local_1016429 == INT64_C(6023));
    if (v1256 != 0) {
    int64_t v1257;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(20), &v1257))) goto function_error_1016289;
    (void)(v1257);
    } else {
    }
    int64_t v1258 = (local_1016429 == INT64_C(6024));
    if (v1258 != 0) {
    int64_t v1259;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(20), &v1259))) goto function_error_1016289;
    (void)(v1259);
    } else {
    }
    int64_t v1260 = (local_1016429 == INT64_C(6025));
    if (v1260 != 0) {
    int64_t v1261;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(21), &v1261))) goto function_error_1016289;
    (void)(v1261);
    } else {
    }
    int64_t v1366;
    if ((gubid_error = gubid_fn_1009946(p0, local_1016328, local_1016429, local_1016437, &v1366))) goto function_error_1016289;
    (void)(v1366);
    int64_t v1367;
    if ((gubid_error = gubid_fn_1001623(p0, local_1016328, &v1367))) goto function_error_1016289;
    int64_t v1368 = (v1367 == INT64_C(1));
    if (v1368 != 0) {
    } else {
    int64_t v1369;
    if ((gubid_error = gubid_fn_1001036(local_1016328, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\145\144\147\145\040\163\150\141\160\145", 22}), &v1369))) goto function_error_1016289;
    (void)(v1369);
    }
    int64_t v1370;
    if ((gubid_error = gubid_fn_1002503(p0, local_1016328, INT64_C(0), INT64_C(1), &v1370))) goto function_error_1016289;
    (void)(v1370);
    int64_t v1371;
    if ((gubid_error = gubid_fn_1001665(p0, local_1016328, INT64_C(0), &v1371))) goto function_error_1016289;
    int64_t local_1016897 = v1371;
    (void)local_1016897;
    int64_t v1372;
    if ((gubid_error = gubid_fn_1004734(p0, local_1016897, INT64_C(1), &v1372))) goto function_error_1016289;
    int64_t local_1016907 = v1372;
    (void)local_1016907;
    int64_t v1373;
    if ((gubid_error = gubid_fn_1001623(p0, local_1016907, &v1373))) goto function_error_1016289;
    int64_t local_1016915 = v1373;
    (void)local_1016915;
    int64_t v1374;
    if ((gubid_error = gubid_remainder(local_1016472, INT64_C(8), &v1374))) goto function_error_1016289;
    int64_t local_1016923 = v1374;
    (void)local_1016923;
    int64_t v1375;
    if ((gubid_error = gubid_fn_1001299(&v1375))) goto function_error_1016289;
    int64_t local_1016927 = v1375;
    (void)local_1016927;
    int64_t v1388;
    if ((gubid_error = gubid_fn_1009877(local_1016927, local_1016408, local_1016416, &v1388))) goto function_error_1016289;
    (void)(v1388);
    int64_t v1389;
    if ((gubid_error = gubid_fn_1001299(&v1389))) goto function_error_1016289;
    int64_t local_1016939 = v1389;
    (void)local_1016939;
    gubid_bytes v1390;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\151\156\164\066\064\137\164\040", 15}), &v1390))) goto function_error_1016289;
    int64_t v1391;
    if ((gubid_error = gubid_fn_1001154(local_1016939, v1390, &v1391))) goto function_error_1016289;
    (void)(v1391);
    int64_t v1392;
    if ((gubid_error = gubid_fn_1009877(local_1016939, local_1016408, local_1016416, &v1392))) goto function_error_1016289;
    (void)(v1392);
    int64_t v1393;
    if ((gubid_error = gubid_divide(local_1016472, INT64_C(8), &v1393))) goto function_error_1016289;
    int64_t local_1016964 = v1393;
    (void)local_1016964;
    int64_t local_1016967 = INT64_C(0);
    (void)local_1016967;
    if (0) goto loop_continue_1394;
    if (0) goto loop_break_1394;
    for (;;) {
    loop_continue_1394: ;
    int64_t v1395 = (local_1016967 < local_1016915);
    if (v1395 == 0) break;
    if (local_1016964 != 0) {
    } else {
    int64_t v1396;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\150\145\143\153\145\144\040\146\165\156\143\164\151\157\156\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\160\162\157\164\157\164\171\160\145", 50}), &v1396))) goto function_error_1016289;
    (void)(v1396);
    }
    int64_t v1404;
    if ((gubid_error = gubid_remainder(local_1016964, INT64_C(8), &v1404))) goto function_error_1016289;
    int64_t v1405;
    if ((gubid_error = gubid_fn_1015848(v1404, &v1405))) goto function_error_1016289;
    int64_t local_1017013 = v1405;
    (void)local_1017013;
    int64_t v1406;
    if ((gubid_error = gubid_fn_1001665(p0, local_1016907, local_1016967, &v1406))) goto function_error_1016289;
    int64_t v1407;
    if ((gubid_error = gubid_fn_1003527(p0, v1406, &v1407))) goto function_error_1016289;
    int64_t v1408 = (v1407 == local_1017013);
    if (v1408 != 0) {
    } else {
    int64_t v1409;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\150\145\143\153\145\144\040\146\165\156\143\164\151\157\156\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\160\162\157\164\157\164\171\160\145", 50}), &v1409))) goto function_error_1016289;
    (void)(v1409);
    }
    int64_t v1410;
    if ((gubid_error = gubid_fn_1003715(local_1016939, local_1017013, &v1410))) goto function_error_1016289;
    (void)(v1410);
    gubid_bytes v1411;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v1411))) goto function_error_1016289;
    int64_t v1412;
    if ((gubid_error = gubid_fn_1001154(local_1016939, v1411, &v1412))) goto function_error_1016289;
    (void)(v1412);
    int64_t v1413;
    if ((gubid_error = gubid_divide(local_1016964, INT64_C(8), &v1413))) goto function_error_1016289;
    local_1016964 = v1413;
    (void)local_1016964;
    int64_t v1414;
    if ((gubid_error = gubid_add(local_1016967, INT64_C(1), &v1414))) goto function_error_1016289;
    local_1016967 = v1414;
    (void)local_1016967;
    }
    loop_break_1394: ;
    int64_t v1415 = (local_1016964 == INT64_C(0));
    if (v1415 != 0) {
    } else {
    int64_t v1416;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\150\145\143\153\145\144\040\146\165\156\143\164\151\157\156\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\160\162\157\164\157\164\171\160\145", 50}), &v1416))) goto function_error_1016289;
    (void)(v1416);
    }
    int64_t v1417;
    if ((gubid_error = gubid_fn_1015848(local_1016923, &v1417))) goto function_error_1016289;
    int64_t local_1017098 = v1417;
    (void)local_1017098;
    int64_t v1418;
    if ((gubid_error = gubid_fn_1004557(p0, local_1016897, &v1418))) goto function_error_1016289;
    int64_t v1419 = (v1418 == local_1017098);
    if (v1419 != 0) {
    } else {
    int64_t v1420;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\150\145\143\153\145\144\040\146\165\156\143\164\151\157\156\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\160\162\157\164\157\164\171\160\145", 50}), &v1420))) goto function_error_1016289;
    (void)(v1420);
    }
    int64_t v1421;
    if ((gubid_error = gubid_fn_1003715(local_1016939, local_1017098, &v1421))) goto function_error_1016289;
    (void)(v1421);
    gubid_bytes v1422;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\052\162\145\163\165\154\164\051\073\012", 11}), &v1422))) goto function_error_1016289;
    int64_t v1423;
    if ((gubid_error = gubid_fn_1001154(local_1016939, v1422, &v1423))) goto function_error_1016289;
    (void)(v1423);
    int64_t v1431;
    if ((gubid_error = gubid_fn_1015724(local_1016923, &v1431))) goto function_error_1016289;
    int64_t local_1017143 = v1431;
    (void)local_1017143;
    int64_t v1432;
    if ((gubid_error = gubid_fn_1002764(p0, local_1016338, INT64_C(8), &v1432))) goto function_error_1016289;
    int64_t local_1017153 = v1432;
    (void)local_1017153;
    int64_t v1433 = (local_1017153 == local_1016915);
    if (v1433 != 0) {
    } else {
    int64_t v1434;
    if ((gubid_error = gubid_fn_1001036(local_1016338, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\141\162\147\165\155\145\156\164\040\143\157\165\156\164", 24}), &v1434))) goto function_error_1016289;
    (void)(v1434);
    }
    int64_t v1435;
    if ((gubid_error = gubid_fn_1003850(p0, local_1017143, INT64_C(0), &v1435))) goto function_error_1016289;
    (void)(v1435);
    int64_t v1436;
    if ((gubid_error = gubid_divide(local_1016472, INT64_C(8), &v1436))) goto function_error_1016289;
    int64_t local_1017188 = v1436;
    (void)local_1017188;
    if (0) goto loop_continue_1437;
    if (0) goto loop_break_1437;
    for (;;) {
    loop_continue_1437: ;
    if (local_1017188 == 0) break;
    int64_t v1438;
    if ((gubid_error = gubid_remainder(local_1017188, INT64_C(8), &v1438))) goto function_error_1016289;
    int64_t v1439;
    if ((gubid_error = gubid_fn_1015724(v1438, &v1439))) goto function_error_1016289;
    int64_t v1440;
    if ((gubid_error = gubid_fn_1003850(p0, v1439, INT64_C(0), &v1440))) goto function_error_1016289;
    (void)(v1440);
    int64_t v1441;
    if ((gubid_error = gubid_divide(local_1017188, INT64_C(8), &v1441))) goto function_error_1016289;
    local_1017188 = v1441;
    (void)local_1017188;
    }
    loop_break_1437: ;
    int64_t v1442;
    if ((gubid_error = gubid_divide(local_1016472, INT64_C(8), &v1442))) goto function_error_1016289;
    int64_t local_1017235 = v1442;
    (void)local_1017235;
    int64_t local_1017238 = INT64_C(0);
    (void)local_1017238;
    if (0) goto loop_continue_1443;
    if (0) goto loop_break_1443;
    for (;;) {
    loop_continue_1443: ;
    int64_t v1444 = (local_1017238 < local_1016915);
    if (v1444 == 0) break;
    int64_t v1454;
    if ((gubid_error = gubid_fn_1001665(p0, local_1016338, local_1017238, &v1454))) goto function_error_1016289;
    int64_t v1455;
    if ((gubid_error = gubid_fn_1001665(p0, local_1016907, local_1017238, &v1455))) goto function_error_1016289;
    int64_t v1456;
    if ((gubid_error = gubid_remainder(local_1017235, INT64_C(8), &v1456))) goto function_error_1016289;
    int64_t v1457;
    if ((gubid_error = gubid_fn_1015724(v1456, &v1457))) goto function_error_1016289;
    int64_t v1458;
    if ((gubid_error = gubid_fn_1012986(p0, v1454, v1455, v1457, p2, p3, p4, p5, &v1458))) goto function_error_1016289;
    int64_t v1459;
    if ((gubid_error = gubid_fn_1001245(local_1016927, v1458, &v1459))) goto function_error_1016289;
    (void)(v1459);
    gubid_bytes v1460;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v1460))) goto function_error_1016289;
    int64_t v1461;
    if ((gubid_error = gubid_fn_1001154(local_1016927, v1460, &v1461))) goto function_error_1016289;
    (void)(v1461);
    int64_t v1462;
    if ((gubid_error = gubid_divide(local_1017235, INT64_C(8), &v1462))) goto function_error_1016289;
    local_1017235 = v1462;
    (void)local_1017235;
    int64_t v1463;
    if ((gubid_error = gubid_add(local_1017238, INT64_C(1), &v1463))) goto function_error_1016289;
    local_1017238 = v1463;
    (void)local_1017238;
    }
    loop_break_1443: ;
    int64_t v1490;
    if ((gubid_error = gubid_fn_1015972(p0, local_1016408, local_1016416, INT64_C(1), local_1016939, &v1490))) goto function_error_1016289;
    (void)(v1490);
    int64_t v1514;
    if ((gubid_error = gubid_fn_1005238(p0, local_1016927, p3, local_1017143, &v1514))) goto function_error_1016289;
    int64_t local_1017351 = v1514;
    (void)local_1017351;
    int64_t v1515;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), local_1017143, &v1515))) goto function_error_1016289;
    (void)(v1515);
    *result = local_1017351;
    return 0;
    function_error_1016289: return gubid_error;
}

static int64_t gubid_fn_1017365(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1017365;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v898 = (p2 < INT64_C(101));
    if (v898 != 0) {
    } else {
    int64_t v899;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\143\171\143\154\151\143\040\157\162\040\164\157\157\040\144\145\145\160\040\145\170\143\145\160\164\151\157\156\040\164\171\160\145\040\150\151\145\162\141\162\143\150\171", 43}), &v899))) goto function_error_1017365;
    (void)(v899);
    }
    int64_t v900;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(312), &v900))) goto function_error_1017365;
    int64_t v901 = (v900 != 0);
    if (v901) {
    int64_t v902 = (INT64_C(999999) < p1);
    v901 = (v902 != 0);
    }
    int64_t v903 = (v901 == 0);
    if (v903 != 0) {
    } else {
    int64_t v904;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\163\145\162\040\145\170\143\145\160\164\151\157\156\040\164\171\160\145\163\040\143\141\156\156\157\164\040\143\162\157\163\163\040\154\151\142\162\141\162\171\040\142\157\165\156\144\141\162\151\145\163", 52}), &v904))) goto function_error_1017365;
    (void)(v904);
    }
    int64_t v905;
    if ((gubid_error = gubid_fn_1002429(p0, p1, INT64_C(19), &v905))) goto function_error_1017365;
    (void)(v905);
    int64_t v906;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(216), &v906))) goto function_error_1017365;
    int64_t local_1017444 = v906;
    (void)local_1017444;
    int64_t v907;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v907))) goto function_error_1017365;
    int64_t local_1017452 = v907;
    (void)local_1017452;
    int64_t v908 = (p1 < INT64_C(1000000));
    if (v908 != 0) {
    int64_t v909;
    if ((gubid_error = gubid_lib_7_fn_19(local_1017444, p1, &v909))) goto function_error_1017365;
    if (v909 != 0) {
    } else {
    int64_t v910;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\040\162\145\163\145\162\166\145\144\040\111\104\040\151\163\040\165\163\145\144\040\151\156\143\157\162\162\145\143\164\154\171", 33}), &v910))) goto function_error_1017365;
    (void)(v910);
    }
    int64_t v911 = (local_1017452 == INT64_C(0));
    if (v911 != 0) {
    } else {
    int64_t v912;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\145\144\147\145\040\163\150\141\160\145", 22}), &v912))) goto function_error_1017365;
    (void)(v912);
    }
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v913 = (local_1017452 < INT64_C(2));
    if (v913 != 0) {
    } else {
    int64_t v914;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\145\170\143\145\160\164\151\157\156\040\164\171\160\145\163\040\163\165\160\160\157\162\164\040\141\164\040\155\157\163\164\040\157\156\145\040\160\141\162\145\156\164", 42}), &v914))) goto function_error_1017365;
    (void)(v914);
    }
    int64_t local_1017529 = INT64_C(6);
    (void)local_1017529;
    if (local_1017452 != 0) {
    int64_t v915;
    if ((gubid_error = gubid_fn_1002503(p0, p1, INT64_C(0), INT64_C(2), &v915))) goto function_error_1017365;
    (void)(v915);
    int64_t v916;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v916))) goto function_error_1017365;
    local_1017529 = v916;
    (void)local_1017529;
    } else {
    }
    int64_t v917 = (local_1017529 < INT64_C(1000000));
    int64_t v918 = (v917 != 0);
    if (v918) {
    int64_t v919;
    if ((gubid_error = gubid_lib_7_fn_19(local_1017444, local_1017529, &v919))) goto function_error_1017365;
    v918 = (v919 != 0);
    }
    if (v918 != 0) {
    int64_t v920;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v920))) goto function_error_1017365;
    int64_t v921;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v921))) goto function_error_1017365;
    int64_t v922;
    if ((gubid_error = gubid_fn_1000824(v920, v921, INT64_C(2), local_1017529, &v922))) goto function_error_1017365;
    int64_t v923 = (INT64_C(0) < v922);
    if (v923 != 0) {
    int64_t v924;
    if ((gubid_error = gubid_add(p2, INT64_C(1), &v924))) goto function_error_1017365;
    int64_t v925;
    if ((gubid_error = gubid_fn_1017365(p0, local_1017529, v924, &v925))) goto function_error_1017365;
    (void)(v925);
    } else {
    }
    } else {
    int64_t v926;
    if ((gubid_error = gubid_add(p2, INT64_C(1), &v926))) goto function_error_1017365;
    int64_t v927;
    if ((gubid_error = gubid_fn_1017365(p0, local_1017529, v926, &v927))) goto function_error_1017365;
    (void)(v927);
    }
    int64_t v928;
    if ((gubid_error = gubid_lib_7_fn_21(local_1017444, p1, &v928))) goto function_error_1017365;
    int64_t local_1017645 = v928;
    (void)local_1017645;
    int64_t local_1017648 = INT64_C(0);
    (void)local_1017648;
    int64_t v929;
    if ((gubid_error = gubid_lib_7_fn_2(local_1017444, &v929))) goto function_error_1017365;
    int64_t v930 = (local_1017645 < v929);
    if (v930 != 0) {
    int64_t v931;
    if ((gubid_error = gubid_lib_7_fn_3(local_1017444, local_1017645, &v931))) goto function_error_1017365;
    int64_t v932 = (v931 == p1);
    local_1017648 = v932;
    (void)local_1017648;
    } else {
    }
    int64_t v933 = (local_1017648 == 0);
    if (v933 != 0) {
    int64_t v934;
    if ((gubid_error = gubid_lib_7_fn_12(local_1017444, local_1017645, p1, &v934))) goto function_error_1017365;
    (void)(v934);
    int64_t v935;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(224), &v935))) goto function_error_1017365;
    int64_t v936;
    if ((gubid_error = gubid_lib_7_fn_12(v935, local_1017645, local_1017529, &v936))) goto function_error_1017365;
    (void)(v936);
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1017365: return gubid_error;
}

static int64_t gubid_fn_1017714(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1017714;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    int64_t v895;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(32), INT64_C(1), INT64_C(2), INT64_C(0), &v895))) goto function_error_1017714;
    (void)(v895);
    int64_t v896;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v896))) goto function_error_1017714;
    int64_t local_1017753 = v896;
    (void)local_1017753;
    int64_t v897;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v897))) goto function_error_1017714;
    int64_t local_1017763 = v897;
    (void)local_1017763;
    int64_t v937;
    if ((gubid_error = gubid_fn_1017365(p0, local_1017763, INT64_C(0), &v937))) goto function_error_1017714;
    (void)(v937);
    int64_t v938;
    if ((gubid_error = gubid_fn_1013585(p0, local_1017753, p2, p3, p4, p5, &v938))) goto function_error_1017714;
    int64_t local_1017787 = v938;
    (void)local_1017787;
    int64_t v939;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v939))) goto function_error_1017714;
    int64_t v940 = (v939 == INT64_C(1));
    if (v940 != 0) {
    } else {
    int64_t v941;
    if ((gubid_error = gubid_fn_1001036(local_1017753, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\157\156\144\151\164\151\157\156\040\155\165\163\164\040\142\145\040\151\156\164\066\064", 27}), &v941))) goto function_error_1017714;
    (void)(v941);
    }
    gubid_bytes v942;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050\041\050", 10}), &v942))) goto function_error_1017714;
    int64_t v943;
    if ((gubid_error = gubid_fn_1001154(p3, v942, &v943))) goto function_error_1017714;
    (void)(v943);
    int64_t v949;
    if ((gubid_error = gubid_fn_1001245(p3, local_1017787, &v949))) goto function_error_1017714;
    (void)(v949);
    gubid_bytes v950;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051\040\173\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\111\116\124\066\064\137\103\050", 27}), &v950))) goto function_error_1017714;
    int64_t v951;
    if ((gubid_error = gubid_fn_1001154(p3, v950, &v951))) goto function_error_1017714;
    (void)(v951);
    gubid_text v952;
    if ((gubid_error = gubid_lib_84_fn_6(local_1017763, &v952))) goto function_error_1017714;
    gubid_bytes v953;
    if ((gubid_error = gubid_lib_3_fn_10(v952, &v953))) goto function_error_1017714;
    int64_t v954;
    if ((gubid_error = gubid_fn_1001154(p3, v953, &v954))) goto function_error_1017714;
    (void)(v954);
    gubid_bytes v955;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\040", 3}), &v955))) goto function_error_1017714;
    int64_t v956;
    if ((gubid_error = gubid_fn_1001154(p3, v955, &v956))) goto function_error_1017714;
    (void)(v956);
    int64_t v992;
    if ((gubid_error = gubid_fn_1005160(p0, p3, &v992))) goto function_error_1017714;
    (void)(v992);
    gubid_bytes v993;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040\175\012", 4}), &v993))) goto function_error_1017714;
    int64_t v994;
    if ((gubid_error = gubid_fn_1001154(p3, v993, &v994))) goto function_error_1017714;
    (void)(v994);
    int64_t v995;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), INT64_C(1), &v995))) goto function_error_1017714;
    (void)(v995);
    int64_t v996;
    if ((gubid_error = gubid_fn_1001299(&v996))) goto function_error_1017714;
    int64_t local_1017883 = v996;
    (void)local_1017883;
    gubid_bytes v997;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\111\116\124\066\064\137\103\050\060\051", 10}), &v997))) goto function_error_1017714;
    int64_t v998;
    if ((gubid_error = gubid_fn_1001154(local_1017883, v997, &v998))) goto function_error_1017714;
    (void)(v998);
    *result = local_1017883;
    return 0;
    function_error_1017714: return gubid_error;
}

static int64_t gubid_fn_1017898(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1017898;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    int64_t v1002;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(20), INT64_C(2), INT64_C(2), INT64_C(0), &v1002))) goto function_error_1017898;
    (void)(v1002);
    int64_t v1003;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v1003))) goto function_error_1017898;
    int64_t local_1017937 = v1003;
    (void)local_1017937;
    int64_t v1004;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v1004))) goto function_error_1017898;
    int64_t local_1017947 = v1004;
    (void)local_1017947;
    int64_t v1005;
    if ((gubid_error = gubid_fn_1017365(p0, local_1017937, INT64_C(0), &v1005))) goto function_error_1017898;
    (void)(v1005);
    int64_t v1006;
    if ((gubid_error = gubid_fn_1003551(local_1017947, &v1006))) goto function_error_1017898;
    if (v1006 != 0) {
    } else {
    int64_t v1007;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\164\171\160\145\040\151\163\040\156\157\164\040\163\165\160\160\157\162\164\145\144\040\171\145\164", 30}), &v1007))) goto function_error_1017898;
    (void)(v1007);
    }
    int64_t v1008;
    if ((gubid_error = gubid_fn_1002624(p0, local_1017947, INT64_C(1), INT64_C(0), INT64_C(0), INT64_C(0), &v1008))) goto function_error_1017898;
    (void)(v1008);
    gubid_bytes v1009;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\111\116\124\066\064\137\103\050", 26}), &v1009))) goto function_error_1017898;
    int64_t v1010;
    if ((gubid_error = gubid_fn_1001154(p3, v1009, &v1010))) goto function_error_1017898;
    (void)(v1010);
    gubid_text v1011;
    if ((gubid_error = gubid_lib_84_fn_6(local_1017937, &v1011))) goto function_error_1017898;
    gubid_bytes v1012;
    if ((gubid_error = gubid_lib_3_fn_10(v1011, &v1012))) goto function_error_1017898;
    int64_t v1013;
    if ((gubid_error = gubid_fn_1001154(p3, v1012, &v1013))) goto function_error_1017898;
    (void)(v1013);
    gubid_bytes v1014;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\040", 3}), &v1014))) goto function_error_1017898;
    int64_t v1015;
    if ((gubid_error = gubid_fn_1001154(p3, v1014, &v1015))) goto function_error_1017898;
    (void)(v1015);
    int64_t v1016;
    if ((gubid_error = gubid_fn_1005160(p0, p3, &v1016))) goto function_error_1017898;
    (void)(v1016);
    gubid_bytes v1017;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1017))) goto function_error_1017898;
    int64_t v1018;
    if ((gubid_error = gubid_fn_1001154(p3, v1017, &v1018))) goto function_error_1017898;
    (void)(v1018);
    int64_t v1019;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), local_1017947, &v1019))) goto function_error_1017898;
    (void)(v1019);
    int64_t v1020 = (local_1017947 == INT64_C(1));
    if (v1020 != 0) {
    int64_t v1021;
    if ((gubid_error = gubid_fn_1001299(&v1021))) goto function_error_1017898;
    int64_t local_1018056 = v1021;
    (void)local_1018056;
    gubid_bytes v1022;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\111\116\124\066\064\137\103\050\060\051", 10}), &v1022))) goto function_error_1017898;
    int64_t v1023;
    if ((gubid_error = gubid_fn_1001154(local_1018056, v1022, &v1023))) goto function_error_1017898;
    (void)(v1023);
    *result = local_1018056;
    return 0;
    } else {
    }
    int64_t v1024;
    if ((gubid_error = gubid_fn_1001299(&v1024))) goto function_error_1017898;
    int64_t local_1018073 = v1024;
    (void)local_1018073;
    gubid_bytes v1025;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050\050", 2}), &v1025))) goto function_error_1017898;
    int64_t v1026;
    if ((gubid_error = gubid_fn_1001154(local_1018073, v1025, &v1026))) goto function_error_1017898;
    (void)(v1026);
    int64_t v1027;
    if ((gubid_error = gubid_fn_1003715(local_1018073, local_1017947, &v1027))) goto function_error_1017898;
    (void)(v1027);
    gubid_bytes v1028;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\173\116\125\114\114\054\040\060\175\051", 11}), &v1028))) goto function_error_1017898;
    int64_t v1029;
    if ((gubid_error = gubid_fn_1001154(local_1018073, v1028, &v1029))) goto function_error_1017898;
    (void)(v1029);
    *result = local_1018073;
    return 0;
    function_error_1017898: return gubid_error;
}

static int64_t gubid_fn_1018103(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1018103;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    int64_t v1033;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(21), INT64_C(1), INT64_C(1), INT64_C(1), &v1033))) goto function_error_1018103;
    (void)(v1033);
    int64_t v1034;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v1034))) goto function_error_1018103;
    int64_t local_1018142 = v1034;
    (void)local_1018142;
    int64_t v1035;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v1035))) goto function_error_1018103;
    int64_t local_1018152 = v1035;
    (void)local_1018152;
    int64_t v1036;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(2), &v1036))) goto function_error_1018103;
    int64_t local_1018162 = v1036;
    (void)local_1018162;
    int64_t v1037;
    if ((gubid_error = gubid_fn_1002764(p0, local_1018152, INT64_C(22), &v1037))) goto function_error_1018103;
    int64_t local_1018172 = v1037;
    (void)local_1018172;
    if (local_1018172 != 0) {
    } else {
    int64_t v1038;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\162\171\040\162\145\161\165\151\162\145\163\040\141\164\040\154\145\141\163\164\040\157\156\145\040\143\141\164\143\150\040\143\154\141\165\163\145", 38}), &v1038))) goto function_error_1018103;
    (void)(v1038);
    }
    int64_t v1042;
    if ((gubid_error = gubid_fn_1004827(p0, &v1042))) goto function_error_1018103;
    int64_t local_1018192 = v1042;
    (void)local_1018192;
    int64_t v1043;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(128), &v1043))) goto function_error_1018103;
    int64_t local_1018200 = v1043;
    (void)local_1018200;
    int64_t v1044;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(136), &v1044))) goto function_error_1018103;
    int64_t local_1018208 = v1044;
    (void)local_1018208;
    int64_t v1045;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(1), local_1018192, &v1045))) goto function_error_1018103;
    (void)(v1045);
    int64_t v1046;
    if ((gubid_error = gubid_fn_1001299(&v1046))) goto function_error_1018103;
    int64_t local_1018220 = v1046;
    (void)local_1018220;
    int64_t v1047;
    if ((gubid_error = gubid_fn_1013585(p0, local_1018142, p2, local_1018220, p4, p5, &v1047))) goto function_error_1018103;
    int64_t local_1018236 = v1047;
    (void)local_1018236;
    int64_t v1048;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v1048))) goto function_error_1018103;
    int64_t local_1018244 = v1048;
    (void)local_1018244;
    gubid_bytes v1049;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v1049))) goto function_error_1018103;
    int64_t v1050;
    if ((gubid_error = gubid_fn_1001154(p3, v1049, &v1050))) goto function_error_1018103;
    (void)(v1050);
    int64_t v1051;
    if ((gubid_error = gubid_fn_1003715(p3, local_1018244, &v1051))) goto function_error_1018103;
    (void)(v1051);
    gubid_bytes v1052;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\166", 2}), &v1052))) goto function_error_1018103;
    int64_t v1053;
    if ((gubid_error = gubid_fn_1001154(p3, v1052, &v1053))) goto function_error_1018103;
    (void)(v1053);
    gubid_text v1054;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018192, &v1054))) goto function_error_1018103;
    gubid_bytes v1055;
    if ((gubid_error = gubid_lib_3_fn_10(v1054, &v1055))) goto function_error_1018103;
    int64_t v1056;
    if ((gubid_error = gubid_fn_1001154(p3, v1055, &v1056))) goto function_error_1018103;
    (void)(v1056);
    int64_t v1057 = (local_1018244 == INT64_C(1));
    int64_t v1058 = (v1057 != 0);
    if (!v1058) {
    int64_t v1059;
    if ((gubid_error = gubid_fn_1003615(local_1018244, &v1059))) goto function_error_1018103;
    v1058 = (v1059 != 0);
    }
    if (v1058 != 0) {
    gubid_bytes v1060;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\060", 4}), &v1060))) goto function_error_1018103;
    int64_t v1061;
    if ((gubid_error = gubid_fn_1001154(p3, v1060, &v1061))) goto function_error_1018103;
    (void)(v1061);
    } else {
    int64_t v1062;
    if ((gubid_error = gubid_fn_1003694(local_1018244, &v1062))) goto function_error_1018103;
    int64_t v1063 = (v1062 == 0);
    if (v1063 != 0) {
    gubid_bytes v1064;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\173\116\125\114\114\054\040\060\175", 12}), &v1064))) goto function_error_1018103;
    int64_t v1065;
    if ((gubid_error = gubid_fn_1001154(p3, v1064, &v1065))) goto function_error_1018103;
    (void)(v1065);
    } else {
    }
    }
    gubid_bytes v1066;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040\151\146\040\050\060\051\040\147\157\164\157\040\143\141\164\143\150\137", 20}), &v1066))) goto function_error_1018103;
    int64_t v1067;
    if ((gubid_error = gubid_fn_1001154(p3, v1066, &v1067))) goto function_error_1018103;
    (void)(v1067);
    gubid_text v1068;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018192, &v1068))) goto function_error_1018103;
    gubid_bytes v1069;
    if ((gubid_error = gubid_lib_3_fn_10(v1068, &v1069))) goto function_error_1018103;
    int64_t v1070;
    if ((gubid_error = gubid_fn_1001154(p3, v1069, &v1070))) goto function_error_1018103;
    (void)(v1070);
    gubid_bytes v1071;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040\151\146\040\050\060\051\040\147\157\164\157\040\141\146\164\145\162\137\146\151\156\141\154\154\171\137", 28}), &v1071))) goto function_error_1018103;
    int64_t v1072;
    if ((gubid_error = gubid_fn_1001154(p3, v1071, &v1072))) goto function_error_1018103;
    (void)(v1072);
    gubid_text v1073;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018192, &v1073))) goto function_error_1018103;
    gubid_bytes v1074;
    if ((gubid_error = gubid_lib_3_fn_10(v1073, &v1074))) goto function_error_1018103;
    int64_t v1075;
    if ((gubid_error = gubid_fn_1001154(p3, v1074, &v1075))) goto function_error_1018103;
    (void)(v1075);
    gubid_bytes v1076;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1076))) goto function_error_1018103;
    int64_t v1077;
    if ((gubid_error = gubid_fn_1001154(p3, v1076, &v1077))) goto function_error_1018103;
    (void)(v1077);
    int64_t v1078;
    if ((gubid_error = gubid_fn_1001245(p3, local_1018220, &v1078))) goto function_error_1018103;
    (void)(v1078);
    gubid_bytes v1079;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\166", 5}), &v1079))) goto function_error_1018103;
    int64_t v1080;
    if ((gubid_error = gubid_fn_1001154(p3, v1079, &v1080))) goto function_error_1018103;
    (void)(v1080);
    gubid_text v1081;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018192, &v1081))) goto function_error_1018103;
    gubid_bytes v1082;
    if ((gubid_error = gubid_lib_3_fn_10(v1081, &v1082))) goto function_error_1018103;
    int64_t v1083;
    if ((gubid_error = gubid_fn_1001154(p3, v1082, &v1083))) goto function_error_1018103;
    (void)(v1083);
    gubid_bytes v1084;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1084))) goto function_error_1018103;
    int64_t v1085;
    if ((gubid_error = gubid_fn_1001154(p3, v1084, &v1085))) goto function_error_1018103;
    (void)(v1085);
    int64_t v1086;
    if ((gubid_error = gubid_fn_1001245(p3, local_1018236, &v1086))) goto function_error_1018103;
    (void)(v1086);
    gubid_bytes v1087;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\147\157\164\157\040\146\151\156\141\154\154\171\137", 19}), &v1087))) goto function_error_1018103;
    int64_t v1088;
    if ((gubid_error = gubid_fn_1001154(p3, v1087, &v1088))) goto function_error_1018103;
    (void)(v1088);
    gubid_text v1089;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018192, &v1089))) goto function_error_1018103;
    gubid_bytes v1090;
    if ((gubid_error = gubid_lib_3_fn_10(v1089, &v1090))) goto function_error_1018103;
    int64_t v1091;
    if ((gubid_error = gubid_fn_1001154(p3, v1090, &v1091))) goto function_error_1018103;
    (void)(v1091);
    gubid_bytes v1092;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\143\141\164\143\150\137", 12}), &v1092))) goto function_error_1018103;
    int64_t v1093;
    if ((gubid_error = gubid_fn_1001154(p3, v1092, &v1093))) goto function_error_1018103;
    (void)(v1093);
    gubid_text v1094;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018192, &v1094))) goto function_error_1018103;
    gubid_bytes v1095;
    if ((gubid_error = gubid_lib_3_fn_10(v1094, &v1095))) goto function_error_1018103;
    int64_t v1096;
    if ((gubid_error = gubid_fn_1001154(p3, v1095, &v1096))) goto function_error_1018103;
    (void)(v1096);
    gubid_bytes v1097;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012", 4}), &v1097))) goto function_error_1018103;
    int64_t v1098;
    if ((gubid_error = gubid_fn_1001154(p3, v1097, &v1098))) goto function_error_1018103;
    (void)(v1098);
    int64_t v1099;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(208), INT64_C(1), &v1099))) goto function_error_1018103;
    (void)(v1099);
    int64_t local_1018488 = INT64_C(0);
    (void)local_1018488;
    if (0) goto loop_continue_1100;
    if (0) goto loop_break_1100;
    for (;;) {
    loop_continue_1100: ;
    int64_t v1101 = (local_1018488 < local_1018172);
    if (v1101 == 0) break;
    int64_t v1102;
    if ((gubid_error = gubid_fn_1001665(p0, local_1018152, local_1018488, &v1102))) goto function_error_1018103;
    int64_t local_1018519 = v1102;
    (void)local_1018519;
    int64_t v1103;
    if ((gubid_error = gubid_fn_1002624(p0, local_1018519, INT64_C(23), INT64_C(2), INT64_C(1), INT64_C(0), &v1103))) goto function_error_1018103;
    (void)(v1103);
    int64_t v1104;
    if ((gubid_error = gubid_fn_1001665(p0, local_1018519, INT64_C(0), &v1104))) goto function_error_1018103;
    int64_t local_1018543 = v1104;
    (void)local_1018543;
    int64_t v1105;
    if ((gubid_error = gubid_fn_1001665(p0, local_1018519, INT64_C(1), &v1105))) goto function_error_1018103;
    int64_t local_1018553 = v1105;
    (void)local_1018553;
    int64_t v1106;
    if ((gubid_error = gubid_fn_1017365(p0, local_1018543, INT64_C(0), &v1106))) goto function_error_1018103;
    (void)(v1106);
    gubid_bytes v1107;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050\147\165\142\151\144\137\151\163\137\141\050\147\165\142\151\144\137\145\162\162\157\162\054\040\111\116\124\066\064\137\103\050", 40}), &v1107))) goto function_error_1018103;
    int64_t v1108;
    if ((gubid_error = gubid_fn_1001154(p3, v1107, &v1108))) goto function_error_1018103;
    (void)(v1108);
    gubid_text v1109;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018543, &v1109))) goto function_error_1018103;
    gubid_bytes v1110;
    if ((gubid_error = gubid_lib_3_fn_10(v1109, &v1110))) goto function_error_1018103;
    int64_t v1111;
    if ((gubid_error = gubid_fn_1001154(p3, v1110, &v1111))) goto function_error_1018103;
    (void)(v1111);
    gubid_bytes v1112;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051\051\040\173\012\040\040\040\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\060\073\012", 27}), &v1112))) goto function_error_1018103;
    int64_t v1113;
    if ((gubid_error = gubid_fn_1001154(p3, v1112, &v1113))) goto function_error_1018103;
    (void)(v1113);
    int64_t v1114;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(2), local_1018192, &v1114))) goto function_error_1018103;
    (void)(v1114);
    int64_t v1115;
    if ((gubid_error = gubid_fn_1013585(p0, local_1018553, p2, p3, p4, p5, &v1115))) goto function_error_1018103;
    int64_t local_1018615 = v1115;
    (void)local_1018615;
    int64_t v1116;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v1116))) goto function_error_1018103;
    int64_t v1117 = (v1116 == local_1018244);
    if (v1117 != 0) {
    } else {
    int64_t v1118;
    if ((gubid_error = gubid_fn_1001036(local_1018553, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\141\164\143\150\040\162\145\163\165\154\164\040\164\171\160\145\040\144\157\145\163\040\156\157\164\040\155\141\164\143\150", 36}), &v1118))) goto function_error_1018103;
    (void)(v1118);
    }
    gubid_bytes v1119;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\166", 5}), &v1119))) goto function_error_1018103;
    int64_t v1120;
    if ((gubid_error = gubid_fn_1001154(p3, v1119, &v1120))) goto function_error_1018103;
    (void)(v1120);
    gubid_text v1121;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018192, &v1121))) goto function_error_1018103;
    gubid_bytes v1122;
    if ((gubid_error = gubid_lib_3_fn_10(v1121, &v1122))) goto function_error_1018103;
    int64_t v1123;
    if ((gubid_error = gubid_fn_1001154(p3, v1122, &v1123))) goto function_error_1018103;
    (void)(v1123);
    gubid_bytes v1124;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1124))) goto function_error_1018103;
    int64_t v1125;
    if ((gubid_error = gubid_fn_1001154(p3, v1124, &v1125))) goto function_error_1018103;
    (void)(v1125);
    int64_t v1126;
    if ((gubid_error = gubid_fn_1001245(p3, local_1018615, &v1126))) goto function_error_1018103;
    (void)(v1126);
    gubid_bytes v1127;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\147\157\164\157\040\146\151\156\141\154\154\171\137", 19}), &v1127))) goto function_error_1018103;
    int64_t v1128;
    if ((gubid_error = gubid_fn_1001154(p3, v1127, &v1128))) goto function_error_1018103;
    (void)(v1128);
    gubid_text v1129;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018192, &v1129))) goto function_error_1018103;
    gubid_bytes v1130;
    if ((gubid_error = gubid_lib_3_fn_10(v1129, &v1130))) goto function_error_1018103;
    int64_t v1131;
    if ((gubid_error = gubid_fn_1001154(p3, v1130, &v1131))) goto function_error_1018103;
    (void)(v1131);
    gubid_bytes v1132;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\175\012", 8}), &v1132))) goto function_error_1018103;
    int64_t v1133;
    if ((gubid_error = gubid_fn_1001154(p3, v1132, &v1133))) goto function_error_1018103;
    (void)(v1133);
    int64_t v1134;
    if ((gubid_error = gubid_add(local_1018488, INT64_C(1), &v1134))) goto function_error_1018103;
    local_1018488 = v1134;
    (void)local_1018488;
    }
    loop_break_1100: ;
    gubid_bytes v1135;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\146\151\156\141\154\154\171\137", 12}), &v1135))) goto function_error_1018103;
    int64_t v1136;
    if ((gubid_error = gubid_fn_1001154(p3, v1135, &v1136))) goto function_error_1018103;
    (void)(v1136);
    gubid_text v1137;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018192, &v1137))) goto function_error_1018103;
    gubid_bytes v1138;
    if ((gubid_error = gubid_lib_3_fn_10(v1137, &v1138))) goto function_error_1018103;
    int64_t v1139;
    if ((gubid_error = gubid_fn_1001154(p3, v1138, &v1139))) goto function_error_1018103;
    (void)(v1139);
    gubid_bytes v1140;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\151\156\164\066\064\137\164\040\160\162\145\166\151\157\165\163\137", 25}), &v1140))) goto function_error_1018103;
    int64_t v1141;
    if ((gubid_error = gubid_fn_1001154(p3, v1140, &v1141))) goto function_error_1018103;
    (void)(v1141);
    gubid_text v1142;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018192, &v1142))) goto function_error_1018103;
    gubid_bytes v1143;
    if ((gubid_error = gubid_lib_3_fn_10(v1142, &v1143))) goto function_error_1018103;
    int64_t v1144;
    if ((gubid_error = gubid_fn_1001154(p3, v1143, &v1144))) goto function_error_1018103;
    (void)(v1144);
    gubid_bytes v1145;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\147\165\142\151\144\137\145\162\162\157\162\073\012\040\040\040\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\060\073\012", 37}), &v1145))) goto function_error_1018103;
    int64_t v1146;
    if ((gubid_error = gubid_fn_1001154(p3, v1145, &v1146))) goto function_error_1018103;
    (void)(v1146);
    int64_t v1147;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(3), local_1018192, &v1147))) goto function_error_1018103;
    (void)(v1147);
    int64_t v1148;
    if ((gubid_error = gubid_fn_1013585(p0, local_1018162, p2, p3, p4, p5, &v1148))) goto function_error_1018103;
    int64_t local_1018787 = v1148;
    (void)local_1018787;
    gubid_bytes v1149;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\050\166\157\151\144\051\050", 11}), &v1149))) goto function_error_1018103;
    int64_t v1150;
    if ((gubid_error = gubid_fn_1001154(p3, v1149, &v1150))) goto function_error_1018103;
    (void)(v1150);
    int64_t v1151;
    if ((gubid_error = gubid_fn_1001245(p3, local_1018787, &v1151))) goto function_error_1018103;
    (void)(v1151);
    gubid_bytes v1152;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\012\040\040\040\040\141\146\164\145\162\137\146\151\156\141\154\154\171\137", 21}), &v1152))) goto function_error_1018103;
    int64_t v1153;
    if ((gubid_error = gubid_fn_1001154(p3, v1152, &v1153))) goto function_error_1018103;
    (void)(v1153);
    gubid_text v1154;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018192, &v1154))) goto function_error_1018103;
    gubid_bytes v1155;
    if ((gubid_error = gubid_lib_3_fn_10(v1154, &v1155))) goto function_error_1018103;
    int64_t v1156;
    if ((gubid_error = gubid_fn_1001154(p3, v1155, &v1156))) goto function_error_1018103;
    (void)(v1156);
    gubid_bytes v1157;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\151\146\040\050\041\147\165\142\151\144\137\145\162\162\157\162\051\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\160\162\145\166\151\157\165\163\137", 49}), &v1157))) goto function_error_1018103;
    int64_t v1158;
    if ((gubid_error = gubid_fn_1001154(p3, v1157, &v1158))) goto function_error_1018103;
    (void)(v1158);
    gubid_text v1159;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018192, &v1159))) goto function_error_1018103;
    gubid_bytes v1160;
    if ((gubid_error = gubid_lib_3_fn_10(v1159, &v1160))) goto function_error_1018103;
    int64_t v1161;
    if ((gubid_error = gubid_fn_1001154(p3, v1160, &v1161))) goto function_error_1018103;
    (void)(v1161);
    gubid_bytes v1162;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\147\165\142\151\144\137\145\162\162\157\162\051\040\147\157\164\157\040", 28}), &v1162))) goto function_error_1018103;
    int64_t v1163;
    if ((gubid_error = gubid_fn_1001154(p3, v1162, &v1163))) goto function_error_1018103;
    (void)(v1163);
    int64_t v1164;
    if ((gubid_error = gubid_fn_1004932(p3, local_1018200, local_1018208, &v1164))) goto function_error_1018103;
    (void)(v1164);
    gubid_bytes v1165;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1165))) goto function_error_1018103;
    int64_t v1166;
    if ((gubid_error = gubid_fn_1001154(p3, v1165, &v1166))) goto function_error_1018103;
    (void)(v1166);
    int64_t v1167;
    if ((gubid_error = gubid_fn_1005204(p0, local_1018200, local_1018208, &v1167))) goto function_error_1018103;
    (void)(v1167);
    int64_t v1168;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), local_1018244, &v1168))) goto function_error_1018103;
    (void)(v1168);
    int64_t v1169;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1018192, &v1169))) goto function_error_1018103;
    *result = v1169;
    return 0;
    function_error_1018103: return gubid_error;
}

static int64_t gubid_fn_1018897(int64_t p0, int64_t p1, gubid_text p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1018897;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v2382 = (p1 == INT64_C(0));
    if (v2382 != 0) {
    gubid_bytes v2383;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\163\143\157\160\145\137", 6}), &v2383))) goto function_error_1018897;
    int64_t v2384;
    if ((gubid_error = gubid_fn_1001154(p0, v2383, &v2384))) goto function_error_1018897;
    (void)(v2384);
    } else {
    }
    int64_t v2385 = (p1 == INT64_C(1));
    if (v2385 != 0) {
    gubid_bytes v2386;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\163\164\141\164\145\155\145\156\164\137", 10}), &v2386))) goto function_error_1018897;
    int64_t v2387;
    if ((gubid_error = gubid_fn_1001154(p0, v2386, &v2387))) goto function_error_1018897;
    (void)(v2387);
    } else {
    }
    gubid_bytes v2388;
    if ((gubid_error = gubid_lib_3_fn_10(p2, &v2388))) goto function_error_1018897;
    int64_t v2389;
    if ((gubid_error = gubid_fn_1001154(p0, v2388, &v2389))) goto function_error_1018897;
    (void)(v2389);
    gubid_text v2390;
    if ((gubid_error = gubid_lib_84_fn_6(p3, &v2390))) goto function_error_1018897;
    gubid_bytes v2391;
    if ((gubid_error = gubid_lib_3_fn_10(v2390, &v2391))) goto function_error_1018897;
    int64_t v2392;
    if ((gubid_error = gubid_fn_1001154(p0, v2391, &v2392))) goto function_error_1018897;
    (void)(v2392);
    *result = INT64_C(0);
    return 0;
    function_error_1018897: return gubid_error;
}

static int64_t gubid_fn_1018981(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1018981;
    (void)p0;
    (void)p1;
    int64_t v2409 = (p1 == 0);
    if (v2409 != 0) {
    gubid_bytes v2410;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\162\145\164\165\162\156\040\060\073", 9}), &v2410))) goto function_error_1018981;
    int64_t v2411;
    if ((gubid_error = gubid_fn_1001154(p0, v2410, &v2411))) goto function_error_1018981;
    (void)(v2411);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2412;
    if ((gubid_error = gubid_remainder(p1, INT64_C(2), &v2412))) goto function_error_1018981;
    if (v2412 != 0) {
    gubid_bytes v2413;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\157\164\157\040\154\157\157\160\137\142\162\145\141\153\137", 16}), &v2413))) goto function_error_1018981;
    int64_t v2414;
    if ((gubid_error = gubid_fn_1001154(p0, v2413, &v2414))) goto function_error_1018981;
    (void)(v2414);
    } else {
    gubid_bytes v2415;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\157\164\157\040\154\157\157\160\137\143\157\156\164\151\156\165\145\137", 19}), &v2415))) goto function_error_1018981;
    int64_t v2416;
    if ((gubid_error = gubid_fn_1001154(p0, v2415, &v2416))) goto function_error_1018981;
    (void)(v2416);
    }
    int64_t v2417;
    if ((gubid_error = gubid_subtract(p1, INT64_C(1), &v2417))) goto function_error_1018981;
    int64_t v2418;
    if ((gubid_error = gubid_divide(v2417, INT64_C(2), &v2418))) goto function_error_1018981;
    gubid_text v2419;
    if ((gubid_error = gubid_lib_84_fn_6(v2418, &v2419))) goto function_error_1018981;
    gubid_bytes v2420;
    if ((gubid_error = gubid_lib_3_fn_10(v2419, &v2420))) goto function_error_1018981;
    int64_t v2421;
    if ((gubid_error = gubid_fn_1001154(p0, v2420, &v2421))) goto function_error_1018981;
    (void)(v2421);
    gubid_bytes v2422;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073", 1}), &v2422))) goto function_error_1018981;
    int64_t v2423;
    if ((gubid_error = gubid_fn_1001154(p0, v2422, &v2423))) goto function_error_1018981;
    (void)(v2423);
    *result = INT64_C(0);
    return 0;
    function_error_1018981: return gubid_error;
}

static int64_t gubid_fn_1019084(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1019084;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    gubid_bytes v2365;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v2365))) goto function_error_1019084;
    int64_t v2366;
    if ((gubid_error = gubid_fn_1001154(p1, v2365, &v2366))) goto function_error_1019084;
    (void)(v2366);
    int64_t v2367;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v2367))) goto function_error_1019084;
    int64_t v2368 = (p3 < v2367);
    if (v2368 != 0) {
    int64_t v2369;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(144), &v2369))) goto function_error_1019084;
    int64_t local_1019147 = v2369;
    (void)local_1019147;
    int64_t v2370;
    if ((gubid_error = gubid_multiply(p2, INT64_C(1000), &v2370))) goto function_error_1019084;
    int64_t v2371;
    if ((gubid_error = gubid_add(v2370, p3, &v2371))) goto function_error_1019084;
    int64_t local_1019160 = v2371;
    (void)local_1019160;
    int64_t v2372;
    if ((gubid_error = gubid_lib_7_fn_2(local_1019147, &v2372))) goto function_error_1019084;
    int64_t local_1019166 = v2372;
    (void)local_1019166;
    int64_t local_1019169 = INT64_C(0);
    (void)local_1019169;
    if (0) goto loop_continue_2373;
    if (0) goto loop_break_2373;
    for (;;) {
    loop_continue_2373: ;
    int64_t v2374;
    if ((gubid_error = gubid_lib_7_fn_2(local_1019147, &v2374))) goto function_error_1019084;
    int64_t v2375 = (local_1019169 < v2374);
    if (v2375 == 0) break;
    int64_t v2376;
    if ((gubid_error = gubid_lib_7_fn_3(local_1019147, local_1019169, &v2376))) goto function_error_1019084;
    int64_t v2377 = (v2376 == local_1019160);
    if (v2377 != 0) {
    local_1019166 = local_1019169;
    (void)local_1019166;
    } else {
    }
    int64_t v2378;
    if ((gubid_error = gubid_add(local_1019169, INT64_C(1), &v2378))) goto function_error_1019084;
    local_1019169 = v2378;
    (void)local_1019169;
    }
    loop_break_2373: ;
    int64_t v2379;
    if ((gubid_error = gubid_lib_7_fn_2(local_1019147, &v2379))) goto function_error_1019084;
    int64_t v2380 = (local_1019166 == v2379);
    if (v2380 != 0) {
    int64_t v2381;
    if ((gubid_error = gubid_lib_7_fn_5(local_1019147, local_1019160, &v2381))) goto function_error_1019084;
    (void)(v2381);
    } else {
    }
    int64_t v2393;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(160), &v2393))) goto function_error_1019084;
    int64_t v2394;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(168), &v2394))) goto function_error_1019084;
    int64_t v2395;
    if ((gubid_error = gubid_fn_1018897(p1, v2393, ((gubid_text){(const unsigned char *)"\146\154\157\167\137", 5}), v2394, &v2395))) goto function_error_1019084;
    (void)(v2395);
    gubid_bytes v2396;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v2396))) goto function_error_1019084;
    int64_t v2397;
    if ((gubid_error = gubid_fn_1001154(p1, v2396, &v2397))) goto function_error_1019084;
    (void)(v2397);
    int64_t v2398;
    if ((gubid_error = gubid_add(local_1019166, INT64_C(1), &v2398))) goto function_error_1019084;
    gubid_text v2399;
    if ((gubid_error = gubid_lib_84_fn_6(v2398, &v2399))) goto function_error_1019084;
    gubid_bytes v2400;
    if ((gubid_error = gubid_lib_3_fn_10(v2399, &v2400))) goto function_error_1019084;
    int64_t v2401;
    if ((gubid_error = gubid_fn_1001154(p1, v2400, &v2401))) goto function_error_1019084;
    (void)(v2401);
    gubid_bytes v2402;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040\147\157\164\157\040", 7}), &v2402))) goto function_error_1019084;
    int64_t v2403;
    if ((gubid_error = gubid_fn_1001154(p1, v2402, &v2403))) goto function_error_1019084;
    (void)(v2403);
    int64_t v2404;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(160), &v2404))) goto function_error_1019084;
    int64_t v2405;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(168), &v2405))) goto function_error_1019084;
    int64_t v2406;
    if ((gubid_error = gubid_fn_1018897(p1, v2404, ((gubid_text){(const unsigned char *)"\146\151\156\151\163\150\137", 7}), v2405, &v2406))) goto function_error_1019084;
    (void)(v2406);
    gubid_bytes v2407;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2407))) goto function_error_1019084;
    int64_t v2408;
    if ((gubid_error = gubid_fn_1001154(p1, v2407, &v2408))) goto function_error_1019084;
    (void)(v2408);
    } else {
    int64_t v2424;
    if ((gubid_error = gubid_fn_1018981(p1, p2, &v2424))) goto function_error_1019084;
    (void)(v2424);
    gubid_bytes v2425;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012", 1}), &v2425))) goto function_error_1019084;
    int64_t v2426;
    if ((gubid_error = gubid_fn_1001154(p1, v2425, &v2426))) goto function_error_1019084;
    (void)(v2426);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1019084: return gubid_error;
}

static int64_t gubid_fn_1019332(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1019332;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    gubid_bytes v2701;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012\040\040\040\040", 10}), &v2701))) goto function_error_1019332;
    int64_t v2702;
    if ((gubid_error = gubid_fn_1001154(p1, v2701, &v2702))) goto function_error_1019332;
    (void)(v2702);
    int64_t v2703;
    if ((gubid_error = gubid_fn_1004932(p1, p5, p3, &v2703))) goto function_error_1019332;
    (void)(v2703);
    gubid_bytes v2704;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\151\146\040\050\147\165\142\151\144\137\145\162\162\157\162\051\040", 25}), &v2704))) goto function_error_1019332;
    int64_t v2705;
    if ((gubid_error = gubid_fn_1001154(p1, v2704, &v2705))) goto function_error_1019332;
    (void)(v2705);
    gubid_bytes v2706;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\157\164\157\040", 5}), &v2706))) goto function_error_1019332;
    int64_t v2707;
    if ((gubid_error = gubid_fn_1001154(p1, v2706, &v2707))) goto function_error_1019332;
    (void)(v2707);
    int64_t v2708;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(128), &v2708))) goto function_error_1019332;
    int64_t v2709;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(136), &v2709))) goto function_error_1019332;
    int64_t v2710;
    if ((gubid_error = gubid_fn_1004932(p1, v2708, v2709, &v2710))) goto function_error_1019332;
    (void)(v2710);
    gubid_bytes v2711;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050", 10}), &v2711))) goto function_error_1019332;
    int64_t v2712;
    if ((gubid_error = gubid_fn_1001154(p1, v2711, &v2712))) goto function_error_1019332;
    (void)(v2712);
    int64_t v2713;
    if ((gubid_error = gubid_fn_1018897(p1, p2, ((gubid_text){(const unsigned char *)"\160\162\145\166\151\157\165\163\137\145\162\162\157\162\137", 15}), p3, &v2713))) goto function_error_1019332;
    (void)(v2713);
    gubid_bytes v2714;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\040\173\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040", 18}), &v2714))) goto function_error_1019332;
    int64_t v2715;
    if ((gubid_error = gubid_fn_1001154(p1, v2714, &v2715))) goto function_error_1019332;
    (void)(v2715);
    int64_t v2716;
    if ((gubid_error = gubid_fn_1018897(p1, p2, ((gubid_text){(const unsigned char *)"\160\162\145\166\151\157\165\163\137\145\162\162\157\162\137", 15}), p3, &v2716))) goto function_error_1019332;
    (void)(v2716);
    gubid_bytes v2717;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040", 2}), &v2717))) goto function_error_1019332;
    int64_t v2718;
    if ((gubid_error = gubid_fn_1001154(p1, v2717, &v2718))) goto function_error_1019332;
    (void)(v2718);
    gubid_bytes v2719;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\157\164\157\040", 5}), &v2719))) goto function_error_1019332;
    int64_t v2720;
    if ((gubid_error = gubid_fn_1001154(p1, v2719, &v2720))) goto function_error_1019332;
    (void)(v2720);
    int64_t v2721;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(128), &v2721))) goto function_error_1019332;
    int64_t v2722;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(136), &v2722))) goto function_error_1019332;
    int64_t v2723;
    if ((gubid_error = gubid_fn_1004932(p1, v2721, v2722, &v2723))) goto function_error_1019332;
    (void)(v2723);
    gubid_bytes v2724;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040\175\012\040\040\040\040\050\166\157\151\144\051", 14}), &v2724))) goto function_error_1019332;
    int64_t v2725;
    if ((gubid_error = gubid_fn_1001154(p1, v2724, &v2725))) goto function_error_1019332;
    (void)(v2725);
    int64_t v2726;
    if ((gubid_error = gubid_fn_1018897(p1, p2, ((gubid_text){(const unsigned char *)"\146\154\157\167\137", 5}), p3, &v2726))) goto function_error_1019332;
    (void)(v2726);
    gubid_bytes v2727;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2727))) goto function_error_1019332;
    int64_t v2728;
    if ((gubid_error = gubid_fn_1001154(p1, v2727, &v2728))) goto function_error_1019332;
    (void)(v2728);
    int64_t local_1019505 = INT64_C(0);
    (void)local_1019505;
    if (0) goto loop_continue_2729;
    if (0) goto loop_break_2729;
    for (;;) {
    loop_continue_2729: ;
    int64_t v2730;
    if ((gubid_error = gubid_lib_7_fn_2(p4, &v2730))) goto function_error_1019332;
    int64_t v2731 = (local_1019505 < v2730);
    if (v2731 == 0) break;
    int64_t v2732;
    if ((gubid_error = gubid_lib_7_fn_3(p4, local_1019505, &v2732))) goto function_error_1019332;
    int64_t local_1019537 = v2732;
    (void)local_1019537;
    gubid_bytes v2733;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050", 8}), &v2733))) goto function_error_1019332;
    int64_t v2734;
    if ((gubid_error = gubid_fn_1001154(p1, v2733, &v2734))) goto function_error_1019332;
    (void)(v2734);
    int64_t v2735;
    if ((gubid_error = gubid_fn_1018897(p1, p2, ((gubid_text){(const unsigned char *)"\146\154\157\167\137", 5}), p3, &v2735))) goto function_error_1019332;
    (void)(v2735);
    gubid_bytes v2736;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\075\040", 4}), &v2736))) goto function_error_1019332;
    int64_t v2737;
    if ((gubid_error = gubid_fn_1001154(p1, v2736, &v2737))) goto function_error_1019332;
    (void)(v2737);
    int64_t v2738;
    if ((gubid_error = gubid_add(local_1019505, INT64_C(1), &v2738))) goto function_error_1019332;
    gubid_text v2739;
    if ((gubid_error = gubid_lib_84_fn_6(v2738, &v2739))) goto function_error_1019332;
    gubid_bytes v2740;
    if ((gubid_error = gubid_lib_3_fn_10(v2739, &v2740))) goto function_error_1019332;
    int64_t v2741;
    if ((gubid_error = gubid_fn_1001154(p1, v2740, &v2741))) goto function_error_1019332;
    (void)(v2741);
    gubid_bytes v2742;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\040\173\012", 4}), &v2742))) goto function_error_1019332;
    int64_t v2743;
    if ((gubid_error = gubid_fn_1001154(p1, v2742, &v2743))) goto function_error_1019332;
    (void)(v2743);
    int64_t v2744;
    if ((gubid_error = gubid_divide(local_1019537, INT64_C(1000), &v2744))) goto function_error_1019332;
    int64_t v2745;
    if ((gubid_error = gubid_remainder(local_1019537, INT64_C(1000), &v2745))) goto function_error_1019332;
    int64_t v2746;
    if ((gubid_error = gubid_fn_1019084(p0, p1, v2744, v2745, &v2746))) goto function_error_1019332;
    (void)(v2746);
    gubid_bytes v2747;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012", 6}), &v2747))) goto function_error_1019332;
    int64_t v2748;
    if ((gubid_error = gubid_fn_1001154(p1, v2747, &v2748))) goto function_error_1019332;
    (void)(v2748);
    int64_t v2749;
    if ((gubid_error = gubid_add(local_1019505, INT64_C(1), &v2749))) goto function_error_1019332;
    local_1019505 = v2749;
    (void)local_1019505;
    }
    loop_break_2729: ;
    gubid_bytes v2750;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012", 6}), &v2750))) goto function_error_1019332;
    int64_t v2751;
    if ((gubid_error = gubid_fn_1001154(p1, v2750, &v2751))) goto function_error_1019332;
    (void)(v2751);
    int64_t v2752;
    if ((gubid_error = gubid_lib_7_fn_10(p4, &v2752))) goto function_error_1019332;
    (void)(v2752);
    *result = INT64_C(0);
    return 0;
    function_error_1019332: return gubid_error;
}

static int64_t gubid_fn_1019646(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1019646;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v879;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v879))) goto function_error_1019646;
    int64_t v880;
    if ((gubid_error = gubid_lib_7_fn_19(v879, p2, &v880))) goto function_error_1019646;
    if (v880 != 0) {
    } else {
    int64_t v881;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\166\141\162\151\141\142\154\145\040\151\163\040\157\165\164\040\157\146\040\163\143\157\160\145", 28}), &v881))) goto function_error_1019646;
    (void)(v881);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1019646: return gubid_error;
}

static int64_t gubid_fn_1019688(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1019688;
    (void)p0;
    (void)p1;
    int64_t v877;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(27), INT64_C(2), INT64_C(0), INT64_C(0), &v877))) goto function_error_1019688;
    (void)(v877);
    int64_t v878;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v878))) goto function_error_1019688;
    int64_t local_1019723 = v878;
    (void)local_1019723;
    int64_t v882;
    if ((gubid_error = gubid_fn_1019646(p0, p1, local_1019723, &v882))) goto function_error_1019688;
    (void)(v882);
    int64_t v883;
    if ((gubid_error = gubid_fn_1003527(p0, local_1019723, &v883))) goto function_error_1019688;
    int64_t v884;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), v883, &v884))) goto function_error_1019688;
    (void)(v884);
    int64_t v892;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\154\157\143\141\154\137", 6}), local_1019723, &v892))) goto function_error_1019688;
    *result = v892;
    return 0;
    function_error_1019688: return gubid_error;
}

static int64_t gubid_fn_1019755(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1019755;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    int64_t v767;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(25), INT64_C(1), INT64_C(1), INT64_C(0), &v767))) goto function_error_1019755;
    (void)(v767);
    int64_t v768;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v768))) goto function_error_1019755;
    int64_t local_1019793 = v768;
    (void)local_1019793;
    int64_t v769;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v769))) goto function_error_1019755;
    int64_t local_1019803 = v769;
    (void)local_1019803;
    int64_t v770;
    if ((gubid_error = gubid_fn_1002624(p0, local_1019793, INT64_C(24), INT64_C(2), INT64_C(0), INT64_C(0), &v770))) goto function_error_1019755;
    (void)(v770);
    int64_t v771;
    if ((gubid_error = gubid_fn_1004412(p0, local_1019793, &v771))) goto function_error_1019755;
    int64_t local_1019825 = v771;
    (void)local_1019825;
    int64_t v772;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(88), &v772))) goto function_error_1019755;
    int64_t v773;
    if ((gubid_error = gubid_lib_7_fn_19(v772, local_1019793, &v773))) goto function_error_1019755;
    int64_t v774 = (v773 == 0);
    if (v774 != 0) {
    } else {
    int64_t v775;
    if ((gubid_error = gubid_fn_1001036(local_1019793, ((gubid_text){(const unsigned char *)"\164\150\145\040\166\141\162\151\141\142\154\145\040\151\163\040\144\145\143\154\141\162\145\144\040\164\167\151\143\145", 30}), &v775))) goto function_error_1019755;
    (void)(v775);
    }
    int64_t v2288;
    if ((gubid_error = gubid_fn_1013585(p0, local_1019803, p2, p3, p4, INT64_C(0), &v2288))) goto function_error_1019755;
    int64_t local_1019868 = v2288;
    (void)local_1019868;
    int64_t v2289;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v2289))) goto function_error_1019755;
    int64_t v2290 = (v2289 == local_1019825);
    if (v2290 != 0) {
    } else {
    int64_t v2291;
    if ((gubid_error = gubid_fn_1001036(local_1019803, ((gubid_text){(const unsigned char *)"\164\150\145\040\151\156\151\164\151\141\154\040\166\141\154\165\145\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\164\171\160\145", 42}), &v2291))) goto function_error_1019755;
    (void)(v2291);
    }
    int64_t v2292;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(88), &v2292))) goto function_error_1019755;
    int64_t v2293;
    if ((gubid_error = gubid_lib_7_fn_5(v2292, local_1019793, &v2293))) goto function_error_1019755;
    (void)(v2293);
    int64_t v2294;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v2294))) goto function_error_1019755;
    int64_t v2295;
    if ((gubid_error = gubid_lib_7_fn_5(v2294, local_1019793, &v2295))) goto function_error_1019755;
    (void)(v2295);
    gubid_bytes v2296;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v2296))) goto function_error_1019755;
    int64_t v2297;
    if ((gubid_error = gubid_fn_1001154(p3, v2296, &v2297))) goto function_error_1019755;
    (void)(v2297);
    int64_t v2298;
    if ((gubid_error = gubid_fn_1003715(p3, local_1019825, &v2298))) goto function_error_1019755;
    (void)(v2298);
    gubid_bytes v2299;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040", 1}), &v2299))) goto function_error_1019755;
    int64_t v2300;
    if ((gubid_error = gubid_fn_1001154(p3, v2299, &v2300))) goto function_error_1019755;
    (void)(v2300);
    int64_t v2301;
    if ((gubid_error = gubid_fn_1004864(p3, ((gubid_text){(const unsigned char *)"\154\157\143\141\154\137", 6}), local_1019793, &v2301))) goto function_error_1019755;
    (void)(v2301);
    gubid_bytes v2302;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v2302))) goto function_error_1019755;
    int64_t v2303;
    if ((gubid_error = gubid_fn_1001154(p3, v2302, &v2303))) goto function_error_1019755;
    (void)(v2303);
    int64_t v2304;
    if ((gubid_error = gubid_fn_1001245(p3, local_1019868, &v2304))) goto function_error_1019755;
    (void)(v2304);
    gubid_bytes v2305;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2305))) goto function_error_1019755;
    int64_t v2306;
    if ((gubid_error = gubid_fn_1001154(p3, v2305, &v2306))) goto function_error_1019755;
    (void)(v2306);
    gubid_bytes v2307;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\050\166\157\151\144\051", 10}), &v2307))) goto function_error_1019755;
    int64_t v2308;
    if ((gubid_error = gubid_fn_1001154(p3, v2307, &v2308))) goto function_error_1019755;
    (void)(v2308);
    int64_t v2309;
    if ((gubid_error = gubid_fn_1004864(p3, ((gubid_text){(const unsigned char *)"\154\157\143\141\154\137", 6}), local_1019793, &v2309))) goto function_error_1019755;
    (void)(v2309);
    gubid_bytes v2310;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2310))) goto function_error_1019755;
    int64_t v2311;
    if ((gubid_error = gubid_fn_1001154(p3, v2310, &v2311))) goto function_error_1019755;
    (void)(v2311);
    *result = INT64_C(0);
    return 0;
    function_error_1019755: return gubid_error;
}

static int64_t gubid_fn_1020002(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1020002;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    int64_t v2314;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(26), INT64_C(2), INT64_C(1), INT64_C(0), &v2314))) goto function_error_1020002;
    (void)(v2314);
    int64_t v2315;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v2315))) goto function_error_1020002;
    int64_t local_1020040 = v2315;
    (void)local_1020040;
    int64_t v2316;
    if ((gubid_error = gubid_fn_1019646(p0, p1, local_1020040, &v2316))) goto function_error_1020002;
    (void)(v2316);
    int64_t v2317;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v2317))) goto function_error_1020002;
    int64_t v2318;
    if ((gubid_error = gubid_fn_1013585(p0, v2317, p2, p3, p4, INT64_C(0), &v2318))) goto function_error_1020002;
    int64_t local_1020071 = v2318;
    (void)local_1020071;
    int64_t v2319;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v2319))) goto function_error_1020002;
    int64_t v2320;
    if ((gubid_error = gubid_fn_1003527(p0, local_1020040, &v2320))) goto function_error_1020002;
    int64_t v2321 = (v2319 == v2320);
    if (v2321 != 0) {
    } else {
    int64_t v2322;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\166\141\154\165\145\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\164\171\160\145", 34}), &v2322))) goto function_error_1020002;
    (void)(v2322);
    }
    gubid_bytes v2323;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v2323))) goto function_error_1020002;
    int64_t v2324;
    if ((gubid_error = gubid_fn_1001154(p3, v2323, &v2324))) goto function_error_1020002;
    (void)(v2324);
    int64_t v2325;
    if ((gubid_error = gubid_fn_1004864(p3, ((gubid_text){(const unsigned char *)"\154\157\143\141\154\137", 6}), local_1020040, &v2325))) goto function_error_1020002;
    (void)(v2325);
    gubid_bytes v2326;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v2326))) goto function_error_1020002;
    int64_t v2327;
    if ((gubid_error = gubid_fn_1001154(p3, v2326, &v2327))) goto function_error_1020002;
    (void)(v2327);
    int64_t v2328;
    if ((gubid_error = gubid_fn_1001245(p3, local_1020071, &v2328))) goto function_error_1020002;
    (void)(v2328);
    gubid_bytes v2329;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2329))) goto function_error_1020002;
    int64_t v2330;
    if ((gubid_error = gubid_fn_1001154(p3, v2329, &v2330))) goto function_error_1020002;
    (void)(v2330);
    gubid_bytes v2331;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\050\166\157\151\144\051", 10}), &v2331))) goto function_error_1020002;
    int64_t v2332;
    if ((gubid_error = gubid_fn_1001154(p3, v2331, &v2332))) goto function_error_1020002;
    (void)(v2332);
    int64_t v2333;
    if ((gubid_error = gubid_fn_1004864(p3, ((gubid_text){(const unsigned char *)"\154\157\143\141\154\137", 6}), local_1020040, &v2333))) goto function_error_1020002;
    (void)(v2333);
    gubid_bytes v2334;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2334))) goto function_error_1020002;
    int64_t v2335;
    if ((gubid_error = gubid_fn_1001154(p3, v2334, &v2335))) goto function_error_1020002;
    (void)(v2335);
    *result = INT64_C(0);
    return 0;
    function_error_1020002: return gubid_error;
}

static int64_t gubid_fn_1020173(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t p9, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1020173;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    (void)p9;
    int64_t v747 = (p7 < INT64_C(101));
    if (v747 != 0) {
    } else {
    int64_t v748;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\142\154\157\143\153\040\156\145\163\164\151\156\147\040\145\170\143\145\145\144\163\040\164\150\145\040\154\151\155\151\164\040\157\146\040\061\060\060", 38}), &v748))) goto function_error_1020173;
    (void)(v748);
    }
    int64_t v749;
    if ((gubid_error = gubid_fn_1002764(p0, p1, INT64_C(4), &v749))) goto function_error_1020173;
    int64_t local_1020221 = v749;
    (void)local_1020221;
    if (p8 != 0) {
    int64_t v750 = (INT64_C(0) < local_1020221);
    if (v750 != 0) {
    } else {
    int64_t v751;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\146\165\156\143\164\151\157\156\040\142\157\144\171\040\151\163\040\145\155\160\164\171", 26}), &v751))) goto function_error_1020173;
    (void)(v751);
    }
    int64_t v752 = (local_1020221 == INT64_C(1));
    int64_t v753 = (v752 == 0);
    if (v753 != 0) {
    int64_t v754;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(5), &v754))) goto function_error_1020173;
    (void)(v754);
    } else {
    }
    int64_t v755;
    if ((gubid_error = gubid_subtract(local_1020221, INT64_C(1), &v755))) goto function_error_1020173;
    int64_t v756;
    if ((gubid_error = gubid_fn_1001665(p0, p1, v755, &v756))) goto function_error_1020173;
    int64_t local_1020287 = v756;
    (void)local_1020287;
    int64_t v757;
    if ((gubid_error = gubid_fn_1002624(p0, local_1020287, INT64_C(14), INT64_C(2), INT64_C(1), INT64_C(0), &v757))) goto function_error_1020173;
    (void)(v757);
    int64_t v758;
    if ((gubid_error = gubid_fn_1001665(p0, local_1020287, INT64_C(0), &v758))) goto function_error_1020173;
    int64_t v759 = (v758 == p5);
    if (v759 != 0) {
    } else {
    int64_t v760;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\142\154\157\143\153\040\155\165\163\164\040\145\156\144\040\167\151\164\150\040\151\164\163\040\146\165\156\143\164\151\157\156\047\163\040\162\145\164\165\162\156", 45}), &v760))) goto function_error_1020173;
    (void)(v760);
    }
    } else {
    }
    int64_t v761;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v761))) goto function_error_1020173;
    int64_t v762;
    if ((gubid_error = gubid_lib_7_fn_2(v761, &v762))) goto function_error_1020173;
    int64_t local_1020338 = v762;
    (void)local_1020338;
    int64_t local_1020341 = INT64_C(0);
    (void)local_1020341;
    if (0) goto loop_continue_763;
    if (0) goto loop_break_763;
    for (;;) {
    loop_continue_763: ;
    int64_t v764 = (local_1020341 < local_1020221);
    if (v764 == 0) break;
    int64_t v2885;
    if ((gubid_error = gubid_fn_1001665(p0, p1, local_1020341, &v2885))) goto function_error_1020173;
    int64_t v2886;
    if ((gubid_error = gubid_fn_1023152(p0, v2885, p2, p3, p4, p5, p6, p7, &v2886))) goto function_error_1020173;
    (void)(v2886);
    int64_t v2887;
    if ((gubid_error = gubid_add(local_1020341, INT64_C(1), &v2887))) goto function_error_1020173;
    local_1020341 = v2887;
    (void)local_1020341;
    }
    loop_break_763: ;
    int64_t v2888 = (p9 == 0);
    if (v2888 != 0) {
    int64_t v2889;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v2889))) goto function_error_1020173;
    int64_t v2890;
    if ((gubid_error = gubid_lib_7_fn_7(v2889, local_1020338, &v2890))) goto function_error_1020173;
    (void)(v2890);
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1020173: return gubid_error;
}

static int64_t gubid_fn_1020422(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1020422;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v1595;
    if ((gubid_error = gubid_fn_1002624(p0, p3, INT64_C(5), INT64_C(0), INT64_C(0), INT64_C(0), &v1595))) goto function_error_1020422;
    (void)(v1595);
    int64_t v1596;
    if ((gubid_error = gubid_fn_1001665(p0, p1, p2, &v1596))) goto function_error_1020422;
    int64_t local_1020459 = v1596;
    (void)local_1020459;
    int64_t v1597;
    if ((gubid_error = gubid_fn_1002624(p0, local_1020459, INT64_C(6), INT64_C(2), INT64_C(1), INT64_C(0), &v1597))) goto function_error_1020422;
    (void)(v1597);
    int64_t v1598;
    if ((gubid_error = gubid_fn_1001665(p0, local_1020459, INT64_C(0), &v1598))) goto function_error_1020422;
    int64_t v1599 = (v1598 == p3);
    if (v1599 != 0) {
    } else {
    int64_t v1600;
    if ((gubid_error = gubid_fn_1001036(local_1020459, ((gubid_text){(const unsigned char *)"\164\150\145\040\141\162\147\165\155\145\156\164\040\162\145\146\145\162\163\040\164\157\040\164\150\145\040\167\162\157\156\147\040\144\145\146\151\156\151\164\151\157\156", 43}), &v1600))) goto function_error_1020422;
    (void)(v1600);
    }
    int64_t v1601;
    if ((gubid_error = gubid_fn_1001665(p0, local_1020459, INT64_C(1), &v1601))) goto function_error_1020422;
    *result = v1601;
    return 0;
    function_error_1020422: return gubid_error;
}

static int64_t gubid_fn_1020512(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1020512;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v1590;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(2), INT64_C(0), INT64_C(0), INT64_C(0), &v1590))) goto function_error_1020512;
    (void)(v1590);
    int64_t v1591;
    if ((gubid_error = gubid_fn_1002764(p0, p2, INT64_C(8), &v1591))) goto function_error_1020512;
    int64_t v1592 = (v1591 == p3);
    if (v1592 != 0) {
    } else {
    int64_t v1593;
    if ((gubid_error = gubid_fn_1001036(p2, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\141\162\147\165\155\145\156\164\040\143\157\165\156\164", 24}), &v1593))) goto function_error_1020512;
    (void)(v1593);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1020512: return gubid_error;
}

static int64_t gubid_fn_1020571(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1020571;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    int64_t v2453;
    if ((gubid_error = gubid_fn_1020512(p0, p1, p2, INT64_C(3), &v2453))) goto function_error_1020571;
    (void)(v2453);
    int64_t v2454;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(0), INT64_C(20), &v2454))) goto function_error_1020571;
    int64_t local_1020611 = v2454;
    (void)local_1020611;
    int64_t v2455;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(1), INT64_C(21), &v2455))) goto function_error_1020571;
    int64_t local_1020623 = v2455;
    (void)local_1020623;
    int64_t v2456;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(2), INT64_C(22), &v2456))) goto function_error_1020571;
    int64_t local_1020635 = v2456;
    (void)local_1020635;
    int64_t v2457;
    if ((gubid_error = gubid_fn_1013585(p0, local_1020611, p3, p4, p5, INT64_C(0), &v2457))) goto function_error_1020571;
    int64_t local_1020651 = v2457;
    (void)local_1020651;
    int64_t v2458;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v2458))) goto function_error_1020571;
    int64_t v2459 = (v2458 == INT64_C(1));
    if (v2459 != 0) {
    } else {
    int64_t v2460;
    if ((gubid_error = gubid_fn_1001036(local_1020611, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\157\156\144\151\164\151\157\156\040\155\165\163\164\040\142\145\040\151\156\164\066\064", 27}), &v2460))) goto function_error_1020571;
    (void)(v2460);
    }
    gubid_bytes v2461;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050", 8}), &v2461))) goto function_error_1020571;
    int64_t v2462;
    if ((gubid_error = gubid_fn_1001154(p4, v2461, &v2462))) goto function_error_1020571;
    (void)(v2462);
    int64_t v2463;
    if ((gubid_error = gubid_fn_1001245(p4, local_1020651, &v2463))) goto function_error_1020571;
    (void)(v2463);
    gubid_bytes v2464;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\041\075\040\060\051\040\173\012", 9}), &v2464))) goto function_error_1020571;
    int64_t v2465;
    if ((gubid_error = gubid_fn_1001154(p4, v2464, &v2465))) goto function_error_1020571;
    (void)(v2465);
    int64_t v2466;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2466))) goto function_error_1020571;
    int64_t v2467;
    if ((gubid_error = gubid_fn_1020173(p0, local_1020623, p3, p4, p5, p6, p7, v2466, INT64_C(0), INT64_C(0), &v2467))) goto function_error_1020571;
    (void)(v2467);
    gubid_bytes v2468;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\040\145\154\163\145\040\173\012", 13}), &v2468))) goto function_error_1020571;
    int64_t v2469;
    if ((gubid_error = gubid_fn_1001154(p4, v2468, &v2469))) goto function_error_1020571;
    (void)(v2469);
    int64_t v2470;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2470))) goto function_error_1020571;
    int64_t v2471;
    if ((gubid_error = gubid_fn_1020173(p0, local_1020635, p3, p4, p5, p6, p7, v2470, INT64_C(0), INT64_C(0), &v2471))) goto function_error_1020571;
    (void)(v2471);
    gubid_bytes v2472;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012", 6}), &v2472))) goto function_error_1020571;
    int64_t v2473;
    if ((gubid_error = gubid_fn_1001154(p4, v2472, &v2473))) goto function_error_1020571;
    (void)(v2473);
    *result = INT64_C(0);
    return 0;
    function_error_1020571: return gubid_error;
}

static int64_t gubid_fn_1020777(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1020777;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v2481 = (p1 == p2);
    int64_t v2482 = (v2481 == 0);
    int64_t v2483 = (v2482 != 0);
    if (v2483) {
    int64_t v2484 = (p1 == p3);
    int64_t v2485 = (v2484 == 0);
    v2483 = (v2485 != 0);
    }
    if (v2483 != 0) {
    } else {
    int64_t v2486;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\154\157\157\160\040\146\165\156\143\164\151\157\156\163\040\155\165\163\164\040\142\145\040\144\151\163\164\151\156\143\164", 31}), &v2486))) goto function_error_1020777;
    (void)(v2486);
    }
    int64_t v2487;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(96), &v2487))) goto function_error_1020777;
    int64_t v2488 = (p1 == v2487);
    int64_t v2489 = (v2488 == 0);
    int64_t v2490 = (v2489 != 0);
    if (v2490) {
    int64_t v2491;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(104), &v2491))) goto function_error_1020777;
    int64_t v2492 = (p1 == v2491);
    int64_t v2493 = (v2492 == 0);
    v2490 = (v2493 != 0);
    }
    if (v2490 != 0) {
    } else {
    int64_t v2494;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\154\157\157\160\040\146\165\156\143\164\151\157\156\163\040\155\165\163\164\040\142\145\040\144\151\163\164\151\156\143\164", 31}), &v2494))) goto function_error_1020777;
    (void)(v2494);
    }
    int64_t v2495;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(12), INT64_C(1), INT64_C(0), INT64_C(0), &v2495))) goto function_error_1020777;
    (void)(v2495);
    int64_t v2496;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v2496))) goto function_error_1020777;
    int64_t v2497;
    if ((gubid_error = gubid_fn_1004734(p0, v2496, INT64_C(0), &v2497))) goto function_error_1020777;
    int64_t local_1020901 = v2497;
    (void)local_1020901;
    int64_t v2498;
    if ((gubid_error = gubid_fn_1001623(p0, local_1020901, &v2498))) goto function_error_1020777;
    int64_t v2499 = (v2498 == INT64_C(0));
    if (v2499 != 0) {
    } else {
    int64_t v2500;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\163\151\147\156\141\164\165\162\145", 21}), &v2500))) goto function_error_1020777;
    (void)(v2500);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1020777: return gubid_error;
}

static int64_t gubid_fn_1020931(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1020931;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    int64_t v2521;
    if ((gubid_error = gubid_fn_1013585(p0, p1, p2, p3, p4, INT64_C(0), &v2521))) goto function_error_1020931;
    int64_t local_1020961 = v2521;
    (void)local_1020961;
    int64_t v2522;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v2522))) goto function_error_1020931;
    int64_t v2523 = (v2522 == INT64_C(1));
    if (v2523 != 0) {
    } else {
    int64_t v2524;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\157\156\144\151\164\151\157\156\040\155\165\163\164\040\142\145\040\151\156\164\066\064", 27}), &v2524))) goto function_error_1020931;
    (void)(v2524);
    }
    gubid_bytes v2525;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050", 8}), &v2525))) goto function_error_1020931;
    int64_t v2526;
    if ((gubid_error = gubid_fn_1001154(p3, v2525, &v2526))) goto function_error_1020931;
    (void)(v2526);
    int64_t v2527;
    if ((gubid_error = gubid_fn_1001245(p3, local_1020961, &v2527))) goto function_error_1020931;
    (void)(v2527);
    gubid_bytes v2528;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\075\040\060\051\040\142\162\145\141\153\073\012", 14}), &v2528))) goto function_error_1020931;
    int64_t v2529;
    if ((gubid_error = gubid_fn_1001154(p3, v2528, &v2529))) goto function_error_1020931;
    (void)(v2529);
    *result = INT64_C(0);
    return 0;
    function_error_1020931: return gubid_error;
}

static int64_t gubid_fn_1021015(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1021015;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    int64_t v2476;
    if ((gubid_error = gubid_fn_1020512(p0, p1, p2, INT64_C(4), &v2476))) goto function_error_1021015;
    (void)(v2476);
    int64_t v2477;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(0), INT64_C(24), &v2477))) goto function_error_1021015;
    int64_t local_1021055 = v2477;
    (void)local_1021055;
    int64_t v2478;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(1), INT64_C(25), &v2478))) goto function_error_1021015;
    int64_t local_1021067 = v2478;
    (void)local_1021067;
    int64_t v2479;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(2), INT64_C(32), &v2479))) goto function_error_1021015;
    int64_t local_1021079 = v2479;
    (void)local_1021079;
    int64_t v2480;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(3), INT64_C(33), &v2480))) goto function_error_1021015;
    int64_t local_1021091 = v2480;
    (void)local_1021091;
    int64_t v2501;
    if ((gubid_error = gubid_fn_1020777(p0, local_1021079, local_1021091, p6, &v2501))) goto function_error_1021015;
    (void)(v2501);
    int64_t v2502;
    if ((gubid_error = gubid_fn_1020777(p0, local_1021091, local_1021079, p6, &v2502))) goto function_error_1021015;
    (void)(v2502);
    int64_t v2503;
    if ((gubid_error = gubid_fn_1004827(p0, &v2503))) goto function_error_1021015;
    int64_t local_1021117 = v2503;
    (void)local_1021117;
    gubid_bytes v2504;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\154\157\157\160\137\143\157\156\164\151\156\165\145\137", 30}), &v2504))) goto function_error_1021015;
    int64_t v2505;
    if ((gubid_error = gubid_fn_1001154(p4, v2504, &v2505))) goto function_error_1021015;
    (void)(v2505);
    gubid_text v2506;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021117, &v2506))) goto function_error_1021015;
    gubid_bytes v2507;
    if ((gubid_error = gubid_lib_3_fn_10(v2506, &v2507))) goto function_error_1021015;
    int64_t v2508;
    if ((gubid_error = gubid_fn_1001154(p4, v2507, &v2508))) goto function_error_1021015;
    (void)(v2508);
    gubid_bytes v2509;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\154\157\157\160\137\142\162\145\141\153\137", 29}), &v2509))) goto function_error_1021015;
    int64_t v2510;
    if ((gubid_error = gubid_fn_1001154(p4, v2509, &v2510))) goto function_error_1021015;
    (void)(v2510);
    gubid_text v2511;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021117, &v2511))) goto function_error_1021015;
    gubid_bytes v2512;
    if ((gubid_error = gubid_lib_3_fn_10(v2511, &v2512))) goto function_error_1021015;
    int64_t v2513;
    if ((gubid_error = gubid_fn_1001154(p4, v2512, &v2513))) goto function_error_1021015;
    (void)(v2513);
    gubid_bytes v2514;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\146\157\162\040\050\073\073\051\040\173\012\040\040\040\040\154\157\157\160\137\143\157\156\164\151\156\165\145\137", 35}), &v2514))) goto function_error_1021015;
    int64_t v2515;
    if ((gubid_error = gubid_fn_1001154(p4, v2514, &v2515))) goto function_error_1021015;
    (void)(v2515);
    gubid_text v2516;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021117, &v2516))) goto function_error_1021015;
    gubid_bytes v2517;
    if ((gubid_error = gubid_lib_3_fn_10(v2516, &v2517))) goto function_error_1021015;
    int64_t v2518;
    if ((gubid_error = gubid_fn_1001154(p4, v2517, &v2518))) goto function_error_1021015;
    (void)(v2518);
    gubid_bytes v2519;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012", 4}), &v2519))) goto function_error_1021015;
    int64_t v2520;
    if ((gubid_error = gubid_fn_1001154(p4, v2519, &v2520))) goto function_error_1021015;
    (void)(v2520);
    int64_t v2530;
    if ((gubid_error = gubid_fn_1020931(p0, local_1021055, p3, p4, p5, &v2530))) goto function_error_1021015;
    (void)(v2530);
    int64_t v2531;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(96), &v2531))) goto function_error_1021015;
    int64_t local_1021209 = v2531;
    (void)local_1021209;
    int64_t v2532;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(104), &v2532))) goto function_error_1021015;
    int64_t local_1021217 = v2532;
    (void)local_1021217;
    int64_t v2533;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(112), &v2533))) goto function_error_1021015;
    int64_t local_1021225 = v2533;
    (void)local_1021225;
    int64_t v2534;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(120), &v2534))) goto function_error_1021015;
    int64_t local_1021233 = v2534;
    (void)local_1021233;
    int64_t v2535;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(96), local_1021079, &v2535))) goto function_error_1021015;
    (void)(v2535);
    int64_t v2536;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(104), local_1021091, &v2536))) goto function_error_1021015;
    (void)(v2536);
    int64_t v2537;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(112), local_1021117, &v2537))) goto function_error_1021015;
    (void)(v2537);
    int64_t v2538;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v2538))) goto function_error_1021015;
    int64_t v2539;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(120), v2538, &v2539))) goto function_error_1021015;
    (void)(v2539);
    int64_t v2540;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2540))) goto function_error_1021015;
    int64_t v2541;
    if ((gubid_error = gubid_fn_1020173(p0, local_1021067, p3, p4, p5, p6, p7, v2540, INT64_C(0), INT64_C(0), &v2541))) goto function_error_1021015;
    (void)(v2541);
    int64_t v2542;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(96), local_1021209, &v2542))) goto function_error_1021015;
    (void)(v2542);
    int64_t v2543;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(104), local_1021217, &v2543))) goto function_error_1021015;
    (void)(v2543);
    int64_t v2544;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(112), local_1021225, &v2544))) goto function_error_1021015;
    (void)(v2544);
    int64_t v2545;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(120), local_1021233, &v2545))) goto function_error_1021015;
    (void)(v2545);
    gubid_bytes v2546;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012\040\040\040\040\154\157\157\160\137\142\162\145\141\153\137", 21}), &v2546))) goto function_error_1021015;
    int64_t v2547;
    if ((gubid_error = gubid_fn_1001154(p4, v2546, &v2547))) goto function_error_1021015;
    (void)(v2547);
    gubid_text v2548;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021117, &v2548))) goto function_error_1021015;
    gubid_bytes v2549;
    if ((gubid_error = gubid_lib_3_fn_10(v2548, &v2549))) goto function_error_1021015;
    int64_t v2550;
    if ((gubid_error = gubid_fn_1001154(p4, v2549, &v2550))) goto function_error_1021015;
    (void)(v2550);
    gubid_bytes v2551;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012", 4}), &v2551))) goto function_error_1021015;
    int64_t v2552;
    if ((gubid_error = gubid_fn_1001154(p4, v2551, &v2552))) goto function_error_1021015;
    (void)(v2552);
    *result = INT64_C(0);
    return 0;
    function_error_1021015: return gubid_error;
}

static int64_t gubid_fn_1021365(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1021365;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    int64_t v2555;
    if ((gubid_error = gubid_fn_1020512(p0, p1, p2, INT64_C(6), &v2555))) goto function_error_1021365;
    (void)(v2555);
    int64_t v2556;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(0), INT64_C(67), &v2556))) goto function_error_1021365;
    int64_t local_1021405 = v2556;
    (void)local_1021405;
    int64_t v2557;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(1), INT64_C(68), &v2557))) goto function_error_1021365;
    int64_t local_1021417 = v2557;
    (void)local_1021417;
    int64_t v2558;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(2), INT64_C(69), &v2558))) goto function_error_1021365;
    int64_t local_1021429 = v2558;
    (void)local_1021429;
    int64_t v2559;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(3), INT64_C(70), &v2559))) goto function_error_1021365;
    int64_t local_1021441 = v2559;
    (void)local_1021441;
    int64_t v2560;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(4), INT64_C(71), &v2560))) goto function_error_1021365;
    int64_t local_1021453 = v2560;
    (void)local_1021453;
    int64_t v2561;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(5), INT64_C(72), &v2561))) goto function_error_1021365;
    int64_t local_1021465 = v2561;
    (void)local_1021465;
    int64_t v2562;
    if ((gubid_error = gubid_fn_1020777(p0, local_1021453, local_1021465, p6, &v2562))) goto function_error_1021365;
    (void)(v2562);
    int64_t v2563;
    if ((gubid_error = gubid_fn_1020777(p0, local_1021465, local_1021453, p6, &v2563))) goto function_error_1021365;
    (void)(v2563);
    int64_t v2564;
    if ((gubid_error = gubid_fn_1004827(p0, &v2564))) goto function_error_1021365;
    int64_t local_1021491 = v2564;
    (void)local_1021491;
    gubid_bytes v2565;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\173\012", 6}), &v2565))) goto function_error_1021365;
    int64_t v2566;
    if ((gubid_error = gubid_fn_1001154(p4, v2565, &v2566))) goto function_error_1021365;
    (void)(v2566);
    int64_t v2567;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v2567))) goto function_error_1021365;
    int64_t v2568;
    if ((gubid_error = gubid_lib_7_fn_2(v2567, &v2568))) goto function_error_1021365;
    int64_t local_1021511 = v2568;
    (void)local_1021511;
    int64_t v2569;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2569))) goto function_error_1021365;
    int64_t v2570;
    if ((gubid_error = gubid_fn_1020173(p0, local_1021405, p3, p4, p5, p6, p7, v2569, INT64_C(0), INT64_C(1), &v2570))) goto function_error_1021365;
    (void)(v2570);
    gubid_bytes v2571;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\154\157\157\160\137\143\157\156\164\151\156\165\145\137", 30}), &v2571))) goto function_error_1021365;
    int64_t v2572;
    if ((gubid_error = gubid_fn_1001154(p4, v2571, &v2572))) goto function_error_1021365;
    (void)(v2572);
    gubid_text v2573;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021491, &v2573))) goto function_error_1021365;
    gubid_bytes v2574;
    if ((gubid_error = gubid_lib_3_fn_10(v2573, &v2574))) goto function_error_1021365;
    int64_t v2575;
    if ((gubid_error = gubid_fn_1001154(p4, v2574, &v2575))) goto function_error_1021365;
    (void)(v2575);
    gubid_bytes v2576;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\154\157\157\160\137\142\162\145\141\153\137", 29}), &v2576))) goto function_error_1021365;
    int64_t v2577;
    if ((gubid_error = gubid_fn_1001154(p4, v2576, &v2577))) goto function_error_1021365;
    (void)(v2577);
    gubid_text v2578;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021491, &v2578))) goto function_error_1021365;
    gubid_bytes v2579;
    if ((gubid_error = gubid_lib_3_fn_10(v2578, &v2579))) goto function_error_1021365;
    int64_t v2580;
    if ((gubid_error = gubid_fn_1001154(p4, v2579, &v2580))) goto function_error_1021365;
    (void)(v2580);
    gubid_bytes v2581;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\146\157\162\040\050\073\073\051\040\173\012", 17}), &v2581))) goto function_error_1021365;
    int64_t v2582;
    if ((gubid_error = gubid_fn_1001154(p4, v2581, &v2582))) goto function_error_1021365;
    (void)(v2582);
    int64_t v2583;
    if ((gubid_error = gubid_fn_1020931(p0, local_1021429, p3, p4, p5, &v2583))) goto function_error_1021365;
    (void)(v2583);
    int64_t v2584;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(96), &v2584))) goto function_error_1021365;
    int64_t local_1021609 = v2584;
    (void)local_1021609;
    int64_t v2585;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(104), &v2585))) goto function_error_1021365;
    int64_t local_1021617 = v2585;
    (void)local_1021617;
    int64_t v2586;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(112), &v2586))) goto function_error_1021365;
    int64_t local_1021625 = v2586;
    (void)local_1021625;
    int64_t v2587;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(120), &v2587))) goto function_error_1021365;
    int64_t local_1021633 = v2587;
    (void)local_1021633;
    int64_t v2588;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(96), local_1021453, &v2588))) goto function_error_1021365;
    (void)(v2588);
    int64_t v2589;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(104), local_1021465, &v2589))) goto function_error_1021365;
    (void)(v2589);
    int64_t v2590;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(112), local_1021491, &v2590))) goto function_error_1021365;
    (void)(v2590);
    int64_t v2591;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v2591))) goto function_error_1021365;
    int64_t v2592;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(120), v2591, &v2592))) goto function_error_1021365;
    (void)(v2592);
    int64_t v2593;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2593))) goto function_error_1021365;
    int64_t v2594;
    if ((gubid_error = gubid_fn_1020173(p0, local_1021441, p3, p4, p5, p6, p7, v2593, INT64_C(0), INT64_C(0), &v2594))) goto function_error_1021365;
    (void)(v2594);
    int64_t v2595;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(96), INT64_C(0), &v2595))) goto function_error_1021365;
    (void)(v2595);
    int64_t v2596;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(104), INT64_C(0), &v2596))) goto function_error_1021365;
    (void)(v2596);
    gubid_bytes v2597;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\154\157\157\160\137\143\157\156\164\151\156\165\145\137", 18}), &v2597))) goto function_error_1021365;
    int64_t v2598;
    if ((gubid_error = gubid_fn_1001154(p4, v2597, &v2598))) goto function_error_1021365;
    (void)(v2598);
    gubid_text v2599;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021491, &v2599))) goto function_error_1021365;
    gubid_bytes v2600;
    if ((gubid_error = gubid_lib_3_fn_10(v2599, &v2600))) goto function_error_1021365;
    int64_t v2601;
    if ((gubid_error = gubid_fn_1001154(p4, v2600, &v2601))) goto function_error_1021365;
    (void)(v2601);
    gubid_bytes v2602;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012", 4}), &v2602))) goto function_error_1021365;
    int64_t v2603;
    if ((gubid_error = gubid_fn_1001154(p4, v2602, &v2603))) goto function_error_1021365;
    (void)(v2603);
    int64_t v2604;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2604))) goto function_error_1021365;
    int64_t v2605;
    if ((gubid_error = gubid_fn_1020173(p0, local_1021417, p3, p4, p5, p6, p7, v2604, INT64_C(0), INT64_C(0), &v2605))) goto function_error_1021365;
    (void)(v2605);
    int64_t v2606;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(96), local_1021609, &v2606))) goto function_error_1021365;
    (void)(v2606);
    int64_t v2607;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(104), local_1021617, &v2607))) goto function_error_1021365;
    (void)(v2607);
    int64_t v2608;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(112), local_1021625, &v2608))) goto function_error_1021365;
    (void)(v2608);
    int64_t v2609;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(120), local_1021633, &v2609))) goto function_error_1021365;
    (void)(v2609);
    gubid_bytes v2610;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012\040\040\040\040\154\157\157\160\137\142\162\145\141\153\137", 21}), &v2610))) goto function_error_1021365;
    int64_t v2611;
    if ((gubid_error = gubid_fn_1001154(p4, v2610, &v2611))) goto function_error_1021365;
    (void)(v2611);
    gubid_text v2612;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021491, &v2612))) goto function_error_1021365;
    gubid_bytes v2613;
    if ((gubid_error = gubid_lib_3_fn_10(v2612, &v2613))) goto function_error_1021365;
    int64_t v2614;
    if ((gubid_error = gubid_fn_1001154(p4, v2613, &v2614))) goto function_error_1021365;
    (void)(v2614);
    gubid_bytes v2615;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\175\012", 10}), &v2615))) goto function_error_1021365;
    int64_t v2616;
    if ((gubid_error = gubid_fn_1001154(p4, v2615, &v2616))) goto function_error_1021365;
    (void)(v2616);
    int64_t v2617;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v2617))) goto function_error_1021365;
    int64_t v2618;
    if ((gubid_error = gubid_lib_7_fn_7(v2617, local_1021511, &v2618))) goto function_error_1021365;
    (void)(v2618);
    *result = INT64_C(0);
    return 0;
    function_error_1021365: return gubid_error;
}

static int64_t gubid_fn_1021849(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1021849;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    int64_t v2621;
    if ((gubid_error = gubid_fn_1020512(p0, p1, p2, INT64_C(2), &v2621))) goto function_error_1021849;
    (void)(v2621);
    int64_t v2622;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(0), INT64_C(47), &v2622))) goto function_error_1021849;
    int64_t local_1021889 = v2622;
    (void)local_1021889;
    int64_t v2623;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(1), INT64_C(48), &v2623))) goto function_error_1021849;
    int64_t local_1021901 = v2623;
    (void)local_1021901;
    int64_t v2624;
    if ((gubid_error = gubid_fn_1004827(p0, &v2624))) goto function_error_1021849;
    int64_t local_1021907 = v2624;
    (void)local_1021907;
    int64_t v2625;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(128), &v2625))) goto function_error_1021849;
    int64_t local_1021915 = v2625;
    (void)local_1021915;
    int64_t v2626;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(136), &v2626))) goto function_error_1021849;
    int64_t local_1021923 = v2626;
    (void)local_1021923;
    int64_t v2627;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(144), &v2627))) goto function_error_1021849;
    int64_t local_1021931 = v2627;
    (void)local_1021931;
    int64_t v2628;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v2628))) goto function_error_1021849;
    int64_t local_1021939 = v2628;
    (void)local_1021939;
    int64_t v2629;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(160), &v2629))) goto function_error_1021849;
    int64_t local_1021947 = v2629;
    (void)local_1021947;
    int64_t v2630;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(168), &v2630))) goto function_error_1021849;
    int64_t local_1021955 = v2630;
    (void)local_1021955;
    int64_t v2631;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v2631))) goto function_error_1021849;
    int64_t local_1021961 = v2631;
    (void)local_1021961;
    int64_t v2632;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(144), local_1021961, &v2632))) goto function_error_1021849;
    (void)(v2632);
    int64_t v2633;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v2633))) goto function_error_1021849;
    int64_t v2634;
    if ((gubid_error = gubid_add(v2633, INT64_C(1), &v2634))) goto function_error_1021849;
    int64_t v2635;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(152), v2634, &v2635))) goto function_error_1021849;
    (void)(v2635);
    int64_t v2636;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(160), INT64_C(0), &v2636))) goto function_error_1021849;
    (void)(v2636);
    int64_t v2637;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(168), local_1021907, &v2637))) goto function_error_1021849;
    (void)(v2637);
    gubid_bytes v2638;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\173\012\040\040\040\040\151\156\164\066\064\137\164\040\163\143\157\160\145\137\160\162\145\166\151\157\165\163\137\145\162\162\157\162\137", 39}), &v2638))) goto function_error_1021849;
    int64_t v2639;
    if ((gubid_error = gubid_fn_1001154(p4, v2638, &v2639))) goto function_error_1021849;
    (void)(v2639);
    gubid_text v2640;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021907, &v2640))) goto function_error_1021849;
    gubid_bytes v2641;
    if ((gubid_error = gubid_lib_3_fn_10(v2640, &v2641))) goto function_error_1021849;
    int64_t v2642;
    if ((gubid_error = gubid_fn_1001154(p4, v2641, &v2642))) goto function_error_1021849;
    (void)(v2642);
    gubid_bytes v2643;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\060\073\040\151\156\164\040\163\143\157\160\145\137\146\154\157\167\137", 21}), &v2643))) goto function_error_1021849;
    int64_t v2644;
    if ((gubid_error = gubid_fn_1001154(p4, v2643, &v2644))) goto function_error_1021849;
    (void)(v2644);
    gubid_text v2645;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021907, &v2645))) goto function_error_1021849;
    gubid_bytes v2646;
    if ((gubid_error = gubid_lib_3_fn_10(v2645, &v2646))) goto function_error_1021849;
    int64_t v2647;
    if ((gubid_error = gubid_fn_1001154(p4, v2646, &v2647))) goto function_error_1021849;
    (void)(v2647);
    gubid_bytes v2648;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\060\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\163\143\157\160\145\137\142\157\144\171\137\145\162\162\157\162\137", 39}), &v2648))) goto function_error_1021849;
    int64_t v2649;
    if ((gubid_error = gubid_fn_1001154(p4, v2648, &v2649))) goto function_error_1021849;
    (void)(v2649);
    gubid_text v2650;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021907, &v2650))) goto function_error_1021849;
    gubid_bytes v2651;
    if ((gubid_error = gubid_lib_3_fn_10(v2650, &v2651))) goto function_error_1021849;
    int64_t v2652;
    if ((gubid_error = gubid_fn_1001154(p4, v2651, &v2652))) goto function_error_1021849;
    (void)(v2652);
    gubid_bytes v2653;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\163\143\157\160\145\137\146\151\156\151\163\150\137", 31}), &v2653))) goto function_error_1021849;
    int64_t v2654;
    if ((gubid_error = gubid_fn_1001154(p4, v2653, &v2654))) goto function_error_1021849;
    (void)(v2654);
    gubid_text v2655;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021907, &v2655))) goto function_error_1021849;
    gubid_bytes v2656;
    if ((gubid_error = gubid_lib_3_fn_10(v2655, &v2656))) goto function_error_1021849;
    int64_t v2657;
    if ((gubid_error = gubid_fn_1001154(p4, v2656, &v2657))) goto function_error_1021849;
    (void)(v2657);
    gubid_bytes v2658;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\163\143\157\160\145\137\143\154\145\141\156\165\160\137\145\162\162\157\162\137", 38}), &v2658))) goto function_error_1021849;
    int64_t v2659;
    if ((gubid_error = gubid_fn_1001154(p4, v2658, &v2659))) goto function_error_1021849;
    (void)(v2659);
    gubid_text v2660;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021907, &v2660))) goto function_error_1021849;
    gubid_bytes v2661;
    if ((gubid_error = gubid_lib_3_fn_10(v2660, &v2661))) goto function_error_1021849;
    int64_t v2662;
    if ((gubid_error = gubid_fn_1001154(p4, v2661, &v2662))) goto function_error_1021849;
    (void)(v2662);
    gubid_bytes v2663;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\173\012", 8}), &v2663))) goto function_error_1021849;
    int64_t v2664;
    if ((gubid_error = gubid_fn_1001154(p4, v2663, &v2664))) goto function_error_1021849;
    (void)(v2664);
    int64_t v2665;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(4), local_1021907, &v2665))) goto function_error_1021849;
    (void)(v2665);
    int64_t v2666;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2666))) goto function_error_1021849;
    int64_t v2667;
    if ((gubid_error = gubid_fn_1020173(p0, local_1021889, p3, p4, p5, p6, p7, v2666, INT64_C(0), INT64_C(0), &v2667))) goto function_error_1021849;
    (void)(v2667);
    int64_t v2668;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(144), local_1021931, &v2668))) goto function_error_1021849;
    (void)(v2668);
    int64_t v2669;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(152), local_1021939, &v2669))) goto function_error_1021849;
    (void)(v2669);
    int64_t v2670;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(160), local_1021947, &v2670))) goto function_error_1021849;
    (void)(v2670);
    int64_t v2671;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(168), local_1021955, &v2671))) goto function_error_1021849;
    (void)(v2671);
    gubid_bytes v2672;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012\040\040\040\040\147\157\164\157\040\163\143\157\160\145\137\146\151\156\151\163\150\137", 28}), &v2672))) goto function_error_1021849;
    int64_t v2673;
    if ((gubid_error = gubid_fn_1001154(p4, v2672, &v2673))) goto function_error_1021849;
    (void)(v2673);
    gubid_text v2674;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021907, &v2674))) goto function_error_1021849;
    gubid_bytes v2675;
    if ((gubid_error = gubid_lib_3_fn_10(v2674, &v2675))) goto function_error_1021849;
    int64_t v2676;
    if ((gubid_error = gubid_fn_1001154(p4, v2675, &v2676))) goto function_error_1021849;
    (void)(v2676);
    gubid_bytes v2677;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\163\143\157\160\145\137\142\157\144\171\137\145\162\162\157\162\137", 23}), &v2677))) goto function_error_1021849;
    int64_t v2678;
    if ((gubid_error = gubid_fn_1001154(p4, v2677, &v2678))) goto function_error_1021849;
    (void)(v2678);
    gubid_text v2679;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021907, &v2679))) goto function_error_1021849;
    gubid_bytes v2680;
    if ((gubid_error = gubid_lib_3_fn_10(v2679, &v2680))) goto function_error_1021849;
    int64_t v2681;
    if ((gubid_error = gubid_fn_1001154(p4, v2680, &v2681))) goto function_error_1021849;
    (void)(v2681);
    gubid_bytes v2682;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\163\143\157\160\145\137\160\162\145\166\151\157\165\163\137\145\162\162\157\162\137", 29}), &v2682))) goto function_error_1021849;
    int64_t v2683;
    if ((gubid_error = gubid_fn_1001154(p4, v2682, &v2683))) goto function_error_1021849;
    (void)(v2683);
    gubid_text v2684;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021907, &v2684))) goto function_error_1021849;
    gubid_bytes v2685;
    if ((gubid_error = gubid_lib_3_fn_10(v2684, &v2685))) goto function_error_1021849;
    int64_t v2686;
    if ((gubid_error = gubid_fn_1001154(p4, v2685, &v2686))) goto function_error_1021849;
    (void)(v2686);
    gubid_bytes v2687;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\147\165\142\151\144\137\145\162\162\157\162\073\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\060\073\012\040\040\040\040\163\143\157\160\145\137\146\151\156\151\163\150\137", 50}), &v2687))) goto function_error_1021849;
    int64_t v2688;
    if ((gubid_error = gubid_fn_1001154(p4, v2687, &v2688))) goto function_error_1021849;
    (void)(v2688);
    gubid_text v2689;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021907, &v2689))) goto function_error_1021849;
    gubid_bytes v2690;
    if ((gubid_error = gubid_lib_3_fn_10(v2689, &v2690))) goto function_error_1021849;
    int64_t v2691;
    if ((gubid_error = gubid_fn_1001154(p4, v2690, &v2691))) goto function_error_1021849;
    (void)(v2691);
    gubid_bytes v2692;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\173\012", 10}), &v2692))) goto function_error_1021849;
    int64_t v2693;
    if ((gubid_error = gubid_fn_1001154(p4, v2692, &v2693))) goto function_error_1021849;
    (void)(v2693);
    int64_t v2694;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(5), local_1021907, &v2694))) goto function_error_1021849;
    (void)(v2694);
    int64_t v2695;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(176), &v2695))) goto function_error_1021849;
    int64_t local_1022293 = v2695;
    (void)local_1022293;
    int64_t v2696;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(176), INT64_C(1), &v2696))) goto function_error_1021849;
    (void)(v2696);
    int64_t v2697;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2697))) goto function_error_1021849;
    int64_t v2698;
    if ((gubid_error = gubid_fn_1020173(p0, local_1021901, p3, p4, p5, p6, p7, v2697, INT64_C(0), INT64_C(0), &v2698))) goto function_error_1021849;
    (void)(v2698);
    int64_t v2699;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(176), local_1022293, &v2699))) goto function_error_1021849;
    (void)(v2699);
    int64_t v2700;
    if ((gubid_error = gubid_fn_1005204(p0, local_1021915, local_1021923, &v2700))) goto function_error_1021849;
    (void)(v2700);
    int64_t v2753;
    if ((gubid_error = gubid_fn_1019332(p0, p4, INT64_C(0), local_1021907, local_1021961, INT64_C(5), &v2753))) goto function_error_1021849;
    (void)(v2753);
    *result = INT64_C(0);
    return 0;
    function_error_1021849: return gubid_error;
}

static int64_t gubid_fn_1022364(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1022364;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    int64_t v2756;
    if ((gubid_error = gubid_fn_1020512(p0, p1, p2, INT64_C(3), &v2756))) goto function_error_1022364;
    (void)(v2756);
    int64_t v2757;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(0), INT64_C(110), &v2757))) goto function_error_1022364;
    int64_t local_1022404 = v2757;
    (void)local_1022404;
    int64_t v2758;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(1), INT64_C(111), &v2758))) goto function_error_1022364;
    int64_t local_1022416 = v2758;
    (void)local_1022416;
    int64_t v2759;
    if ((gubid_error = gubid_fn_1020422(p0, p2, INT64_C(2), INT64_C(112), &v2759))) goto function_error_1022364;
    int64_t local_1022428 = v2759;
    (void)local_1022428;
    int64_t v2760;
    if ((gubid_error = gubid_fn_1002764(p0, local_1022416, INT64_C(22), &v2760))) goto function_error_1022364;
    int64_t local_1022438 = v2760;
    (void)local_1022438;
    if (local_1022438 != 0) {
    } else {
    int64_t v2761;
    if ((gubid_error = gubid_fn_1001036(local_1022416, ((gubid_text){(const unsigned char *)"\164\162\171\040\162\145\161\165\151\162\145\163\040\141\164\040\154\145\141\163\164\040\157\156\145\040\143\141\164\143\150\040\143\154\141\165\163\145", 38}), &v2761))) goto function_error_1022364;
    (void)(v2761);
    }
    int64_t v2762;
    if ((gubid_error = gubid_fn_1004827(p0, &v2762))) goto function_error_1022364;
    int64_t local_1022458 = v2762;
    (void)local_1022458;
    int64_t v2763;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(128), &v2763))) goto function_error_1022364;
    int64_t local_1022466 = v2763;
    (void)local_1022466;
    int64_t v2764;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(136), &v2764))) goto function_error_1022364;
    int64_t local_1022474 = v2764;
    (void)local_1022474;
    int64_t v2765;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(144), &v2765))) goto function_error_1022364;
    int64_t local_1022482 = v2765;
    (void)local_1022482;
    int64_t v2766;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v2766))) goto function_error_1022364;
    int64_t local_1022490 = v2766;
    (void)local_1022490;
    int64_t v2767;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(160), &v2767))) goto function_error_1022364;
    int64_t local_1022498 = v2767;
    (void)local_1022498;
    int64_t v2768;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(168), &v2768))) goto function_error_1022364;
    int64_t local_1022506 = v2768;
    (void)local_1022506;
    int64_t v2769;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v2769))) goto function_error_1022364;
    int64_t local_1022512 = v2769;
    (void)local_1022512;
    int64_t v2770;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(144), local_1022512, &v2770))) goto function_error_1022364;
    (void)(v2770);
    int64_t v2771;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v2771))) goto function_error_1022364;
    int64_t v2772;
    if ((gubid_error = gubid_add(v2771, INT64_C(1), &v2772))) goto function_error_1022364;
    int64_t v2773;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(152), v2772, &v2773))) goto function_error_1022364;
    (void)(v2773);
    int64_t v2774;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(160), INT64_C(1), &v2774))) goto function_error_1022364;
    (void)(v2774);
    int64_t v2775;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(168), local_1022458, &v2775))) goto function_error_1022364;
    (void)(v2775);
    gubid_bytes v2776;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\173\012\040\040\040\040\151\156\164\066\064\137\164\040\163\164\141\164\145\155\145\156\164\137\160\162\145\166\151\157\165\163\137\145\162\162\157\162\137", 43}), &v2776))) goto function_error_1022364;
    int64_t v2777;
    if ((gubid_error = gubid_fn_1001154(p4, v2776, &v2777))) goto function_error_1022364;
    (void)(v2777);
    gubid_text v2778;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022458, &v2778))) goto function_error_1022364;
    gubid_bytes v2779;
    if ((gubid_error = gubid_lib_3_fn_10(v2778, &v2779))) goto function_error_1022364;
    int64_t v2780;
    if ((gubid_error = gubid_fn_1001154(p4, v2779, &v2780))) goto function_error_1022364;
    (void)(v2780);
    gubid_bytes v2781;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\060\073\040\151\156\164\040\163\164\141\164\145\155\145\156\164\137\146\154\157\167\137", 25}), &v2781))) goto function_error_1022364;
    int64_t v2782;
    if ((gubid_error = gubid_fn_1001154(p4, v2781, &v2782))) goto function_error_1022364;
    (void)(v2782);
    gubid_text v2783;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022458, &v2783))) goto function_error_1022364;
    gubid_bytes v2784;
    if ((gubid_error = gubid_lib_3_fn_10(v2783, &v2784))) goto function_error_1022364;
    int64_t v2785;
    if ((gubid_error = gubid_fn_1001154(p4, v2784, &v2785))) goto function_error_1022364;
    (void)(v2785);
    gubid_bytes v2786;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\060\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\163\164\141\164\145\155\145\156\164\137\143\141\164\143\150\137", 38}), &v2786))) goto function_error_1022364;
    int64_t v2787;
    if ((gubid_error = gubid_fn_1001154(p4, v2786, &v2787))) goto function_error_1022364;
    (void)(v2787);
    gubid_text v2788;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022458, &v2788))) goto function_error_1022364;
    gubid_bytes v2789;
    if ((gubid_error = gubid_lib_3_fn_10(v2788, &v2789))) goto function_error_1022364;
    int64_t v2790;
    if ((gubid_error = gubid_fn_1001154(p4, v2789, &v2790))) goto function_error_1022364;
    (void)(v2790);
    gubid_bytes v2791;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\163\164\141\164\145\155\145\156\164\137\143\141\164\143\150\137\145\162\162\157\162\137", 40}), &v2791))) goto function_error_1022364;
    int64_t v2792;
    if ((gubid_error = gubid_fn_1001154(p4, v2791, &v2792))) goto function_error_1022364;
    (void)(v2792);
    gubid_text v2793;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022458, &v2793))) goto function_error_1022364;
    gubid_bytes v2794;
    if ((gubid_error = gubid_lib_3_fn_10(v2793, &v2794))) goto function_error_1022364;
    int64_t v2795;
    if ((gubid_error = gubid_fn_1001154(p4, v2794, &v2795))) goto function_error_1022364;
    (void)(v2795);
    gubid_bytes v2796;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\163\164\141\164\145\155\145\156\164\137\146\151\156\151\163\150\137", 35}), &v2796))) goto function_error_1022364;
    int64_t v2797;
    if ((gubid_error = gubid_fn_1001154(p4, v2796, &v2797))) goto function_error_1022364;
    (void)(v2797);
    gubid_text v2798;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022458, &v2798))) goto function_error_1022364;
    gubid_bytes v2799;
    if ((gubid_error = gubid_lib_3_fn_10(v2798, &v2799))) goto function_error_1022364;
    int64_t v2800;
    if ((gubid_error = gubid_fn_1001154(p4, v2799, &v2800))) goto function_error_1022364;
    (void)(v2800);
    gubid_bytes v2801;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\163\164\141\164\145\155\145\156\164\137\146\151\156\141\154\154\171\137\145\162\162\157\162\137", 42}), &v2801))) goto function_error_1022364;
    int64_t v2802;
    if ((gubid_error = gubid_fn_1001154(p4, v2801, &v2802))) goto function_error_1022364;
    (void)(v2802);
    gubid_text v2803;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022458, &v2803))) goto function_error_1022364;
    gubid_bytes v2804;
    if ((gubid_error = gubid_lib_3_fn_10(v2803, &v2804))) goto function_error_1022364;
    int64_t v2805;
    if ((gubid_error = gubid_fn_1001154(p4, v2804, &v2805))) goto function_error_1022364;
    (void)(v2805);
    gubid_bytes v2806;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\173\012", 8}), &v2806))) goto function_error_1022364;
    int64_t v2807;
    if ((gubid_error = gubid_fn_1001154(p4, v2806, &v2807))) goto function_error_1022364;
    (void)(v2807);
    int64_t v2808;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(6), local_1022458, &v2808))) goto function_error_1022364;
    (void)(v2808);
    int64_t v2809;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2809))) goto function_error_1022364;
    int64_t v2810;
    if ((gubid_error = gubid_fn_1020173(p0, local_1022404, p3, p4, p5, p6, p7, v2809, INT64_C(0), INT64_C(0), &v2810))) goto function_error_1022364;
    (void)(v2810);
    gubid_bytes v2811;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012\040\040\040\040\147\157\164\157\040\163\164\141\164\145\155\145\156\164\137\146\151\156\151\163\150\137", 32}), &v2811))) goto function_error_1022364;
    int64_t v2812;
    if ((gubid_error = gubid_fn_1001154(p4, v2811, &v2812))) goto function_error_1022364;
    (void)(v2812);
    gubid_text v2813;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022458, &v2813))) goto function_error_1022364;
    gubid_bytes v2814;
    if ((gubid_error = gubid_lib_3_fn_10(v2813, &v2814))) goto function_error_1022364;
    int64_t v2815;
    if ((gubid_error = gubid_fn_1001154(p4, v2814, &v2815))) goto function_error_1022364;
    (void)(v2815);
    gubid_bytes v2816;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\163\164\141\164\145\155\145\156\164\137\143\141\164\143\150\137", 22}), &v2816))) goto function_error_1022364;
    int64_t v2817;
    if ((gubid_error = gubid_fn_1001154(p4, v2816, &v2817))) goto function_error_1022364;
    (void)(v2817);
    gubid_text v2818;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022458, &v2818))) goto function_error_1022364;
    gubid_bytes v2819;
    if ((gubid_error = gubid_lib_3_fn_10(v2818, &v2819))) goto function_error_1022364;
    int64_t v2820;
    if ((gubid_error = gubid_fn_1001154(p4, v2819, &v2820))) goto function_error_1022364;
    (void)(v2820);
    gubid_bytes v2821;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012", 4}), &v2821))) goto function_error_1022364;
    int64_t v2822;
    if ((gubid_error = gubid_fn_1001154(p4, v2821, &v2822))) goto function_error_1022364;
    (void)(v2822);
    int64_t v2823;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(208), INT64_C(1), &v2823))) goto function_error_1022364;
    (void)(v2823);
    int64_t local_1022786 = INT64_C(0);
    (void)local_1022786;
    if (0) goto loop_continue_2824;
    if (0) goto loop_break_2824;
    for (;;) {
    loop_continue_2824: ;
    int64_t v2825 = (local_1022786 < local_1022438);
    if (v2825 == 0) break;
    int64_t v2826;
    if ((gubid_error = gubid_fn_1001665(p0, local_1022416, local_1022786, &v2826))) goto function_error_1022364;
    int64_t local_1022817 = v2826;
    (void)local_1022817;
    int64_t v2827;
    if ((gubid_error = gubid_fn_1002624(p0, local_1022817, INT64_C(23), INT64_C(2), INT64_C(1), INT64_C(0), &v2827))) goto function_error_1022364;
    (void)(v2827);
    int64_t v2828;
    if ((gubid_error = gubid_fn_1001665(p0, local_1022817, INT64_C(0), &v2828))) goto function_error_1022364;
    int64_t local_1022841 = v2828;
    (void)local_1022841;
    int64_t v2829;
    if ((gubid_error = gubid_fn_1001665(p0, local_1022817, INT64_C(1), &v2829))) goto function_error_1022364;
    int64_t local_1022851 = v2829;
    (void)local_1022851;
    int64_t v2830;
    if ((gubid_error = gubid_fn_1017365(p0, local_1022841, INT64_C(0), &v2830))) goto function_error_1022364;
    (void)(v2830);
    gubid_bytes v2831;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050\147\165\142\151\144\137\151\163\137\141\050\147\165\142\151\144\137\145\162\162\157\162\054\040\111\116\124\066\064\137\103\050", 40}), &v2831))) goto function_error_1022364;
    int64_t v2832;
    if ((gubid_error = gubid_fn_1001154(p4, v2831, &v2832))) goto function_error_1022364;
    (void)(v2832);
    gubid_text v2833;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022841, &v2833))) goto function_error_1022364;
    gubid_bytes v2834;
    if ((gubid_error = gubid_lib_3_fn_10(v2833, &v2834))) goto function_error_1022364;
    int64_t v2835;
    if ((gubid_error = gubid_fn_1001154(p4, v2834, &v2835))) goto function_error_1022364;
    (void)(v2835);
    gubid_bytes v2836;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051\051\040\173\012\040\040\040\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\060\073\012\040\040\040\040\173\012", 33}), &v2836))) goto function_error_1022364;
    int64_t v2837;
    if ((gubid_error = gubid_fn_1001154(p4, v2836, &v2837))) goto function_error_1022364;
    (void)(v2837);
    int64_t v2838;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(7), local_1022458, &v2838))) goto function_error_1022364;
    (void)(v2838);
    int64_t v2839;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2839))) goto function_error_1022364;
    int64_t v2840;
    if ((gubid_error = gubid_fn_1020173(p0, local_1022851, p3, p4, p5, p6, p7, v2839, INT64_C(0), INT64_C(0), &v2840))) goto function_error_1022364;
    (void)(v2840);
    gubid_bytes v2841;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012\040\040\040\040\147\157\164\157\040\163\164\141\164\145\155\145\156\164\137\146\151\156\151\163\150\137", 32}), &v2841))) goto function_error_1022364;
    int64_t v2842;
    if ((gubid_error = gubid_fn_1001154(p4, v2841, &v2842))) goto function_error_1022364;
    (void)(v2842);
    gubid_text v2843;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022458, &v2843))) goto function_error_1022364;
    gubid_bytes v2844;
    if ((gubid_error = gubid_lib_3_fn_10(v2843, &v2844))) goto function_error_1022364;
    int64_t v2845;
    if ((gubid_error = gubid_fn_1001154(p4, v2844, &v2845))) goto function_error_1022364;
    (void)(v2845);
    gubid_bytes v2846;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\175\012", 8}), &v2846))) goto function_error_1022364;
    int64_t v2847;
    if ((gubid_error = gubid_fn_1001154(p4, v2846, &v2847))) goto function_error_1022364;
    (void)(v2847);
    int64_t v2848;
    if ((gubid_error = gubid_add(local_1022786, INT64_C(1), &v2848))) goto function_error_1022364;
    local_1022786 = v2848;
    (void)local_1022786;
    }
    loop_break_2824: ;
    gubid_bytes v2849;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\163\164\141\164\145\155\145\156\164\137\143\141\164\143\150\137\145\162\162\157\162\137", 26}), &v2849))) goto function_error_1022364;
    int64_t v2850;
    if ((gubid_error = gubid_fn_1001154(p4, v2849, &v2850))) goto function_error_1022364;
    (void)(v2850);
    gubid_text v2851;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022458, &v2851))) goto function_error_1022364;
    gubid_bytes v2852;
    if ((gubid_error = gubid_lib_3_fn_10(v2851, &v2852))) goto function_error_1022364;
    int64_t v2853;
    if ((gubid_error = gubid_fn_1001154(p4, v2852, &v2853))) goto function_error_1022364;
    (void)(v2853);
    gubid_bytes v2854;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\163\164\141\164\145\155\145\156\164\137\160\162\145\166\151\157\165\163\137\145\162\162\157\162\137", 33}), &v2854))) goto function_error_1022364;
    int64_t v2855;
    if ((gubid_error = gubid_fn_1001154(p4, v2854, &v2855))) goto function_error_1022364;
    (void)(v2855);
    gubid_text v2856;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022458, &v2856))) goto function_error_1022364;
    gubid_bytes v2857;
    if ((gubid_error = gubid_lib_3_fn_10(v2856, &v2857))) goto function_error_1022364;
    int64_t v2858;
    if ((gubid_error = gubid_fn_1001154(p4, v2857, &v2858))) goto function_error_1022364;
    (void)(v2858);
    gubid_bytes v2859;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\147\165\142\151\144\137\145\162\162\157\162\073\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\060\073\012\040\040\040\040\163\164\141\164\145\155\145\156\164\137\146\151\156\151\163\150\137", 54}), &v2859))) goto function_error_1022364;
    int64_t v2860;
    if ((gubid_error = gubid_fn_1001154(p4, v2859, &v2860))) goto function_error_1022364;
    (void)(v2860);
    gubid_text v2861;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022458, &v2861))) goto function_error_1022364;
    gubid_bytes v2862;
    if ((gubid_error = gubid_lib_3_fn_10(v2861, &v2862))) goto function_error_1022364;
    int64_t v2863;
    if ((gubid_error = gubid_fn_1001154(p4, v2862, &v2863))) goto function_error_1022364;
    (void)(v2863);
    gubid_bytes v2864;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\173\012", 10}), &v2864))) goto function_error_1022364;
    int64_t v2865;
    if ((gubid_error = gubid_fn_1001154(p4, v2864, &v2865))) goto function_error_1022364;
    (void)(v2865);
    int64_t v2866;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(144), local_1022482, &v2866))) goto function_error_1022364;
    (void)(v2866);
    int64_t v2867;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(152), local_1022490, &v2867))) goto function_error_1022364;
    (void)(v2867);
    int64_t v2868;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(160), local_1022498, &v2868))) goto function_error_1022364;
    (void)(v2868);
    int64_t v2869;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(168), local_1022506, &v2869))) goto function_error_1022364;
    (void)(v2869);
    int64_t v2870;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(8), local_1022458, &v2870))) goto function_error_1022364;
    (void)(v2870);
    int64_t v2871;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(176), &v2871))) goto function_error_1022364;
    int64_t local_1023081 = v2871;
    (void)local_1023081;
    int64_t v2872;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(176), INT64_C(1), &v2872))) goto function_error_1022364;
    (void)(v2872);
    int64_t v2873;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2873))) goto function_error_1022364;
    int64_t v2874;
    if ((gubid_error = gubid_fn_1020173(p0, local_1022428, p3, p4, p5, p6, p7, v2873, INT64_C(0), INT64_C(0), &v2874))) goto function_error_1022364;
    (void)(v2874);
    int64_t v2875;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(176), local_1023081, &v2875))) goto function_error_1022364;
    (void)(v2875);
    int64_t v2876;
    if ((gubid_error = gubid_fn_1005204(p0, local_1022466, local_1022474, &v2876))) goto function_error_1022364;
    (void)(v2876);
    int64_t v2877;
    if ((gubid_error = gubid_fn_1019332(p0, p4, INT64_C(1), local_1022458, local_1022512, INT64_C(8), &v2877))) goto function_error_1022364;
    (void)(v2877);
    *result = INT64_C(0);
    return 0;
    function_error_1022364: return gubid_error;
}

static int64_t gubid_fn_1023152(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1023152;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    int64_t v765;
    if ((gubid_error = gubid_fn_1001703(p0, p1, &v765))) goto function_error_1023152;
    int64_t local_1023177 = v765;
    (void)local_1023177;
    int64_t v766 = (local_1023177 == INT64_C(25));
    if (v766 != 0) {
    int64_t v2312;
    if ((gubid_error = gubid_fn_1019755(p0, p1, p2, p3, p4, &v2312))) goto function_error_1023152;
    (void)(v2312);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2313 = (local_1023177 == INT64_C(26));
    if (v2313 != 0) {
    int64_t v2336;
    if ((gubid_error = gubid_fn_1020002(p0, p1, p2, p3, p4, &v2336))) goto function_error_1023152;
    (void)(v2336);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2337 = (local_1023177 == INT64_C(32));
    int64_t v2338 = (v2337 != 0);
    if (!v2338) {
    int64_t v2339 = (local_1023177 == INT64_C(31));
    v2338 = (v2339 != 0);
    }
    if (v2338 != 0) {
    int64_t v2340;
    if ((gubid_error = gubid_fn_1013585(p0, p1, p2, p3, p4, INT64_C(0), &v2340))) goto function_error_1023152;
    int64_t local_1023274 = v2340;
    (void)local_1023274;
    gubid_bytes v2341;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\050\166\157\151\144\051\050", 11}), &v2341))) goto function_error_1023152;
    int64_t v2342;
    if ((gubid_error = gubid_fn_1001154(p3, v2341, &v2342))) goto function_error_1023152;
    (void)(v2342);
    int64_t v2343;
    if ((gubid_error = gubid_fn_1001245(p3, local_1023274, &v2343))) goto function_error_1023152;
    (void)(v2343);
    gubid_bytes v2344;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\012", 3}), &v2344))) goto function_error_1023152;
    int64_t v2345;
    if ((gubid_error = gubid_fn_1001154(p3, v2344, &v2345))) goto function_error_1023152;
    (void)(v2345);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2346 = (local_1023177 == INT64_C(14));
    if (v2346 != 0) {
    } else {
    int64_t v2347;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\163\164\141\164\145\155\145\156\164\040\151\163\040\156\157\164\040\163\165\160\160\157\162\164\145\144\040\171\145\164", 35}), &v2347))) goto function_error_1023152;
    (void)(v2347);
    }
    int64_t v2348;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(14), INT64_C(2), INT64_C(1), INT64_C(0), &v2348))) goto function_error_1023152;
    (void)(v2348);
    int64_t v2349;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v2349))) goto function_error_1023152;
    int64_t local_1023345 = v2349;
    (void)local_1023345;
    int64_t v2350;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v2350))) goto function_error_1023152;
    int64_t local_1023355 = v2350;
    (void)local_1023355;
    int64_t v2351 = (local_1023345 == p5);
    if (v2351 != 0) {
    int64_t v2352;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(176), &v2352))) goto function_error_1023152;
    int64_t v2353 = (v2352 == 0);
    if (v2353 != 0) {
    } else {
    int64_t v2354;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\040\146\151\156\141\154\040\142\154\157\143\153\040\143\141\156\156\157\164\040\162\145\164\165\162\156\040\157\162\040\154\145\141\166\145\040\141\040\154\157\157\160", 43}), &v2354))) goto function_error_1023152;
    (void)(v2354);
    }
    int64_t v2355;
    if ((gubid_error = gubid_fn_1002764(p0, local_1023355, INT64_C(8), &v2355))) goto function_error_1023152;
    int64_t local_1023400 = v2355;
    (void)local_1023400;
    int64_t v2356 = (local_1023400 == INT64_C(1));
    if (v2356 != 0) {
    } else {
    int64_t v2357;
    if ((gubid_error = gubid_fn_1001036(local_1023355, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\141\162\147\165\155\145\156\164\040\143\157\165\156\164", 24}), &v2357))) goto function_error_1023152;
    (void)(v2357);
    }
    int64_t v2358;
    if ((gubid_error = gubid_fn_1001665(p0, local_1023355, INT64_C(0), &v2358))) goto function_error_1023152;
    int64_t v2359;
    if ((gubid_error = gubid_fn_1012942(p0, v2358, p6, p2, p3, p4, INT64_C(1), &v2359))) goto function_error_1023152;
    int64_t local_1023444 = v2359;
    (void)local_1023444;
    gubid_bytes v2360;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\052\162\145\163\165\154\164\040\075\040", 14}), &v2360))) goto function_error_1023152;
    int64_t v2361;
    if ((gubid_error = gubid_fn_1001154(p3, v2360, &v2361))) goto function_error_1023152;
    (void)(v2361);
    int64_t v2362;
    if ((gubid_error = gubid_fn_1001245(p3, local_1023444, &v2362))) goto function_error_1023152;
    (void)(v2362);
    gubid_bytes v2363;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2363))) goto function_error_1023152;
    int64_t v2364;
    if ((gubid_error = gubid_fn_1001154(p3, v2363, &v2364))) goto function_error_1023152;
    (void)(v2364);
    int64_t v2427;
    if ((gubid_error = gubid_fn_1019084(p0, p3, INT64_C(0), INT64_C(0), &v2427))) goto function_error_1023152;
    (void)(v2427);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2428;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(96), &v2428))) goto function_error_1023152;
    int64_t v2429 = (local_1023345 == v2428);
    int64_t v2430 = (v2429 != 0);
    if (!v2430) {
    int64_t v2431;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(104), &v2431))) goto function_error_1023152;
    int64_t v2432 = (local_1023345 == v2431);
    v2430 = (v2432 != 0);
    }
    if (v2430 != 0) {
    int64_t v2433;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(176), &v2433))) goto function_error_1023152;
    int64_t v2434 = (v2433 == 0);
    if (v2434 != 0) {
    } else {
    int64_t v2435;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\040\146\151\156\141\154\040\142\154\157\143\153\040\143\141\156\156\157\164\040\162\145\164\165\162\156\040\157\162\040\154\145\141\166\145\040\141\040\154\157\157\160", 43}), &v2435))) goto function_error_1023152;
    (void)(v2435);
    }
    int64_t v2436;
    if ((gubid_error = gubid_fn_1002764(p0, local_1023355, INT64_C(8), &v2436))) goto function_error_1023152;
    int64_t local_1023547 = v2436;
    (void)local_1023547;
    int64_t v2437 = (local_1023547 == INT64_C(0));
    if (v2437 != 0) {
    } else {
    int64_t v2438;
    if ((gubid_error = gubid_fn_1001036(local_1023355, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\141\162\147\165\155\145\156\164\040\143\157\165\156\164", 24}), &v2438))) goto function_error_1023152;
    (void)(v2438);
    }
    int64_t v2439;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(96), &v2439))) goto function_error_1023152;
    int64_t v2440 = (local_1023345 == v2439);
    int64_t v2441 = (v2440 == 0);
    int64_t local_1023582 = v2441;
    (void)local_1023582;
    int64_t v2442;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(112), &v2442))) goto function_error_1023152;
    int64_t v2443;
    if ((gubid_error = gubid_multiply(v2442, INT64_C(2), &v2443))) goto function_error_1023152;
    int64_t v2444;
    if ((gubid_error = gubid_add(v2443, INT64_C(1), &v2444))) goto function_error_1023152;
    int64_t v2445;
    if ((gubid_error = gubid_add(v2444, local_1023582, &v2445))) goto function_error_1023152;
    int64_t v2446;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(120), &v2446))) goto function_error_1023152;
    int64_t v2447;
    if ((gubid_error = gubid_fn_1019084(p0, p3, v2445, v2446, &v2447))) goto function_error_1023152;
    (void)(v2447);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2448;
    if ((gubid_error = gubid_fn_1001703(p0, local_1023345, &v2448))) goto function_error_1023152;
    int64_t v2449 = (v2448 == INT64_C(12));
    int64_t v2450 = (v2449 == 0);
    if (v2450 != 0) {
    } else {
    int64_t v2451;
    if ((gubid_error = gubid_fn_1001036(local_1023345, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\157\156\164\162\157\154\040\146\165\156\143\164\151\157\156\040\151\163\040\157\165\164\040\157\146\040\163\143\157\160\145", 36}), &v2451))) goto function_error_1023152;
    (void)(v2451);
    }
    int64_t v2452 = (local_1023345 == INT64_C(19));
    if (v2452 != 0) {
    int64_t v2474;
    if ((gubid_error = gubid_fn_1020571(p0, local_1023345, local_1023355, p2, p3, p4, p5, p6, p7, &v2474))) goto function_error_1023152;
    (void)(v2474);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2475 = (local_1023345 == INT64_C(23));
    if (v2475 != 0) {
    int64_t v2553;
    if ((gubid_error = gubid_fn_1021015(p0, local_1023345, local_1023355, p2, p3, p4, p5, p6, p7, &v2553))) goto function_error_1023152;
    (void)(v2553);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2554 = (local_1023345 == INT64_C(66));
    if (v2554 != 0) {
    int64_t v2619;
    if ((gubid_error = gubid_fn_1021365(p0, local_1023345, local_1023355, p2, p3, p4, p5, p6, p7, &v2619))) goto function_error_1023152;
    (void)(v2619);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2620 = (local_1023345 == INT64_C(46));
    if (v2620 != 0) {
    int64_t v2754;
    if ((gubid_error = gubid_fn_1021849(p0, local_1023345, local_1023355, p2, p3, p4, p5, p6, p7, &v2754))) goto function_error_1023152;
    (void)(v2754);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2755 = (local_1023345 == INT64_C(109));
    if (v2755 != 0) {
    int64_t v2878;
    if ((gubid_error = gubid_fn_1022364(p0, local_1023345, local_1023355, p2, p3, p4, p5, p6, p7, &v2878))) goto function_error_1023152;
    (void)(v2878);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2879;
    if ((gubid_error = gubid_fn_1013585(p0, p1, p2, p3, p4, INT64_C(0), &v2879))) goto function_error_1023152;
    int64_t local_1023849 = v2879;
    (void)local_1023849;
    gubid_bytes v2880;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\050\166\157\151\144\051\050", 11}), &v2880))) goto function_error_1023152;
    int64_t v2881;
    if ((gubid_error = gubid_fn_1001154(p3, v2880, &v2881))) goto function_error_1023152;
    (void)(v2881);
    int64_t v2882;
    if ((gubid_error = gubid_fn_1001245(p3, local_1023849, &v2882))) goto function_error_1023152;
    (void)(v2882);
    gubid_bytes v2883;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\012", 3}), &v2883))) goto function_error_1023152;
    int64_t v2884;
    if ((gubid_error = gubid_fn_1001154(p3, v2883, &v2884))) goto function_error_1023152;
    (void)(v2884);
    *result = INT64_C(0);
    return 0;
    function_error_1023152: return gubid_error;
}

static int64_t gubid_fn_1023879(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1023879;
    (void)p0;
    (void)p1;
    (void)p2;
    gubid_bytes v682;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\163\164\141\164\151\143\040\151\156\164\066\064\137\164\040\147\165\142\151\144\137\146\156\137", 24}), &v682))) goto function_error_1023879;
    int64_t v683;
    if ((gubid_error = gubid_fn_1001154(p1, v682, &v683))) goto function_error_1023879;
    (void)(v683);
    gubid_text v684;
    if ((gubid_error = gubid_lib_84_fn_6(p2, &v684))) goto function_error_1023879;
    gubid_bytes v685;
    if ((gubid_error = gubid_lib_3_fn_10(v684, &v685))) goto function_error_1023879;
    int64_t v686;
    if ((gubid_error = gubid_fn_1001154(p1, v685, &v686))) goto function_error_1023879;
    (void)(v686);
    gubid_bytes v687;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v687))) goto function_error_1023879;
    int64_t v688;
    if ((gubid_error = gubid_fn_1001154(p1, v687, &v688))) goto function_error_1023879;
    (void)(v688);
    int64_t v691;
    if ((gubid_error = gubid_fn_1004526(p0, p2, &v691))) goto function_error_1023879;
    int64_t local_1023929 = v691;
    (void)local_1023929;
    int64_t v692;
    if ((gubid_error = gubid_fn_1001623(p0, local_1023929, &v692))) goto function_error_1023879;
    int64_t local_1023937 = v692;
    (void)local_1023937;
    int64_t local_1023940 = INT64_C(0);
    (void)local_1023940;
    if (0) goto loop_continue_693;
    if (0) goto loop_break_693;
    for (;;) {
    loop_continue_693: ;
    int64_t v694 = (local_1023940 < local_1023937);
    if (v694 == 0) break;
    int64_t v713;
    if ((gubid_error = gubid_fn_1001665(p0, local_1023929, local_1023940, &v713))) goto function_error_1023879;
    int64_t v714;
    if ((gubid_error = gubid_fn_1003527(p0, v713, &v714))) goto function_error_1023879;
    int64_t v715;
    if ((gubid_error = gubid_fn_1003715(p1, v714, &v715))) goto function_error_1023879;
    (void)(v715);
    gubid_bytes v716;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\160", 2}), &v716))) goto function_error_1023879;
    int64_t v717;
    if ((gubid_error = gubid_fn_1001154(p1, v716, &v717))) goto function_error_1023879;
    (void)(v717);
    gubid_text v718;
    if ((gubid_error = gubid_lib_84_fn_6(local_1023940, &v718))) goto function_error_1023879;
    gubid_bytes v719;
    if ((gubid_error = gubid_lib_3_fn_10(v718, &v719))) goto function_error_1023879;
    int64_t v720;
    if ((gubid_error = gubid_fn_1001154(p1, v719, &v720))) goto function_error_1023879;
    (void)(v720);
    gubid_bytes v721;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v721))) goto function_error_1023879;
    int64_t v722;
    if ((gubid_error = gubid_fn_1001154(p1, v721, &v722))) goto function_error_1023879;
    (void)(v722);
    int64_t v723;
    if ((gubid_error = gubid_add(local_1023940, INT64_C(1), &v723))) goto function_error_1023879;
    local_1023940 = v723;
    (void)local_1023940;
    }
    loop_break_693: ;
    int64_t v724;
    if ((gubid_error = gubid_fn_1001665(p0, p2, INT64_C(0), &v724))) goto function_error_1023879;
    int64_t v725;
    if ((gubid_error = gubid_fn_1004557(p0, v724, &v725))) goto function_error_1023879;
    int64_t v726;
    if ((gubid_error = gubid_fn_1003715(p1, v725, &v726))) goto function_error_1023879;
    (void)(v726);
    gubid_bytes v727;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\052\162\145\163\165\154\164\051", 9}), &v727))) goto function_error_1023879;
    int64_t v728;
    if ((gubid_error = gubid_fn_1001154(p1, v727, &v728))) goto function_error_1023879;
    (void)(v728);
    *result = INT64_C(0);
    return 0;
    function_error_1023879: return gubid_error;
}

static int64_t gubid_fn_1024049(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1024049;
    (void)p0;
    (void)p1;
    int64_t v408;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(48), &v408))) goto function_error_1024049;
    int64_t local_1024068 = v408;
    (void)local_1024068;
    int64_t v409;
    if ((gubid_error = gubid_lib_7_fn_21(local_1024068, p1, &v409))) goto function_error_1024049;
    int64_t local_1024076 = v409;
    (void)local_1024076;
    int64_t v410;
    if ((gubid_error = gubid_lib_7_fn_2(local_1024068, &v410))) goto function_error_1024049;
    int64_t v411 = (local_1024076 < v410);
    if (v411 != 0) {
    int64_t v412;
    if ((gubid_error = gubid_lib_7_fn_3(local_1024068, local_1024076, &v412))) goto function_error_1024049;
    int64_t v413 = (v412 == p1);
    if (v413 != 0) {
    *result = INT64_C(0);
    return 0;
    } else {
    }
    } else {
    }
    int64_t v414;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(72), &v414))) goto function_error_1024049;
    int64_t local_1024122 = v414;
    (void)local_1024122;
    int64_t v415 = (local_1024122 < INT64_C(100));
    if (v415 != 0) {
    } else {
    int64_t v416;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\146\165\156\143\164\151\157\156\040\143\141\154\154\040\156\145\163\164\151\156\147\040\145\170\143\145\145\144\163\040\164\150\145\040\154\151\155\151\164\040\157\146\040\061\060\060", 46}), &v416))) goto function_error_1024049;
    (void)(v416);
    }
    int64_t v417;
    if ((gubid_error = gubid_add(local_1024122, INT64_C(1), &v417))) goto function_error_1024049;
    int64_t v418;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(72), v417, &v418))) goto function_error_1024049;
    (void)(v418);
    int64_t v512;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(13), INT64_C(1), INT64_C(1), INT64_C(1), &v512))) goto function_error_1024049;
    (void)(v512);
    int64_t v517;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v517))) goto function_error_1024049;
    int64_t local_1024178 = v517;
    (void)local_1024178;
    int64_t v518;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v518))) goto function_error_1024049;
    int64_t local_1024188 = v518;
    (void)local_1024188;
    int64_t v519;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(2), &v519))) goto function_error_1024049;
    int64_t local_1024198 = v519;
    (void)local_1024198;
    int64_t v614;
    if ((gubid_error = gubid_fn_1004734(p0, local_1024178, INT64_C(1), &v614))) goto function_error_1024049;
    int64_t local_1024208 = v614;
    (void)local_1024208;
    int64_t v615;
    if ((gubid_error = gubid_fn_1001623(p0, local_1024208, &v615))) goto function_error_1024049;
    int64_t local_1024216 = v615;
    (void)local_1024216;
    if (local_1024216 != 0) {
    int64_t v616;
    if ((gubid_error = gubid_fn_1001773(p0, local_1024178, INT64_C(3), &v616))) goto function_error_1024049;
    (void)(v616);
    } else {
    }
    int64_t v617;
    if ((gubid_error = gubid_fn_1002624(p0, local_1024198, INT64_C(12), INT64_C(1), INT64_C(0), INT64_C(0), &v617))) goto function_error_1024049;
    (void)(v617);
    int64_t v618;
    if ((gubid_error = gubid_fn_1001665(p0, local_1024198, INT64_C(0), &v618))) goto function_error_1024049;
    int64_t v619;
    if ((gubid_error = gubid_fn_1004734(p0, v618, INT64_C(0), &v619))) goto function_error_1024049;
    int64_t local_1024263 = v619;
    (void)local_1024263;
    int64_t v620;
    if ((gubid_error = gubid_fn_1001623(p0, local_1024263, &v620))) goto function_error_1024049;
    int64_t v621 = (v620 == INT64_C(1));
    if (v621 != 0) {
    } else {
    int64_t v622;
    if ((gubid_error = gubid_fn_1001036(local_1024198, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\163\151\147\156\141\164\165\162\145", 21}), &v622))) goto function_error_1024049;
    (void)(v622);
    }
    int64_t v623;
    if ((gubid_error = gubid_fn_1001665(p0, local_1024263, INT64_C(0), &v623))) goto function_error_1024049;
    int64_t local_1024297 = v623;
    (void)local_1024297;
    int64_t v624 = (INT64_C(999999) < local_1024297);
    if (v624 != 0) {
    } else {
    int64_t v625;
    if ((gubid_error = gubid_fn_1001036(local_1024297, ((gubid_text){(const unsigned char *)"\164\150\145\040\162\145\164\165\162\156\040\146\165\156\143\164\151\157\156\040\155\165\163\164\040\150\141\166\145\040\151\164\163\040\157\167\156\040\141\162\147\165\155\145\156\164\040\144\145\146\151\156\151\164\151\157\156", 57}), &v625))) goto function_error_1024049;
    (void)(v625);
    }
    int64_t v626;
    if ((gubid_error = gubid_fn_1003527(p0, local_1024297, &v626))) goto function_error_1024049;
    int64_t v630;
    if ((gubid_error = gubid_fn_1004557(p0, local_1024178, &v630))) goto function_error_1024049;
    int64_t v631 = (v626 == v630);
    if (v631 != 0) {
    } else {
    int64_t v632;
    if ((gubid_error = gubid_fn_1001036(local_1024297, ((gubid_text){(const unsigned char *)"\164\150\145\040\162\145\164\165\162\156\040\146\165\156\143\164\151\157\156\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\164\171\160\145", 44}), &v632))) goto function_error_1024049;
    (void)(v632);
    }
    int64_t v634;
    if ((gubid_error = gubid_fn_1001299(&v634))) goto function_error_1024049;
    int64_t local_1024349 = v634;
    (void)local_1024349;
    int64_t v635;
    if ((gubid_error = gubid_lib_7_fn_12(local_1024068, local_1024076, p1, &v635))) goto function_error_1024049;
    (void)(v635);
    int64_t v636;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(56), &v636))) goto function_error_1024049;
    int64_t v637;
    if ((gubid_error = gubid_lib_7_fn_12(v636, local_1024076, local_1024349, &v637))) goto function_error_1024049;
    (void)(v637);
    int64_t v638;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v638))) goto function_error_1024049;
    int64_t local_1024378 = v638;
    (void)local_1024378;
    int64_t v639;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(88), &v639))) goto function_error_1024049;
    int64_t local_1024386 = v639;
    (void)local_1024386;
    int64_t v640;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(96), &v640))) goto function_error_1024049;
    int64_t local_1024394 = v640;
    (void)local_1024394;
    int64_t v641;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(104), &v641))) goto function_error_1024049;
    int64_t local_1024402 = v641;
    (void)local_1024402;
    int64_t v642;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(112), &v642))) goto function_error_1024049;
    int64_t local_1024410 = v642;
    (void)local_1024410;
    int64_t v643;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(120), &v643))) goto function_error_1024049;
    int64_t local_1024418 = v643;
    (void)local_1024418;
    int64_t v644;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(128), &v644))) goto function_error_1024049;
    int64_t local_1024426 = v644;
    (void)local_1024426;
    int64_t v645;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(136), &v645))) goto function_error_1024049;
    int64_t local_1024434 = v645;
    (void)local_1024434;
    int64_t v646;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(144), &v646))) goto function_error_1024049;
    int64_t local_1024442 = v646;
    (void)local_1024442;
    int64_t v647;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v647))) goto function_error_1024049;
    int64_t local_1024450 = v647;
    (void)local_1024450;
    int64_t v648;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(160), &v648))) goto function_error_1024049;
    int64_t local_1024458 = v648;
    (void)local_1024458;
    int64_t v649;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(168), &v649))) goto function_error_1024049;
    int64_t local_1024466 = v649;
    (void)local_1024466;
    int64_t v650;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(176), &v650))) goto function_error_1024049;
    int64_t local_1024474 = v650;
    (void)local_1024474;
    int64_t v651;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v651))) goto function_error_1024049;
    int64_t v652;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(80), v651, &v652))) goto function_error_1024049;
    (void)(v652);
    int64_t v653;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v653))) goto function_error_1024049;
    int64_t v654;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(88), v653, &v654))) goto function_error_1024049;
    (void)(v654);
    int64_t v655;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(96), INT64_C(0), &v655))) goto function_error_1024049;
    (void)(v655);
    int64_t v656;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(104), INT64_C(0), &v656))) goto function_error_1024049;
    (void)(v656);
    int64_t v657;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(112), INT64_C(0), &v657))) goto function_error_1024049;
    (void)(v657);
    int64_t v658;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(120), INT64_C(0), &v658))) goto function_error_1024049;
    (void)(v658);
    int64_t v659;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(128), INT64_C(0), &v659))) goto function_error_1024049;
    (void)(v659);
    int64_t v660;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(136), INT64_C(0), &v660))) goto function_error_1024049;
    (void)(v660);
    int64_t v661;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(144), INT64_C(0), &v661))) goto function_error_1024049;
    (void)(v661);
    int64_t v662;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(152), INT64_C(0), &v662))) goto function_error_1024049;
    (void)(v662);
    int64_t v663;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(160), INT64_C(0), &v663))) goto function_error_1024049;
    (void)(v663);
    int64_t v664;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(168), INT64_C(0), &v664))) goto function_error_1024049;
    (void)(v664);
    int64_t v665;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(176), INT64_C(0), &v665))) goto function_error_1024049;
    (void)(v665);
    int64_t v668;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(0), p1, &v668))) goto function_error_1024049;
    (void)(v668);
    int64_t v729;
    if ((gubid_error = gubid_fn_1023879(p0, local_1024349, p1, &v729))) goto function_error_1024049;
    (void)(v729);
    gubid_bytes v730;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\173\012\040\040\040\040\151\156\164\066\064\137\164\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\060\073\040\151\146\040\050\060\051\040\147\157\164\157\040\146\165\156\143\164\151\157\156\137\145\162\162\157\162\137", 59}), &v730))) goto function_error_1024049;
    int64_t v731;
    if ((gubid_error = gubid_fn_1001154(local_1024349, v730, &v731))) goto function_error_1024049;
    (void)(v731);
    gubid_text v732;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v732))) goto function_error_1024049;
    gubid_bytes v733;
    if ((gubid_error = gubid_lib_3_fn_10(v732, &v733))) goto function_error_1024049;
    int64_t v734;
    if ((gubid_error = gubid_fn_1001154(local_1024349, v733, &v734))) goto function_error_1024049;
    (void)(v734);
    gubid_bytes v735;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v735))) goto function_error_1024049;
    int64_t v736;
    if ((gubid_error = gubid_fn_1001154(local_1024349, v735, &v736))) goto function_error_1024049;
    (void)(v736);
    int64_t local_1024633 = INT64_C(0);
    (void)local_1024633;
    if (0) goto loop_continue_737;
    if (0) goto loop_break_737;
    for (;;) {
    loop_continue_737: ;
    int64_t v738 = (local_1024633 < local_1024216);
    if (v738 == 0) break;
    gubid_bytes v739;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\050\166\157\151\144\051\160", 11}), &v739))) goto function_error_1024049;
    int64_t v740;
    if ((gubid_error = gubid_fn_1001154(local_1024349, v739, &v740))) goto function_error_1024049;
    (void)(v740);
    gubid_text v741;
    if ((gubid_error = gubid_lib_84_fn_6(local_1024633, &v741))) goto function_error_1024049;
    gubid_bytes v742;
    if ((gubid_error = gubid_lib_3_fn_10(v741, &v742))) goto function_error_1024049;
    int64_t v743;
    if ((gubid_error = gubid_fn_1001154(local_1024349, v742, &v743))) goto function_error_1024049;
    (void)(v743);
    gubid_bytes v744;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v744))) goto function_error_1024049;
    int64_t v745;
    if ((gubid_error = gubid_fn_1001154(local_1024349, v744, &v745))) goto function_error_1024049;
    (void)(v745);
    int64_t v746;
    if ((gubid_error = gubid_add(local_1024633, INT64_C(1), &v746))) goto function_error_1024049;
    local_1024633 = v746;
    (void)local_1024633;
    }
    loop_break_737: ;
    int64_t v2891;
    if ((gubid_error = gubid_fn_1020173(p0, local_1024188, local_1024208, local_1024349, p1, local_1024198, local_1024297, INT64_C(0), INT64_C(1), INT64_C(0), &v2891))) goto function_error_1024049;
    (void)(v2891);
    gubid_bytes v2892;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\146\165\156\143\164\151\157\156\137\145\162\162\157\162\137", 19}), &v2892))) goto function_error_1024049;
    int64_t v2893;
    if ((gubid_error = gubid_fn_1001154(local_1024349, v2892, &v2893))) goto function_error_1024049;
    (void)(v2893);
    gubid_text v2894;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v2894))) goto function_error_1024049;
    gubid_bytes v2895;
    if ((gubid_error = gubid_lib_3_fn_10(v2894, &v2895))) goto function_error_1024049;
    int64_t v2896;
    if ((gubid_error = gubid_fn_1001154(local_1024349, v2895, &v2896))) goto function_error_1024049;
    (void)(v2896);
    gubid_bytes v2897;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\162\145\164\165\162\156\040\147\165\142\151\144\137\145\162\162\157\162\073\012\175\012", 24}), &v2897))) goto function_error_1024049;
    int64_t v2898;
    if ((gubid_error = gubid_fn_1001154(local_1024349, v2897, &v2898))) goto function_error_1024049;
    (void)(v2898);
    int64_t v2899;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v2899))) goto function_error_1024049;
    int64_t v2900;
    if ((gubid_error = gubid_lib_7_fn_10(v2899, &v2900))) goto function_error_1024049;
    (void)(v2900);
    int64_t v2901;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(88), &v2901))) goto function_error_1024049;
    int64_t v2902;
    if ((gubid_error = gubid_lib_7_fn_10(v2901, &v2902))) goto function_error_1024049;
    (void)(v2902);
    int64_t v2903;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(80), local_1024378, &v2903))) goto function_error_1024049;
    (void)(v2903);
    int64_t v2904;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(88), local_1024386, &v2904))) goto function_error_1024049;
    (void)(v2904);
    int64_t v2905;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(96), local_1024394, &v2905))) goto function_error_1024049;
    (void)(v2905);
    int64_t v2906;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(104), local_1024402, &v2906))) goto function_error_1024049;
    (void)(v2906);
    int64_t v2907;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(112), local_1024410, &v2907))) goto function_error_1024049;
    (void)(v2907);
    int64_t v2908;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(120), local_1024418, &v2908))) goto function_error_1024049;
    (void)(v2908);
    int64_t v2909;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(128), local_1024426, &v2909))) goto function_error_1024049;
    (void)(v2909);
    int64_t v2910;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(136), local_1024434, &v2910))) goto function_error_1024049;
    (void)(v2910);
    int64_t v2911;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(144), local_1024442, &v2911))) goto function_error_1024049;
    (void)(v2911);
    int64_t v2912;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(152), local_1024450, &v2912))) goto function_error_1024049;
    (void)(v2912);
    int64_t v2913;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(160), local_1024458, &v2913))) goto function_error_1024049;
    (void)(v2913);
    int64_t v2914;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(168), local_1024466, &v2914))) goto function_error_1024049;
    (void)(v2914);
    int64_t v2915;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(176), local_1024474, &v2915))) goto function_error_1024049;
    (void)(v2915);
    int64_t v2916;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(72), local_1024122, &v2916))) goto function_error_1024049;
    (void)(v2916);
    *result = INT64_C(0);
    return 0;
    function_error_1024049: return gubid_error;
}

static int64_t gubid_fn_1024879(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1024879;
    (void)p0;
    (void)p1;
    int64_t v3027;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(272), &v3027))) goto function_error_1024879;
    int64_t local_1024898 = v3027;
    (void)local_1024898;
    int64_t v3028;
    if ((gubid_error = gubid_lib_7_fn_21(local_1024898, p1, &v3028))) goto function_error_1024879;
    int64_t local_1024906 = v3028;
    (void)local_1024906;
    int64_t local_1024909 = INT64_C(0);
    (void)local_1024909;
    int64_t v3029;
    if ((gubid_error = gubid_lib_7_fn_2(local_1024898, &v3029))) goto function_error_1024879;
    int64_t v3030 = (local_1024906 < v3029);
    if (v3030 != 0) {
    int64_t v3031;
    if ((gubid_error = gubid_lib_7_fn_3(local_1024898, local_1024906, &v3031))) goto function_error_1024879;
    int64_t v3032 = (v3031 == p1);
    local_1024909 = v3032;
    (void)local_1024909;
    } else {
    }
    *result = local_1024909;
    return 0;
    function_error_1024879: return gubid_error;
}

static int64_t gubid_fn_1024943(int64_t p0, int64_t p1, gubid_text p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1024943;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v3621;
    if ((gubid_error = gubid_fn_1024879(p0, INT64_C(2), &v3621))) goto function_error_1024943;
    if (v3621 != 0) {
    gubid_bytes v3622;
    if ((gubid_error = gubid_lib_3_fn_10(p2, &v3622))) goto function_error_1024943;
    int64_t v3623;
    if ((gubid_error = gubid_fn_1001154(p1, v3622, &v3623))) goto function_error_1024943;
    (void)(v3623);
    gubid_bytes v3624;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\151\157\137\143\154\145\141\156\165\160\050\051\073\012", 20}), &v3624))) goto function_error_1024943;
    int64_t v3625;
    if ((gubid_error = gubid_fn_1001154(p1, v3624, &v3625))) goto function_error_1024943;
    (void)(v3625);
    } else {
    }
    int64_t v3626;
    if ((gubid_error = gubid_fn_1024879(p0, INT64_C(3), &v3626))) goto function_error_1024943;
    if (v3626 != 0) {
    gubid_bytes v3627;
    if ((gubid_error = gubid_lib_3_fn_10(p2, &v3627))) goto function_error_1024943;
    int64_t v3628;
    if ((gubid_error = gubid_fn_1001154(p1, v3627, &v3628))) goto function_error_1024943;
    (void)(v3628);
    gubid_bytes v3629;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\142\171\164\145\163\137\143\154\145\141\156\165\160\050\051\073\012", 23}), &v3629))) goto function_error_1024943;
    int64_t v3630;
    if ((gubid_error = gubid_fn_1001154(p1, v3629, &v3630))) goto function_error_1024943;
    (void)(v3630);
    } else {
    }
    int64_t v3631;
    if ((gubid_error = gubid_fn_1024879(p0, INT64_C(4), &v3631))) goto function_error_1024943;
    if (v3631 != 0) {
    gubid_bytes v3632;
    if ((gubid_error = gubid_lib_3_fn_10(p2, &v3632))) goto function_error_1024943;
    int64_t v3633;
    if ((gubid_error = gubid_fn_1001154(p1, v3632, &v3633))) goto function_error_1024943;
    (void)(v3633);
    gubid_bytes v3634;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\142\151\156\141\162\171\137\146\151\154\145\137\143\154\145\141\156\165\160\050\051\073\012", 29}), &v3634))) goto function_error_1024943;
    int64_t v3635;
    if ((gubid_error = gubid_fn_1001154(p1, v3634, &v3635))) goto function_error_1024943;
    (void)(v3635);
    } else {
    }
    int64_t v3636;
    if ((gubid_error = gubid_fn_1024879(p0, INT64_C(5), &v3636))) goto function_error_1024943;
    if (v3636 != 0) {
    gubid_bytes v3637;
    if ((gubid_error = gubid_lib_3_fn_10(p2, &v3637))) goto function_error_1024943;
    int64_t v3638;
    if ((gubid_error = gubid_fn_1001154(p1, v3637, &v3638))) goto function_error_1024943;
    (void)(v3638);
    gubid_bytes v3639;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\156\165\155\145\162\151\143\137\142\165\146\146\145\162\137\143\154\145\141\156\165\160\050\051\073\012", 32}), &v3639))) goto function_error_1024943;
    int64_t v3640;
    if ((gubid_error = gubid_fn_1001154(p1, v3639, &v3640))) goto function_error_1024943;
    (void)(v3640);
    } else {
    }
    int64_t v3641;
    if ((gubid_error = gubid_fn_1024879(p0, INT64_C(6), &v3641))) goto function_error_1024943;
    if (v3641 != 0) {
    gubid_bytes v3642;
    if ((gubid_error = gubid_lib_3_fn_10(p2, &v3642))) goto function_error_1024943;
    int64_t v3643;
    if ((gubid_error = gubid_fn_1001154(p1, v3642, &v3643))) goto function_error_1024943;
    (void)(v3643);
    gubid_bytes v3644;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\160\157\163\151\164\151\157\156\145\144\137\146\151\154\145\137\143\154\145\141\156\165\160\050\051\073\012", 33}), &v3644))) goto function_error_1024943;
    int64_t v3645;
    if ((gubid_error = gubid_fn_1001154(p1, v3644, &v3645))) goto function_error_1024943;
    (void)(v3645);
    } else {
    }
    int64_t v3646;
    if ((gubid_error = gubid_fn_1024879(p0, INT64_C(84), &v3646))) goto function_error_1024943;
    if (v3646 != 0) {
    gubid_bytes v3647;
    if ((gubid_error = gubid_lib_3_fn_10(p2, &v3647))) goto function_error_1024943;
    int64_t v3648;
    if ((gubid_error = gubid_fn_1001154(p1, v3647, &v3648))) goto function_error_1024943;
    (void)(v3648);
    gubid_bytes v3649;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\160\162\157\143\145\163\163\137\143\154\145\141\156\165\160\050\051\073\012", 25}), &v3649))) goto function_error_1024943;
    int64_t v3650;
    if ((gubid_error = gubid_fn_1001154(p1, v3649, &v3650))) goto function_error_1024943;
    (void)(v3650);
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1024943: return gubid_error;
}

static int64_t gubid_fn_1025147(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1025147;
    (void)p0;
    (void)p1;
    (void)p2;
    gubid_bytes v2942;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\164\171\160\145\144\145\146\040\163\164\162\165\143\164\040\173\040", 17}), &v2942))) goto function_error_1025147;
    int64_t v2943;
    if ((gubid_error = gubid_fn_1001154(p1, v2942, &v2943))) goto function_error_1025147;
    (void)(v2943);
    int64_t v2944;
    if ((gubid_error = gubid_fn_1001623(p0, p2, &v2944))) goto function_error_1025147;
    int64_t local_1025176 = v2944;
    (void)local_1025176;
    int64_t v2945 = (local_1025176 == INT64_C(0));
    if (v2945 != 0) {
    gubid_bytes v2946;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\165\156\163\151\147\156\145\144\040\143\150\141\162\040\137\145\155\160\164\171\073", 21}), &v2946))) goto function_error_1025147;
    int64_t v2947;
    if ((gubid_error = gubid_fn_1001154(p1, v2946, &v2947))) goto function_error_1025147;
    (void)(v2947);
    } else {
    }
    int64_t local_1025201 = INT64_C(0);
    (void)local_1025201;
    if (0) goto loop_continue_2948;
    if (0) goto loop_break_2948;
    for (;;) {
    loop_continue_2948: ;
    int64_t v2949 = (local_1025201 < local_1025176);
    if (v2949 == 0) break;
    if (local_1025201 != 0) {
    gubid_bytes v2950;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040", 1}), &v2950))) goto function_error_1025147;
    int64_t v2951;
    if ((gubid_error = gubid_fn_1001154(p1, v2950, &v2951))) goto function_error_1025147;
    (void)(v2951);
    } else {
    }
    int64_t v2952;
    if ((gubid_error = gubid_fn_1001665(p0, p2, local_1025201, &v2952))) goto function_error_1025147;
    int64_t v2953;
    if ((gubid_error = gubid_fn_1003715(p1, v2952, &v2953))) goto function_error_1025147;
    (void)(v2953);
    gubid_bytes v2954;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\146", 2}), &v2954))) goto function_error_1025147;
    int64_t v2955;
    if ((gubid_error = gubid_fn_1001154(p1, v2954, &v2955))) goto function_error_1025147;
    (void)(v2955);
    gubid_text v2956;
    if ((gubid_error = gubid_lib_84_fn_6(local_1025201, &v2956))) goto function_error_1025147;
    gubid_bytes v2957;
    if ((gubid_error = gubid_lib_3_fn_10(v2956, &v2957))) goto function_error_1025147;
    int64_t v2958;
    if ((gubid_error = gubid_fn_1001154(p1, v2957, &v2958))) goto function_error_1025147;
    (void)(v2958);
    gubid_bytes v2959;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073", 1}), &v2959))) goto function_error_1025147;
    int64_t v2960;
    if ((gubid_error = gubid_fn_1001154(p1, v2959, &v2960))) goto function_error_1025147;
    (void)(v2960);
    int64_t v2961;
    if ((gubid_error = gubid_add(local_1025201, INT64_C(1), &v2961))) goto function_error_1025147;
    local_1025201 = v2961;
    (void)local_1025201;
    }
    loop_break_2948: ;
    gubid_bytes v2962;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\175\040\147\165\142\151\144\137\141\147\147\162\145\147\141\164\145\137", 19}), &v2962))) goto function_error_1025147;
    int64_t v2963;
    if ((gubid_error = gubid_fn_1001154(p1, v2962, &v2963))) goto function_error_1025147;
    (void)(v2963);
    gubid_text v2964;
    if ((gubid_error = gubid_lib_84_fn_6(p2, &v2964))) goto function_error_1025147;
    gubid_bytes v2965;
    if ((gubid_error = gubid_lib_3_fn_10(v2964, &v2965))) goto function_error_1025147;
    int64_t v2966;
    if ((gubid_error = gubid_fn_1001154(p1, v2965, &v2966))) goto function_error_1025147;
    (void)(v2966);
    gubid_bytes v2967;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2967))) goto function_error_1025147;
    int64_t v2968;
    if ((gubid_error = gubid_fn_1001154(p1, v2967, &v2968))) goto function_error_1025147;
    (void)(v2968);
    *result = INT64_C(0);
    return 0;
    function_error_1025147: return gubid_error;
}

static int64_t gubid_fn_1025325(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1025325;
    (void)p0;
    int64_t v2935;
    if ((gubid_error = gubid_fn_1001299(&v2935))) goto function_error_1025325;
    int64_t local_1025339 = v2935;
    (void)local_1025339;
    gubid_bytes v2936;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\043\151\156\143\154\165\144\145\040\074\163\164\144\151\156\164\056\150\076\012\043\151\156\143\154\165\144\145\040\074\163\164\144\144\145\146\056\150\076\012\043\151\156\143\154\165\144\145\040\074\151\156\164\164\171\160\145\163\056\150\076\012\043\151\156\143\154\165\144\145\040\074\163\164\144\151\157\056\150\076\012\164\171\160\145\144\145\146\040\163\164\162\165\143\164\040\173\040\143\157\156\163\164\040\165\156\163\151\147\156\145\144\040\143\150\141\162\040\052\144\141\164\141\073\040\163\151\172\145\137\164\040\154\145\156\147\164\150\073\040\175\040\147\165\142\151\144\137\164\145\170\164\073\012\164\171\160\145\144\145\146\040\163\164\162\165\143\164\040\173\040\143\157\156\163\164\040\165\156\163\151\147\156\145\144\040\143\150\141\162\040\052\144\141\164\141\073\040\163\151\172\145\137\164\040\154\145\156\147\164\150\073\040\175\040\147\165\142\151\144\137\142\171\164\145\163\073\012", 228}), &v2936))) goto function_error_1025325;
    int64_t v2937;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v2936, &v2937))) goto function_error_1025325;
    (void)(v2937);
    int64_t v2938;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(232), &v2938))) goto function_error_1025325;
    int64_t local_1025356 = v2938;
    (void)local_1025356;
    int64_t local_1025359 = INT64_C(0);
    (void)local_1025359;
    if (0) goto loop_continue_2939;
    if (0) goto loop_break_2939;
    for (;;) {
    loop_continue_2939: ;
    int64_t v2940;
    if ((gubid_error = gubid_lib_7_fn_2(local_1025356, &v2940))) goto function_error_1025325;
    int64_t v2941 = (local_1025359 < v2940);
    if (v2941 == 0) break;
    int64_t v2969;
    if ((gubid_error = gubid_lib_7_fn_3(local_1025356, local_1025359, &v2969))) goto function_error_1025325;
    int64_t v2970;
    if ((gubid_error = gubid_fn_1025147(p0, local_1025339, v2969, &v2970))) goto function_error_1025325;
    (void)(v2970);
    int64_t v2971;
    if ((gubid_error = gubid_add(local_1025359, INT64_C(1), &v2971))) goto function_error_1025325;
    local_1025359 = v2971;
    (void)local_1025359;
    }
    loop_break_2939: ;
    int64_t v2972;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(328), &v2972))) goto function_error_1025325;
    if (v2972 != 0) {
    gubid_bytes v2973;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\141\144\144\050\151\156\164\066\064\137\164\040\141\054\040\151\156\164\066\064\137\164\040\142\054\040\151\156\164\066\064\137\164\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\151\146\040\050\050\142\040\076\040\060\040\046\046\040\141\040\076\040\111\116\124\066\064\137\115\101\130\040\055\040\142\051\040\174\174\040\050\142\040\074\040\060\040\046\046\040\141\040\074\040\111\116\124\066\064\137\115\111\116\040\055\040\142\051\051\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\052\162\145\163\165\154\164\040\075\040\141\040\053\040\142\073\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 180}), &v2973))) goto function_error_1025325;
    int64_t v2974;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v2973, &v2974))) goto function_error_1025325;
    (void)(v2974);
    } else {
    }
    int64_t v2975;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(336), &v2975))) goto function_error_1025325;
    if (v2975 != 0) {
    gubid_bytes v2976;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\141\142\163\157\154\165\164\145\050\151\156\164\066\064\137\164\040\141\054\040\151\156\164\066\064\137\164\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\151\146\040\050\141\040\075\075\040\111\116\124\066\064\137\115\111\116\051\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\052\162\145\163\165\154\164\040\075\040\141\040\074\040\060\040\077\040\055\141\040\072\040\141\073\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 137}), &v2976))) goto function_error_1025325;
    int64_t v2977;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v2976, &v2977))) goto function_error_1025325;
    (void)(v2977);
    } else {
    }
    int64_t v2978;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(344), &v2978))) goto function_error_1025325;
    if (v2978 != 0) {
    gubid_bytes v2979;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\144\151\166\151\144\145\050\151\156\164\066\064\137\164\040\141\054\040\151\156\164\066\064\137\164\040\142\054\040\151\156\164\066\064\137\164\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\151\146\040\050\041\142\051\040\162\145\164\165\162\156\040\064\071\073\012\040\040\040\040\151\146\040\050\141\040\075\075\040\111\116\124\066\064\137\115\111\116\040\046\046\040\142\040\075\075\040\055\061\051\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\052\162\145\163\165\154\164\040\075\040\141\040\057\040\142\073\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 171}), &v2979))) goto function_error_1025325;
    int64_t v2980;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v2979, &v2980))) goto function_error_1025325;
    (void)(v2980);
    } else {
    }
    int64_t v2981;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(352), &v2981))) goto function_error_1025325;
    if (v2981 != 0) {
    gubid_bytes v2982;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\155\165\154\164\151\160\154\171\050\151\156\164\066\064\137\164\040\141\054\040\151\156\164\066\064\137\164\040\142\054\040\151\156\164\066\064\137\164\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\151\146\040\050\050\141\040\076\040\060\040\046\046\040\142\040\076\040\060\040\046\046\040\141\040\076\040\111\116\124\066\064\137\115\101\130\040\057\040\142\051\040\174\174\012\040\040\040\040\040\040\040\040\050\141\040\076\040\060\040\046\046\040\142\040\074\040\060\040\046\046\040\142\040\074\040\111\116\124\066\064\137\115\111\116\040\057\040\141\051\040\174\174\012\040\040\040\040\040\040\040\040\050\141\040\074\040\060\040\046\046\040\142\040\076\040\060\040\046\046\040\141\040\074\040\111\116\124\066\064\137\115\111\116\040\057\040\142\051\040\174\174\012\040\040\040\040\040\040\040\040\050\141\040\074\040\060\040\046\046\040\142\040\074\040\060\040\046\046\040\141\040\074\040\111\116\124\066\064\137\115\101\130\040\057\040\142\051\051\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\052\162\145\163\165\154\164\040\075\040\141\040\052\040\142\073\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 309}), &v2982))) goto function_error_1025325;
    int64_t v2983;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v2982, &v2983))) goto function_error_1025325;
    (void)(v2983);
    } else {
    }
    int64_t v2984;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(360), &v2984))) goto function_error_1025325;
    if (v2984 != 0) {
    gubid_bytes v2985;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\156\145\147\141\164\145\050\151\156\164\066\064\137\164\040\141\054\040\151\156\164\066\064\137\164\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\151\146\040\050\141\040\075\075\040\111\116\124\066\064\137\115\111\116\051\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\052\162\145\163\165\154\164\040\075\040\055\141\073\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 123}), &v2985))) goto function_error_1025325;
    int64_t v2986;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v2985, &v2986))) goto function_error_1025325;
    (void)(v2986);
    } else {
    }
    int64_t v2987;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(368), &v2987))) goto function_error_1025325;
    if (v2987 != 0) {
    gubid_bytes v2988;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\162\145\155\141\151\156\144\145\162\050\151\156\164\066\064\137\164\040\141\054\040\151\156\164\066\064\137\164\040\142\054\040\151\156\164\066\064\137\164\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\151\146\040\050\041\142\051\040\162\145\164\165\162\156\040\064\071\073\012\040\040\040\040\052\162\145\163\165\154\164\040\075\040\050\141\040\075\075\040\111\116\124\066\064\137\115\111\116\040\046\046\040\142\040\075\075\040\055\061\051\040\077\040\060\040\072\040\141\040\045\040\142\073\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 163}), &v2988))) goto function_error_1025325;
    int64_t v2989;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v2988, &v2989))) goto function_error_1025325;
    (void)(v2989);
    } else {
    }
    int64_t v2990;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(376), &v2990))) goto function_error_1025325;
    if (v2990 != 0) {
    gubid_bytes v2991;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\163\165\142\164\162\141\143\164\050\151\156\164\066\064\137\164\040\141\054\040\151\156\164\066\064\137\164\040\142\054\040\151\156\164\066\064\137\164\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\151\146\040\050\050\142\040\076\040\060\040\046\046\040\141\040\074\040\111\116\124\066\064\137\115\111\116\040\053\040\142\051\040\174\174\040\050\142\040\074\040\060\040\046\046\040\141\040\076\040\111\116\124\066\064\137\115\101\130\040\053\040\142\051\051\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\052\162\145\163\165\154\164\040\075\040\141\040\055\040\142\073\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 185}), &v2991))) goto function_error_1025325;
    int64_t v2992;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v2991, &v2992))) goto function_error_1025325;
    (void)(v2992);
    } else {
    }
    int64_t v2993;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(208), &v2993))) goto function_error_1025325;
    if (v2993 != 0) {
    gubid_bytes v2994;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\151\163\137\141\050\151\156\164\066\064\137\164\040\166\141\154\165\145\054\040\151\156\164\066\064\137\164\040\145\170\160\145\143\164\145\144\051\040\173\012\040\040\040\040\151\146\040\050\166\141\154\165\145\040\075\075\040\061\051\040\166\141\154\165\145\040\075\040\111\116\124\066\064\137\103\050\067\051\073\012\040\040\040\040\167\150\151\154\145\040\050\166\141\154\165\145\051\040\173\012\040\040\040\040\040\040\040\040\151\146\040\050\166\141\154\165\145\040\075\075\040\145\170\160\145\143\164\145\144\051\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\040\040\040\040\163\167\151\164\143\150\040\050\166\141\154\165\145\051\040\173\012", 183}), &v2994))) goto function_error_1025325;
    int64_t v2995;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v2994, &v2995))) goto function_error_1025325;
    (void)(v2995);
    int64_t v2996;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(216), &v2996))) goto function_error_1025325;
    int64_t local_1025587 = v2996;
    (void)local_1025587;
    int64_t local_1025590 = INT64_C(0);
    (void)local_1025590;
    if (0) goto loop_continue_2997;
    if (0) goto loop_break_2997;
    for (;;) {
    loop_continue_2997: ;
    int64_t v2998;
    if ((gubid_error = gubid_lib_7_fn_2(local_1025587, &v2998))) goto function_error_1025325;
    int64_t v2999 = (local_1025590 < v2998);
    if (v2999 == 0) break;
    gubid_bytes v3000;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\040\040\040\040\143\141\163\145\040\111\116\124\066\064\137\103\050", 21}), &v3000))) goto function_error_1025325;
    int64_t v3001;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3000, &v3001))) goto function_error_1025325;
    (void)(v3001);
    int64_t v3002;
    if ((gubid_error = gubid_lib_7_fn_3(local_1025587, local_1025590, &v3002))) goto function_error_1025325;
    gubid_text v3003;
    if ((gubid_error = gubid_lib_84_fn_6(v3002, &v3003))) goto function_error_1025325;
    gubid_bytes v3004;
    if ((gubid_error = gubid_lib_3_fn_10(v3003, &v3004))) goto function_error_1025325;
    int64_t v3005;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3004, &v3005))) goto function_error_1025325;
    (void)(v3005);
    gubid_bytes v3006;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\072\040\166\141\154\165\145\040\075\040\111\116\124\066\064\137\103\050", 19}), &v3006))) goto function_error_1025325;
    int64_t v3007;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3006, &v3007))) goto function_error_1025325;
    (void)(v3007);
    int64_t v3008;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(224), &v3008))) goto function_error_1025325;
    int64_t v3009;
    if ((gubid_error = gubid_lib_7_fn_3(v3008, local_1025590, &v3009))) goto function_error_1025325;
    gubid_text v3010;
    if ((gubid_error = gubid_lib_84_fn_6(v3009, &v3010))) goto function_error_1025325;
    gubid_bytes v3011;
    if ((gubid_error = gubid_lib_3_fn_10(v3010, &v3011))) goto function_error_1025325;
    int64_t v3012;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3011, &v3012))) goto function_error_1025325;
    (void)(v3012);
    gubid_bytes v3013;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\040\142\162\145\141\153\073\012", 10}), &v3013))) goto function_error_1025325;
    int64_t v3014;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3013, &v3014))) goto function_error_1025325;
    (void)(v3014);
    int64_t v3015;
    if ((gubid_error = gubid_add(local_1025590, INT64_C(1), &v3015))) goto function_error_1025325;
    local_1025590 = v3015;
    (void)local_1025590;
    }
    loop_break_2997: ;
    gubid_bytes v3016;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\040\040\040\040\144\145\146\141\165\154\164\072\040\162\145\164\165\162\156\040\060\073\012\040\040\040\040\040\040\040\040\175\012\040\040\040\040\175\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 59}), &v3016))) goto function_error_1025325;
    int64_t v3017;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3016, &v3017))) goto function_error_1025325;
    (void)(v3017);
    } else {
    }
    gubid_bytes v3018;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012", 1}), &v3018))) goto function_error_1025325;
    int64_t v3019;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3018, &v3019))) goto function_error_1025325;
    (void)(v3019);
    int64_t v3020;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(200), &v3020))) goto function_error_1025325;
    int64_t local_1025713 = v3020;
    (void)local_1025713;
    int64_t local_1025716 = INT64_C(0);
    (void)local_1025716;
    if (0) goto loop_continue_3021;
    if (0) goto loop_break_3021;
    for (;;) {
    loop_continue_3021: ;
    int64_t v3022;
    if ((gubid_error = gubid_lib_7_fn_2(local_1025713, &v3022))) goto function_error_1025325;
    int64_t v3023 = (local_1025716 < v3022);
    if (v3023 == 0) break;
    int64_t v3024;
    if ((gubid_error = gubid_lib_7_fn_3(local_1025713, local_1025716, &v3024))) goto function_error_1025325;
    int64_t v3025;
    if ((gubid_error = gubid_fn_1001245(local_1025339, v3024, &v3025))) goto function_error_1025325;
    (void)(v3025);
    int64_t v3026;
    if ((gubid_error = gubid_add(local_1025716, INT64_C(1), &v3026))) goto function_error_1025325;
    local_1025716 = v3026;
    (void)local_1025716;
    }
    loop_break_3021: ;
    int64_t v3033;
    if ((gubid_error = gubid_fn_1024879(p0, INT64_C(2), &v3033))) goto function_error_1025325;
    if (v3033 != 0) {
    gubid_bytes v3034;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\166\157\151\144\040\147\165\142\151\144\137\151\157\137\143\154\145\141\156\165\160\050\166\157\151\144\051\073\012", 36}), &v3034))) goto function_error_1025325;
    int64_t v3035;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3034, &v3035))) goto function_error_1025325;
    (void)(v3035);
    } else {
    }
    int64_t v3036;
    if ((gubid_error = gubid_fn_1024879(p0, INT64_C(3), &v3036))) goto function_error_1025325;
    if (v3036 != 0) {
    gubid_bytes v3037;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\166\157\151\144\040\147\165\142\151\144\137\142\171\164\145\163\137\143\154\145\141\156\165\160\050\166\157\151\144\051\073\012", 39}), &v3037))) goto function_error_1025325;
    int64_t v3038;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3037, &v3038))) goto function_error_1025325;
    (void)(v3038);
    } else {
    }
    int64_t v3039;
    if ((gubid_error = gubid_fn_1024879(p0, INT64_C(4), &v3039))) goto function_error_1025325;
    if (v3039 != 0) {
    gubid_bytes v3040;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\166\157\151\144\040\147\165\142\151\144\137\142\151\156\141\162\171\137\146\151\154\145\137\143\154\145\141\156\165\160\050\166\157\151\144\051\073\012", 45}), &v3040))) goto function_error_1025325;
    int64_t v3041;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3040, &v3041))) goto function_error_1025325;
    (void)(v3041);
    } else {
    }
    int64_t v3042;
    if ((gubid_error = gubid_fn_1024879(p0, INT64_C(5), &v3042))) goto function_error_1025325;
    if (v3042 != 0) {
    gubid_bytes v3043;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\166\157\151\144\040\147\165\142\151\144\137\156\165\155\145\162\151\143\137\142\165\146\146\145\162\137\143\154\145\141\156\165\160\050\166\157\151\144\051\073\012", 48}), &v3043))) goto function_error_1025325;
    int64_t v3044;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3043, &v3044))) goto function_error_1025325;
    (void)(v3044);
    } else {
    }
    int64_t v3045;
    if ((gubid_error = gubid_fn_1024879(p0, INT64_C(6), &v3045))) goto function_error_1025325;
    if (v3045 != 0) {
    gubid_bytes v3046;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\166\157\151\144\040\147\165\142\151\144\137\160\157\163\151\164\151\157\156\145\144\137\146\151\154\145\137\143\154\145\141\156\165\160\050\166\157\151\144\051\073\012", 49}), &v3046))) goto function_error_1025325;
    int64_t v3047;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3046, &v3047))) goto function_error_1025325;
    (void)(v3047);
    } else {
    }
    int64_t v3048;
    if ((gubid_error = gubid_fn_1024879(p0, INT64_C(84), &v3048))) goto function_error_1025325;
    if (v3048 != 0) {
    gubid_bytes v3049;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\166\157\151\144\040\147\165\142\151\144\137\160\162\157\143\145\163\163\137\143\154\145\141\156\165\160\050\166\157\151\144\051\073\012", 41}), &v3049))) goto function_error_1025325;
    int64_t v3050;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3049, &v3050))) goto function_error_1025325;
    (void)(v3050);
    } else {
    }
    int64_t v3051;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(48), &v3051))) goto function_error_1025325;
    int64_t local_1025898 = v3051;
    (void)local_1025898;
    int64_t v3052;
    if ((gubid_error = gubid_lib_7_fn_2(local_1025898, &v3052))) goto function_error_1025325;
    int64_t local_1025904 = v3052;
    (void)local_1025904;
    int64_t local_1025907 = INT64_C(0);
    (void)local_1025907;
    if (0) goto loop_continue_3053;
    if (0) goto loop_break_3053;
    for (;;) {
    loop_continue_3053: ;
    int64_t v3054 = (local_1025907 < local_1025904);
    if (v3054 == 0) break;
    int64_t v3055;
    if ((gubid_error = gubid_lib_7_fn_3(local_1025898, local_1025907, &v3055))) goto function_error_1025325;
    int64_t v3056;
    if ((gubid_error = gubid_fn_1023879(p0, local_1025339, v3055, &v3056))) goto function_error_1025325;
    (void)(v3056);
    gubid_bytes v3057;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v3057))) goto function_error_1025325;
    int64_t v3058;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3057, &v3058))) goto function_error_1025325;
    (void)(v3058);
    int64_t v3059;
    if ((gubid_error = gubid_add(local_1025907, INT64_C(1), &v3059))) goto function_error_1025325;
    local_1025907 = v3059;
    (void)local_1025907;
    }
    loop_break_3053: ;
    gubid_bytes v3060;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012", 1}), &v3060))) goto function_error_1025325;
    int64_t v3061;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3060, &v3061))) goto function_error_1025325;
    (void)(v3061);
    int64_t local_1025969 = INT64_C(0);
    (void)local_1025969;
    if (0) goto loop_continue_3062;
    if (0) goto loop_break_3062;
    for (;;) {
    loop_continue_3062: ;
    int64_t v3063 = (local_1025969 < local_1025904);
    if (v3063 == 0) break;
    if (local_1025969 != 0) {
    gubid_bytes v3064;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012", 1}), &v3064))) goto function_error_1025325;
    int64_t v3065;
    if ((gubid_error = gubid_fn_1001154(local_1025339, v3064, &v3065))) goto function_error_1025325;
    (void)(v3065);
    } else {
    }
    int64_t v3066;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(56), &v3066))) goto function_error_1025325;
    int64_t v3067;
    if ((gubid_error = gubid_lib_7_fn_3(v3066, local_1025969, &v3067))) goto function_error_1025325;
    int64_t v3068;
    if ((gubid_error = gubid_fn_1001245(local_1025339, v3067, &v3068))) goto function_error_1025325;
    (void)(v3068);
    int64_t v3069;
    if ((gubid_error = gubid_add(local_1025969, INT64_C(1), &v3069))) goto function_error_1025325;
    local_1025969 = v3069;
    (void)local_1025969;
    }
    loop_break_3062: ;
    *result = local_1025339;
    return 0;
    function_error_1025325: return gubid_error;
}

static int64_t gubid_fn_1026036(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1026036;
    (void)p0;
    (void)p1;
    (void)p2;
    gubid_bytes v3609;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\151\156\164\040\155\141\151\156\050\166\157\151\144\051\040\173\012\040\040\040\040\151\156\164\066\064\137\164\040\162\145\163\165\154\164\073\012\040\040\040\040\151\156\164\066\064\137\164\040\145\162\162\157\162\040\075\040\147\165\142\151\144\137\146\156\137", 67}), &v3609))) goto function_error_1026036;
    int64_t v3610;
    if ((gubid_error = gubid_fn_1001154(p1, v3609, &v3610))) goto function_error_1026036;
    (void)(v3610);
    gubid_text v3611;
    if ((gubid_error = gubid_lib_84_fn_6(p2, &v3611))) goto function_error_1026036;
    gubid_bytes v3612;
    if ((gubid_error = gubid_lib_3_fn_10(v3611, &v3612))) goto function_error_1026036;
    int64_t v3613;
    if ((gubid_error = gubid_fn_1001154(p1, v3612, &v3613))) goto function_error_1026036;
    (void)(v3613);
    gubid_bytes v3614;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050\046\162\145\163\165\154\164\051\073\012\040\040\040\040\151\146\040\050\145\162\162\157\162\051\040\173\012\040\040\040\040\040\040\040\040\151\146\040\050\145\162\162\157\162\040\075\075\040\061\040\174\174\040\145\162\162\157\162\040\075\075\040\111\116\124\066\064\137\103\050", 71}), &v3614))) goto function_error_1026036;
    int64_t v3615;
    if ((gubid_error = gubid_fn_1001154(p1, v3614, &v3615))) goto function_error_1026036;
    (void)(v3615);
    gubid_text v3616;
    if ((gubid_error = gubid_lib_84_fn_6(INT64_C(7), &v3616))) goto function_error_1026036;
    gubid_bytes v3617;
    if ((gubid_error = gubid_lib_3_fn_10(v3616, &v3617))) goto function_error_1026036;
    int64_t v3618;
    if ((gubid_error = gubid_fn_1001154(p1, v3617, &v3618))) goto function_error_1026036;
    (void)(v3618);
    gubid_bytes v3619;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051\012\040\040\040\040\040\040\040\040\040\040\040\040\146\160\165\164\163\050\042\107\125\102\111\104\040\145\162\162\157\162\072\040\151\156\164\066\064\040\157\166\145\162\146\154\157\167\134\156\042\054\040\163\164\144\145\162\162\051\073\012\040\040\040\040\040\040\040\040\145\154\163\145\040\146\160\162\151\156\164\146\050\163\164\144\145\162\162\054\040\042\107\125\102\111\104\040\145\162\162\157\162\072\040\145\170\143\145\160\164\151\157\156\040\045\042\040\120\122\111\144\066\064\040\042\134\156\042\054\040\145\162\162\157\162\051\073\012", 140}), &v3619))) goto function_error_1026036;
    int64_t v3620;
    if ((gubid_error = gubid_fn_1001154(p1, v3619, &v3620))) goto function_error_1026036;
    (void)(v3620);
    int64_t v3651;
    if ((gubid_error = gubid_fn_1024943(p0, p1, ((gubid_text){(const unsigned char *)"\040\040\040\040\040\040\040\040", 8}), &v3651))) goto function_error_1026036;
    (void)(v3651);
    gubid_bytes v3652;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\040\040\040\040\057\052\040\147\165\142\151\144\040\144\145\160\145\156\144\145\156\143\171\040\143\154\145\141\156\165\160\040\052\057\012\040\040\040\040\040\040\040\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\175\012", 63}), &v3652))) goto function_error_1026036;
    int64_t v3653;
    if ((gubid_error = gubid_fn_1001154(p1, v3652, &v3653))) goto function_error_1026036;
    (void)(v3653);
    int64_t v3654;
    if ((gubid_error = gubid_fn_1024879(p0, INT64_C(84), &v3654))) goto function_error_1026036;
    if (v3654 != 0) {
    gubid_bytes v3655;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050\162\145\163\165\154\164\040\074\040\060\040\174\174\040\162\145\163\165\154\164\040\076\040\062\065\065\051\040\173\012\040\040\040\040\040\040\040\040\146\160\162\151\156\164\146\050\163\164\144\145\162\162\054\040\042\107\125\102\111\104\040\145\162\162\157\162\072\040\145\170\151\164\040\163\164\141\164\165\163\040\045\042\040\120\122\111\144\066\064\040\042\040\151\163\040\157\165\164\163\151\144\145\040\060\056\056\062\065\065\134\156\042\054\040\162\145\163\165\154\164\051\073\012\040\040\040\040\040\040\040\040\162\145\163\165\154\164\040\075\040\061\073\012\040\040\040\040\175\012", 157}), &v3655))) goto function_error_1026036;
    int64_t v3656;
    if ((gubid_error = gubid_fn_1001154(p1, v3655, &v3656))) goto function_error_1026036;
    (void)(v3656);
    } else {
    gubid_bytes v3657;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\160\162\151\156\164\146\050\042\045\042\040\120\122\111\144\066\064\040\042\134\156\042\054\040\162\145\163\165\154\164\051\073\012", 37}), &v3657))) goto function_error_1026036;
    int64_t v3658;
    if ((gubid_error = gubid_fn_1001154(p1, v3657, &v3658))) goto function_error_1026036;
    (void)(v3658);
    }
    int64_t v3659;
    if ((gubid_error = gubid_fn_1024943(p0, p1, ((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v3659))) goto function_error_1026036;
    (void)(v3659);
    gubid_bytes v3660;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\057\052\040\147\165\142\151\144\040\144\145\160\145\156\144\145\156\143\171\040\143\154\145\141\156\165\160\040\052\057\012", 35}), &v3660))) goto function_error_1026036;
    int64_t v3661;
    if ((gubid_error = gubid_fn_1001154(p1, v3660, &v3661))) goto function_error_1026036;
    (void)(v3661);
    int64_t v3662;
    if ((gubid_error = gubid_fn_1024879(p0, INT64_C(84), &v3662))) goto function_error_1026036;
    if (v3662 != 0) {
    gubid_bytes v3663;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\162\145\164\165\162\156\040\050\151\156\164\051\162\145\163\165\154\164\073\012\175\012", 26}), &v3663))) goto function_error_1026036;
    int64_t v3664;
    if ((gubid_error = gubid_fn_1001154(p1, v3663, &v3664))) goto function_error_1026036;
    (void)(v3664);
    } else {
    gubid_bytes v3665;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 16}), &v3665))) goto function_error_1026036;
    int64_t v3666;
    if ((gubid_error = gubid_fn_1001154(p1, v3665, &v3666))) goto function_error_1026036;
    (void)(v3666);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1026036: return gubid_error;
}

static int64_t gubid_fn_1026201(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1026201;
    (void)p0;
    (void)p1;
    int64_t v3202;
    if ((gubid_error = gubid_fn_1001076(p0, INT64_C(1), &v3202))) goto function_error_1026201;
    int64_t local_1026220 = v3202;
    (void)local_1026220;
    int64_t v3203;
    if ((gubid_error = gubid_add(local_1026220, INT64_C(8), &v3203))) goto function_error_1026201;
    int64_t v3204;
    if ((gubid_error = gubid_lib_6_fn_13(p0, v3203, p1, &v3204))) goto function_error_1026201;
    (void)(v3204);
    *result = INT64_C(0);
    return 0;
    function_error_1026201: return gubid_error;
}

static int64_t gubid_fn_1026239(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1026239;
    (void)p0;
    (void)p1;
    int64_t v3146;
    if ((gubid_error = gubid_lib_6_fn_12(p0, p1, &v3146))) goto function_error_1026239;
    int64_t local_1026258 = v3146;
    (void)local_1026258;
    int64_t v3147 = (local_1026258 < INT64_C(128));
    if (v3147 != 0) {
    int64_t v3148;
    if ((gubid_error = gubid_multiply(local_1026258, INT64_C(8), &v3148))) goto function_error_1026239;
    int64_t v3149;
    if ((gubid_error = gubid_add(v3148, INT64_C(1), &v3149))) goto function_error_1026239;
    *result = v3149;
    return 0;
    } else {
    }
    int64_t local_1026288 = INT64_C(2);
    (void)local_1026288;
    int64_t v3150;
    if ((gubid_error = gubid_subtract(local_1026258, INT64_C(192), &v3150))) goto function_error_1026239;
    int64_t local_1026296 = v3150;
    (void)local_1026296;
    int64_t v3151 = (INT64_C(223) < local_1026258);
    if (v3151 != 0) {
    local_1026288 = INT64_C(3);
    (void)local_1026288;
    int64_t v3152;
    if ((gubid_error = gubid_subtract(local_1026258, INT64_C(224), &v3152))) goto function_error_1026239;
    local_1026296 = v3152;
    (void)local_1026296;
    } else {
    }
    int64_t v3153 = (INT64_C(239) < local_1026258);
    if (v3153 != 0) {
    local_1026288 = INT64_C(4);
    (void)local_1026288;
    int64_t v3154;
    if ((gubid_error = gubid_subtract(local_1026258, INT64_C(240), &v3154))) goto function_error_1026239;
    local_1026296 = v3154;
    (void)local_1026296;
    } else {
    }
    int64_t local_1026343 = INT64_C(1);
    (void)local_1026343;
    if (0) goto loop_continue_3155;
    if (0) goto loop_break_3155;
    for (;;) {
    loop_continue_3155: ;
    int64_t v3156 = (local_1026343 < local_1026288);
    if (v3156 == 0) break;
    int64_t v3157;
    if ((gubid_error = gubid_multiply(local_1026296, INT64_C(64), &v3157))) goto function_error_1026239;
    int64_t v3158;
    if ((gubid_error = gubid_add(p1, local_1026343, &v3158))) goto function_error_1026239;
    int64_t v3159;
    if ((gubid_error = gubid_lib_6_fn_12(p0, v3158, &v3159))) goto function_error_1026239;
    int64_t v3160;
    if ((gubid_error = gubid_subtract(v3159, INT64_C(128), &v3160))) goto function_error_1026239;
    int64_t v3161;
    if ((gubid_error = gubid_add(v3157, v3160, &v3161))) goto function_error_1026239;
    local_1026296 = v3161;
    (void)local_1026296;
    int64_t v3162;
    if ((gubid_error = gubid_add(local_1026343, INT64_C(1), &v3162))) goto function_error_1026239;
    local_1026343 = v3162;
    (void)local_1026343;
    }
    loop_break_3155: ;
    int64_t v3163;
    if ((gubid_error = gubid_multiply(local_1026296, INT64_C(8), &v3163))) goto function_error_1026239;
    int64_t v3164;
    if ((gubid_error = gubid_add(v3163, local_1026288, &v3164))) goto function_error_1026239;
    *result = v3164;
    return 0;
    function_error_1026239: return gubid_error;
}

static int64_t gubid_fn_1026414(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1026414;
    (void)p0;
    int64_t local_1026427 = INT64_C(0);
    (void)local_1026427;
    int64_t v3169 = (INT64_C(8) < p0);
    int64_t v3170 = (v3169 != 0);
    if (v3170) {
    int64_t v3171 = (p0 < INT64_C(14));
    v3170 = (v3171 != 0);
    }
    if (v3170 != 0) {
    local_1026427 = INT64_C(1);
    (void)local_1026427;
    } else {
    }
    int64_t v3172 = (INT64_C(27) < p0);
    int64_t v3173 = (v3172 != 0);
    if (v3173) {
    int64_t v3174 = (p0 < INT64_C(33));
    v3173 = (v3174 != 0);
    }
    if (v3173 != 0) {
    local_1026427 = INT64_C(1);
    (void)local_1026427;
    } else {
    }
    int64_t v3175 = (INT64_C(132) < p0);
    int64_t v3176 = (v3175 != 0);
    if (v3176) {
    int64_t v3177 = (p0 < INT64_C(134));
    v3176 = (v3177 != 0);
    }
    if (v3176 != 0) {
    local_1026427 = INT64_C(1);
    (void)local_1026427;
    } else {
    }
    int64_t v3178 = (INT64_C(159) < p0);
    int64_t v3179 = (v3178 != 0);
    if (v3179) {
    int64_t v3180 = (p0 < INT64_C(161));
    v3179 = (v3180 != 0);
    }
    if (v3179 != 0) {
    local_1026427 = INT64_C(1);
    (void)local_1026427;
    } else {
    }
    int64_t v3181 = (INT64_C(5759) < p0);
    int64_t v3182 = (v3181 != 0);
    if (v3182) {
    int64_t v3183 = (p0 < INT64_C(5761));
    v3182 = (v3183 != 0);
    }
    if (v3182 != 0) {
    local_1026427 = INT64_C(1);
    (void)local_1026427;
    } else {
    }
    int64_t v3184 = (INT64_C(8191) < p0);
    int64_t v3185 = (v3184 != 0);
    if (v3185) {
    int64_t v3186 = (p0 < INT64_C(8203));
    v3185 = (v3186 != 0);
    }
    if (v3185 != 0) {
    local_1026427 = INT64_C(1);
    (void)local_1026427;
    } else {
    }
    int64_t v3187 = (INT64_C(8231) < p0);
    int64_t v3188 = (v3187 != 0);
    if (v3188) {
    int64_t v3189 = (p0 < INT64_C(8234));
    v3188 = (v3189 != 0);
    }
    if (v3188 != 0) {
    local_1026427 = INT64_C(1);
    (void)local_1026427;
    } else {
    }
    int64_t v3190 = (INT64_C(8238) < p0);
    int64_t v3191 = (v3190 != 0);
    if (v3191) {
    int64_t v3192 = (p0 < INT64_C(8240));
    v3191 = (v3192 != 0);
    }
    if (v3191 != 0) {
    local_1026427 = INT64_C(1);
    (void)local_1026427;
    } else {
    }
    int64_t v3193 = (INT64_C(8286) < p0);
    int64_t v3194 = (v3193 != 0);
    if (v3194) {
    int64_t v3195 = (p0 < INT64_C(8288));
    v3194 = (v3195 != 0);
    }
    if (v3194 != 0) {
    local_1026427 = INT64_C(1);
    (void)local_1026427;
    } else {
    }
    int64_t v3196 = (INT64_C(12287) < p0);
    int64_t v3197 = (v3196 != 0);
    if (v3197) {
    int64_t v3198 = (p0 < INT64_C(12289));
    v3197 = (v3198 != 0);
    }
    if (v3197 != 0) {
    local_1026427 = INT64_C(1);
    (void)local_1026427;
    } else {
    }
    *result = local_1026427;
    return 0;
    function_error_1026414: return gubid_error;
}

static int64_t gubid_fn_1026683(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1026683;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v3138;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v3138))) goto function_error_1026683;
    int64_t local_1026703 = v3138;
    (void)local_1026703;
    int64_t v3139;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v3139))) goto function_error_1026683;
    int64_t v3140;
    if ((gubid_error = gubid_fn_1000824(v3139, local_1026703, INT64_C(2), p2, &v3140))) goto function_error_1026683;
    int64_t local_1026720 = v3140;
    (void)local_1026720;
    int64_t local_1026723 = INT64_C(0);
    (void)local_1026723;
    int64_t v3141 = (INT64_C(0) < local_1026720);
    if (v3141 != 0) {
    int64_t v3142;
    if ((gubid_error = gubid_lib_6_fn_28(local_1026703, INT64_C(24), &v3142))) goto function_error_1026683;
    local_1026723 = v3142;
    (void)local_1026723;
    } else {
    }
    int64_t v3143;
    if ((gubid_error = gubid_fn_1001299(&v3143))) goto function_error_1026683;
    int64_t local_1026747 = v3143;
    (void)local_1026747;
    int64_t local_1026750 = INT64_C(0);
    (void)local_1026750;
    int64_t local_1026753 = INT64_C(0);
    (void)local_1026753;
    int64_t local_1026756 = INT64_C(0);
    (void)local_1026756;
    if (0) goto loop_continue_3144;
    if (0) goto loop_break_3144;
    for (;;) {
    loop_continue_3144: ;
    int64_t v3145 = (local_1026750 < local_1026723);
    if (v3145 == 0) break;
    int64_t v3165;
    if ((gubid_error = gubid_add(INT64_C(32), local_1026750, &v3165))) goto function_error_1026683;
    int64_t v3166;
    if ((gubid_error = gubid_fn_1026239(local_1026703, v3165, &v3166))) goto function_error_1026683;
    int64_t local_1026790 = v3166;
    (void)local_1026790;
    int64_t v3167;
    if ((gubid_error = gubid_divide(local_1026790, INT64_C(8), &v3167))) goto function_error_1026683;
    int64_t local_1026798 = v3167;
    (void)local_1026798;
    int64_t v3168;
    if ((gubid_error = gubid_remainder(local_1026790, INT64_C(8), &v3168))) goto function_error_1026683;
    int64_t local_1026806 = v3168;
    (void)local_1026806;
    int64_t v3199;
    if ((gubid_error = gubid_fn_1026414(local_1026798, &v3199))) goto function_error_1026683;
    if (v3199 != 0) {
    int64_t v3200;
    if ((gubid_error = gubid_lib_6_fn_28(local_1026747, INT64_C(0), &v3200))) goto function_error_1026683;
    int64_t v3201 = (INT64_C(0) < v3200);
    local_1026753 = v3201;
    (void)local_1026753;
    } else {
    if (local_1026753 != 0) {
    int64_t v3205;
    if ((gubid_error = gubid_fn_1026201(local_1026747, INT64_C(32), &v3205))) goto function_error_1026683;
    (void)(v3205);
    local_1026753 = INT64_C(0);
    (void)local_1026753;
    local_1026756 = INT64_C(32);
    (void)local_1026756;
    } else {
    }
    int64_t v3206 = (local_1026798 == INT64_C(47));
    int64_t v3207 = (v3206 != 0);
    if (v3207) {
    int64_t v3208 = (local_1026756 == INT64_C(42));
    v3207 = (v3208 != 0);
    }
    if (v3207 != 0) {
    int64_t v3209;
    if ((gubid_error = gubid_fn_1026201(local_1026747, INT64_C(32), &v3209))) goto function_error_1026683;
    (void)(v3209);
    } else {
    }
    int64_t local_1026879 = INT64_C(0);
    (void)local_1026879;
    if (0) goto loop_continue_3210;
    if (0) goto loop_break_3210;
    for (;;) {
    loop_continue_3210: ;
    int64_t v3211 = (local_1026879 < local_1026806);
    if (v3211 == 0) break;
    int64_t v3212;
    if ((gubid_error = gubid_add(INT64_C(32), local_1026750, &v3212))) goto function_error_1026683;
    int64_t v3213;
    if ((gubid_error = gubid_add(v3212, local_1026879, &v3213))) goto function_error_1026683;
    int64_t v3214;
    if ((gubid_error = gubid_lib_6_fn_12(local_1026703, v3213, &v3214))) goto function_error_1026683;
    int64_t v3215;
    if ((gubid_error = gubid_fn_1026201(local_1026747, v3214, &v3215))) goto function_error_1026683;
    (void)(v3215);
    int64_t v3216;
    if ((gubid_error = gubid_add(local_1026879, INT64_C(1), &v3216))) goto function_error_1026683;
    local_1026879 = v3216;
    (void)local_1026879;
    }
    loop_break_3210: ;
    local_1026756 = local_1026798;
    (void)local_1026756;
    }
    int64_t v3217;
    if ((gubid_error = gubid_add(local_1026750, local_1026806, &v3217))) goto function_error_1026683;
    local_1026750 = v3217;
    (void)local_1026750;
    }
    loop_break_3144: ;
    int64_t v3218;
    if ((gubid_error = gubid_lib_6_fn_28(local_1026747, INT64_C(0), &v3218))) goto function_error_1026683;
    if (v3218 != 0) {
    gubid_bytes v3219;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\057\052\040", 4}), &v3219))) goto function_error_1026683;
    int64_t v3220;
    if ((gubid_error = gubid_fn_1001154(p1, v3219, &v3220))) goto function_error_1026683;
    (void)(v3220);
    int64_t v3221;
    if ((gubid_error = gubid_fn_1001245(p1, local_1026747, &v3221))) goto function_error_1026683;
    (void)(v3221);
    gubid_bytes v3222;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\052\057", 3}), &v3222))) goto function_error_1026683;
    int64_t v3223;
    if ((gubid_error = gubid_fn_1001154(p1, v3222, &v3223))) goto function_error_1026683;
    (void)(v3223);
    } else {
    int64_t v3224;
    if ((gubid_error = gubid_lib_6_fn_17(local_1026747, &v3224))) goto function_error_1026683;
    (void)(v3224);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1026683: return gubid_error;
}

static int64_t gubid_fn_1026984(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1026984;
    (void)p0;
    (void)p1;
    gubid_bytes v3501;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\134\165", 2}), &v3501))) goto function_error_1026984;
    int64_t v3502;
    if ((gubid_error = gubid_fn_1001154(p0, v3501, &v3502))) goto function_error_1026984;
    (void)(v3502);
    int64_t local_1027007 = INT64_C(4096);
    (void)local_1027007;
    if (0) goto loop_continue_3503;
    if (0) goto loop_break_3503;
    for (;;) {
    loop_continue_3503: ;
    if (local_1027007 == 0) break;
    int64_t v3504;
    if ((gubid_error = gubid_divide(p1, local_1027007, &v3504))) goto function_error_1026984;
    int64_t v3505;
    if ((gubid_error = gubid_remainder(v3504, INT64_C(16), &v3505))) goto function_error_1026984;
    int64_t local_1027036 = v3505;
    (void)local_1027036;
    int64_t v3506 = (local_1027036 < INT64_C(10));
    if (v3506 != 0) {
    int64_t v3507;
    if ((gubid_error = gubid_add(local_1027036, INT64_C(48), &v3507))) goto function_error_1026984;
    int64_t v3508;
    if ((gubid_error = gubid_fn_1026201(p0, v3507, &v3508))) goto function_error_1026984;
    (void)(v3508);
    } else {
    int64_t v3509;
    if ((gubid_error = gubid_add(local_1027036, INT64_C(87), &v3509))) goto function_error_1026984;
    int64_t v3510;
    if ((gubid_error = gubid_fn_1026201(p0, v3509, &v3510))) goto function_error_1026984;
    (void)(v3510);
    }
    int64_t v3511;
    if ((gubid_error = gubid_divide(local_1027007, INT64_C(16), &v3511))) goto function_error_1026984;
    local_1027007 = v3511;
    (void)local_1027007;
    }
    loop_break_3503: ;
    *result = INT64_C(0);
    return 0;
    function_error_1026984: return gubid_error;
}

static int64_t gubid_fn_1027084(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1027084;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    gubid_bytes v3479;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\042", 1}), &v3479))) goto function_error_1027084;
    int64_t v3480;
    if ((gubid_error = gubid_fn_1001154(p0, v3479, &v3480))) goto function_error_1027084;
    (void)(v3480);
    int64_t local_1027109 = INT64_C(0);
    (void)local_1027109;
    if (0) goto loop_continue_3481;
    if (0) goto loop_break_3481;
    for (;;) {
    loop_continue_3481: ;
    int64_t v3482 = (local_1027109 < p3);
    if (v3482 == 0) break;
    int64_t v3483;
    if ((gubid_error = gubid_add(p2, local_1027109, &v3483))) goto function_error_1027084;
    int64_t v3484;
    if ((gubid_error = gubid_fn_1026239(p1, v3483, &v3484))) goto function_error_1027084;
    int64_t local_1027143 = v3484;
    (void)local_1027143;
    int64_t v3485;
    if ((gubid_error = gubid_divide(local_1027143, INT64_C(8), &v3485))) goto function_error_1027084;
    int64_t local_1027151 = v3485;
    (void)local_1027151;
    int64_t v3486 = (INT64_C(31) < local_1027151);
    int64_t v3487 = (v3486 != 0);
    if (v3487) {
    int64_t v3488 = (local_1027151 < INT64_C(127));
    v3487 = (v3488 != 0);
    }
    int64_t local_1027169 = v3487;
    (void)local_1027169;
    int64_t local_1027172 = INT64_C(0);
    (void)local_1027172;
    int64_t v3489 = (local_1027151 == INT64_C(34));
    if (v3489 != 0) {
    local_1027172 = INT64_C(34);
    (void)local_1027172;
    } else {
    }
    int64_t v3490 = (local_1027151 == INT64_C(92));
    if (v3490 != 0) {
    local_1027172 = INT64_C(92);
    (void)local_1027172;
    } else {
    }
    int64_t v3491 = (local_1027151 == INT64_C(10));
    if (v3491 != 0) {
    local_1027172 = INT64_C(110);
    (void)local_1027172;
    } else {
    }
    int64_t v3492 = (local_1027151 == INT64_C(13));
    if (v3492 != 0) {
    local_1027172 = INT64_C(114);
    (void)local_1027172;
    } else {
    }
    int64_t v3493 = (local_1027151 == INT64_C(9));
    if (v3493 != 0) {
    local_1027172 = INT64_C(116);
    (void)local_1027172;
    } else {
    }
    int64_t v3494 = (local_1027151 == INT64_C(8));
    if (v3494 != 0) {
    local_1027172 = INT64_C(98);
    (void)local_1027172;
    } else {
    }
    int64_t v3495 = (local_1027151 == INT64_C(12));
    if (v3495 != 0) {
    local_1027172 = INT64_C(102);
    (void)local_1027172;
    } else {
    }
    if (local_1027172 != 0) {
    int64_t v3496;
    if ((gubid_error = gubid_fn_1026201(p0, INT64_C(92), &v3496))) goto function_error_1027084;
    (void)(v3496);
    int64_t v3497;
    if ((gubid_error = gubid_fn_1026201(p0, local_1027172, &v3497))) goto function_error_1027084;
    (void)(v3497);
    } else {
    if (local_1027169 != 0) {
    int64_t v3498;
    if ((gubid_error = gubid_fn_1026201(p0, local_1027151, &v3498))) goto function_error_1027084;
    (void)(v3498);
    } else {
    int64_t v3499 = (INT64_C(65535) < local_1027151);
    if (v3499 != 0) {
    int64_t v3500;
    if ((gubid_error = gubid_subtract(local_1027151, INT64_C(65536), &v3500))) goto function_error_1027084;
    int64_t local_1027332 = v3500;
    (void)local_1027332;
    int64_t v3512;
    if ((gubid_error = gubid_divide(local_1027332, INT64_C(1024), &v3512))) goto function_error_1027084;
    int64_t v3513;
    if ((gubid_error = gubid_add(INT64_C(55296), v3512, &v3513))) goto function_error_1027084;
    int64_t v3514;
    if ((gubid_error = gubid_fn_1026984(p0, v3513, &v3514))) goto function_error_1027084;
    (void)(v3514);
    int64_t v3515;
    if ((gubid_error = gubid_remainder(local_1027332, INT64_C(1024), &v3515))) goto function_error_1027084;
    int64_t v3516;
    if ((gubid_error = gubid_add(INT64_C(56320), v3515, &v3516))) goto function_error_1027084;
    int64_t v3517;
    if ((gubid_error = gubid_fn_1026984(p0, v3516, &v3517))) goto function_error_1027084;
    (void)(v3517);
    } else {
    int64_t v3518;
    if ((gubid_error = gubid_fn_1026984(p0, local_1027151, &v3518))) goto function_error_1027084;
    (void)(v3518);
    }
    }
    }
    int64_t v3519;
    if ((gubid_error = gubid_remainder(local_1027143, INT64_C(8), &v3519))) goto function_error_1027084;
    int64_t v3520;
    if ((gubid_error = gubid_add(local_1027109, v3519, &v3520))) goto function_error_1027084;
    local_1027109 = v3520;
    (void)local_1027109;
    }
    loop_break_3481: ;
    gubid_bytes v3521;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\042", 1}), &v3521))) goto function_error_1027084;
    int64_t v3522;
    if ((gubid_error = gubid_fn_1001154(p0, v3521, &v3522))) goto function_error_1027084;
    (void)(v3522);
    *result = INT64_C(0);
    return 0;
    function_error_1027084: return gubid_error;
}

static int64_t gubid_fn_1027397(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1027397;
    (void)p0;
    int64_t v3301;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v3301))) goto function_error_1027397;
    int64_t local_1027413 = v3301;
    (void)local_1027413;
    int64_t v3302;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v3302))) goto function_error_1027397;
    int64_t local_1027419 = v3302;
    (void)local_1027419;
    int64_t v3303;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(280), &v3303))) goto function_error_1027397;
    int64_t local_1027427 = v3303;
    (void)local_1027427;
    int64_t local_1027430 = INT64_C(0);
    (void)local_1027430;
    if (0) goto loop_continue_3304;
    if (0) goto loop_break_3304;
    for (;;) {
    loop_continue_3304: ;
    int64_t v3305;
    if ((gubid_error = gubid_lib_7_fn_2(local_1027427, &v3305))) goto function_error_1027397;
    int64_t v3306 = (local_1027430 < v3305);
    if (v3306 == 0) break;
    int64_t v3307;
    if ((gubid_error = gubid_lib_7_fn_3(local_1027427, local_1027430, &v3307))) goto function_error_1027397;
    int64_t v3308;
    if ((gubid_error = gubid_lib_7_fn_5(local_1027419, v3307, &v3308))) goto function_error_1027397;
    (void)(v3308);
    int64_t v3309;
    if ((gubid_error = gubid_add(local_1027430, INT64_C(1), &v3309))) goto function_error_1027397;
    local_1027430 = v3309;
    (void)local_1027430;
    }
    loop_break_3304: ;
    if (0) goto loop_continue_3310;
    if (0) goto loop_break_3310;
    for (;;) {
    loop_continue_3310: ;
    int64_t v3311;
    if ((gubid_error = gubid_lib_7_fn_2(local_1027419, &v3311))) goto function_error_1027397;
    if (v3311 == 0) break;
    int64_t v3312;
    if ((gubid_error = gubid_lib_7_fn_2(local_1027419, &v3312))) goto function_error_1027397;
    int64_t v3313;
    if ((gubid_error = gubid_subtract(v3312, INT64_C(1), &v3313))) goto function_error_1027397;
    int64_t local_1027502 = v3313;
    (void)local_1027502;
    int64_t v3314;
    if ((gubid_error = gubid_lib_7_fn_3(local_1027419, local_1027502, &v3314))) goto function_error_1027397;
    int64_t local_1027510 = v3314;
    (void)local_1027510;
    int64_t v3315;
    if ((gubid_error = gubid_lib_7_fn_7(local_1027419, local_1027502, &v3315))) goto function_error_1027397;
    (void)(v3315);
    int64_t v3316;
    if ((gubid_error = gubid_fn_1016209(local_1027413, local_1027510, &v3316))) goto function_error_1027397;
    if (v3316 != 0) {
    int64_t v3317;
    if ((gubid_error = gubid_fn_1001623(p0, local_1027510, &v3317))) goto function_error_1027397;
    int64_t local_1027537 = v3317;
    (void)local_1027537;
    int64_t local_1027540 = INT64_C(0);
    (void)local_1027540;
    if (0) goto loop_continue_3318;
    if (0) goto loop_break_3318;
    for (;;) {
    loop_continue_3318: ;
    int64_t v3319 = (local_1027540 < local_1027537);
    if (v3319 == 0) break;
    int64_t v3320;
    if ((gubid_error = gubid_fn_1001665(p0, local_1027510, local_1027540, &v3320))) goto function_error_1027397;
    int64_t v3321;
    if ((gubid_error = gubid_lib_7_fn_5(local_1027419, v3320, &v3321))) goto function_error_1027397;
    (void)(v3321);
    int64_t v3322;
    if ((gubid_error = gubid_add(local_1027540, INT64_C(1), &v3322))) goto function_error_1027397;
    local_1027540 = v3322;
    (void)local_1027540;
    }
    loop_break_3318: ;
    } else {
    }
    }
    loop_break_3310: ;
    int64_t v3323;
    if ((gubid_error = gubid_lib_7_fn_10(local_1027419, &v3323))) goto function_error_1027397;
    (void)(v3323);
    *result = local_1027413;
    return 0;
    function_error_1027397: return gubid_error;
}

static int64_t gubid_fn_1027591(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1027591;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v3300;
    if ((gubid_error = gubid_fn_1001299(&v3300))) goto function_error_1027591;
    int64_t local_1027607 = v3300;
    (void)local_1027607;
    int64_t v3324;
    if ((gubid_error = gubid_fn_1027397(p0, &v3324))) goto function_error_1027591;
    int64_t local_1027613 = v3324;
    (void)local_1027613;
    int64_t v3325;
    if ((gubid_error = gubid_lib_7_fn_2(local_1027613, &v3325))) goto function_error_1027591;
    int64_t local_1027619 = v3325;
    (void)local_1027619;
    int64_t v3326;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v3326))) goto function_error_1027591;
    int64_t local_1027627 = v3326;
    (void)local_1027627;
    gubid_bytes v3327;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\173\042\142\165\156\144\154\145\137\166\145\162\163\151\157\156\042\072\156\165\154\154\054\042\145\144\147\145\163\042\072\133", 32}), &v3327))) goto function_error_1027591;
    int64_t v3328;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3327, &v3328))) goto function_error_1027591;
    (void)(v3328);
    int64_t local_1027639 = INT64_C(0);
    (void)local_1027639;
    int64_t local_1027642 = INT64_C(0);
    (void)local_1027642;
    if (0) goto loop_continue_3329;
    if (0) goto loop_break_3329;
    for (;;) {
    loop_continue_3329: ;
    int64_t v3330 = (local_1027642 < local_1027619);
    if (v3330 == 0) break;
    int64_t v3331;
    if ((gubid_error = gubid_lib_7_fn_3(local_1027613, local_1027642, &v3331))) goto function_error_1027591;
    int64_t local_1027671 = v3331;
    (void)local_1027671;
    int64_t v3332;
    if ((gubid_error = gubid_fn_1001596(p0, local_1027671, &v3332))) goto function_error_1027591;
    int64_t local_1027679 = v3332;
    (void)local_1027679;
    int64_t local_1027682 = local_1027679;
    (void)local_1027682;
    if (0) goto loop_continue_3333;
    if (0) goto loop_break_3333;
    for (;;) {
    loop_continue_3333: ;
    int64_t v3334;
    if ((gubid_error = gubid_fn_1001623(p0, local_1027671, &v3334))) goto function_error_1027591;
    int64_t v3335;
    if ((gubid_error = gubid_add(local_1027679, v3334, &v3335))) goto function_error_1027591;
    int64_t v3336 = (local_1027682 < v3335);
    if (v3336 == 0) break;
    if (local_1027639 != 0) {
    gubid_bytes v3337;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054", 1}), &v3337))) goto function_error_1027591;
    int64_t v3338;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3337, &v3338))) goto function_error_1027591;
    (void)(v3338);
    } else {
    }
    local_1027639 = INT64_C(1);
    (void)local_1027639;
    gubid_bytes v3339;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\173\042\151\144\042\072", 6}), &v3339))) goto function_error_1027591;
    int64_t v3340;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3339, &v3340))) goto function_error_1027591;
    (void)(v3340);
    int64_t v3341;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(256), &v3341))) goto function_error_1027591;
    int64_t v3342;
    if ((gubid_error = gubid_lib_7_fn_3(v3341, local_1027682, &v3342))) goto function_error_1027591;
    gubid_text v3343;
    if ((gubid_error = gubid_lib_84_fn_6(v3342, &v3343))) goto function_error_1027591;
    gubid_bytes v3344;
    if ((gubid_error = gubid_lib_3_fn_10(v3343, &v3344))) goto function_error_1027591;
    int64_t v3345;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3344, &v3345))) goto function_error_1027591;
    (void)(v3345);
    gubid_bytes v3346;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\153\151\156\144\042\072", 8}), &v3346))) goto function_error_1027591;
    int64_t v3347;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3346, &v3347))) goto function_error_1027591;
    (void)(v3347);
    int64_t v3348;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(32), &v3348))) goto function_error_1027591;
    int64_t v3349;
    if ((gubid_error = gubid_lib_7_fn_3(v3348, local_1027682, &v3349))) goto function_error_1027591;
    gubid_text v3350;
    if ((gubid_error = gubid_lib_84_fn_6(v3349, &v3350))) goto function_error_1027591;
    gubid_bytes v3351;
    if ((gubid_error = gubid_lib_3_fn_10(v3350, &v3351))) goto function_error_1027591;
    int64_t v3352;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3351, &v3352))) goto function_error_1027591;
    (void)(v3352);
    gubid_bytes v3353;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\160\157\163\151\164\151\157\156\042\072", 12}), &v3353))) goto function_error_1027591;
    int64_t v3354;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3353, &v3354))) goto function_error_1027591;
    (void)(v3354);
    int64_t v3355;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(40), &v3355))) goto function_error_1027591;
    int64_t v3356;
    if ((gubid_error = gubid_lib_7_fn_3(v3355, local_1027682, &v3356))) goto function_error_1027591;
    gubid_text v3357;
    if ((gubid_error = gubid_lib_84_fn_6(v3356, &v3357))) goto function_error_1027591;
    gubid_bytes v3358;
    if ((gubid_error = gubid_lib_3_fn_10(v3357, &v3358))) goto function_error_1027591;
    int64_t v3359;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3358, &v3359))) goto function_error_1027591;
    (void)(v3359);
    gubid_bytes v3360;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\163\157\165\162\143\145\137\151\144\042\072", 13}), &v3360))) goto function_error_1027591;
    int64_t v3361;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3360, &v3361))) goto function_error_1027591;
    (void)(v3361);
    gubid_text v3362;
    if ((gubid_error = gubid_lib_84_fn_6(local_1027671, &v3362))) goto function_error_1027591;
    gubid_bytes v3363;
    if ((gubid_error = gubid_lib_3_fn_10(v3362, &v3363))) goto function_error_1027591;
    int64_t v3364;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3363, &v3364))) goto function_error_1027591;
    (void)(v3364);
    gubid_bytes v3365;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\164\141\162\147\145\164\137\151\144\042\072", 13}), &v3365))) goto function_error_1027591;
    int64_t v3366;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3365, &v3366))) goto function_error_1027591;
    (void)(v3366);
    int64_t v3367;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(24), &v3367))) goto function_error_1027591;
    int64_t v3368;
    if ((gubid_error = gubid_lib_7_fn_3(v3367, local_1027682, &v3368))) goto function_error_1027591;
    gubid_text v3369;
    if ((gubid_error = gubid_lib_84_fn_6(v3368, &v3369))) goto function_error_1027591;
    gubid_bytes v3370;
    if ((gubid_error = gubid_lib_3_fn_10(v3369, &v3370))) goto function_error_1027591;
    int64_t v3371;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3370, &v3371))) goto function_error_1027591;
    (void)(v3371);
    gubid_bytes v3372;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\175", 1}), &v3372))) goto function_error_1027591;
    int64_t v3373;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3372, &v3373))) goto function_error_1027591;
    (void)(v3373);
    int64_t v3374;
    if ((gubid_error = gubid_add(local_1027682, INT64_C(1), &v3374))) goto function_error_1027591;
    local_1027682 = v3374;
    (void)local_1027682;
    }
    loop_break_3333: ;
    int64_t v3375;
    if ((gubid_error = gubid_add(local_1027642, INT64_C(1), &v3375))) goto function_error_1027591;
    local_1027642 = v3375;
    (void)local_1027642;
    }
    loop_break_3329: ;
    gubid_bytes v3376;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\135\054\042\145\170\160\157\162\164\163\042\072\133", 13}), &v3376))) goto function_error_1027591;
    int64_t v3377;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3376, &v3377))) goto function_error_1027591;
    (void)(v3377);
    local_1027642 = INT64_C(0);
    (void)local_1027642;
    if (0) goto loop_continue_3378;
    if (0) goto loop_break_3378;
    for (;;) {
    loop_continue_3378: ;
    int64_t v3379;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(288), &v3379))) goto function_error_1027591;
    int64_t v3380;
    if ((gubid_error = gubid_lib_7_fn_2(v3379, &v3380))) goto function_error_1027591;
    int64_t v3381 = (local_1027642 < v3380);
    if (v3381 == 0) break;
    if (local_1027642 != 0) {
    gubid_bytes v3382;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054", 1}), &v3382))) goto function_error_1027591;
    int64_t v3383;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3382, &v3383))) goto function_error_1027591;
    (void)(v3383);
    } else {
    }
    gubid_bytes v3384;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\173\042\145\170\164\145\162\156\141\154\137\151\144\042\072", 15}), &v3384))) goto function_error_1027591;
    int64_t v3385;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3384, &v3385))) goto function_error_1027591;
    (void)(v3385);
    int64_t v3386;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(288), &v3386))) goto function_error_1027591;
    int64_t v3387;
    if ((gubid_error = gubid_lib_7_fn_3(v3386, local_1027642, &v3387))) goto function_error_1027591;
    gubid_text v3388;
    if ((gubid_error = gubid_lib_84_fn_6(v3387, &v3388))) goto function_error_1027591;
    gubid_bytes v3389;
    if ((gubid_error = gubid_lib_3_fn_10(v3388, &v3389))) goto function_error_1027591;
    int64_t v3390;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3389, &v3390))) goto function_error_1027591;
    (void)(v3390);
    gubid_bytes v3391;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\154\157\143\141\154\137\156\157\144\145\137\151\144\042\072", 17}), &v3391))) goto function_error_1027591;
    int64_t v3392;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3391, &v3392))) goto function_error_1027591;
    (void)(v3392);
    int64_t v3393;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(296), &v3393))) goto function_error_1027591;
    int64_t v3394;
    if ((gubid_error = gubid_lib_7_fn_3(v3393, local_1027642, &v3394))) goto function_error_1027591;
    gubid_text v3395;
    if ((gubid_error = gubid_lib_84_fn_6(v3394, &v3395))) goto function_error_1027591;
    gubid_bytes v3396;
    if ((gubid_error = gubid_lib_3_fn_10(v3395, &v3396))) goto function_error_1027591;
    int64_t v3397;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3396, &v3397))) goto function_error_1027591;
    (void)(v3397);
    gubid_bytes v3398;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\175", 1}), &v3398))) goto function_error_1027591;
    int64_t v3399;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3398, &v3399))) goto function_error_1027591;
    (void)(v3399);
    int64_t v3400;
    if ((gubid_error = gubid_add(local_1027642, INT64_C(1), &v3400))) goto function_error_1027591;
    local_1027642 = v3400;
    (void)local_1027642;
    }
    loop_break_3378: ;
    gubid_bytes v3401;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\135\054\042\146\157\162\155\141\164\042\072\042\147\165\142\151\144\055\154\151\142\162\141\162\171\055\151\156\164\145\156\164\151\157\156\163\042\054\042\151\155\160\154\145\155\145\156\164\141\164\151\157\156\042\072\042\147\165\142\151\144\042\054\042\151\155\160\157\162\164\163\042\072\133", 74}), &v3401))) goto function_error_1027591;
    int64_t v3402;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3401, &v3402))) goto function_error_1027591;
    (void)(v3402);
    local_1027642 = INT64_C(0);
    (void)local_1027642;
    local_1027639 = INT64_C(0);
    (void)local_1027639;
    if (0) goto loop_continue_3403;
    if (0) goto loop_break_3403;
    for (;;) {
    loop_continue_3403: ;
    int64_t v3404 = (local_1027642 < local_1027619);
    if (v3404 == 0) break;
    int64_t v3405;
    if ((gubid_error = gubid_lib_7_fn_3(local_1027613, local_1027642, &v3405))) goto function_error_1027591;
    int64_t local_1028077 = v3405;
    (void)local_1028077;
    int64_t v3406;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v3406))) goto function_error_1027591;
    int64_t v3407;
    if ((gubid_error = gubid_fn_1000824(v3406, local_1027627, INT64_C(7), local_1028077, &v3407))) goto function_error_1027591;
    int64_t local_1028094 = v3407;
    (void)local_1028094;
    int64_t v3408 = (INT64_C(0) < local_1028094);
    if (v3408 != 0) {
    if (local_1027639 != 0) {
    gubid_bytes v3409;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054", 1}), &v3409))) goto function_error_1027591;
    int64_t v3410;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3409, &v3410))) goto function_error_1027591;
    (void)(v3410);
    } else {
    }
    local_1027639 = INT64_C(1);
    (void)local_1027639;
    gubid_bytes v3411;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\173\042\142\165\156\144\154\145\137\166\145\162\163\151\157\156\042\072", 18}), &v3411))) goto function_error_1027591;
    int64_t v3412;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3411, &v3412))) goto function_error_1027591;
    (void)(v3412);
    int64_t v3413;
    if ((gubid_error = gubid_lib_6_fn_12(local_1027627, INT64_C(8), &v3413))) goto function_error_1027591;
    if (v3413 != 0) {
    int64_t v3414;
    if ((gubid_error = gubid_lib_6_fn_28(local_1027627, INT64_C(32), &v3414))) goto function_error_1027591;
    gubid_text v3415;
    if ((gubid_error = gubid_lib_84_fn_6(v3414, &v3415))) goto function_error_1027591;
    gubid_bytes v3416;
    if ((gubid_error = gubid_lib_3_fn_10(v3415, &v3416))) goto function_error_1027591;
    int64_t v3417;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3416, &v3417))) goto function_error_1027591;
    (void)(v3417);
    } else {
    gubid_bytes v3418;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\156\165\154\154", 4}), &v3418))) goto function_error_1027591;
    int64_t v3419;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3418, &v3419))) goto function_error_1027591;
    (void)(v3419);
    }
    gubid_bytes v3420;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\145\170\164\145\162\156\141\154\137\151\144\042\072", 15}), &v3420))) goto function_error_1027591;
    int64_t v3421;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3420, &v3421))) goto function_error_1027591;
    (void)(v3421);
    int64_t v3422;
    if ((gubid_error = gubid_lib_6_fn_28(local_1027627, INT64_C(24), &v3422))) goto function_error_1027591;
    gubid_text v3423;
    if ((gubid_error = gubid_lib_84_fn_6(v3422, &v3423))) goto function_error_1027591;
    gubid_bytes v3424;
    if ((gubid_error = gubid_lib_3_fn_10(v3423, &v3424))) goto function_error_1027591;
    int64_t v3425;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3424, &v3425))) goto function_error_1027591;
    (void)(v3425);
    gubid_bytes v3426;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\154\151\142\162\141\162\171\137\151\144\042\072", 14}), &v3426))) goto function_error_1027591;
    int64_t v3427;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3426, &v3427))) goto function_error_1027591;
    (void)(v3427);
    int64_t v3428;
    if ((gubid_error = gubid_lib_6_fn_28(local_1027627, INT64_C(16), &v3428))) goto function_error_1027591;
    gubid_text v3429;
    if ((gubid_error = gubid_lib_84_fn_6(v3428, &v3429))) goto function_error_1027591;
    gubid_bytes v3430;
    if ((gubid_error = gubid_lib_3_fn_10(v3429, &v3430))) goto function_error_1027591;
    int64_t v3431;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3430, &v3431))) goto function_error_1027591;
    (void)(v3431);
    gubid_bytes v3432;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\154\157\143\141\154\137\156\157\144\145\137\151\144\042\072", 17}), &v3432))) goto function_error_1027591;
    int64_t v3433;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3432, &v3433))) goto function_error_1027591;
    (void)(v3433);
    gubid_text v3434;
    if ((gubid_error = gubid_lib_84_fn_6(local_1028077, &v3434))) goto function_error_1027591;
    gubid_bytes v3435;
    if ((gubid_error = gubid_lib_3_fn_10(v3434, &v3435))) goto function_error_1027591;
    int64_t v3436;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3435, &v3436))) goto function_error_1027591;
    (void)(v3436);
    gubid_bytes v3437;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\163\157\165\162\143\145\042\072", 10}), &v3437))) goto function_error_1027591;
    int64_t v3438;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3437, &v3438))) goto function_error_1027591;
    (void)(v3438);
    int64_t v3439;
    if ((gubid_error = gubid_lib_6_fn_12(local_1027627, INT64_C(8), &v3439))) goto function_error_1027591;
    if (v3439 != 0) {
    gubid_bytes v3440;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\042\163\164\141\156\144\141\162\144\042\175", 11}), &v3440))) goto function_error_1027591;
    int64_t v3441;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3440, &v3441))) goto function_error_1027591;
    (void)(v3441);
    } else {
    gubid_bytes v3442;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\042\145\170\164\145\162\156\141\154\042\175", 11}), &v3442))) goto function_error_1027591;
    int64_t v3443;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3442, &v3443))) goto function_error_1027591;
    (void)(v3443);
    }
    } else {
    }
    int64_t v3444;
    if ((gubid_error = gubid_add(local_1027642, INT64_C(1), &v3444))) goto function_error_1027591;
    local_1027642 = v3444;
    (void)local_1027642;
    }
    loop_break_3403: ;
    gubid_bytes v3445;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\135\054\042\154\141\156\147\165\141\147\145\137\166\145\162\163\151\157\156\042\072", 21}), &v3445))) goto function_error_1027591;
    int64_t v3446;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3445, &v3446))) goto function_error_1027591;
    (void)(v3446);
    gubid_text v3447;
    if ((gubid_error = gubid_lib_84_fn_6(p2, &v3447))) goto function_error_1027591;
    gubid_bytes v3448;
    if ((gubid_error = gubid_lib_3_fn_10(v3447, &v3448))) goto function_error_1027591;
    int64_t v3449;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3448, &v3449))) goto function_error_1027591;
    (void)(v3449);
    gubid_bytes v3450;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\154\151\142\162\141\162\171\137\151\144\042\072", 14}), &v3450))) goto function_error_1027591;
    int64_t v3451;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3450, &v3451))) goto function_error_1027591;
    (void)(v3451);
    gubid_text v3452;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v3452))) goto function_error_1027591;
    gubid_bytes v3453;
    if ((gubid_error = gubid_lib_3_fn_10(v3452, &v3453))) goto function_error_1027591;
    int64_t v3454;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3453, &v3454))) goto function_error_1027591;
    (void)(v3454);
    gubid_bytes v3455;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\156\157\144\145\163\042\072\133", 10}), &v3455))) goto function_error_1027591;
    int64_t v3456;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3455, &v3456))) goto function_error_1027591;
    (void)(v3456);
    local_1027642 = INT64_C(0);
    (void)local_1027642;
    if (0) goto loop_continue_3457;
    if (0) goto loop_break_3457;
    for (;;) {
    loop_continue_3457: ;
    int64_t v3458 = (local_1027642 < local_1027619);
    if (v3458 == 0) break;
    int64_t v3459;
    if ((gubid_error = gubid_lib_7_fn_3(local_1027613, local_1027642, &v3459))) goto function_error_1027591;
    int64_t local_1028376 = v3459;
    (void)local_1028376;
    int64_t v3460;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v3460))) goto function_error_1027591;
    int64_t v3461;
    if ((gubid_error = gubid_fn_1000824(v3460, local_1027627, INT64_C(2), local_1028376, &v3461))) goto function_error_1027591;
    int64_t local_1028393 = v3461;
    (void)local_1028393;
    int64_t v3462 = (INT64_C(0) < local_1028393);
    if (v3462 != 0) {
    } else {
    int64_t v3463;
    if ((gubid_error = gubid_fn_1001036(local_1028376, ((gubid_text){(const unsigned char *)"\164\150\145\040\156\157\144\145\040\144\157\145\163\040\156\157\164\040\145\170\151\163\164", 23}), &v3463))) goto function_error_1027591;
    (void)(v3463);
    }
    if (local_1027642 != 0) {
    gubid_bytes v3464;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054", 1}), &v3464))) goto function_error_1027591;
    int64_t v3465;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3464, &v3465))) goto function_error_1027591;
    (void)(v3465);
    } else {
    }
    gubid_bytes v3466;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\173\042\141\143\164\151\166\141\164\145\144\042\072", 13}), &v3466))) goto function_error_1027591;
    int64_t v3467;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3466, &v3467))) goto function_error_1027591;
    (void)(v3467);
    int64_t v3468;
    if ((gubid_error = gubid_lib_6_fn_12(local_1027627, INT64_C(9), &v3468))) goto function_error_1027591;
    gubid_text v3469;
    if ((gubid_error = gubid_lib_84_fn_6(v3468, &v3469))) goto function_error_1027591;
    gubid_bytes v3470;
    if ((gubid_error = gubid_lib_3_fn_10(v3469, &v3470))) goto function_error_1027591;
    int64_t v3471;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3470, &v3471))) goto function_error_1027591;
    (void)(v3471);
    gubid_bytes v3472;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\151\144\042\072", 6}), &v3472))) goto function_error_1027591;
    int64_t v3473;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3472, &v3473))) goto function_error_1027591;
    (void)(v3473);
    gubid_text v3474;
    if ((gubid_error = gubid_lib_84_fn_6(local_1028376, &v3474))) goto function_error_1027591;
    gubid_bytes v3475;
    if ((gubid_error = gubid_lib_3_fn_10(v3474, &v3475))) goto function_error_1027591;
    int64_t v3476;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3475, &v3476))) goto function_error_1027591;
    (void)(v3476);
    gubid_bytes v3477;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\151\156\164\145\156\164\151\157\156\042\072", 13}), &v3477))) goto function_error_1027591;
    int64_t v3478;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3477, &v3478))) goto function_error_1027591;
    (void)(v3478);
    int64_t v3523;
    if ((gubid_error = gubid_lib_6_fn_28(local_1027627, INT64_C(24), &v3523))) goto function_error_1027591;
    int64_t v3524;
    if ((gubid_error = gubid_fn_1027084(local_1027607, local_1027627, INT64_C(32), v3523, &v3524))) goto function_error_1027591;
    (void)(v3524);
    gubid_bytes v3525;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\153\151\156\144\042\072", 8}), &v3525))) goto function_error_1027591;
    int64_t v3526;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3525, &v3526))) goto function_error_1027591;
    (void)(v3526);
    int64_t v3527;
    if ((gubid_error = gubid_fn_1000888(local_1027627, INT64_C(8), INT64_C(16), &v3527))) goto function_error_1027591;
    gubid_text v3528;
    if ((gubid_error = gubid_lib_84_fn_6(v3527, &v3528))) goto function_error_1027591;
    gubid_bytes v3529;
    if ((gubid_error = gubid_lib_3_fn_10(v3528, &v3529))) goto function_error_1027591;
    int64_t v3530;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3529, &v3530))) goto function_error_1027591;
    (void)(v3530);
    gubid_bytes v3531;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\175", 1}), &v3531))) goto function_error_1027591;
    int64_t v3532;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3531, &v3532))) goto function_error_1027591;
    (void)(v3532);
    int64_t v3533;
    if ((gubid_error = gubid_add(local_1027642, INT64_C(1), &v3533))) goto function_error_1027591;
    local_1027642 = v3533;
    (void)local_1027642;
    }
    loop_break_3457: ;
    gubid_bytes v3534;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\135\054\042\166\145\162\163\151\157\156\042\072\061\175", 14}), &v3534))) goto function_error_1027591;
    int64_t v3535;
    if ((gubid_error = gubid_fn_1001154(local_1027607, v3534, &v3535))) goto function_error_1027591;
    (void)(v3535);
    int64_t v3536;
    if ((gubid_error = gubid_lib_7_fn_10(local_1027613, &v3536))) goto function_error_1027591;
    (void)(v3536);
    *result = local_1027607;
    return 0;
    function_error_1027591: return gubid_error;
}

static int64_t gubid_fn_1028563(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1028563;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v3537;
    if ((gubid_error = gubid_fn_1027591(p0, p2, p3, &v3537))) goto function_error_1028563;
    int64_t local_1028586 = v3537;
    (void)local_1028586;
    int64_t v3538;
    if ((gubid_error = gubid_lib_6_fn_28(local_1028586, INT64_C(0), &v3538))) goto function_error_1028563;
    int64_t local_1028594 = v3538;
    (void)local_1028594;
    int64_t v3539 = (local_1028594 < INT64_C(16777217));
    if (v3539 != 0) {
    } else {
    int64_t v3540;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\154\151\142\162\141\162\171\040\151\156\164\145\156\164\151\157\156\040\155\145\164\141\144\141\164\141\040\141\142\157\166\145\040\061\066\040\115\151\102\040\151\163\040\156\157\164\040\163\165\160\160\157\162\164\145\144", 56}), &v3540))) goto function_error_1028563;
    (void)(v3540);
    }
    int64_t v3541;
    if ((gubid_error = gubid_fn_1001299(&v3541))) goto function_error_1028563;
    int64_t local_1028617 = v3541;
    (void)local_1028617;
    int64_t v3542;
    if ((gubid_error = gubid_fn_1026201(local_1028617, INT64_C(0), &v3542))) goto function_error_1028563;
    (void)(v3542);
    gubid_bytes v3543;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\107\125\102\111\104\056\111\116\124\105\116\124\111\117\116\123\056\126\061", 19}), &v3543))) goto function_error_1028563;
    int64_t v3544;
    if ((gubid_error = gubid_fn_1001154(local_1028617, v3543, &v3544))) goto function_error_1028563;
    (void)(v3544);
    int64_t v3545;
    if ((gubid_error = gubid_fn_1026201(local_1028617, INT64_C(0), &v3545))) goto function_error_1028563;
    (void)(v3545);
    int64_t local_1028641 = local_1028594;
    (void)local_1028641;
    int64_t local_1028644 = INT64_C(0);
    (void)local_1028644;
    if (0) goto loop_continue_3546;
    if (0) goto loop_break_3546;
    for (;;) {
    loop_continue_3546: ;
    int64_t v3547 = (local_1028644 < INT64_C(8));
    if (v3547 == 0) break;
    int64_t v3548;
    if ((gubid_error = gubid_remainder(local_1028641, INT64_C(256), &v3548))) goto function_error_1028563;
    int64_t v3549;
    if ((gubid_error = gubid_fn_1026201(local_1028617, v3548, &v3549))) goto function_error_1028563;
    (void)(v3549);
    int64_t v3550;
    if ((gubid_error = gubid_divide(local_1028641, INT64_C(256), &v3550))) goto function_error_1028563;
    local_1028641 = v3550;
    (void)local_1028641;
    int64_t v3551;
    if ((gubid_error = gubid_add(local_1028644, INT64_C(1), &v3551))) goto function_error_1028563;
    local_1028644 = v3551;
    (void)local_1028644;
    }
    loop_break_3546: ;
    int64_t v3552;
    if ((gubid_error = gubid_fn_1001245(local_1028617, local_1028586, &v3552))) goto function_error_1028563;
    (void)(v3552);
    gubid_bytes v3553;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\143\157\156\163\164\040\165\156\163\151\147\156\145\144\040\143\150\141\162\040\147\165\142\151\144\137\151\156\164\145\156\164\151\157\156\137\155\145\164\141\144\141\164\141\133\135\040\075\040\173\012", 59}), &v3553))) goto function_error_1028563;
    int64_t v3554;
    if ((gubid_error = gubid_fn_1001154(p1, v3553, &v3554))) goto function_error_1028563;
    (void)(v3554);
    int64_t v3555;
    if ((gubid_error = gubid_lib_6_fn_28(local_1028617, INT64_C(0), &v3555))) goto function_error_1028563;
    int64_t local_1028713 = v3555;
    (void)local_1028713;
    int64_t local_1028716 = INT64_C(0);
    (void)local_1028716;
    if (0) goto loop_continue_3556;
    if (0) goto loop_break_3556;
    for (;;) {
    loop_continue_3556: ;
    int64_t v3557 = (local_1028716 < local_1028713);
    if (v3557 == 0) break;
    if (local_1028716 != 0) {
    int64_t v3558;
    if ((gubid_error = gubid_remainder(local_1028716, INT64_C(32), &v3558))) goto function_error_1028563;
    int64_t v3559 = (v3558 == INT64_C(0));
    if (v3559 != 0) {
    gubid_bytes v3560;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\012", 2}), &v3560))) goto function_error_1028563;
    int64_t v3561;
    if ((gubid_error = gubid_fn_1001154(p1, v3560, &v3561))) goto function_error_1028563;
    (void)(v3561);
    } else {
    gubid_bytes v3562;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054", 1}), &v3562))) goto function_error_1028563;
    int64_t v3563;
    if ((gubid_error = gubid_fn_1001154(p1, v3562, &v3563))) goto function_error_1028563;
    (void)(v3563);
    }
    } else {
    }
    int64_t v3564;
    if ((gubid_error = gubid_add(INT64_C(8), local_1028716, &v3564))) goto function_error_1028563;
    int64_t v3565;
    if ((gubid_error = gubid_lib_6_fn_12(local_1028617, v3564, &v3565))) goto function_error_1028563;
    int64_t local_1028794 = v3565;
    (void)local_1028794;
    int64_t v3566 = (INT64_C(99) < local_1028794);
    if (v3566 != 0) {
    int64_t v3567;
    if ((gubid_error = gubid_divide(local_1028794, INT64_C(100), &v3567))) goto function_error_1028563;
    int64_t v3568;
    if ((gubid_error = gubid_add(INT64_C(48), v3567, &v3568))) goto function_error_1028563;
    int64_t v3569;
    if ((gubid_error = gubid_fn_1026201(p1, v3568, &v3569))) goto function_error_1028563;
    (void)(v3569);
    } else {
    }
    int64_t v3570 = (INT64_C(9) < local_1028794);
    if (v3570 != 0) {
    int64_t v3571;
    if ((gubid_error = gubid_divide(local_1028794, INT64_C(10), &v3571))) goto function_error_1028563;
    int64_t v3572;
    if ((gubid_error = gubid_remainder(v3571, INT64_C(10), &v3572))) goto function_error_1028563;
    int64_t v3573;
    if ((gubid_error = gubid_add(INT64_C(48), v3572, &v3573))) goto function_error_1028563;
    int64_t v3574;
    if ((gubid_error = gubid_fn_1026201(p1, v3573, &v3574))) goto function_error_1028563;
    (void)(v3574);
    } else {
    }
    int64_t v3575;
    if ((gubid_error = gubid_remainder(local_1028794, INT64_C(10), &v3575))) goto function_error_1028563;
    int64_t v3576;
    if ((gubid_error = gubid_add(INT64_C(48), v3575, &v3576))) goto function_error_1028563;
    int64_t v3577;
    if ((gubid_error = gubid_fn_1026201(p1, v3576, &v3577))) goto function_error_1028563;
    (void)(v3577);
    int64_t v3578;
    if ((gubid_error = gubid_add(local_1028716, INT64_C(1), &v3578))) goto function_error_1028563;
    local_1028716 = v3578;
    (void)local_1028716;
    }
    loop_break_3556: ;
    int64_t v3579;
    if ((gubid_error = gubid_lib_6_fn_17(local_1028617, &v3579))) goto function_error_1028563;
    (void)(v3579);
    gubid_bytes v3580;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\175\073\012\143\157\156\163\164\040\165\156\163\151\147\156\145\144\040\143\150\141\162\040\052\147\165\142\151\144\137\154\151\142\137", 35}), &v3580))) goto function_error_1028563;
    int64_t v3581;
    if ((gubid_error = gubid_fn_1001154(p1, v3580, &v3581))) goto function_error_1028563;
    (void)(v3581);
    gubid_text v3582;
    if ((gubid_error = gubid_lib_84_fn_6(p2, &v3582))) goto function_error_1028563;
    gubid_bytes v3583;
    if ((gubid_error = gubid_lib_3_fn_10(v3582, &v3583))) goto function_error_1028563;
    int64_t v3584;
    if ((gubid_error = gubid_fn_1001154(p1, v3583, &v3584))) goto function_error_1028563;
    (void)(v3584);
    gubid_bytes v3585;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\137\151\156\164\145\156\164\151\157\156\163\137\166\061\050\163\151\172\145\137\164\040\052\154\145\156\147\164\150\051\040\173\012\040\040\040\040\151\146\040\050\154\145\156\147\164\150\051\040\052\154\145\156\147\164\150\040\075\040\163\151\172\145\157\146\050\147\165\142\151\144\137\151\156\164\145\156\164\151\157\156\137\155\145\164\141\144\141\164\141\051\073\012\040\040\040\040\162\145\164\165\162\156\040\147\165\142\151\144\137\151\156\164\145\156\164\151\157\156\137\155\145\164\141\144\141\164\141\073\012\175\012", 132}), &v3585))) goto function_error_1028563;
    int64_t v3586;
    if ((gubid_error = gubid_fn_1001154(p1, v3585, &v3586))) goto function_error_1028563;
    (void)(v3586);
    *result = INT64_C(0);
    return 0;
    function_error_1028563: return gubid_error;
}

static int64_t gubid_fn_1028920(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1028920;
    (void)p0;
    (void)p1;
    int64_t v2919;
    if ((gubid_error = gubid_fn_1004526(p0, p1, &v2919))) goto function_error_1028920;
    int64_t local_1028939 = v2919;
    (void)local_1028939;
    int64_t local_1028942 = INT64_C(0);
    (void)local_1028942;
    if (0) goto loop_continue_2920;
    if (0) goto loop_break_2920;
    for (;;) {
    loop_continue_2920: ;
    int64_t v2921;
    if ((gubid_error = gubid_fn_1001623(p0, local_1028939, &v2921))) goto function_error_1028920;
    int64_t v2922 = (local_1028942 < v2921);
    if (v2922 == 0) break;
    int64_t v2923;
    if ((gubid_error = gubid_fn_1001665(p0, local_1028939, local_1028942, &v2923))) goto function_error_1028920;
    int64_t v2924;
    if ((gubid_error = gubid_fn_1003527(p0, v2923, &v2924))) goto function_error_1028920;
    int64_t v2925;
    if ((gubid_error = gubid_fn_1004317(p0, v2924, &v2925))) goto function_error_1028920;
    if (v2925 != 0) {
    int64_t v2926;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(22), &v2926))) goto function_error_1028920;
    (void)(v2926);
    } else {
    }
    int64_t v2927;
    if ((gubid_error = gubid_add(local_1028942, INT64_C(1), &v2927))) goto function_error_1028920;
    local_1028942 = v2927;
    (void)local_1028942;
    }
    loop_break_2920: ;
    int64_t v2928;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v2928))) goto function_error_1028920;
    int64_t v2929;
    if ((gubid_error = gubid_fn_1004557(p0, v2928, &v2929))) goto function_error_1028920;
    int64_t v2930;
    if ((gubid_error = gubid_fn_1004317(p0, v2929, &v2930))) goto function_error_1028920;
    if (v2930 != 0) {
    int64_t v2931;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(22), &v2931))) goto function_error_1028920;
    (void)(v2931);
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1028920: return gubid_error;
}

static int64_t gubid_fn_1029047(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1029047;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    gubid_bytes v3073;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\151\156\164\066\064\137\164\040", 9}), &v3073))) goto function_error_1029047;
    int64_t v3074;
    if ((gubid_error = gubid_fn_1001154(p1, v3073, &v3074))) goto function_error_1029047;
    (void)(v3074);
    int64_t v3075;
    if ((gubid_error = gubid_fn_1009877(p1, p2, p3, &v3075))) goto function_error_1029047;
    (void)(v3075);
    int64_t v3076;
    if ((gubid_error = gubid_fn_1004526(p0, p4, &v3076))) goto function_error_1029047;
    int64_t local_1029086 = v3076;
    (void)local_1029086;
    int64_t v3077;
    if ((gubid_error = gubid_fn_1001623(p0, local_1029086, &v3077))) goto function_error_1029047;
    int64_t local_1029094 = v3077;
    (void)local_1029094;
    int64_t local_1029097 = INT64_C(0);
    (void)local_1029097;
    if (0) goto loop_continue_3078;
    if (0) goto loop_break_3078;
    for (;;) {
    loop_continue_3078: ;
    int64_t v3079 = (local_1029097 < local_1029094);
    if (v3079 == 0) break;
    int64_t v3080;
    if ((gubid_error = gubid_fn_1001665(p0, local_1029086, local_1029097, &v3080))) goto function_error_1029047;
    int64_t v3081;
    if ((gubid_error = gubid_fn_1003527(p0, v3080, &v3081))) goto function_error_1029047;
    int64_t v3082;
    if ((gubid_error = gubid_fn_1003715(p1, v3081, &v3082))) goto function_error_1029047;
    (void)(v3082);
    gubid_bytes v3083;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\160", 2}), &v3083))) goto function_error_1029047;
    int64_t v3084;
    if ((gubid_error = gubid_fn_1001154(p1, v3083, &v3084))) goto function_error_1029047;
    (void)(v3084);
    gubid_text v3085;
    if ((gubid_error = gubid_lib_84_fn_6(local_1029097, &v3085))) goto function_error_1029047;
    gubid_bytes v3086;
    if ((gubid_error = gubid_lib_3_fn_10(v3085, &v3086))) goto function_error_1029047;
    int64_t v3087;
    if ((gubid_error = gubid_fn_1001154(p1, v3086, &v3087))) goto function_error_1029047;
    (void)(v3087);
    gubid_bytes v3088;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v3088))) goto function_error_1029047;
    int64_t v3089;
    if ((gubid_error = gubid_fn_1001154(p1, v3088, &v3089))) goto function_error_1029047;
    (void)(v3089);
    int64_t v3090;
    if ((gubid_error = gubid_add(local_1029097, INT64_C(1), &v3090))) goto function_error_1029047;
    local_1029097 = v3090;
    (void)local_1029097;
    }
    loop_break_3078: ;
    int64_t v3091;
    if ((gubid_error = gubid_fn_1001665(p0, p4, INT64_C(0), &v3091))) goto function_error_1029047;
    int64_t v3092;
    if ((gubid_error = gubid_fn_1004557(p0, v3091, &v3092))) goto function_error_1029047;
    int64_t v3093;
    if ((gubid_error = gubid_fn_1003715(p1, v3092, &v3093))) goto function_error_1029047;
    (void)(v3093);
    gubid_bytes v3094;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\162\145\164\165\162\156\040\147\165\142\151\144\137\146\156\137", 32}), &v3094))) goto function_error_1029047;
    int64_t v3095;
    if ((gubid_error = gubid_fn_1001154(p1, v3094, &v3095))) goto function_error_1029047;
    (void)(v3095);
    gubid_text v3096;
    if ((gubid_error = gubid_lib_84_fn_6(p4, &v3096))) goto function_error_1029047;
    gubid_bytes v3097;
    if ((gubid_error = gubid_lib_3_fn_10(v3096, &v3097))) goto function_error_1029047;
    int64_t v3098;
    if ((gubid_error = gubid_fn_1001154(p1, v3097, &v3098))) goto function_error_1029047;
    (void)(v3098);
    gubid_bytes v3099;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v3099))) goto function_error_1029047;
    int64_t v3100;
    if ((gubid_error = gubid_fn_1001154(p1, v3099, &v3100))) goto function_error_1029047;
    (void)(v3100);
    local_1029097 = INT64_C(0);
    (void)local_1029097;
    if (0) goto loop_continue_3101;
    if (0) goto loop_break_3101;
    for (;;) {
    loop_continue_3101: ;
    int64_t v3102 = (local_1029097 < local_1029094);
    if (v3102 == 0) break;
    gubid_bytes v3103;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\160", 1}), &v3103))) goto function_error_1029047;
    int64_t v3104;
    if ((gubid_error = gubid_fn_1001154(p1, v3103, &v3104))) goto function_error_1029047;
    (void)(v3104);
    gubid_text v3105;
    if ((gubid_error = gubid_lib_84_fn_6(local_1029097, &v3105))) goto function_error_1029047;
    gubid_bytes v3106;
    if ((gubid_error = gubid_lib_3_fn_10(v3105, &v3106))) goto function_error_1029047;
    int64_t v3107;
    if ((gubid_error = gubid_fn_1001154(p1, v3106, &v3107))) goto function_error_1029047;
    (void)(v3107);
    gubid_bytes v3108;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v3108))) goto function_error_1029047;
    int64_t v3109;
    if ((gubid_error = gubid_fn_1001154(p1, v3108, &v3109))) goto function_error_1029047;
    (void)(v3109);
    int64_t v3110;
    if ((gubid_error = gubid_add(local_1029097, INT64_C(1), &v3110))) goto function_error_1029047;
    local_1029097 = v3110;
    (void)local_1029097;
    }
    loop_break_3101: ;
    gubid_bytes v3111;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\162\145\163\165\154\164\051\073\012\175\012", 11}), &v3111))) goto function_error_1029047;
    int64_t v3112;
    if ((gubid_error = gubid_fn_1001154(p1, v3111, &v3112))) goto function_error_1029047;
    (void)(v3112);
    *result = INT64_C(0);
    return 0;
    function_error_1029047: return gubid_error;
}

static int64_t gubid_fn_1029296(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1029296;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v3233;
    if ((gubid_error = gubid_fn_1003694(p2, &v3233))) goto function_error_1029296;
    int64_t v3234 = (v3233 == 0);
    int64_t local_1029317 = v3234;
    (void)local_1029317;
    int64_t local_1029320 = INT64_C(0);
    (void)local_1029320;
    if (0) goto loop_continue_3235;
    if (0) goto loop_break_3235;
    for (;;) {
    loop_continue_3235: ;
    int64_t v3236;
    if ((gubid_error = gubid_lib_7_fn_2(p1, &v3236))) goto function_error_1029296;
    int64_t v3237 = (local_1029320 < v3236);
    if (v3237 == 0) break;
    int64_t v3238;
    if ((gubid_error = gubid_lib_7_fn_3(p1, local_1029320, &v3238))) goto function_error_1029296;
    int64_t v3239 = (v3238 == p2);
    if (v3239 != 0) {
    local_1029317 = INT64_C(1);
    (void)local_1029317;
    } else {
    }
    int64_t v3240;
    if ((gubid_error = gubid_add(local_1029320, INT64_C(1), &v3240))) goto function_error_1029296;
    local_1029320 = v3240;
    (void)local_1029320;
    }
    loop_break_3235: ;
    int64_t v3241 = (local_1029317 == 0);
    if (v3241 != 0) {
    int64_t v3242;
    if ((gubid_error = gubid_fn_1001623(p0, p2, &v3242))) goto function_error_1029296;
    int64_t local_1029390 = v3242;
    (void)local_1029390;
    int64_t local_1029393 = INT64_C(0);
    (void)local_1029393;
    if (0) goto loop_continue_3243;
    if (0) goto loop_break_3243;
    for (;;) {
    loop_continue_3243: ;
    int64_t v3244 = (local_1029393 < local_1029390);
    if (v3244 == 0) break;
    int64_t v3245;
    if ((gubid_error = gubid_fn_1001665(p0, p2, local_1029393, &v3245))) goto function_error_1029296;
    int64_t v3246;
    if ((gubid_error = gubid_fn_1029296(p0, p1, v3245, &v3246))) goto function_error_1029296;
    (void)(v3246);
    int64_t v3247;
    if ((gubid_error = gubid_add(local_1029393, INT64_C(1), &v3247))) goto function_error_1029296;
    local_1029393 = v3247;
    (void)local_1029393;
    }
    loop_break_3243: ;
    int64_t v3248;
    if ((gubid_error = gubid_lib_7_fn_5(p1, p2, &v3248))) goto function_error_1029296;
    (void)(v3248);
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1029296: return gubid_error;
}

static int64_t gubid_fn_1029448(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1029448;
    (void)p0;
    (void)p1;
    int64_t v3117;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v3117))) goto function_error_1029448;
    int64_t local_1029465 = v3117;
    (void)local_1029465;
    int64_t v3118;
    if ((gubid_error = gubid_fn_1001299(&v3118))) goto function_error_1029448;
    int64_t local_1029469 = v3118;
    (void)local_1029469;
    int64_t v3119;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(288), &v3119))) goto function_error_1029448;
    int64_t v3120;
    if ((gubid_error = gubid_lib_7_fn_2(v3119, &v3120))) goto function_error_1029448;
    int64_t local_1029480 = v3120;
    (void)local_1029480;
    int64_t local_1029483 = INT64_C(0);
    (void)local_1029483;
    if (0) goto loop_continue_3121;
    if (0) goto loop_break_3121;
    for (;;) {
    loop_continue_3121: ;
    int64_t v3122 = (local_1029483 < local_1029480);
    if (v3122 == 0) break;
    int64_t v3123;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(296), &v3123))) goto function_error_1029448;
    int64_t v3124;
    if ((gubid_error = gubid_lib_7_fn_3(v3123, local_1029483, &v3124))) goto function_error_1029448;
    int64_t local_1029517 = v3124;
    (void)local_1029517;
    int64_t v3125;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(288), &v3125))) goto function_error_1029448;
    int64_t v3126;
    if ((gubid_error = gubid_lib_7_fn_3(v3125, local_1029483, &v3126))) goto function_error_1029448;
    int64_t local_1029530 = v3126;
    (void)local_1029530;
    int64_t v3127;
    if ((gubid_error = gubid_fn_1004526(p0, local_1029517, &v3127))) goto function_error_1029448;
    int64_t local_1029538 = v3127;
    (void)local_1029538;
    int64_t v3128;
    if ((gubid_error = gubid_fn_1001623(p0, local_1029538, &v3128))) goto function_error_1029448;
    int64_t local_1029546 = v3128;
    (void)local_1029546;
    int64_t v3129;
    if ((gubid_error = gubid_fn_1001665(p0, local_1029517, INT64_C(0), &v3129))) goto function_error_1029448;
    int64_t v3130;
    if ((gubid_error = gubid_fn_1004557(p0, v3129, &v3130))) goto function_error_1029448;
    int64_t local_1029561 = v3130;
    (void)local_1029561;
    gubid_bytes v3131;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\057\052\040\105\170\160\157\162\164\040", 11}), &v3131))) goto function_error_1029448;
    int64_t v3132;
    if ((gubid_error = gubid_fn_1001154(local_1029469, v3131, &v3132))) goto function_error_1029448;
    (void)(v3132);
    gubid_text v3133;
    if ((gubid_error = gubid_lib_84_fn_6(local_1029530, &v3133))) goto function_error_1029448;
    gubid_bytes v3134;
    if ((gubid_error = gubid_lib_3_fn_10(v3133, &v3134))) goto function_error_1029448;
    int64_t v3135;
    if ((gubid_error = gubid_fn_1001154(local_1029469, v3134, &v3135))) goto function_error_1029448;
    (void)(v3135);
    gubid_bytes v3136;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\056\040\052\057", 4}), &v3136))) goto function_error_1029448;
    int64_t v3137;
    if ((gubid_error = gubid_fn_1001154(local_1029469, v3136, &v3137))) goto function_error_1029448;
    (void)(v3137);
    int64_t v3225;
    if ((gubid_error = gubid_fn_1026683(p0, local_1029469, local_1029517, &v3225))) goto function_error_1029448;
    (void)(v3225);
    gubid_bytes v3226;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\151\156\164\066\064\137\164\040", 9}), &v3226))) goto function_error_1029448;
    int64_t v3227;
    if ((gubid_error = gubid_fn_1001154(local_1029469, v3226, &v3227))) goto function_error_1029448;
    (void)(v3227);
    int64_t v3228;
    if ((gubid_error = gubid_fn_1009877(local_1029469, p1, local_1029530, &v3228))) goto function_error_1029448;
    (void)(v3228);
    int64_t local_1029619 = INT64_C(0);
    (void)local_1029619;
    if (0) goto loop_continue_3229;
    if (0) goto loop_break_3229;
    for (;;) {
    loop_continue_3229: ;
    int64_t v3230 = (local_1029619 < local_1029546);
    if (v3230 == 0) break;
    int64_t v3231;
    if ((gubid_error = gubid_fn_1001665(p0, local_1029538, local_1029619, &v3231))) goto function_error_1029448;
    int64_t local_1029650 = v3231;
    (void)local_1029650;
    int64_t v3232;
    if ((gubid_error = gubid_fn_1003527(p0, local_1029650, &v3232))) goto function_error_1029448;
    int64_t local_1029658 = v3232;
    (void)local_1029658;
    int64_t v3249;
    if ((gubid_error = gubid_fn_1029296(p0, local_1029465, local_1029658, &v3249))) goto function_error_1029448;
    (void)(v3249);
    gubid_bytes v3250;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\040\040\040\040", 5}), &v3250))) goto function_error_1029448;
    int64_t v3251;
    if ((gubid_error = gubid_fn_1001154(local_1029469, v3250, &v3251))) goto function_error_1029448;
    (void)(v3251);
    int64_t v3252;
    if ((gubid_error = gubid_fn_1003715(local_1029469, local_1029658, &v3252))) goto function_error_1029448;
    (void)(v3252);
    gubid_bytes v3253;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\160", 2}), &v3253))) goto function_error_1029448;
    int64_t v3254;
    if ((gubid_error = gubid_fn_1001154(local_1029469, v3253, &v3254))) goto function_error_1029448;
    (void)(v3254);
    gubid_text v3255;
    if ((gubid_error = gubid_lib_84_fn_6(local_1029619, &v3255))) goto function_error_1029448;
    gubid_bytes v3256;
    if ((gubid_error = gubid_lib_3_fn_10(v3255, &v3256))) goto function_error_1029448;
    int64_t v3257;
    if ((gubid_error = gubid_fn_1001154(local_1029469, v3256, &v3257))) goto function_error_1029448;
    (void)(v3257);
    gubid_bytes v3258;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054", 1}), &v3258))) goto function_error_1029448;
    int64_t v3259;
    if ((gubid_error = gubid_fn_1001154(local_1029469, v3258, &v3259))) goto function_error_1029448;
    (void)(v3259);
    int64_t v3260;
    if ((gubid_error = gubid_fn_1026683(p0, local_1029469, local_1029650, &v3260))) goto function_error_1029448;
    (void)(v3260);
    int64_t v3261;
    if ((gubid_error = gubid_add(local_1029619, INT64_C(1), &v3261))) goto function_error_1029448;
    local_1029619 = v3261;
    (void)local_1029619;
    }
    loop_break_3229: ;
    int64_t v3262;
    if ((gubid_error = gubid_fn_1029296(p0, local_1029465, local_1029561, &v3262))) goto function_error_1029448;
    (void)(v3262);
    gubid_bytes v3263;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\040\040\040\040", 5}), &v3263))) goto function_error_1029448;
    int64_t v3264;
    if ((gubid_error = gubid_fn_1001154(local_1029469, v3263, &v3264))) goto function_error_1029448;
    (void)(v3264);
    int64_t v3265;
    if ((gubid_error = gubid_fn_1003715(local_1029469, local_1029561, &v3265))) goto function_error_1029448;
    (void)(v3265);
    gubid_bytes v3266;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\052\162\145\163\165\154\164\051\073\012", 11}), &v3266))) goto function_error_1029448;
    int64_t v3267;
    if ((gubid_error = gubid_fn_1001154(local_1029469, v3266, &v3267))) goto function_error_1029448;
    (void)(v3267);
    int64_t v3268;
    if ((gubid_error = gubid_add(local_1029483, INT64_C(1), &v3268))) goto function_error_1029448;
    local_1029483 = v3268;
    (void)local_1029483;
    }
    loop_break_3121: ;
    int64_t v3269;
    if ((gubid_error = gubid_fn_1001299(&v3269))) goto function_error_1029448;
    int64_t local_1029769 = v3269;
    (void)local_1029769;
    gubid_bytes v3270;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\057\052\040\103\040\151\156\164\145\162\146\141\143\145\040\157\146\040\107\125\102\111\104\040\154\151\142\162\141\162\171\040", 32}), &v3270))) goto function_error_1029448;
    int64_t v3271;
    if ((gubid_error = gubid_fn_1001154(local_1029769, v3270, &v3271))) goto function_error_1029448;
    (void)(v3271);
    gubid_text v3272;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v3272))) goto function_error_1029448;
    gubid_bytes v3273;
    if ((gubid_error = gubid_lib_3_fn_10(v3272, &v3273))) goto function_error_1029448;
    int64_t v3274;
    if ((gubid_error = gubid_fn_1001154(local_1029769, v3273, &v3274))) goto function_error_1029448;
    (void)(v3274);
    gubid_bytes v3275;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040\147\145\156\145\162\141\164\145\144\040\142\171\040\164\150\145\040\142\165\151\154\144\056\012\012\040\040\040\105\166\145\162\171\040\146\165\156\143\164\151\157\156\040\162\145\164\165\162\156\163\040\060\040\157\156\040\163\165\143\143\145\163\163\040\141\156\144\040\163\145\164\163\040\052\162\145\163\165\154\164\073\040\141\156\171\040\157\164\150\145\162\040\166\141\154\165\145\040\151\163\040\141\156\012\040\040\040\145\162\162\157\162\040\141\156\144\040\154\145\141\166\145\163\040\052\162\145\163\165\154\164\040\165\156\163\145\164\056\040\124\150\145\040\166\141\154\165\145\040\151\163\040\061\040\146\157\162\040\151\156\164\066\064\040\157\166\145\162\146\154\157\167\054\040\157\164\150\145\162\167\151\163\145\012\040\040\040\164\150\145\040\111\104\040\157\146\040\164\150\145\040\162\141\151\163\145\144\040\145\170\143\145\160\164\151\157\156\040\164\171\160\145\072\012\040\040\040\040\040\067\040\157\166\145\162\146\154\157\167\012\040\040\040\040\040\070\040\151\157\012\040\040\040\040\040\071\040\151\156\166\141\154\151\144\040\165\164\146\070\012\040\040\040\040\040\061\060\040\156\157\164\040\146\157\165\156\144\012\040\040\040\040\040\061\061\040\141\154\162\145\141\144\171\040\145\170\151\163\164\163\012\040\040\040\040\040\061\062\040\157\164\150\145\162\040\151\157\012\040\040\040\040\040\061\063\040\141\154\154\157\143\141\164\151\157\156\012\040\040\040\040\040\061\064\040\151\156\166\141\154\151\144\040\160\141\164\150\012\040\040\040\040\040\061\066\040\142\157\165\156\144\163\012\040\040\040\040\040\061\067\040\142\151\156\141\162\171\040\146\157\162\155\141\164\012\040\040\040\040\040\061\070\040\156\165\155\145\162\151\143\040\162\141\156\147\145\012\040\040\040\040\040\064\071\040\144\151\166\151\163\151\157\156\040\142\171\040\172\145\162\157\012\040\052\057\012", 458}), &v3275))) goto function_error_1029448;
    int64_t v3276;
    if ((gubid_error = gubid_fn_1001154(local_1029769, v3275, &v3276))) goto function_error_1029448;
    (void)(v3276);
    gubid_bytes v3277;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\043\151\146\156\144\145\146\040\107\125\102\111\104\137\114\111\102\122\101\122\131\137", 22}), &v3277))) goto function_error_1029448;
    int64_t v3278;
    if ((gubid_error = gubid_fn_1001154(local_1029769, v3277, &v3278))) goto function_error_1029448;
    (void)(v3278);
    gubid_text v3279;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v3279))) goto function_error_1029448;
    gubid_bytes v3280;
    if ((gubid_error = gubid_lib_3_fn_10(v3279, &v3280))) goto function_error_1029448;
    int64_t v3281;
    if ((gubid_error = gubid_fn_1001154(local_1029769, v3280, &v3281))) goto function_error_1029448;
    (void)(v3281);
    gubid_bytes v3282;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\137\110\012\043\144\145\146\151\156\145\040\107\125\102\111\104\137\114\111\102\122\101\122\131\137", 25}), &v3282))) goto function_error_1029448;
    int64_t v3283;
    if ((gubid_error = gubid_fn_1001154(local_1029769, v3282, &v3283))) goto function_error_1029448;
    (void)(v3283);
    gubid_text v3284;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v3284))) goto function_error_1029448;
    gubid_bytes v3285;
    if ((gubid_error = gubid_lib_3_fn_10(v3284, &v3285))) goto function_error_1029448;
    int64_t v3286;
    if ((gubid_error = gubid_fn_1001154(local_1029769, v3285, &v3286))) goto function_error_1029448;
    (void)(v3286);
    gubid_bytes v3287;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\137\110\012\012\043\151\156\143\154\165\144\145\040\074\163\164\144\144\145\146\056\150\076\012\043\151\156\143\154\165\144\145\040\074\163\164\144\151\156\164\056\150\076\012\012\043\151\146\144\145\146\040\137\137\143\160\154\165\163\160\154\165\163\012\145\170\164\145\162\156\040\042\103\042\040\173\012\043\145\156\144\151\146\012\012\043\151\146\156\144\145\146\040\107\125\102\111\104\137\126\101\114\125\105\137\124\131\120\105\123\012\043\144\145\146\151\156\145\040\107\125\102\111\104\137\126\101\114\125\105\137\124\131\120\105\123\012\057\052\040\125\124\106\055\070\040\164\145\170\164\040\141\156\144\040\162\141\167\040\142\171\164\145\163\054\040\160\141\163\163\145\144\040\142\171\040\166\141\154\165\145\073\040\156\157\164\040\116\125\114\055\164\145\162\155\151\156\141\164\145\144\056\040\052\057\012\164\171\160\145\144\145\146\040\163\164\162\165\143\164\040\173\040\143\157\156\163\164\040\165\156\163\151\147\156\145\144\040\143\150\141\162\040\052\144\141\164\141\073\040\163\151\172\145\137\164\040\154\145\156\147\164\150\073\040\175\040\147\165\142\151\144\137\164\145\170\164\073\012\164\171\160\145\144\145\146\040\163\164\162\165\143\164\040\173\040\143\157\156\163\164\040\165\156\163\151\147\156\145\144\040\143\150\141\162\040\052\144\141\164\141\073\040\163\151\172\145\137\164\040\154\145\156\147\164\150\073\040\175\040\147\165\142\151\144\137\142\171\164\145\163\073\012\043\145\156\144\151\146\012", 360}), &v3287))) goto function_error_1029448;
    int64_t v3288;
    if ((gubid_error = gubid_fn_1001154(local_1029769, v3287, &v3288))) goto function_error_1029448;
    (void)(v3288);
    local_1029483 = INT64_C(0);
    (void)local_1029483;
    if (0) goto loop_continue_3289;
    if (0) goto loop_break_3289;
    for (;;) {
    loop_continue_3289: ;
    int64_t v3290;
    if ((gubid_error = gubid_lib_7_fn_2(local_1029465, &v3290))) goto function_error_1029448;
    int64_t v3291 = (local_1029483 < v3290);
    if (v3291 == 0) break;
    int64_t v3292;
    if ((gubid_error = gubid_lib_7_fn_3(local_1029465, local_1029483, &v3292))) goto function_error_1029448;
    int64_t v3293;
    if ((gubid_error = gubid_fn_1025147(p0, local_1029769, v3292, &v3293))) goto function_error_1029448;
    (void)(v3293);
    int64_t v3294;
    if ((gubid_error = gubid_add(local_1029483, INT64_C(1), &v3294))) goto function_error_1029448;
    local_1029483 = v3294;
    (void)local_1029483;
    }
    loop_break_3289: ;
    int64_t v3295;
    if ((gubid_error = gubid_fn_1001245(local_1029769, local_1029469, &v3295))) goto function_error_1029448;
    (void)(v3295);
    gubid_bytes v3296;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\043\151\146\144\145\146\040\137\137\143\160\154\165\163\160\154\165\163\012\175\012\043\145\156\144\151\146\012\043\145\156\144\151\146\012", 36}), &v3296))) goto function_error_1029448;
    int64_t v3297;
    if ((gubid_error = gubid_fn_1001154(local_1029769, v3296, &v3297))) goto function_error_1029448;
    (void)(v3297);
    int64_t v3298;
    if ((gubid_error = gubid_lib_7_fn_10(local_1029465, &v3298))) goto function_error_1029448;
    (void)(v3298);
    *result = local_1029769;
    return 0;
    function_error_1029448: return gubid_error;
}

static int64_t gubid_fn_1029921(gubid_text p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1029921;
    (void)p0;
    (void)p1;
    int64_t v3588;
    if ((gubid_error = gubid_lib_6_fn_1(p0, INT64_C(2), &v3588))) goto function_error_1029921;
    int64_t local_1029940 = v3588;
    (void)local_1029940;
    int64_t v3589;
    if ((gubid_error = gubid_lib_6_fn_28(p1, INT64_C(0), &v3589))) goto function_error_1029921;
    int64_t v3590;
    if ((gubid_error = gubid_lib_6_fn_19(local_1029940, INT64_C(0), p1, INT64_C(8), v3589, &v3590))) goto function_error_1029921;
    (void)(v3590);
    int64_t v3591;
    if ((gubid_error = gubid_lib_6_fn_2(local_1029940, &v3591))) goto function_error_1029921;
    (void)(v3591);
    *result = INT64_C(0);
    return 0;
    function_error_1029921: return gubid_error;
}

static int64_t gubid_fn_1029967(int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1029967;
    int64_t v0;
    if ((gubid_error = gubid_lib_84_fn_1(&v0))) goto function_error_1029967;
    int64_t v1 = (v0 == INT64_C(3));
    int64_t local_1029985 = v1;
    (void)local_1029985;
    int64_t v2 = (local_1029985 != 0);
    if (!v2) {
    int64_t v3;
    if ((gubid_error = gubid_lib_84_fn_1(&v3))) goto function_error_1029967;
    int64_t v4 = (v3 == INT64_C(2));
    v2 = (v4 != 0);
    }
    int64_t v5 = (v2 == 0);
    if (v5 != 0) {
    int64_t v6;
    if ((gubid_error = gubid_lib_84_fn_4(((gubid_text){(const unsigned char *)"\165\163\141\147\145\072\040\143\157\155\160\151\154\145\162\040\104\111\122\105\103\124\117\122\131\040\117\125\124\120\125\124\056\143\040\133\110\105\101\104\105\122\056\150\135\012", 46}), &v6))) goto function_error_1029967;
    (void)(v6);
    *result = INT64_C(2);
    return 0;
    } else {
    }
    gubid_text v7;
    if ((gubid_error = gubid_lib_84_fn_2(INT64_C(0), &v7))) goto function_error_1029967;
    gubid_text local_1030021 = v7;
    (void)local_1030021;
    gubid_bytes v8;
    if ((gubid_error = gubid_lib_3_fn_10(local_1030021, &v8))) goto function_error_1029967;
    gubid_bytes v9;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\057\147\165\142\151\144\055\163\164\157\162\145\056\152\163\157\156", 17}), &v9))) goto function_error_1029967;
    gubid_bytes v10;
    if ((gubid_error = gubid_lib_3_fn_6(v8, v9, &v10))) goto function_error_1029967;
    gubid_text v11;
    if ((gubid_error = gubid_lib_3_fn_11(v10, &v11))) goto function_error_1029967;
    gubid_bytes v12;
    if ((gubid_error = gubid_lib_4_fn_1(v11, &v12))) goto function_error_1029967;
    gubid_bytes local_1030041 = v12;
    (void)local_1030041;
    gubid_bytes v35;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\042\151\144\145\156\164\151\164\171\042\072\040", 12}), &v35))) goto function_error_1029967;
    int64_t v36;
    if ((gubid_error = gubid_fn_1000399(local_1030041, v35, &v36))) goto function_error_1029967;
    int64_t local_1030052 = v36;
    (void)local_1030052;
    gubid_bytes v46;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\042\152\157\165\162\156\141\154\042\072\040\042", 12}), &v46))) goto function_error_1029967;
    gubid_text v47;
    if ((gubid_error = gubid_fn_1000521(local_1030041, v46, &v47))) goto function_error_1029967;
    gubid_text local_1030063 = v47;
    (void)local_1030063;
    gubid_bytes v48;
    if ((gubid_error = gubid_lib_3_fn_10(local_1030021, &v48))) goto function_error_1029967;
    gubid_bytes v49;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\057\143\157\144\145\056\147\165\142\151\144", 11}), &v49))) goto function_error_1029967;
    gubid_bytes v50;
    if ((gubid_error = gubid_lib_3_fn_6(v48, v49, &v50))) goto function_error_1029967;
    gubid_text v51;
    if ((gubid_error = gubid_lib_3_fn_11(v50, &v51))) goto function_error_1029967;
    int64_t v52;
    if ((gubid_error = gubid_lib_6_fn_1(v51, INT64_C(1), &v52))) goto function_error_1029967;
    int64_t local_1030085 = v52;
    (void)local_1030085;
    int64_t v53;
    if ((gubid_error = gubid_lib_6_fn_8(local_1030085, INT64_C(2), &v53))) goto function_error_1029967;
    (void)(v53);
    int64_t v54;
    if ((gubid_error = gubid_lib_6_fn_25(local_1030085, local_1030021, ((gubid_text){(const unsigned char *)"\143\157\144\145\056\147\165\142\151\144", 10}), local_1030063, &v54))) goto function_error_1029967;
    int64_t local_1030103 = v54;
    (void)local_1030103;
    if (local_1030103 != 0) {
    int64_t v55;
    if ((gubid_error = gubid_lib_84_fn_4(((gubid_text){(const unsigned char *)"\124\150\145\040\144\141\164\141\142\141\163\145\040\156\145\145\144\163\040\162\145\143\157\166\145\162\171\072\040\157\160\145\156\040\151\164\040\157\156\143\145\040\167\151\164\150\040\164\150\145\040\120\171\164\150\157\156\040\164\157\157\154\163\040\050\160\171\164\150\157\156\063\040\055\155\040\147\165\142\151\144\040\163\164\157\162\145\055\143\150\145\143\153\051\012", 95}), &v55))) goto function_error_1029967;
    (void)(v55);
    *result = INT64_C(1);
    return 0;
    } else {
    }
    int64_t v56;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v56))) goto function_error_1029967;
    int64_t local_1030125 = v56;
    (void)local_1030125;
    int64_t v57;
    if ((gubid_error = gubid_lib_11_fn_1(local_1030085, INT64_C(16), local_1030052, local_1030125, &v57))) goto function_error_1029967;
    int64_t local_1030137 = v57;
    (void)local_1030137;
    int64_t v58;
    if ((gubid_error = gubid_lib_18_fn_1(local_1030137, INT64_C(64), &v58))) goto function_error_1029967;
    int64_t local_1030145 = v58;
    (void)local_1030145;
    int64_t v94;
    if ((gubid_error = gubid_fn_1000600(local_1030145, INT64_C(0), &v94))) goto function_error_1029967;
    int64_t local_1030153 = v94;
    (void)local_1030153;
    int64_t v95;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v95))) goto function_error_1029967;
    int64_t local_1030159 = v95;
    (void)local_1030159;
    int64_t v96;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(384), &v96))) goto function_error_1029967;
    int64_t local_1030165 = v96;
    (void)local_1030165;
    int64_t v97;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(0), local_1030153, &v97))) goto function_error_1029967;
    (void)(v97);
    int64_t v98;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(8), local_1030159, &v98))) goto function_error_1029967;
    (void)(v98);
    int64_t v99;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v99))) goto function_error_1029967;
    int64_t v100;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(16), v99, &v100))) goto function_error_1029967;
    (void)(v100);
    int64_t v101;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v101))) goto function_error_1029967;
    int64_t v102;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(24), v101, &v102))) goto function_error_1029967;
    (void)(v102);
    int64_t v103;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v103))) goto function_error_1029967;
    int64_t v104;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(32), v103, &v104))) goto function_error_1029967;
    (void)(v104);
    int64_t v105;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v105))) goto function_error_1029967;
    int64_t v106;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(40), v105, &v106))) goto function_error_1029967;
    (void)(v106);
    int64_t v107;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v107))) goto function_error_1029967;
    int64_t v108;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(48), v107, &v108))) goto function_error_1029967;
    (void)(v108);
    int64_t v109;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v109))) goto function_error_1029967;
    int64_t v110;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(56), v109, &v110))) goto function_error_1029967;
    (void)(v110);
    int64_t v111;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v111))) goto function_error_1029967;
    int64_t v112;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(192), v111, &v112))) goto function_error_1029967;
    (void)(v112);
    int64_t v113;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v113))) goto function_error_1029967;
    int64_t v114;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(200), v113, &v114))) goto function_error_1029967;
    (void)(v114);
    int64_t v115;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v115))) goto function_error_1029967;
    int64_t v116;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(216), v115, &v116))) goto function_error_1029967;
    (void)(v116);
    int64_t v117;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v117))) goto function_error_1029967;
    int64_t v118;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(224), v117, &v118))) goto function_error_1029967;
    (void)(v118);
    int64_t v119;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v119))) goto function_error_1029967;
    int64_t v120;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(232), v119, &v120))) goto function_error_1029967;
    (void)(v120);
    int64_t v121;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v121))) goto function_error_1029967;
    int64_t v122;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(240), v121, &v122))) goto function_error_1029967;
    (void)(v122);
    int64_t v123;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v123))) goto function_error_1029967;
    int64_t v124;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(248), v123, &v124))) goto function_error_1029967;
    (void)(v124);
    int64_t v125;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v125))) goto function_error_1029967;
    int64_t v126;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(256), v125, &v126))) goto function_error_1029967;
    (void)(v126);
    int64_t v127;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v127))) goto function_error_1029967;
    int64_t v128;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(264), v127, &v128))) goto function_error_1029967;
    (void)(v128);
    int64_t v129;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v129))) goto function_error_1029967;
    int64_t v130;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(272), v129, &v130))) goto function_error_1029967;
    (void)(v130);
    int64_t v131;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v131))) goto function_error_1029967;
    int64_t v132;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(280), v131, &v132))) goto function_error_1029967;
    (void)(v132);
    int64_t v133;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v133))) goto function_error_1029967;
    int64_t v134;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(288), v133, &v134))) goto function_error_1029967;
    (void)(v134);
    int64_t v135;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v135))) goto function_error_1029967;
    int64_t v136;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(296), v135, &v136))) goto function_error_1029967;
    (void)(v136);
    int64_t v137;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v137))) goto function_error_1029967;
    int64_t v138;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(320), v137, &v138))) goto function_error_1029967;
    (void)(v138);
    int64_t v139;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(216), &v139))) goto function_error_1029967;
    int64_t v140;
    if ((gubid_error = gubid_lib_7_fn_5(v139, INT64_C(6), &v140))) goto function_error_1029967;
    (void)(v140);
    int64_t v141;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(224), &v141))) goto function_error_1029967;
    int64_t v142;
    if ((gubid_error = gubid_lib_7_fn_5(v141, INT64_C(0), &v142))) goto function_error_1029967;
    (void)(v142);
    int64_t v143;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(216), &v143))) goto function_error_1029967;
    int64_t v144;
    if ((gubid_error = gubid_lib_7_fn_5(v143, INT64_C(7), &v144))) goto function_error_1029967;
    (void)(v144);
    int64_t v145;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(224), &v145))) goto function_error_1029967;
    int64_t v146;
    if ((gubid_error = gubid_lib_7_fn_5(v145, INT64_C(6), &v146))) goto function_error_1029967;
    (void)(v146);
    int64_t v147;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(216), &v147))) goto function_error_1029967;
    int64_t v148;
    if ((gubid_error = gubid_lib_7_fn_5(v147, INT64_C(8), &v148))) goto function_error_1029967;
    (void)(v148);
    int64_t v149;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(224), &v149))) goto function_error_1029967;
    int64_t v150;
    if ((gubid_error = gubid_lib_7_fn_5(v149, INT64_C(6), &v150))) goto function_error_1029967;
    (void)(v150);
    int64_t v151;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(216), &v151))) goto function_error_1029967;
    int64_t v152;
    if ((gubid_error = gubid_lib_7_fn_5(v151, INT64_C(9), &v152))) goto function_error_1029967;
    (void)(v152);
    int64_t v153;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(224), &v153))) goto function_error_1029967;
    int64_t v154;
    if ((gubid_error = gubid_lib_7_fn_5(v153, INT64_C(8), &v154))) goto function_error_1029967;
    (void)(v154);
    int64_t v155;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(216), &v155))) goto function_error_1029967;
    int64_t v156;
    if ((gubid_error = gubid_lib_7_fn_5(v155, INT64_C(10), &v156))) goto function_error_1029967;
    (void)(v156);
    int64_t v157;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(224), &v157))) goto function_error_1029967;
    int64_t v158;
    if ((gubid_error = gubid_lib_7_fn_5(v157, INT64_C(8), &v158))) goto function_error_1029967;
    (void)(v158);
    int64_t v159;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(216), &v159))) goto function_error_1029967;
    int64_t v160;
    if ((gubid_error = gubid_lib_7_fn_5(v159, INT64_C(11), &v160))) goto function_error_1029967;
    (void)(v160);
    int64_t v161;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(224), &v161))) goto function_error_1029967;
    int64_t v162;
    if ((gubid_error = gubid_lib_7_fn_5(v161, INT64_C(8), &v162))) goto function_error_1029967;
    (void)(v162);
    int64_t v163;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(216), &v163))) goto function_error_1029967;
    int64_t v164;
    if ((gubid_error = gubid_lib_7_fn_5(v163, INT64_C(12), &v164))) goto function_error_1029967;
    (void)(v164);
    int64_t v165;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(224), &v165))) goto function_error_1029967;
    int64_t v166;
    if ((gubid_error = gubid_lib_7_fn_5(v165, INT64_C(8), &v166))) goto function_error_1029967;
    (void)(v166);
    int64_t v167;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(216), &v167))) goto function_error_1029967;
    int64_t v168;
    if ((gubid_error = gubid_lib_7_fn_5(v167, INT64_C(13), &v168))) goto function_error_1029967;
    (void)(v168);
    int64_t v169;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(224), &v169))) goto function_error_1029967;
    int64_t v170;
    if ((gubid_error = gubid_lib_7_fn_5(v169, INT64_C(6), &v170))) goto function_error_1029967;
    (void)(v170);
    int64_t v171;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(216), &v171))) goto function_error_1029967;
    int64_t v172;
    if ((gubid_error = gubid_lib_7_fn_5(v171, INT64_C(14), &v172))) goto function_error_1029967;
    (void)(v172);
    int64_t v173;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(224), &v173))) goto function_error_1029967;
    int64_t v174;
    if ((gubid_error = gubid_lib_7_fn_5(v173, INT64_C(8), &v174))) goto function_error_1029967;
    (void)(v174);
    int64_t v175;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(216), &v175))) goto function_error_1029967;
    int64_t v176;
    if ((gubid_error = gubid_lib_7_fn_5(v175, INT64_C(16), &v176))) goto function_error_1029967;
    (void)(v176);
    int64_t v177;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(224), &v177))) goto function_error_1029967;
    int64_t v178;
    if ((gubid_error = gubid_lib_7_fn_5(v177, INT64_C(6), &v178))) goto function_error_1029967;
    (void)(v178);
    int64_t v179;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(216), &v179))) goto function_error_1029967;
    int64_t v180;
    if ((gubid_error = gubid_lib_7_fn_5(v179, INT64_C(17), &v180))) goto function_error_1029967;
    (void)(v180);
    int64_t v181;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(224), &v181))) goto function_error_1029967;
    int64_t v182;
    if ((gubid_error = gubid_lib_7_fn_5(v181, INT64_C(6), &v182))) goto function_error_1029967;
    (void)(v182);
    int64_t v183;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(216), &v183))) goto function_error_1029967;
    int64_t v184;
    if ((gubid_error = gubid_lib_7_fn_5(v183, INT64_C(18), &v184))) goto function_error_1029967;
    (void)(v184);
    int64_t v185;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(224), &v185))) goto function_error_1029967;
    int64_t v186;
    if ((gubid_error = gubid_lib_7_fn_5(v185, INT64_C(6), &v186))) goto function_error_1029967;
    (void)(v186);
    int64_t v187;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(216), &v187))) goto function_error_1029967;
    int64_t v188;
    if ((gubid_error = gubid_lib_7_fn_5(v187, INT64_C(49), &v188))) goto function_error_1029967;
    (void)(v188);
    int64_t v189;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(224), &v189))) goto function_error_1029967;
    int64_t v190;
    if ((gubid_error = gubid_lib_7_fn_5(v189, INT64_C(6), &v190))) goto function_error_1029967;
    (void)(v190);
    int64_t v196;
    if ((gubid_error = gubid_fn_1000824(local_1030153, local_1030159, INT64_C(1), INT64_C(1), &v196))) goto function_error_1029967;
    int64_t local_1030699 = v196;
    (void)local_1030699;
    int64_t v197 = (INT64_C(0) < local_1030699);
    if (v197 != 0) {
    } else {
    int64_t v204;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\164\150\145\040\144\141\164\141\142\141\163\145\040\150\141\163\040\156\157\040\155\145\164\141\144\141\164\141", 28}), &v204))) goto function_error_1029967;
    (void)(v204);
    }
    int64_t v205;
    if ((gubid_error = gubid_lib_6_fn_12(local_1030159, INT64_C(9), &v205))) goto function_error_1029967;
    if (v205 != 0) {
    } else {
    int64_t v206;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\164\150\145\040\144\141\164\141\142\141\163\145\040\150\141\163\040\156\157\040\154\141\156\147\165\141\147\145\040\166\145\162\163\151\157\156", 36}), &v206))) goto function_error_1029967;
    (void)(v206);
    }
    int64_t v207;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030159, INT64_C(24), &v207))) goto function_error_1029967;
    int64_t local_1030745 = v207;
    (void)local_1030745;
    int64_t v208 = (INT64_C(0) < local_1030745);
    int64_t v209 = (v208 != 0);
    if (v209) {
    int64_t v210 = (local_1030745 < INT64_C(24));
    v209 = (v210 != 0);
    }
    if (v209 != 0) {
    } else {
    int64_t v211;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\154\141\156\147\165\141\147\145\040\162\145\147\151\163\164\162\171\040\166\145\162\163\151\157\156", 37}), &v211))) goto function_error_1029967;
    (void)(v211);
    }
    int64_t v212;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(304), local_1030745, &v212))) goto function_error_1029967;
    (void)(v212);
    int64_t v213;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030165, INT64_C(312), local_1029985, &v213))) goto function_error_1029967;
    (void)(v213);
    int64_t v214;
    if ((gubid_error = gubid_lib_6_fn_12(local_1030159, INT64_C(8), &v214))) goto function_error_1029967;
    int64_t local_1030798 = v214;
    (void)local_1030798;
    int64_t v215;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030159, INT64_C(16), &v215))) goto function_error_1029967;
    int64_t local_1030806 = v215;
    (void)local_1030806;
    int64_t v216;
    if ((gubid_error = gubid_lib_6_fn_12(local_1030159, INT64_C(10), &v216))) goto function_error_1029967;
    int64_t local_1030814 = v216;
    (void)local_1030814;
    int64_t v217;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030159, INT64_C(32), &v217))) goto function_error_1029967;
    int64_t local_1030822 = v217;
    (void)local_1030822;
    int64_t v218;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v218))) goto function_error_1029967;
    int64_t local_1030828 = v218;
    (void)local_1030828;
    int64_t v230;
    if ((gubid_error = gubid_fn_1000936(local_1030153, INT64_C(6), INT64_C(0), &v230))) goto function_error_1029967;
    int64_t local_1030838 = v230;
    (void)local_1030838;
    if (0) goto loop_continue_231;
    if (0) goto loop_break_231;
    for (;;) {
    loop_continue_231: ;
    if (local_1030838 == 0) break;
    int64_t v232;
    if ((gubid_error = gubid_fn_1000824(local_1030153, local_1030159, INT64_C(6), local_1030838, &v232))) goto function_error_1029967;
    (void)(v232);
    int64_t v233;
    if ((gubid_error = gubid_lib_6_fn_12(local_1030159, INT64_C(8), &v233))) goto function_error_1029967;
    if (v233 != 0) {
    } else {
    int64_t v234;
    if ((gubid_error = gubid_fn_1001036(local_1030838, ((gubid_text){(const unsigned char *)"\164\150\145\040\160\165\142\154\151\143\040\146\165\156\143\164\151\157\156\040\150\141\163\040\156\157\040\145\170\164\145\162\156\141\154\040\111\104", 38}), &v234))) goto function_error_1029967;
    (void)(v234);
    }
    int64_t v235;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030159, INT64_C(16), &v235))) goto function_error_1029967;
    int64_t local_1030891 = v235;
    (void)local_1030891;
    int64_t v236;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(280), &v236))) goto function_error_1029967;
    int64_t v237;
    if ((gubid_error = gubid_lib_7_fn_5(v236, local_1030838, &v237))) goto function_error_1029967;
    (void)(v237);
    int64_t v238;
    if ((gubid_error = gubid_lib_7_fn_5(local_1030828, local_1030891, &v238))) goto function_error_1029967;
    (void)(v238);
    int64_t v239;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(288), &v239))) goto function_error_1029967;
    int64_t v240;
    if ((gubid_error = gubid_lib_7_fn_21(v239, local_1030891, &v240))) goto function_error_1029967;
    int64_t local_1030921 = v240;
    (void)local_1030921;
    int64_t v241;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(288), &v241))) goto function_error_1029967;
    int64_t v242;
    if ((gubid_error = gubid_lib_7_fn_12(v241, local_1030921, local_1030891, &v242))) goto function_error_1029967;
    (void)(v242);
    int64_t v243;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(296), &v243))) goto function_error_1029967;
    int64_t v244;
    if ((gubid_error = gubid_lib_7_fn_12(v243, local_1030921, local_1030838, &v244))) goto function_error_1029967;
    (void)(v244);
    int64_t v245;
    if ((gubid_error = gubid_fn_1000936(local_1030153, INT64_C(6), local_1030838, &v245))) goto function_error_1029967;
    local_1030838 = v245;
    (void)local_1030838;
    }
    loop_break_231: ;
    int64_t v246;
    if ((gubid_error = gubid_fn_1000936(local_1030153, INT64_C(3), INT64_C(0), &v246))) goto function_error_1029967;
    int64_t local_1030966 = v246;
    (void)local_1030966;
    if (0) goto loop_continue_247;
    if (0) goto loop_break_247;
    for (;;) {
    loop_continue_247: ;
    if (local_1030966 == 0) break;
    int64_t v288;
    if ((gubid_error = gubid_fn_1001317(local_1030165, INT64_C(3), local_1030966, &v288))) goto function_error_1029967;
    (void)(v288);
    int64_t v289;
    if ((gubid_error = gubid_fn_1000936(local_1030153, INT64_C(3), local_1030966, &v289))) goto function_error_1029967;
    local_1030966 = v289;
    (void)local_1030966;
    }
    loop_break_247: ;
    int64_t v290;
    if ((gubid_error = gubid_fn_1000936(local_1030153, INT64_C(8), INT64_C(0), &v290))) goto function_error_1029967;
    int64_t local_1031009 = v290;
    (void)local_1031009;
    if (0) goto loop_continue_291;
    if (0) goto loop_break_291;
    for (;;) {
    loop_continue_291: ;
    if (local_1031009 == 0) break;
    int64_t v292;
    if ((gubid_error = gubid_fn_1001317(local_1030165, INT64_C(8), local_1031009, &v292))) goto function_error_1029967;
    (void)(v292);
    int64_t v293;
    if ((gubid_error = gubid_fn_1000936(local_1030153, INT64_C(8), local_1031009, &v293))) goto function_error_1029967;
    local_1031009 = v293;
    (void)local_1031009;
    }
    loop_break_291: ;
    int64_t v294;
    if ((gubid_error = gubid_fn_1000936(local_1030153, INT64_C(9), INT64_C(0), &v294))) goto function_error_1029967;
    int64_t local_1031052 = v294;
    (void)local_1031052;
    if (0) goto loop_continue_295;
    if (0) goto loop_break_295;
    for (;;) {
    loop_continue_295: ;
    if (local_1031052 == 0) break;
    int64_t v296;
    if ((gubid_error = gubid_fn_1001317(local_1030165, INT64_C(9), local_1031052, &v296))) goto function_error_1029967;
    (void)(v296);
    int64_t v297;
    if ((gubid_error = gubid_fn_1000936(local_1030153, INT64_C(9), local_1031052, &v297))) goto function_error_1029967;
    local_1031052 = v297;
    (void)local_1031052;
    }
    loop_break_295: ;
    int64_t v401;
    if ((gubid_error = gubid_fn_1003179(local_1030165, local_1030798, local_1030806, &v401))) goto function_error_1029967;
    (void)(v401);
    int64_t v402;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030165, INT64_C(280), &v402))) goto function_error_1029967;
    int64_t local_1031101 = v402;
    (void)local_1031101;
    int64_t v403;
    if ((gubid_error = gubid_lib_7_fn_2(local_1031101, &v403))) goto function_error_1029967;
    int64_t local_1031107 = v403;
    (void)local_1031107;
    if (local_1029985 != 0) {
    if (local_1030814 != 0) {
    } else {
    int64_t v404;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\164\150\145\040\154\151\142\162\141\162\171\040\150\141\163\040\156\157\040\154\151\142\162\141\162\171\040\111\104", 29}), &v404))) goto function_error_1029967;
    (void)(v404);
    }
    if (local_1031107 != 0) {
    } else {
    int64_t v405;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\164\150\145\040\154\151\142\162\141\162\171\040\150\141\163\040\156\157\040\160\165\142\154\151\143\040\146\165\156\143\164\151\157\156", 34}), &v405))) goto function_error_1029967;
    (void)(v405);
    }
    int64_t local_1031266 = INT64_C(0);
    (void)local_1031266;
    if (0) goto loop_continue_406;
    if (0) goto loop_break_406;
    for (;;) {
    loop_continue_406: ;
    int64_t v407 = (local_1031266 < local_1031107);
    if (v407 == 0) break;
    int64_t v2917;
    if ((gubid_error = gubid_lib_7_fn_3(local_1031101, local_1031266, &v2917))) goto function_error_1029967;
    int64_t v2918;
    if ((gubid_error = gubid_fn_1024049(local_1030165, v2917, &v2918))) goto function_error_1029967;
    (void)(v2918);
    int64_t v2932;
    if ((gubid_error = gubid_lib_7_fn_3(local_1031101, local_1031266, &v2932))) goto function_error_1029967;
    int64_t v2933;
    if ((gubid_error = gubid_fn_1028920(local_1030165, v2932, &v2933))) goto function_error_1029967;
    (void)(v2933);
    int64_t v2934;
    if ((gubid_error = gubid_add(local_1031266, INT64_C(1), &v2934))) goto function_error_1029967;
    local_1031266 = v2934;
    (void)local_1031266;
    }
    loop_break_406: ;
    int64_t v3070;
    if ((gubid_error = gubid_fn_1025325(local_1030165, &v3070))) goto function_error_1029967;
    int64_t local_1031322 = v3070;
    (void)local_1031322;
    local_1031266 = INT64_C(0);
    (void)local_1031266;
    if (0) goto loop_continue_3071;
    if (0) goto loop_break_3071;
    for (;;) {
    loop_continue_3071: ;
    int64_t v3072 = (local_1031266 < local_1031107);
    if (v3072 == 0) break;
    int64_t v3113;
    if ((gubid_error = gubid_lib_7_fn_3(local_1030828, local_1031266, &v3113))) goto function_error_1029967;
    int64_t v3114;
    if ((gubid_error = gubid_lib_7_fn_3(local_1031101, local_1031266, &v3114))) goto function_error_1029967;
    int64_t v3115;
    if ((gubid_error = gubid_fn_1029047(local_1030165, local_1031322, local_1030822, v3113, v3114, &v3115))) goto function_error_1029967;
    (void)(v3115);
    int64_t v3116;
    if ((gubid_error = gubid_add(local_1031266, INT64_C(1), &v3116))) goto function_error_1029967;
    local_1031266 = v3116;
    (void)local_1031266;
    }
    loop_break_3071: ;
    int64_t v3299;
    if ((gubid_error = gubid_fn_1029448(local_1030165, local_1030822, &v3299))) goto function_error_1029967;
    int64_t local_1031382 = v3299;
    (void)local_1031382;
    int64_t v3587;
    if ((gubid_error = gubid_fn_1028563(local_1030165, local_1031322, local_1030822, local_1030745, &v3587))) goto function_error_1029967;
    (void)(v3587);
    gubid_text v3592;
    if ((gubid_error = gubid_lib_84_fn_2(INT64_C(1), &v3592))) goto function_error_1029967;
    int64_t v3593;
    if ((gubid_error = gubid_fn_1029921(v3592, local_1031322, &v3593))) goto function_error_1029967;
    (void)(v3593);
    gubid_text v3594;
    if ((gubid_error = gubid_lib_84_fn_2(INT64_C(2), &v3594))) goto function_error_1029967;
    int64_t v3595;
    if ((gubid_error = gubid_fn_1029921(v3594, local_1031382, &v3595))) goto function_error_1029967;
    (void)(v3595);
    } else {
    int64_t v3596 = (local_1031107 == 0);
    if (v3596 != 0) {
    } else {
    int64_t v3597;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\154\151\142\162\141\162\151\145\163\040\141\162\145\040\143\157\155\160\151\154\145\144\040\167\151\164\150\040\141\040\150\145\141\144\145\162\040\157\165\164\160\165\164", 43}), &v3597))) goto function_error_1029967;
    (void)(v3597);
    }
    if (local_1030798 != 0) {
    } else {
    int64_t v3598;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\164\150\145\040\160\162\157\147\162\141\155\040\150\141\163\040\156\157\040\145\156\164\162\171\040\146\165\156\143\164\151\157\156", 33}), &v3598))) goto function_error_1029967;
    (void)(v3598);
    }
    int64_t v3599;
    if ((gubid_error = gubid_fn_1024049(local_1030165, local_1030806, &v3599))) goto function_error_1029967;
    (void)(v3599);
    int64_t v3600;
    if ((gubid_error = gubid_fn_1004526(local_1030165, local_1030806, &v3600))) goto function_error_1029967;
    int64_t v3601;
    if ((gubid_error = gubid_fn_1001623(local_1030165, v3600, &v3601))) goto function_error_1029967;
    int64_t v3602 = (v3601 == INT64_C(0));
    if (v3602 != 0) {
    } else {
    int64_t v3603;
    if ((gubid_error = gubid_fn_1001036(local_1030806, ((gubid_text){(const unsigned char *)"\164\150\145\040\145\156\164\162\171\040\146\165\156\143\164\151\157\156\040\155\165\163\164\040\164\141\153\145\040\156\157\040\141\162\147\165\155\145\156\164\163", 41}), &v3603))) goto function_error_1029967;
    (void)(v3603);
    }
    int64_t v3604;
    if ((gubid_error = gubid_fn_1001665(local_1030165, local_1030806, INT64_C(0), &v3604))) goto function_error_1029967;
    int64_t v3605;
    if ((gubid_error = gubid_fn_1004557(local_1030165, v3604, &v3605))) goto function_error_1029967;
    int64_t v3606 = (v3605 == INT64_C(1));
    if (v3606 != 0) {
    } else {
    int64_t v3607;
    if ((gubid_error = gubid_fn_1001036(local_1030806, ((gubid_text){(const unsigned char *)"\164\150\145\040\145\156\164\162\171\040\146\165\156\143\164\151\157\156\040\155\165\163\164\040\162\145\164\165\162\156\040\151\156\164\066\064", 36}), &v3607))) goto function_error_1029967;
    (void)(v3607);
    }
    int64_t v3608;
    if ((gubid_error = gubid_fn_1025325(local_1030165, &v3608))) goto function_error_1029967;
    int64_t local_1031218 = v3608;
    (void)local_1031218;
    int64_t v3667;
    if ((gubid_error = gubid_fn_1026036(local_1030165, local_1031218, local_1030806, &v3667))) goto function_error_1029967;
    (void)(v3667);
    gubid_text v3668;
    if ((gubid_error = gubid_lib_84_fn_2(INT64_C(1), &v3668))) goto function_error_1029967;
    int64_t v3669;
    if ((gubid_error = gubid_fn_1029921(v3668, local_1031218, &v3669))) goto function_error_1029967;
    (void)(v3669);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1029967: return gubid_error;
}

int main(void) {
    int64_t result;
    int64_t error = gubid_fn_1029967(&result);
    if (error) {
        if (error == 1 || error == INT64_C(7))
            fputs("GUBID error: int64 overflow\n", stderr);
        else fprintf(stderr, "GUBID error: exception %" PRId64 "\n", error);
        gubid_bytes_cleanup();
        gubid_binary_file_cleanup();
        gubid_positioned_file_cleanup();
        gubid_process_cleanup();
        gubid_numeric_buffer_cleanup();
        return 1;
    }
    if (result < 0 || result > 255) {
        fprintf(stderr, "GUBID error: exit status %" PRId64 " is outside 0..255\n", result);
        result = 1;
    }
    gubid_bytes_cleanup();
    gubid_binary_file_cleanup();
    gubid_positioned_file_cleanup();
    gubid_process_cleanup();
    gubid_numeric_buffer_cleanup();
    return (int)result;
}
