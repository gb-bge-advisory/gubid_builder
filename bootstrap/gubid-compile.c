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
static int64_t gubid_fn_1009892(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1009961(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1010034(int64_t p0, int64_t *result);
static int64_t gubid_fn_1011523(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t *result);
static int64_t gubid_fn_1012055(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result);
static int64_t gubid_fn_1012221(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t *result);
static int64_t gubid_fn_1012587(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1012809(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1012972(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t *result);
static int64_t gubid_fn_1013016(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result);
static int64_t gubid_fn_1013126(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1013615(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1014007(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1014439(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result);
static int64_t gubid_fn_1014979(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result);
static int64_t gubid_fn_1015240(int64_t p0, int64_t *result);
static int64_t gubid_fn_1015754(int64_t p0, int64_t *result);
static int64_t gubid_fn_1015878(int64_t p0, int64_t *result);
static int64_t gubid_fn_1016002(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result);
static int64_t gubid_fn_1016239(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1016319(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1017395(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1017744(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1017928(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1018133(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1018927(int64_t p0, int64_t p1, gubid_text p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1019011(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1019114(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1019362(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result);
static int64_t gubid_fn_1019676(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1019718(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1019785(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result);
static int64_t gubid_fn_1020032(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result);
static int64_t gubid_fn_1020203(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t p9, int64_t *result);
static int64_t gubid_fn_1020452(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1020542(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1020601(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result);
static int64_t gubid_fn_1020807(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1020961(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result);
static int64_t gubid_fn_1021045(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result);
static int64_t gubid_fn_1021395(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result);
static int64_t gubid_fn_1021879(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result);
static int64_t gubid_fn_1022394(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result);
static int64_t gubid_fn_1023182(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result);
static int64_t gubid_fn_1023909(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1024079(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1024909(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1024973(int64_t p0, int64_t p1, gubid_text p2, int64_t *result);
static int64_t gubid_fn_1025177(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1025355(int64_t p0, int64_t *result);
static int64_t gubid_fn_1026066(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1026231(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1026269(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1026444(int64_t p0, int64_t *result);
static int64_t gubid_fn_1026713(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1027014(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1027114(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1027427(int64_t p0, int64_t *result);
static int64_t gubid_fn_1027621(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1028593(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result);
static int64_t gubid_fn_1028950(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1029077(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result);
static int64_t gubid_fn_1029326(int64_t p0, int64_t p1, int64_t p2, int64_t *result);
static int64_t gubid_fn_1029478(int64_t p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1029951(gubid_text p0, int64_t p1, int64_t *result);
static int64_t gubid_fn_1029997(int64_t *result);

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
    int64_t v1691;
    if ((gubid_error = gubid_lib_6_fn_28(p1, INT64_C(0), &v1691))) goto function_error_1001195;
    int64_t local_1001214 = v1691;
    (void)local_1001214;
    int64_t v1692;
    if ((gubid_error = gubid_fn_1001076(p0, local_1001214, &v1692))) goto function_error_1001195;
    int64_t local_1001222 = v1692;
    (void)local_1001222;
    int64_t v1693;
    if ((gubid_error = gubid_add(local_1001222, INT64_C(8), &v1693))) goto function_error_1001195;
    int64_t v1694;
    if ((gubid_error = gubid_lib_6_fn_15(p1, INT64_C(8), p0, v1693, local_1001214, &v1694))) goto function_error_1001195;
    (void)(v1694);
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
    if ((gubid_error = gubid_fn_1016239(local_1002869, local_1002919, &v364))) goto function_error_1002839;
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
    if ((gubid_error = gubid_fn_1016239(local_1002869, local_1003089, &v387))) goto function_error_1002839;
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
    if ((gubid_error = gubid_fn_1016239(local_1002875, local_1002992, &v394))) goto function_error_1002839;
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
    int64_t v2048;
    if ((gubid_error = gubid_fn_1003615(p1, &v2048))) goto function_error_1004317;
    int64_t local_1004334 = v2048;
    (void)local_1004334;
    int64_t v2049;
    if ((gubid_error = gubid_fn_1003694(p1, &v2049))) goto function_error_1004317;
    if (v2049 != 0) {
    int64_t local_1004348 = INT64_C(0);
    (void)local_1004348;
    if (0) goto loop_continue_2050;
    if (0) goto loop_break_2050;
    for (;;) {
    loop_continue_2050: ;
    int64_t v2051;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v2051))) goto function_error_1004317;
    int64_t v2052 = (local_1004348 < v2051);
    if (v2052 == 0) break;
    int64_t v2053;
    if ((gubid_error = gubid_fn_1001665(p0, p1, local_1004348, &v2053))) goto function_error_1004317;
    int64_t v2054;
    if ((gubid_error = gubid_fn_1004317(p0, v2053, &v2054))) goto function_error_1004317;
    int64_t local_1004389 = v2054;
    (void)local_1004389;
    if (local_1004389 != 0) {
    local_1004334 = INT64_C(1);
    (void)local_1004334;
    } else {
    }
    int64_t v2055;
    if ((gubid_error = gubid_add(local_1004348, INT64_C(1), &v2055))) goto function_error_1004317;
    local_1004348 = v2055;
    (void)local_1004348;
    }
    loop_break_2050: ;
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
    int64_t v1727;
    if ((gubid_error = gubid_fn_1004445(p0, p1, p2, &v1727))) goto function_error_1004482;
    int64_t v1728 = (v1727 == INT64_C(1));
    if (v1728 != 0) {
    } else {
    int64_t v1729;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\142\165\151\154\164\055\151\156\040\157\160\145\162\141\164\151\157\156\040\145\170\160\145\143\164\163\040\151\156\164\066\064", 36}), &v1729))) goto function_error_1004482;
    (void)(v1729);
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
    int64_t v1492;
    if ((gubid_error = gubid_fn_1004827(p0, &v1492))) goto function_error_1005238;
    int64_t local_1005257 = v1492;
    (void)local_1005257;
    gubid_bytes v1493;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v1493))) goto function_error_1005238;
    int64_t v1494;
    if ((gubid_error = gubid_fn_1001154(p2, v1493, &v1494))) goto function_error_1005238;
    (void)(v1494);
    int64_t v1495;
    if ((gubid_error = gubid_fn_1003715(p2, p3, &v1495))) goto function_error_1005238;
    (void)(v1495);
    gubid_bytes v1496;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\166", 2}), &v1496))) goto function_error_1005238;
    int64_t v1497;
    if ((gubid_error = gubid_fn_1001154(p2, v1496, &v1497))) goto function_error_1005238;
    (void)(v1497);
    gubid_text v1498;
    if ((gubid_error = gubid_lib_84_fn_6(local_1005257, &v1498))) goto function_error_1005238;
    gubid_bytes v1499;
    if ((gubid_error = gubid_lib_3_fn_10(v1498, &v1499))) goto function_error_1005238;
    int64_t v1500;
    if ((gubid_error = gubid_fn_1001154(p2, v1499, &v1500))) goto function_error_1005238;
    (void)(v1500);
    gubid_bytes v1501;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\050\147\165\142\151\144\137\145\162\162\157\162\040\075\040", 25}), &v1501))) goto function_error_1005238;
    int64_t v1502;
    if ((gubid_error = gubid_fn_1001154(p2, v1501, &v1502))) goto function_error_1005238;
    (void)(v1502);
    int64_t v1503;
    if ((gubid_error = gubid_fn_1001245(p2, p1, &v1503))) goto function_error_1005238;
    (void)(v1503);
    gubid_bytes v1504;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\046\166", 2}), &v1504))) goto function_error_1005238;
    int64_t v1505;
    if ((gubid_error = gubid_fn_1001154(p2, v1504, &v1505))) goto function_error_1005238;
    (void)(v1505);
    gubid_text v1506;
    if ((gubid_error = gubid_lib_84_fn_6(local_1005257, &v1506))) goto function_error_1005238;
    gubid_bytes v1507;
    if ((gubid_error = gubid_lib_3_fn_10(v1506, &v1507))) goto function_error_1005238;
    int64_t v1508;
    if ((gubid_error = gubid_fn_1001154(p2, v1507, &v1508))) goto function_error_1005238;
    (void)(v1508);
    gubid_bytes v1509;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051\051\040", 4}), &v1509))) goto function_error_1005238;
    int64_t v1510;
    if ((gubid_error = gubid_fn_1001154(p2, v1509, &v1510))) goto function_error_1005238;
    (void)(v1510);
    int64_t v1511;
    if ((gubid_error = gubid_fn_1005160(p0, p2, &v1511))) goto function_error_1005238;
    (void)(v1511);
    gubid_bytes v1512;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1512))) goto function_error_1005238;
    int64_t v1513;
    if ((gubid_error = gubid_fn_1001154(p2, v1512, &v1513))) goto function_error_1005238;
    (void)(v1513);
    int64_t v1514;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1005257, &v1514))) goto function_error_1005238;
    *result = v1514;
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
    int64_t v1726;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(2), INT64_C(0), INT64_C(0), INT64_C(0), &v1726))) goto function_error_1005364;
    (void)(v1726);
    int64_t v1730;
    if ((gubid_error = gubid_fn_1004482(p0, p3, INT64_C(5), &v1730))) goto function_error_1005364;
    (void)(v1730);
    int64_t local_1005403 = INT64_C(1);
    (void)local_1005403;
    if (p4 != 0) {
    int64_t v1731;
    if ((gubid_error = gubid_fn_1004482(p0, p4, INT64_C(5), &v1731))) goto function_error_1005364;
    (void)(v1731);
    local_1005403 = INT64_C(2);
    (void)local_1005403;
    } else {
    }
    int64_t v1732;
    if ((gubid_error = gubid_fn_1002764(p0, p2, INT64_C(8), &v1732))) goto function_error_1005364;
    int64_t local_1005431 = v1732;
    (void)local_1005431;
    int64_t v1733 = (local_1005431 == local_1005403);
    if (v1733 != 0) {
    } else {
    int64_t v1734;
    if ((gubid_error = gubid_fn_1001036(p2, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\141\162\147\165\155\145\156\164\040\143\157\165\156\164", 24}), &v1734))) goto function_error_1005364;
    (void)(v1734);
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
    int64_t v1738;
    if ((gubid_error = gubid_fn_1001665(p0, p1, p2, &v1738))) goto function_error_1005456;
    int64_t v1739;
    if ((gubid_error = gubid_fn_1012972(p0, v1738, p3, p4, p5, p6, p7, &v1739))) goto function_error_1005456;
    *result = v1739;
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
    int64_t v1735;
    if ((gubid_error = gubid_fn_1005364(p0, p1, p2, p3, p4, &v1735))) goto function_error_1005501;
    (void)(v1735);
    int64_t v1740;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(0), p3, p7, p8, p9, p10, &v1740))) goto function_error_1005501;
    int64_t local_1005553 = v1740;
    (void)local_1005553;
    int64_t v1741;
    if ((gubid_error = gubid_fn_1001299(&v1741))) goto function_error_1005501;
    int64_t local_1005557 = v1741;
    (void)local_1005557;
    gubid_bytes v1742;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137", 6}), &v1742))) goto function_error_1005501;
    int64_t v1743;
    if ((gubid_error = gubid_fn_1001154(local_1005557, v1742, &v1743))) goto function_error_1005501;
    (void)(v1743);
    gubid_bytes v1744;
    if ((gubid_error = gubid_lib_3_fn_10(p5, &v1744))) goto function_error_1005501;
    int64_t v1745;
    if ((gubid_error = gubid_fn_1001154(local_1005557, v1744, &v1745))) goto function_error_1005501;
    (void)(v1745);
    gubid_bytes v1746;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v1746))) goto function_error_1005501;
    int64_t v1747;
    if ((gubid_error = gubid_fn_1001154(local_1005557, v1746, &v1747))) goto function_error_1005501;
    (void)(v1747);
    int64_t v1748;
    if ((gubid_error = gubid_fn_1001245(local_1005557, local_1005553, &v1748))) goto function_error_1005501;
    (void)(v1748);
    gubid_bytes v1749;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v1749))) goto function_error_1005501;
    int64_t v1750;
    if ((gubid_error = gubid_fn_1001154(local_1005557, v1749, &v1750))) goto function_error_1005501;
    (void)(v1750);
    if (p4 != 0) {
    int64_t v1751;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(1), p4, p7, p8, p9, p10, &v1751))) goto function_error_1005501;
    int64_t v1752;
    if ((gubid_error = gubid_fn_1001245(local_1005557, v1751, &v1752))) goto function_error_1005501;
    (void)(v1752);
    gubid_bytes v1753;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v1753))) goto function_error_1005501;
    int64_t v1754;
    if ((gubid_error = gubid_fn_1001154(local_1005557, v1753, &v1754))) goto function_error_1005501;
    (void)(v1754);
    } else {
    }
    int64_t v1755;
    if ((gubid_error = gubid_multiply(p6, INT64_C(8), &v1755))) goto function_error_1005501;
    int64_t v1756;
    if ((gubid_error = gubid_lib_9_fn_15(p0, v1755, INT64_C(1), &v1756))) goto function_error_1005501;
    (void)(v1756);
    int64_t v1757;
    if ((gubid_error = gubid_fn_1005238(p0, local_1005557, p8, INT64_C(1), &v1757))) goto function_error_1005501;
    *result = v1757;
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
    int64_t v1772;
    if ((gubid_error = gubid_fn_1005364(p0, p1, p2, p3, p4, &v1772))) goto function_error_1005667;
    (void)(v1772);
    int64_t v1773;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(0), p3, p6, p7, p8, p9, &v1773))) goto function_error_1005667;
    int64_t local_1005718 = v1773;
    (void)local_1005718;
    int64_t v1774;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(1), p4, p6, p7, p8, p9, &v1774))) goto function_error_1005667;
    int64_t local_1005738 = v1774;
    (void)local_1005738;
    int64_t v1775;
    if ((gubid_error = gubid_fn_1004827(p0, &v1775))) goto function_error_1005667;
    int64_t local_1005744 = v1775;
    (void)local_1005744;
    gubid_bytes v1776;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\156\164\066\064\137\164\040\166", 13}), &v1776))) goto function_error_1005667;
    int64_t v1777;
    if ((gubid_error = gubid_fn_1001154(p7, v1776, &v1777))) goto function_error_1005667;
    (void)(v1777);
    gubid_text v1778;
    if ((gubid_error = gubid_lib_84_fn_6(local_1005744, &v1778))) goto function_error_1005667;
    gubid_bytes v1779;
    if ((gubid_error = gubid_lib_3_fn_10(v1778, &v1779))) goto function_error_1005667;
    int64_t v1780;
    if ((gubid_error = gubid_fn_1001154(p7, v1779, &v1780))) goto function_error_1005667;
    (void)(v1780);
    gubid_bytes v1781;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\050", 4}), &v1781))) goto function_error_1005667;
    int64_t v1782;
    if ((gubid_error = gubid_fn_1001154(p7, v1781, &v1782))) goto function_error_1005667;
    (void)(v1782);
    int64_t v1783;
    if ((gubid_error = gubid_fn_1001245(p7, local_1005718, &v1783))) goto function_error_1005667;
    (void)(v1783);
    gubid_bytes v1784;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040", 1}), &v1784))) goto function_error_1005667;
    int64_t v1785;
    if ((gubid_error = gubid_fn_1001154(p7, v1784, &v1785))) goto function_error_1005667;
    (void)(v1785);
    gubid_bytes v1786;
    if ((gubid_error = gubid_lib_3_fn_10(p5, &v1786))) goto function_error_1005667;
    int64_t v1787;
    if ((gubid_error = gubid_fn_1001154(p7, v1786, &v1787))) goto function_error_1005667;
    (void)(v1787);
    gubid_bytes v1788;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040", 1}), &v1788))) goto function_error_1005667;
    int64_t v1789;
    if ((gubid_error = gubid_fn_1001154(p7, v1788, &v1789))) goto function_error_1005667;
    (void)(v1789);
    int64_t v1790;
    if ((gubid_error = gubid_fn_1001245(p7, local_1005738, &v1790))) goto function_error_1005667;
    (void)(v1790);
    gubid_bytes v1791;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\012", 3}), &v1791))) goto function_error_1005667;
    int64_t v1792;
    if ((gubid_error = gubid_fn_1001154(p7, v1791, &v1792))) goto function_error_1005667;
    (void)(v1792);
    int64_t v1793;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1005744, &v1793))) goto function_error_1005667;
    *result = v1793;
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
    int64_t v1806;
    if ((gubid_error = gubid_fn_1005364(p0, p1, p2, p3, p4, &v1806))) goto function_error_1005833;
    (void)(v1806);
    int64_t v1807;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(0), p3, p7, p8, p9, p10, &v1807))) goto function_error_1005833;
    int64_t local_1005885 = v1807;
    (void)local_1005885;
    int64_t v1808;
    if ((gubid_error = gubid_fn_1004827(p0, &v1808))) goto function_error_1005833;
    int64_t local_1005891 = v1808;
    (void)local_1005891;
    gubid_bytes v1809;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\156\164\066\064\137\164\040\166", 13}), &v1809))) goto function_error_1005833;
    int64_t v1810;
    if ((gubid_error = gubid_fn_1001154(p8, v1809, &v1810))) goto function_error_1005833;
    (void)(v1810);
    gubid_text v1811;
    if ((gubid_error = gubid_lib_84_fn_6(local_1005891, &v1811))) goto function_error_1005833;
    gubid_bytes v1812;
    if ((gubid_error = gubid_lib_3_fn_10(v1811, &v1812))) goto function_error_1005833;
    int64_t v1813;
    if ((gubid_error = gubid_fn_1001154(p8, v1812, &v1813))) goto function_error_1005833;
    (void)(v1813);
    gubid_bytes v1814;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\050", 4}), &v1814))) goto function_error_1005833;
    int64_t v1815;
    if ((gubid_error = gubid_fn_1001154(p8, v1814, &v1815))) goto function_error_1005833;
    (void)(v1815);
    int64_t v1816;
    if ((gubid_error = gubid_fn_1001245(p8, local_1005885, &v1816))) goto function_error_1005833;
    (void)(v1816);
    gubid_bytes v1817;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040", 1}), &v1817))) goto function_error_1005833;
    int64_t v1818;
    if ((gubid_error = gubid_fn_1001154(p8, v1817, &v1818))) goto function_error_1005833;
    (void)(v1818);
    gubid_bytes v1819;
    if ((gubid_error = gubid_lib_3_fn_10(p5, &v1819))) goto function_error_1005833;
    int64_t v1820;
    if ((gubid_error = gubid_fn_1001154(p8, v1819, &v1820))) goto function_error_1005833;
    (void)(v1820);
    gubid_bytes v1821;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\060\051\073\012", 5}), &v1821))) goto function_error_1005833;
    int64_t v1822;
    if ((gubid_error = gubid_fn_1001154(p8, v1821, &v1822))) goto function_error_1005833;
    (void)(v1822);
    if (p4 != 0) {
    gubid_bytes v1823;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050", 8}), &v1823))) goto function_error_1005833;
    int64_t v1824;
    if ((gubid_error = gubid_fn_1001154(p8, v1823, &v1824))) goto function_error_1005833;
    (void)(v1824);
    if (p6 != 0) {
    gubid_bytes v1825;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\041", 1}), &v1825))) goto function_error_1005833;
    int64_t v1826;
    if ((gubid_error = gubid_fn_1001154(p8, v1825, &v1826))) goto function_error_1005833;
    (void)(v1826);
    } else {
    }
    int64_t v1827;
    if ((gubid_error = gubid_fn_1004864(p8, ((gubid_text){(const unsigned char *)"\166", 1}), local_1005891, &v1827))) goto function_error_1005833;
    (void)(v1827);
    gubid_bytes v1828;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\040\173\012", 4}), &v1828))) goto function_error_1005833;
    int64_t v1829;
    if ((gubid_error = gubid_fn_1001154(p8, v1828, &v1829))) goto function_error_1005833;
    (void)(v1829);
    int64_t v1830;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(1), p4, p7, p8, p9, p10, &v1830))) goto function_error_1005833;
    int64_t local_1006025 = v1830;
    (void)local_1006025;
    gubid_bytes v1831;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\166", 5}), &v1831))) goto function_error_1005833;
    int64_t v1832;
    if ((gubid_error = gubid_fn_1001154(p8, v1831, &v1832))) goto function_error_1005833;
    (void)(v1832);
    gubid_text v1833;
    if ((gubid_error = gubid_lib_84_fn_6(local_1005891, &v1833))) goto function_error_1005833;
    gubid_bytes v1834;
    if ((gubid_error = gubid_lib_3_fn_10(v1833, &v1834))) goto function_error_1005833;
    int64_t v1835;
    if ((gubid_error = gubid_fn_1001154(p8, v1834, &v1835))) goto function_error_1005833;
    (void)(v1835);
    gubid_bytes v1836;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\050", 4}), &v1836))) goto function_error_1005833;
    int64_t v1837;
    if ((gubid_error = gubid_fn_1001154(p8, v1836, &v1837))) goto function_error_1005833;
    (void)(v1837);
    int64_t v1838;
    if ((gubid_error = gubid_fn_1001245(p8, local_1006025, &v1838))) goto function_error_1005833;
    (void)(v1838);
    gubid_bytes v1839;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\041\075\040\060\051\073\012\040\040\040\040\175\012", 14}), &v1839))) goto function_error_1005833;
    int64_t v1840;
    if ((gubid_error = gubid_fn_1001154(p8, v1839, &v1840))) goto function_error_1005833;
    (void)(v1840);
    } else {
    }
    int64_t v1841;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1005891, &v1841))) goto function_error_1005833;
    *result = v1841;
    return 0;
    function_error_1005833: return gubid_error;
}

static int64_t gubid_fn_1006081(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1006081;
    (void)p0;
    (void)p1;
    gubid_bytes v1878;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\156\164\066\064\137\164\040\166", 13}), &v1878))) goto function_error_1006081;
    int64_t v1879;
    if ((gubid_error = gubid_fn_1001154(p0, v1878, &v1879))) goto function_error_1006081;
    (void)(v1879);
    gubid_text v1880;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v1880))) goto function_error_1006081;
    gubid_bytes v1881;
    if ((gubid_error = gubid_lib_3_fn_10(v1880, &v1881))) goto function_error_1006081;
    int64_t v1882;
    if ((gubid_error = gubid_fn_1001154(p0, v1881, &v1882))) goto function_error_1006081;
    (void)(v1882);
    gubid_bytes v1883;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1883))) goto function_error_1006081;
    int64_t v1884;
    if ((gubid_error = gubid_fn_1001154(p0, v1883, &v1884))) goto function_error_1006081;
    (void)(v1884);
    int64_t v1885;
    if ((gubid_error = gubid_fn_1004864(p0, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), p1, &v1885))) goto function_error_1006081;
    (void)(v1885);
    gubid_bytes v1886;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\074\075\040\050\165\151\156\164\066\064\137\164\051\111\116\124\066\064\137\115\101\130\040\077\040\050\151\156\164\066\064\137\164\051", 35}), &v1886))) goto function_error_1006081;
    int64_t v1887;
    if ((gubid_error = gubid_fn_1001154(p0, v1886, &v1887))) goto function_error_1006081;
    (void)(v1887);
    int64_t v1888;
    if ((gubid_error = gubid_fn_1004864(p0, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), p1, &v1888))) goto function_error_1006081;
    (void)(v1888);
    gubid_bytes v1889;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\072\040\111\116\124\066\064\137\115\111\116\040\053\040\050\151\156\164\066\064\137\164\051\050", 25}), &v1889))) goto function_error_1006081;
    int64_t v1890;
    if ((gubid_error = gubid_fn_1001154(p0, v1889, &v1890))) goto function_error_1006081;
    (void)(v1890);
    int64_t v1891;
    if ((gubid_error = gubid_fn_1004864(p0, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), p1, &v1891))) goto function_error_1006081;
    (void)(v1891);
    gubid_bytes v1892;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\055\040\050\125\111\116\124\066\064\137\103\050\061\051\040\074\074\040\066\063\051\051\073\012", 25}), &v1892))) goto function_error_1006081;
    int64_t v1893;
    if ((gubid_error = gubid_fn_1001154(p0, v1892, &v1893))) goto function_error_1006081;
    (void)(v1893);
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
    int64_t v1850;
    if ((gubid_error = gubid_fn_1005364(p0, p1, p2, p3, p4, &v1850))) goto function_error_1006179;
    (void)(v1850);
    int64_t v1851;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(0), p3, p6, p7, p8, p9, &v1851))) goto function_error_1006179;
    int64_t local_1006230 = v1851;
    (void)local_1006230;
    int64_t v1852;
    if ((gubid_error = gubid_fn_1001299(&v1852))) goto function_error_1006179;
    int64_t local_1006234 = v1852;
    (void)local_1006234;
    if (p4 != 0) {
    gubid_bytes v1853;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050\165\151\156\164\066\064\137\164\051", 10}), &v1853))) goto function_error_1006179;
    int64_t v1854;
    if ((gubid_error = gubid_fn_1001154(local_1006234, v1853, &v1854))) goto function_error_1006179;
    (void)(v1854);
    int64_t v1855;
    if ((gubid_error = gubid_fn_1001245(local_1006234, local_1006230, &v1855))) goto function_error_1006179;
    (void)(v1855);
    gubid_bytes v1856;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040", 1}), &v1856))) goto function_error_1006179;
    int64_t v1857;
    if ((gubid_error = gubid_fn_1001154(local_1006234, v1856, &v1857))) goto function_error_1006179;
    (void)(v1857);
    gubid_bytes v1858;
    if ((gubid_error = gubid_lib_3_fn_10(p5, &v1858))) goto function_error_1006179;
    int64_t v1859;
    if ((gubid_error = gubid_fn_1001154(local_1006234, v1858, &v1859))) goto function_error_1006179;
    (void)(v1859);
    gubid_bytes v1860;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\050\165\151\156\164\066\064\137\164\051", 11}), &v1860))) goto function_error_1006179;
    int64_t v1861;
    if ((gubid_error = gubid_fn_1001154(local_1006234, v1860, &v1861))) goto function_error_1006179;
    (void)(v1861);
    int64_t v1862;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(1), p4, p6, p7, p8, p9, &v1862))) goto function_error_1006179;
    int64_t v1863;
    if ((gubid_error = gubid_fn_1001245(local_1006234, v1862, &v1863))) goto function_error_1006179;
    (void)(v1863);
    } else {
    gubid_bytes v1864;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\176\050\165\151\156\164\066\064\137\164\051", 11}), &v1864))) goto function_error_1006179;
    int64_t v1865;
    if ((gubid_error = gubid_fn_1001154(local_1006234, v1864, &v1865))) goto function_error_1006179;
    (void)(v1865);
    int64_t v1866;
    if ((gubid_error = gubid_fn_1001245(local_1006234, local_1006230, &v1866))) goto function_error_1006179;
    (void)(v1866);
    }
    int64_t v1867;
    if ((gubid_error = gubid_fn_1004827(p0, &v1867))) goto function_error_1006179;
    int64_t local_1006328 = v1867;
    (void)local_1006328;
    gubid_bytes v1868;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\165\151\156\164\066\064\137\164\040\142\151\164\163", 17}), &v1868))) goto function_error_1006179;
    int64_t v1869;
    if ((gubid_error = gubid_fn_1001154(p7, v1868, &v1869))) goto function_error_1006179;
    (void)(v1869);
    gubid_text v1870;
    if ((gubid_error = gubid_lib_84_fn_6(local_1006328, &v1870))) goto function_error_1006179;
    gubid_bytes v1871;
    if ((gubid_error = gubid_lib_3_fn_10(v1870, &v1871))) goto function_error_1006179;
    int64_t v1872;
    if ((gubid_error = gubid_fn_1001154(p7, v1871, &v1872))) goto function_error_1006179;
    (void)(v1872);
    gubid_bytes v1873;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1873))) goto function_error_1006179;
    int64_t v1874;
    if ((gubid_error = gubid_fn_1001154(p7, v1873, &v1874))) goto function_error_1006179;
    (void)(v1874);
    int64_t v1875;
    if ((gubid_error = gubid_fn_1001245(p7, local_1006234, &v1875))) goto function_error_1006179;
    (void)(v1875);
    gubid_bytes v1876;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1876))) goto function_error_1006179;
    int64_t v1877;
    if ((gubid_error = gubid_fn_1001154(p7, v1876, &v1877))) goto function_error_1006179;
    (void)(v1877);
    int64_t v1894;
    if ((gubid_error = gubid_fn_1006081(p7, local_1006328, &v1894))) goto function_error_1006179;
    (void)(v1894);
    int64_t v1895;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1006328, &v1895))) goto function_error_1006179;
    *result = v1895;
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
    int64_t v1904;
    if ((gubid_error = gubid_fn_1005364(p0, p1, p2, p3, p4, &v1904))) goto function_error_1006390;
    (void)(v1904);
    int64_t v1905;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(0), p3, p6, p7, p8, p9, &v1905))) goto function_error_1006390;
    int64_t local_1006441 = v1905;
    (void)local_1006441;
    int64_t v1906;
    if ((gubid_error = gubid_fn_1005456(p0, p2, INT64_C(1), p4, p6, p7, p8, p9, &v1906))) goto function_error_1006390;
    int64_t local_1006461 = v1906;
    (void)local_1006461;
    int64_t v1907;
    if ((gubid_error = gubid_fn_1004827(p0, &v1907))) goto function_error_1006390;
    int64_t local_1006467 = v1907;
    (void)local_1006467;
    gubid_bytes v1908;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\165\151\156\164\066\064\137\164\040", 13}), &v1908))) goto function_error_1006390;
    int64_t v1909;
    if ((gubid_error = gubid_fn_1001154(p7, v1908, &v1909))) goto function_error_1006390;
    (void)(v1909);
    int64_t v1910;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1910))) goto function_error_1006390;
    (void)(v1910);
    gubid_bytes v1911;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\050\165\151\156\164\066\064\137\164\051", 13}), &v1911))) goto function_error_1006390;
    int64_t v1912;
    if ((gubid_error = gubid_fn_1001154(p7, v1911, &v1912))) goto function_error_1006390;
    (void)(v1912);
    int64_t v1913;
    if ((gubid_error = gubid_fn_1001245(p7, local_1006441, &v1913))) goto function_error_1006390;
    (void)(v1913);
    gubid_bytes v1914;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\156\164\066\064\137\164\040", 14}), &v1914))) goto function_error_1006390;
    int64_t v1915;
    if ((gubid_error = gubid_fn_1001154(p7, v1914, &v1915))) goto function_error_1006390;
    (void)(v1915);
    int64_t v1916;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1916))) goto function_error_1006390;
    (void)(v1916);
    gubid_bytes v1917;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1917))) goto function_error_1006390;
    int64_t v1918;
    if ((gubid_error = gubid_fn_1001154(p7, v1917, &v1918))) goto function_error_1006390;
    (void)(v1918);
    int64_t v1919;
    if ((gubid_error = gubid_fn_1001245(p7, local_1006461, &v1919))) goto function_error_1006390;
    (void)(v1919);
    gubid_bytes v1920;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050", 10}), &v1920))) goto function_error_1006390;
    int64_t v1921;
    if ((gubid_error = gubid_fn_1001154(p7, v1920, &v1921))) goto function_error_1006390;
    (void)(v1921);
    int64_t v1922;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1922))) goto function_error_1006390;
    (void)(v1922);
    gubid_bytes v1923;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\074\040\060\040\174\174\040", 8}), &v1923))) goto function_error_1006390;
    int64_t v1924;
    if ((gubid_error = gubid_fn_1001154(p7, v1923, &v1924))) goto function_error_1006390;
    (void)(v1924);
    int64_t v1925;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1925))) goto function_error_1006390;
    (void)(v1925);
    gubid_bytes v1926;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\076\040\066\063\051\040\173\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\111\116\124\066\064\137\103\050", 31}), &v1926))) goto function_error_1006390;
    int64_t v1927;
    if ((gubid_error = gubid_fn_1001154(p7, v1926, &v1927))) goto function_error_1006390;
    (void)(v1927);
    gubid_text v1928;
    if ((gubid_error = gubid_lib_84_fn_6(INT64_C(18), &v1928))) goto function_error_1006390;
    gubid_bytes v1929;
    if ((gubid_error = gubid_lib_3_fn_10(v1928, &v1929))) goto function_error_1006390;
    int64_t v1930;
    if ((gubid_error = gubid_fn_1001154(p7, v1929, &v1930))) goto function_error_1006390;
    (void)(v1930);
    gubid_bytes v1931;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\040", 3}), &v1931))) goto function_error_1006390;
    int64_t v1932;
    if ((gubid_error = gubid_fn_1001154(p7, v1931, &v1932))) goto function_error_1006390;
    (void)(v1932);
    int64_t v1933;
    if ((gubid_error = gubid_fn_1005160(p0, p7, &v1933))) goto function_error_1006390;
    (void)(v1933);
    gubid_bytes v1934;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040\175\012\040\040\040\040\151\146\040\050", 12}), &v1934))) goto function_error_1006390;
    int64_t v1935;
    if ((gubid_error = gubid_fn_1001154(p7, v1934, &v1935))) goto function_error_1006390;
    (void)(v1935);
    int64_t v1936;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1936))) goto function_error_1006390;
    (void)(v1936);
    gubid_bytes v1937;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\041\075\040\060\051\040", 7}), &v1937))) goto function_error_1006390;
    int64_t v1938;
    if ((gubid_error = gubid_fn_1001154(p7, v1937, &v1938))) goto function_error_1006390;
    (void)(v1938);
    int64_t v1939;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1939))) goto function_error_1006390;
    (void)(v1939);
    gubid_bytes v1940;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1940))) goto function_error_1006390;
    int64_t v1941;
    if ((gubid_error = gubid_fn_1001154(p7, v1940, &v1941))) goto function_error_1006390;
    (void)(v1941);
    int64_t v1942 = (p5 == INT64_C(0));
    if (v1942 != 0) {
    int64_t v1943;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1943))) goto function_error_1006390;
    (void)(v1943);
    gubid_bytes v1944;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\074\074\040", 4}), &v1944))) goto function_error_1006390;
    int64_t v1945;
    if ((gubid_error = gubid_fn_1001154(p7, v1944, &v1945))) goto function_error_1006390;
    (void)(v1945);
    int64_t v1946;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1946))) goto function_error_1006390;
    (void)(v1946);
    } else {
    }
    int64_t v1947 = (p5 == INT64_C(1));
    if (v1947 != 0) {
    int64_t v1948;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1948))) goto function_error_1006390;
    (void)(v1948);
    gubid_bytes v1949;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\076\076\040", 4}), &v1949))) goto function_error_1006390;
    int64_t v1950;
    if ((gubid_error = gubid_fn_1001154(p7, v1949, &v1950))) goto function_error_1006390;
    (void)(v1950);
    int64_t v1951;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1951))) goto function_error_1006390;
    (void)(v1951);
    } else {
    }
    int64_t v1952 = (p5 == INT64_C(2));
    if (v1952 != 0) {
    gubid_bytes v1953;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v1953))) goto function_error_1006390;
    int64_t v1954;
    if ((gubid_error = gubid_fn_1001154(p7, v1953, &v1954))) goto function_error_1006390;
    (void)(v1954);
    int64_t v1955;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1955))) goto function_error_1006390;
    (void)(v1955);
    gubid_bytes v1956;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\076\076\040", 4}), &v1956))) goto function_error_1006390;
    int64_t v1957;
    if ((gubid_error = gubid_fn_1001154(p7, v1956, &v1957))) goto function_error_1006390;
    (void)(v1957);
    int64_t v1958;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1958))) goto function_error_1006390;
    (void)(v1958);
    gubid_bytes v1959;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\040\174\040\050\050", 6}), &v1959))) goto function_error_1006390;
    int64_t v1960;
    if ((gubid_error = gubid_fn_1001154(p7, v1959, &v1960))) goto function_error_1006390;
    (void)(v1960);
    int64_t v1961;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1961))) goto function_error_1006390;
    (void)(v1961);
    gubid_bytes v1962;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\046\040\050\125\111\116\124\066\064\137\103\050\061\051\040\074\074\040\066\063\051\051\040\077\040\050\125\111\116\124\066\064\137\115\101\130\040\074\074\040\050\066\064\040\055\040", 47}), &v1962))) goto function_error_1006390;
    int64_t v1963;
    if ((gubid_error = gubid_fn_1001154(p7, v1962, &v1963))) goto function_error_1006390;
    (void)(v1963);
    int64_t v1964;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1964))) goto function_error_1006390;
    (void)(v1964);
    gubid_bytes v1965;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051\040\072\040\125\111\116\124\066\064\137\103\050\060\051\051", 17}), &v1965))) goto function_error_1006390;
    int64_t v1966;
    if ((gubid_error = gubid_fn_1001154(p7, v1965, &v1966))) goto function_error_1006390;
    (void)(v1966);
    } else {
    }
    int64_t v1967 = (p5 == INT64_C(3));
    if (v1967 != 0) {
    gubid_bytes v1968;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v1968))) goto function_error_1006390;
    int64_t v1969;
    if ((gubid_error = gubid_fn_1001154(p7, v1968, &v1969))) goto function_error_1006390;
    (void)(v1969);
    int64_t v1970;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1970))) goto function_error_1006390;
    (void)(v1970);
    gubid_bytes v1971;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\074\074\040", 4}), &v1971))) goto function_error_1006390;
    int64_t v1972;
    if ((gubid_error = gubid_fn_1001154(p7, v1971, &v1972))) goto function_error_1006390;
    (void)(v1972);
    int64_t v1973;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1973))) goto function_error_1006390;
    (void)(v1973);
    gubid_bytes v1974;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\040\174\040\050", 5}), &v1974))) goto function_error_1006390;
    int64_t v1975;
    if ((gubid_error = gubid_fn_1001154(p7, v1974, &v1975))) goto function_error_1006390;
    (void)(v1975);
    int64_t v1976;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1976))) goto function_error_1006390;
    (void)(v1976);
    gubid_bytes v1977;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\076\076\040\050\066\064\040\055\040", 10}), &v1977))) goto function_error_1006390;
    int64_t v1978;
    if ((gubid_error = gubid_fn_1001154(p7, v1977, &v1978))) goto function_error_1006390;
    (void)(v1978);
    int64_t v1979;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1979))) goto function_error_1006390;
    (void)(v1979);
    gubid_bytes v1980;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051", 2}), &v1980))) goto function_error_1006390;
    int64_t v1981;
    if ((gubid_error = gubid_fn_1001154(p7, v1980, &v1981))) goto function_error_1006390;
    (void)(v1981);
    } else {
    }
    int64_t v1982 = (p5 == INT64_C(4));
    if (v1982 != 0) {
    gubid_bytes v1983;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v1983))) goto function_error_1006390;
    int64_t v1984;
    if ((gubid_error = gubid_fn_1001154(p7, v1983, &v1984))) goto function_error_1006390;
    (void)(v1984);
    int64_t v1985;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1985))) goto function_error_1006390;
    (void)(v1985);
    gubid_bytes v1986;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\076\076\040", 4}), &v1986))) goto function_error_1006390;
    int64_t v1987;
    if ((gubid_error = gubid_fn_1001154(p7, v1986, &v1987))) goto function_error_1006390;
    (void)(v1987);
    int64_t v1988;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1988))) goto function_error_1006390;
    (void)(v1988);
    gubid_bytes v1989;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\040\174\040\050", 5}), &v1989))) goto function_error_1006390;
    int64_t v1990;
    if ((gubid_error = gubid_fn_1001154(p7, v1989, &v1990))) goto function_error_1006390;
    (void)(v1990);
    int64_t v1991;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\142\151\164\163", 4}), local_1006467, &v1991))) goto function_error_1006390;
    (void)(v1991);
    gubid_bytes v1992;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\074\074\040\050\066\064\040\055\040", 10}), &v1992))) goto function_error_1006390;
    int64_t v1993;
    if ((gubid_error = gubid_fn_1001154(p7, v1992, &v1993))) goto function_error_1006390;
    (void)(v1993);
    int64_t v1994;
    if ((gubid_error = gubid_fn_1004864(p7, ((gubid_text){(const unsigned char *)"\163\150\151\146\164", 5}), local_1006467, &v1994))) goto function_error_1006390;
    (void)(v1994);
    gubid_bytes v1995;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051", 2}), &v1995))) goto function_error_1006390;
    int64_t v1996;
    if ((gubid_error = gubid_fn_1001154(p7, v1995, &v1996))) goto function_error_1006390;
    (void)(v1996);
    } else {
    }
    gubid_bytes v1997;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1997))) goto function_error_1006390;
    int64_t v1998;
    if ((gubid_error = gubid_fn_1001154(p7, v1997, &v1998))) goto function_error_1006390;
    (void)(v1998);
    int64_t v1999;
    if ((gubid_error = gubid_fn_1006081(p7, local_1006467, &v1999))) goto function_error_1006390;
    (void)(v1999);
    int64_t v2000;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1006467, &v2000))) goto function_error_1006390;
    *result = v2000;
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
    int64_t v1725 = (p1 == INT64_C(2));
    if (v1725 != 0) {
    int64_t v1758;
    if ((gubid_error = gubid_fn_1005501(p0, p1, p2, INT64_C(3), INT64_C(4), ((gubid_text){(const unsigned char *)"\141\144\144", 3}), INT64_C(41), p3, p4, p5, p6, &v1758))) goto function_error_1007016;
    *result = v1758;
    return 0;
    } else {
    }
    int64_t v1759 = (p1 == INT64_C(64));
    if (v1759 != 0) {
    int64_t v1760;
    if ((gubid_error = gubid_fn_1005501(p0, p1, p2, INT64_C(65), INT64_C(0), ((gubid_text){(const unsigned char *)"\141\142\163\157\154\165\164\145", 8}), INT64_C(42), p3, p4, p5, p6, &v1760))) goto function_error_1007016;
    *result = v1760;
    return 0;
    } else {
    }
    int64_t v1761 = (p1 == INT64_C(56));
    if (v1761 != 0) {
    int64_t v1762;
    if ((gubid_error = gubid_fn_1005501(p0, p1, p2, INT64_C(57), INT64_C(58), ((gubid_text){(const unsigned char *)"\144\151\166\151\144\145", 6}), INT64_C(43), p3, p4, p5, p6, &v1762))) goto function_error_1007016;
    *result = v1762;
    return 0;
    } else {
    }
    int64_t v1763 = (p1 == INT64_C(53));
    if (v1763 != 0) {
    int64_t v1764;
    if ((gubid_error = gubid_fn_1005501(p0, p1, p2, INT64_C(54), INT64_C(55), ((gubid_text){(const unsigned char *)"\155\165\154\164\151\160\154\171", 8}), INT64_C(44), p3, p4, p5, p6, &v1764))) goto function_error_1007016;
    *result = v1764;
    return 0;
    } else {
    }
    int64_t v1765 = (p1 == INT64_C(62));
    if (v1765 != 0) {
    int64_t v1766;
    if ((gubid_error = gubid_fn_1005501(p0, p1, p2, INT64_C(63), INT64_C(0), ((gubid_text){(const unsigned char *)"\156\145\147\141\164\145", 6}), INT64_C(45), p3, p4, p5, p6, &v1766))) goto function_error_1007016;
    *result = v1766;
    return 0;
    } else {
    }
    int64_t v1767 = (p1 == INT64_C(59));
    if (v1767 != 0) {
    int64_t v1768;
    if ((gubid_error = gubid_fn_1005501(p0, p1, p2, INT64_C(60), INT64_C(61), ((gubid_text){(const unsigned char *)"\162\145\155\141\151\156\144\145\162", 9}), INT64_C(46), p3, p4, p5, p6, &v1768))) goto function_error_1007016;
    *result = v1768;
    return 0;
    } else {
    }
    int64_t v1769 = (p1 == INT64_C(50));
    if (v1769 != 0) {
    int64_t v1770;
    if ((gubid_error = gubid_fn_1005501(p0, p1, p2, INT64_C(51), INT64_C(52), ((gubid_text){(const unsigned char *)"\163\165\142\164\162\141\143\164", 8}), INT64_C(47), p3, p4, p5, p6, &v1770))) goto function_error_1007016;
    *result = v1770;
    return 0;
    } else {
    }
    int64_t v1771 = (p1 == INT64_C(26));
    if (v1771 != 0) {
    int64_t v1794;
    if ((gubid_error = gubid_fn_1005667(p0, p1, p2, INT64_C(27), INT64_C(28), ((gubid_text){(const unsigned char *)"\074", 1}), p3, p4, p5, p6, &v1794))) goto function_error_1007016;
    *result = v1794;
    return 0;
    } else {
    }
    int64_t v1795 = (p1 == INT64_C(29));
    if (v1795 != 0) {
    int64_t v1796;
    if ((gubid_error = gubid_fn_1005667(p0, p1, p2, INT64_C(30), INT64_C(31), ((gubid_text){(const unsigned char *)"\075\075", 2}), p3, p4, p5, p6, &v1796))) goto function_error_1007016;
    *result = v1796;
    return 0;
    } else {
    }
    int64_t v1797 = (p1 == INT64_C(34));
    if (v1797 != 0) {
    int64_t v1798;
    if ((gubid_error = gubid_fn_1005667(p0, p1, p2, INT64_C(35), INT64_C(36), ((gubid_text){(const unsigned char *)"\041\075", 2}), p3, p4, p5, p6, &v1798))) goto function_error_1007016;
    *result = v1798;
    return 0;
    } else {
    }
    int64_t v1799 = (p1 == INT64_C(37));
    if (v1799 != 0) {
    int64_t v1800;
    if ((gubid_error = gubid_fn_1005667(p0, p1, p2, INT64_C(38), INT64_C(39), ((gubid_text){(const unsigned char *)"\074\075", 2}), p3, p4, p5, p6, &v1800))) goto function_error_1007016;
    *result = v1800;
    return 0;
    } else {
    }
    int64_t v1801 = (p1 == INT64_C(40));
    if (v1801 != 0) {
    int64_t v1802;
    if ((gubid_error = gubid_fn_1005667(p0, p1, p2, INT64_C(41), INT64_C(42), ((gubid_text){(const unsigned char *)"\076", 1}), p3, p4, p5, p6, &v1802))) goto function_error_1007016;
    *result = v1802;
    return 0;
    } else {
    }
    int64_t v1803 = (p1 == INT64_C(43));
    if (v1803 != 0) {
    int64_t v1804;
    if ((gubid_error = gubid_fn_1005667(p0, p1, p2, INT64_C(44), INT64_C(45), ((gubid_text){(const unsigned char *)"\076\075", 2}), p3, p4, p5, p6, &v1804))) goto function_error_1007016;
    *result = v1804;
    return 0;
    } else {
    }
    int64_t v1805 = (p1 == INT64_C(73));
    if (v1805 != 0) {
    int64_t v1842;
    if ((gubid_error = gubid_fn_1005833(p0, p1, p2, INT64_C(74), INT64_C(75), ((gubid_text){(const unsigned char *)"\041\075", 2}), INT64_C(0), p3, p4, p5, p6, &v1842))) goto function_error_1007016;
    *result = v1842;
    return 0;
    } else {
    }
    int64_t v1843 = (p1 == INT64_C(76));
    if (v1843 != 0) {
    int64_t v1844;
    if ((gubid_error = gubid_fn_1005833(p0, p1, p2, INT64_C(77), INT64_C(78), ((gubid_text){(const unsigned char *)"\041\075", 2}), INT64_C(1), p3, p4, p5, p6, &v1844))) goto function_error_1007016;
    *result = v1844;
    return 0;
    } else {
    }
    int64_t v1845 = (p1 == INT64_C(79));
    if (v1845 != 0) {
    int64_t v1846;
    if ((gubid_error = gubid_fn_1005833(p0, p1, p2, INT64_C(80), INT64_C(0), ((gubid_text){(const unsigned char *)"\075\075", 2}), INT64_C(0), p3, p4, p5, p6, &v1846))) goto function_error_1007016;
    *result = v1846;
    return 0;
    } else {
    }
    int64_t v1847 = (p1 == INT64_C(81));
    if (v1847 != 0) {
    int64_t v1848;
    if ((gubid_error = gubid_fn_1005833(p0, p1, p2, INT64_C(82), INT64_C(0), ((gubid_text){(const unsigned char *)"\041\075", 2}), INT64_C(0), p3, p4, p5, p6, &v1848))) goto function_error_1007016;
    *result = v1848;
    return 0;
    } else {
    }
    int64_t v1849 = (p1 == INT64_C(83));
    if (v1849 != 0) {
    int64_t v1896;
    if ((gubid_error = gubid_fn_1006179(p0, p1, p2, INT64_C(84), INT64_C(85), ((gubid_text){(const unsigned char *)"\046", 1}), p3, p4, p5, p6, &v1896))) goto function_error_1007016;
    *result = v1896;
    return 0;
    } else {
    }
    int64_t v1897 = (p1 == INT64_C(86));
    if (v1897 != 0) {
    int64_t v1898;
    if ((gubid_error = gubid_fn_1006179(p0, p1, p2, INT64_C(87), INT64_C(88), ((gubid_text){(const unsigned char *)"\174", 1}), p3, p4, p5, p6, &v1898))) goto function_error_1007016;
    *result = v1898;
    return 0;
    } else {
    }
    int64_t v1899 = (p1 == INT64_C(89));
    if (v1899 != 0) {
    int64_t v1900;
    if ((gubid_error = gubid_fn_1006179(p0, p1, p2, INT64_C(90), INT64_C(91), ((gubid_text){(const unsigned char *)"\136", 1}), p3, p4, p5, p6, &v1900))) goto function_error_1007016;
    *result = v1900;
    return 0;
    } else {
    }
    int64_t v1901 = (p1 == INT64_C(92));
    if (v1901 != 0) {
    int64_t v1902;
    if ((gubid_error = gubid_fn_1006179(p0, p1, p2, INT64_C(93), INT64_C(0), ((gubid_text){(const unsigned char *)"\176", 1}), p3, p4, p5, p6, &v1902))) goto function_error_1007016;
    *result = v1902;
    return 0;
    } else {
    }
    int64_t v1903 = (p1 == INT64_C(94));
    if (v1903 != 0) {
    int64_t v2001;
    if ((gubid_error = gubid_fn_1006390(p0, p1, p2, INT64_C(95), INT64_C(96), INT64_C(0), p3, p4, p5, p6, &v2001))) goto function_error_1007016;
    *result = v2001;
    return 0;
    } else {
    }
    int64_t v2002 = (p1 == INT64_C(97));
    if (v2002 != 0) {
    int64_t v2003;
    if ((gubid_error = gubid_fn_1006390(p0, p1, p2, INT64_C(98), INT64_C(99), INT64_C(1), p3, p4, p5, p6, &v2003))) goto function_error_1007016;
    *result = v2003;
    return 0;
    } else {
    }
    int64_t v2004 = (p1 == INT64_C(100));
    if (v2004 != 0) {
    int64_t v2005;
    if ((gubid_error = gubid_fn_1006390(p0, p1, p2, INT64_C(101), INT64_C(102), INT64_C(2), p3, p4, p5, p6, &v2005))) goto function_error_1007016;
    *result = v2005;
    return 0;
    } else {
    }
    int64_t v2006 = (p1 == INT64_C(103));
    if (v2006 != 0) {
    int64_t v2007;
    if ((gubid_error = gubid_fn_1006390(p0, p1, p2, INT64_C(104), INT64_C(105), INT64_C(3), p3, p4, p5, p6, &v2007))) goto function_error_1007016;
    *result = v2007;
    return 0;
    } else {
    }
    int64_t v2008 = (p1 == INT64_C(106));
    if (v2008 != 0) {
    int64_t v2009;
    if ((gubid_error = gubid_fn_1006390(p0, p1, p2, INT64_C(107), INT64_C(108), INT64_C(4), p3, p4, p5, p6, &v2009))) goto function_error_1007016;
    *result = v2009;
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
    int64_t v2137 = (p0 == INT64_C(2001));
    if (v2137 != 0) {
    local_1008536 = INT64_C(10);
    (void)local_1008536;
    } else {
    }
    int64_t v2138 = (p0 == INT64_C(2002));
    if (v2138 != 0) {
    local_1008536 = INT64_C(41);
    (void)local_1008536;
    } else {
    }
    int64_t v2139 = (p0 == INT64_C(2003));
    if (v2139 != 0) {
    local_1008536 = INT64_C(41);
    (void)local_1008536;
    } else {
    }
    int64_t v2140 = (p0 == INT64_C(3001));
    if (v2140 != 0) {
    local_1008536 = INT64_C(11);
    (void)local_1008536;
    } else {
    }
    int64_t v2141 = (p0 == INT64_C(3002));
    if (v2141 != 0) {
    local_1008536 = INT64_C(14);
    (void)local_1008536;
    } else {
    }
    int64_t v2142 = (p0 == INT64_C(3003));
    if (v2142 != 0) {
    local_1008536 = INT64_C(13);
    (void)local_1008536;
    } else {
    }
    int64_t v2143 = (p0 == INT64_C(3004));
    if (v2143 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2144 = (p0 == INT64_C(3005));
    if (v2144 != 0) {
    local_1008536 = INT64_C(95);
    (void)local_1008536;
    } else {
    }
    int64_t v2145 = (p0 == INT64_C(3006));
    if (v2145 != 0) {
    local_1008536 = INT64_C(63);
    (void)local_1008536;
    } else {
    }
    int64_t v2146 = (p0 == INT64_C(3007));
    if (v2146 != 0) {
    local_1008536 = INT64_C(95);
    (void)local_1008536;
    } else {
    }
    int64_t v2147 = (p0 == INT64_C(3008));
    if (v2147 != 0) {
    local_1008536 = INT64_C(61);
    (void)local_1008536;
    } else {
    }
    int64_t v2148 = (p0 == INT64_C(3009));
    if (v2148 != 0) {
    local_1008536 = INT64_C(61);
    (void)local_1008536;
    } else {
    }
    int64_t v2149 = (p0 == INT64_C(3010));
    if (v2149 != 0) {
    local_1008536 = INT64_C(11);
    (void)local_1008536;
    } else {
    }
    int64_t v2150 = (p0 == INT64_C(3011));
    if (v2150 != 0) {
    local_1008536 = INT64_C(14);
    (void)local_1008536;
    } else {
    }
    int64_t v2151 = (p0 == INT64_C(3012));
    if (v2151 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2152 = (p0 == INT64_C(3013));
    if (v2152 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2153 = (p0 == INT64_C(3014));
    if (v2153 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2154 = (p0 == INT64_C(3015));
    if (v2154 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2155 = (p0 == INT64_C(3016));
    if (v2155 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2156 = (p0 == INT64_C(3017));
    if (v2156 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2157 = (p0 == INT64_C(3018));
    if (v2157 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2158 = (p0 == INT64_C(3019));
    if (v2158 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2159 = (p0 == INT64_C(3020));
    if (v2159 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2160 = (p0 == INT64_C(3021));
    if (v2160 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2161 = (p0 == INT64_C(3022));
    if (v2161 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2162 = (p0 == INT64_C(3023));
    if (v2162 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2163 = (p0 == INT64_C(3024));
    if (v2163 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2164 = (p0 == INT64_C(3025));
    if (v2164 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2165 = (p0 == INT64_C(3026));
    if (v2165 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2166 = (p0 == INT64_C(3027));
    if (v2166 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2167 = (p0 == INT64_C(3028));
    if (v2167 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2168 = (p0 == INT64_C(3029));
    if (v2168 != 0) {
    local_1008536 = INT64_C(23);
    (void)local_1008536;
    } else {
    }
    int64_t v2169 = (p0 == INT64_C(3030));
    if (v2169 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2170 = (p0 == INT64_C(3031));
    if (v2170 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2171 = (p0 == INT64_C(3032));
    if (v2171 != 0) {
    local_1008536 = INT64_C(7);
    (void)local_1008536;
    } else {
    }
    int64_t v2172 = (p0 == INT64_C(3033));
    if (v2172 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2173 = (p0 == INT64_C(3034));
    if (v2173 != 0) {
    local_1008536 = INT64_C(29);
    (void)local_1008536;
    } else {
    }
    int64_t v2174 = (p0 == INT64_C(4001));
    if (v2174 != 0) {
    local_1008536 = INT64_C(11);
    (void)local_1008536;
    } else {
    }
    int64_t v2175 = (p0 == INT64_C(4002));
    if (v2175 != 0) {
    local_1008536 = INT64_C(57);
    (void)local_1008536;
    } else {
    }
    int64_t v2176 = (p0 == INT64_C(4003));
    if (v2176 != 0) {
    local_1008536 = INT64_C(57);
    (void)local_1008536;
    } else {
    }
    int64_t v2177 = (p0 == INT64_C(4004));
    if (v2177 != 0) {
    local_1008536 = INT64_C(91);
    (void)local_1008536;
    } else {
    }
    int64_t v2178 = (p0 == INT64_C(4005));
    if (v2178 != 0) {
    local_1008536 = INT64_C(9);
    (void)local_1008536;
    } else {
    }
    int64_t v2179 = (p0 == INT64_C(5001));
    if (v2179 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2180 = (p0 == INT64_C(5002));
    if (v2180 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2181 = (p0 == INT64_C(5003));
    if (v2181 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2182 = (p0 == INT64_C(5004));
    if (v2182 != 0) {
    local_1008536 = INT64_C(85);
    (void)local_1008536;
    } else {
    }
    int64_t v2183 = (p0 == INT64_C(5005));
    if (v2183 != 0) {
    local_1008536 = INT64_C(341);
    (void)local_1008536;
    } else {
    }
    int64_t v2184 = (p0 == INT64_C(5006));
    if (v2184 != 0) {
    local_1008536 = INT64_C(1365);
    (void)local_1008536;
    } else {
    }
    int64_t v2185 = (p0 == INT64_C(5007));
    if (v2185 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2186 = (p0 == INT64_C(5008));
    if (v2186 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2187 = (p0 == INT64_C(6001));
    if (v2187 != 0) {
    local_1008536 = INT64_C(25);
    (void)local_1008536;
    } else {
    }
    int64_t v2188 = (p0 == INT64_C(6002));
    if (v2188 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2189 = (p0 == INT64_C(6003));
    if (v2189 != 0) {
    local_1008536 = INT64_C(87);
    (void)local_1008536;
    } else {
    }
    int64_t v2190 = (p0 == INT64_C(6004));
    if (v2190 != 0) {
    local_1008536 = INT64_C(213);
    (void)local_1008536;
    } else {
    }
    int64_t v2191 = (p0 == INT64_C(6005));
    if (v2191 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2192 = (p0 == INT64_C(6006));
    if (v2192 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2193 = (p0 == INT64_C(6007));
    if (v2193 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2194 = (p0 == INT64_C(6008));
    if (v2194 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2195 = (p0 == INT64_C(6009));
    if (v2195 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2196 = (p0 == INT64_C(6010));
    if (v2196 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2197 = (p0 == INT64_C(6011));
    if (v2197 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2198 = (p0 == INT64_C(6012));
    if (v2198 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2199 = (p0 == INT64_C(6013));
    if (v2199 != 0) {
    local_1008536 = INT64_C(85);
    (void)local_1008536;
    } else {
    }
    int64_t v2200 = (p0 == INT64_C(6014));
    if (v2200 != 0) {
    local_1008536 = INT64_C(341);
    (void)local_1008536;
    } else {
    }
    int64_t v2201 = (p0 == INT64_C(6015));
    if (v2201 != 0) {
    local_1008536 = INT64_C(1365);
    (void)local_1008536;
    } else {
    }
    int64_t v2202 = (p0 == INT64_C(6016));
    if (v2202 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2203 = (p0 == INT64_C(6017));
    if (v2203 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2204 = (p0 == INT64_C(6018));
    if (v2204 != 0) {
    local_1008536 = INT64_C(1365);
    (void)local_1008536;
    } else {
    }
    int64_t v2205 = (p0 == INT64_C(6019));
    if (v2205 != 0) {
    local_1008536 = INT64_C(1365);
    (void)local_1008536;
    } else {
    }
    int64_t v2206 = (p0 == INT64_C(6020));
    if (v2206 != 0) {
    local_1008536 = INT64_C(213);
    (void)local_1008536;
    } else {
    }
    int64_t v2207 = (p0 == INT64_C(6021));
    if (v2207 != 0) {
    local_1008536 = INT64_C(5);
    (void)local_1008536;
    } else {
    }
    int64_t v2208 = (p0 == INT64_C(6022));
    if (v2208 != 0) {
    local_1008536 = INT64_C(10901);
    (void)local_1008536;
    } else {
    }
    int64_t v2209 = (p0 == INT64_C(6023));
    if (v2209 != 0) {
    local_1008536 = INT64_C(2709);
    (void)local_1008536;
    } else {
    }
    int64_t v2210 = (p0 == INT64_C(6024));
    if (v2210 != 0) {
    local_1008536 = INT64_C(2709);
    (void)local_1008536;
    } else {
    }
    int64_t v2211 = (p0 == INT64_C(6025));
    if (v2211 != 0) {
    local_1008536 = INT64_C(677);
    (void)local_1008536;
    } else {
    }
    int64_t v2212 = (p0 == INT64_C(6026));
    if (v2212 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2213 = (p0 == INT64_C(6027));
    if (v2213 != 0) {
    local_1008536 = INT64_C(85);
    (void)local_1008536;
    } else {
    }
    int64_t v2214 = (p0 == INT64_C(6028));
    if (v2214 != 0) {
    local_1008536 = INT64_C(21);
    (void)local_1008536;
    } else {
    }
    int64_t v2215 = (p0 == INT64_C(8001));
    if (v2215 != 0) {
    local_1008536 = INT64_C(9);
    (void)local_1008536;
    } else {
    }
    int64_t v2216 = (p0 == INT64_C(8002));
    if (v2216 != 0) {
    local_1008536 = INT64_C(41);
    (void)local_1008536;
    } else {
    }
    int64_t v2217 = (p0 == INT64_C(8003));
    if (v2217 != 0) {
    local_1008536 = INT64_C(9);
    (void)local_1008536;
    } else {
    }
    int64_t v2218 = (p0 == INT64_C(8004));
    if (v2218 != 0) {
    local_1008536 = INT64_C(1);
    (void)local_1008536;
    } else {
    }
    int64_t v2219 = (p0 == INT64_C(84001));
    if (v2219 != 0) {
    local_1008536 = INT64_C(1);
    (void)local_1008536;
    } else {
    }
    int64_t v2220 = (p0 == INT64_C(84002));
    if (v2220 != 0) {
    local_1008536 = INT64_C(6);
    (void)local_1008536;
    } else {
    }
    int64_t v2221 = (p0 == INT64_C(84003));
    if (v2221 != 0) {
    local_1008536 = INT64_C(9);
    (void)local_1008536;
    } else {
    }
    int64_t v2222 = (p0 == INT64_C(84004));
    if (v2222 != 0) {
    local_1008536 = INT64_C(9);
    (void)local_1008536;
    } else {
    }
    int64_t v2223 = (p0 == INT64_C(84005));
    if (v2223 != 0) {
    local_1008536 = INT64_C(2);
    (void)local_1008536;
    } else {
    }
    int64_t v2224 = (p0 == INT64_C(84006));
    if (v2224 != 0) {
    local_1008536 = INT64_C(6);
    (void)local_1008536;
    } else {
    }
    int64_t v2225 = (p0 == INT64_C(84007));
    if (v2225 != 0) {
    local_1008536 = INT64_C(9);
    (void)local_1008536;
    } else {
    }
    int64_t v2226 = (p0 == INT64_C(84008));
    if (v2226 != 0) {
    local_1008536 = INT64_C(13);
    (void)local_1008536;
    } else {
    }
    *result = local_1008536;
    return 0;
    function_error_1008523: return gubid_error;
}

static int64_t gubid_fn_1009892(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1009892;
    (void)p0;
    (void)p1;
    (void)p2;
    gubid_bytes v1377;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\154\151\142\137", 10}), &v1377))) goto function_error_1009892;
    int64_t v1378;
    if ((gubid_error = gubid_fn_1001154(p0, v1377, &v1378))) goto function_error_1009892;
    (void)(v1378);
    gubid_text v1379;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v1379))) goto function_error_1009892;
    gubid_bytes v1380;
    if ((gubid_error = gubid_lib_3_fn_10(v1379, &v1380))) goto function_error_1009892;
    int64_t v1381;
    if ((gubid_error = gubid_fn_1001154(p0, v1380, &v1381))) goto function_error_1009892;
    (void)(v1381);
    gubid_bytes v1382;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\137\146\156\137", 4}), &v1382))) goto function_error_1009892;
    int64_t v1383;
    if ((gubid_error = gubid_fn_1001154(p0, v1382, &v1383))) goto function_error_1009892;
    (void)(v1383);
    gubid_text v1384;
    if ((gubid_error = gubid_lib_84_fn_6(p2, &v1384))) goto function_error_1009892;
    gubid_bytes v1385;
    if ((gubid_error = gubid_lib_3_fn_10(v1384, &v1385))) goto function_error_1009892;
    int64_t v1386;
    if ((gubid_error = gubid_fn_1001154(p0, v1385, &v1386))) goto function_error_1009892;
    (void)(v1386);
    gubid_bytes v1387;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v1387))) goto function_error_1009892;
    int64_t v1388;
    if ((gubid_error = gubid_fn_1001154(p0, v1387, &v1388))) goto function_error_1009892;
    (void)(v1388);
    *result = INT64_C(0);
    return 0;
    function_error_1009892: return gubid_error;
}

static int64_t gubid_fn_1009961(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1009961;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v1360;
    if ((gubid_error = gubid_fn_1010034(p2, &v1360))) goto function_error_1009961;
    int64_t local_1009980 = v1360;
    (void)local_1009980;
    if (local_1009980 != 0) {
    } else {
    int64_t v1361;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\153\156\157\167\156\040\163\164\141\156\144\141\162\144\040\146\165\156\143\164\151\157\156", 25}), &v1361))) goto function_error_1009961;
    (void)(v1361);
    }
    int64_t v1362;
    if ((gubid_error = gubid_subtract(local_1009980, INT64_C(1), &v1362))) goto function_error_1009961;
    int64_t v1363 = (v1362 < p3);
    int64_t v1364 = (v1363 != 0);
    if (v1364) {
    int64_t v1365 = (p3 < INT64_C(8));
    v1364 = (v1365 != 0);
    }
    if (v1364 != 0) {
    } else {
    int64_t v1366;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\154\151\142\162\141\162\171\040\142\165\156\144\154\145\040\166\145\162\163\151\157\156\040\144\157\145\163\040\156\157\164\040\150\141\166\145\040\164\150\151\163\040\146\165\156\143\164\151\157\156", 54}), &v1366))) goto function_error_1009961;
    (void)(v1366);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1009961: return gubid_error;
}

static int64_t gubid_fn_1010034(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1010034;
    (void)p0;
    int64_t local_1010047 = INT64_C(0);
    (void)local_1010047;
    int64_t v1262 = (p0 == INT64_C(1000));
    if (v1262 != 0) {
    local_1010047 = INT64_C(1);
    (void)local_1010047;
    } else {
    }
    int64_t v1263 = (p0 == INT64_C(2000));
    if (v1263 != 0) {
    local_1010047 = INT64_C(2);
    (void)local_1010047;
    } else {
    }
    int64_t v1264 = (p0 == INT64_C(2001));
    if (v1264 != 0) {
    local_1010047 = INT64_C(2);
    (void)local_1010047;
    } else {
    }
    int64_t v1265 = (p0 == INT64_C(2002));
    if (v1265 != 0) {
    local_1010047 = INT64_C(2);
    (void)local_1010047;
    } else {
    }
    int64_t v1266 = (p0 == INT64_C(2003));
    if (v1266 != 0) {
    local_1010047 = INT64_C(2);
    (void)local_1010047;
    } else {
    }
    int64_t v1267 = (p0 == INT64_C(3000));
    if (v1267 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1268 = (p0 == INT64_C(3001));
    if (v1268 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1269 = (p0 == INT64_C(3002));
    if (v1269 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1270 = (p0 == INT64_C(3003));
    if (v1270 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1271 = (p0 == INT64_C(3004));
    if (v1271 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1272 = (p0 == INT64_C(3005));
    if (v1272 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1273 = (p0 == INT64_C(3006));
    if (v1273 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1274 = (p0 == INT64_C(3007));
    if (v1274 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1275 = (p0 == INT64_C(3008));
    if (v1275 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1276 = (p0 == INT64_C(3009));
    if (v1276 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1277 = (p0 == INT64_C(3010));
    if (v1277 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1278 = (p0 == INT64_C(3011));
    if (v1278 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1279 = (p0 == INT64_C(3012));
    if (v1279 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1280 = (p0 == INT64_C(3013));
    if (v1280 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1281 = (p0 == INT64_C(3014));
    if (v1281 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1282 = (p0 == INT64_C(3015));
    if (v1282 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1283 = (p0 == INT64_C(3016));
    if (v1283 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1284 = (p0 == INT64_C(3017));
    if (v1284 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1285 = (p0 == INT64_C(3018));
    if (v1285 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1286 = (p0 == INT64_C(3019));
    if (v1286 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1287 = (p0 == INT64_C(3020));
    if (v1287 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1288 = (p0 == INT64_C(3021));
    if (v1288 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1289 = (p0 == INT64_C(3022));
    if (v1289 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1290 = (p0 == INT64_C(3023));
    if (v1290 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1291 = (p0 == INT64_C(3024));
    if (v1291 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1292 = (p0 == INT64_C(3025));
    if (v1292 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1293 = (p0 == INT64_C(3026));
    if (v1293 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1294 = (p0 == INT64_C(3027));
    if (v1294 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1295 = (p0 == INT64_C(3028));
    if (v1295 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1296 = (p0 == INT64_C(3029));
    if (v1296 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1297 = (p0 == INT64_C(3030));
    if (v1297 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1298 = (p0 == INT64_C(3031));
    if (v1298 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1299 = (p0 == INT64_C(3032));
    if (v1299 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1300 = (p0 == INT64_C(3033));
    if (v1300 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1301 = (p0 == INT64_C(3034));
    if (v1301 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1302 = (p0 == INT64_C(4000));
    if (v1302 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1303 = (p0 == INT64_C(4001));
    if (v1303 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1304 = (p0 == INT64_C(4002));
    if (v1304 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1305 = (p0 == INT64_C(4003));
    if (v1305 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1306 = (p0 == INT64_C(4004));
    if (v1306 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1307 = (p0 == INT64_C(4005));
    if (v1307 != 0) {
    local_1010047 = INT64_C(3);
    (void)local_1010047;
    } else {
    }
    int64_t v1308 = (p0 == INT64_C(5000));
    if (v1308 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1309 = (p0 == INT64_C(5001));
    if (v1309 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1310 = (p0 == INT64_C(5002));
    if (v1310 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1311 = (p0 == INT64_C(5003));
    if (v1311 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1312 = (p0 == INT64_C(5004));
    if (v1312 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1313 = (p0 == INT64_C(5005));
    if (v1313 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1314 = (p0 == INT64_C(5006));
    if (v1314 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1315 = (p0 == INT64_C(5007));
    if (v1315 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1316 = (p0 == INT64_C(5008));
    if (v1316 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1317 = (p0 == INT64_C(6000));
    if (v1317 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1318 = (p0 == INT64_C(6001));
    if (v1318 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1319 = (p0 == INT64_C(6002));
    if (v1319 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1320 = (p0 == INT64_C(6003));
    if (v1320 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1321 = (p0 == INT64_C(6004));
    if (v1321 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1322 = (p0 == INT64_C(6005));
    if (v1322 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1323 = (p0 == INT64_C(6006));
    if (v1323 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1324 = (p0 == INT64_C(6007));
    if (v1324 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1325 = (p0 == INT64_C(6008));
    if (v1325 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1326 = (p0 == INT64_C(6009));
    if (v1326 != 0) {
    local_1010047 = INT64_C(5);
    (void)local_1010047;
    } else {
    }
    int64_t v1327 = (p0 == INT64_C(6010));
    if (v1327 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1328 = (p0 == INT64_C(6011));
    if (v1328 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1329 = (p0 == INT64_C(6012));
    if (v1329 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1330 = (p0 == INT64_C(6013));
    if (v1330 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1331 = (p0 == INT64_C(6014));
    if (v1331 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1332 = (p0 == INT64_C(6015));
    if (v1332 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1333 = (p0 == INT64_C(6016));
    if (v1333 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1334 = (p0 == INT64_C(6017));
    if (v1334 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1335 = (p0 == INT64_C(6018));
    if (v1335 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1336 = (p0 == INT64_C(6019));
    if (v1336 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1337 = (p0 == INT64_C(6020));
    if (v1337 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1338 = (p0 == INT64_C(6021));
    if (v1338 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1339 = (p0 == INT64_C(6022));
    if (v1339 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1340 = (p0 == INT64_C(6023));
    if (v1340 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1341 = (p0 == INT64_C(6024));
    if (v1341 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1342 = (p0 == INT64_C(6025));
    if (v1342 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1343 = (p0 == INT64_C(6026));
    if (v1343 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1344 = (p0 == INT64_C(6027));
    if (v1344 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1345 = (p0 == INT64_C(6028));
    if (v1345 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1346 = (p0 == INT64_C(8000));
    if (v1346 != 0) {
    local_1010047 = INT64_C(6);
    (void)local_1010047;
    } else {
    }
    int64_t v1347 = (p0 == INT64_C(8001));
    if (v1347 != 0) {
    local_1010047 = INT64_C(6);
    (void)local_1010047;
    } else {
    }
    int64_t v1348 = (p0 == INT64_C(8002));
    if (v1348 != 0) {
    local_1010047 = INT64_C(6);
    (void)local_1010047;
    } else {
    }
    int64_t v1349 = (p0 == INT64_C(8003));
    if (v1349 != 0) {
    local_1010047 = INT64_C(6);
    (void)local_1010047;
    } else {
    }
    int64_t v1350 = (p0 == INT64_C(8004));
    if (v1350 != 0) {
    local_1010047 = INT64_C(6);
    (void)local_1010047;
    } else {
    }
    int64_t v1351 = (p0 == INT64_C(84000));
    if (v1351 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1352 = (p0 == INT64_C(84001));
    if (v1352 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1353 = (p0 == INT64_C(84002));
    if (v1353 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1354 = (p0 == INT64_C(84003));
    if (v1354 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1355 = (p0 == INT64_C(84004));
    if (v1355 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1356 = (p0 == INT64_C(84005));
    if (v1356 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1357 = (p0 == INT64_C(84006));
    if (v1357 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1358 = (p0 == INT64_C(84007));
    if (v1358 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    int64_t v1359 = (p0 == INT64_C(84008));
    if (v1359 != 0) {
    local_1010047 = INT64_C(7);
    (void)local_1010047;
    } else {
    }
    *result = local_1010047;
    return 0;
    function_error_1010034: return gubid_error;
}

static int64_t gubid_fn_1011523(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1011523;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    int64_t v2014;
    if ((gubid_error = gubid_fn_1002429(p0, p1, INT64_C(16), &v2014))) goto function_error_1011523;
    (void)(v2014);
    int64_t v2015;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v2015))) goto function_error_1011523;
    int64_t local_1011555 = v2015;
    (void)local_1011555;
    int64_t v2016;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v2016))) goto function_error_1011523;
    int64_t v2017;
    if ((gubid_error = gubid_fn_1000824(v2016, local_1011555, INT64_C(7), p1, &v2017))) goto function_error_1011523;
    int64_t local_1011572 = v2017;
    (void)local_1011572;
    int64_t v2018 = (INT64_C(0) < local_1011572);
    if (v2018 != 0) {
    } else {
    int64_t v2019;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\145\170\164\145\162\156\141\154\040\146\165\156\143\164\151\157\156\040\150\141\163\040\156\157\040\154\151\142\162\141\162\171\040\142\151\156\144\151\156\147", 44}), &v2019))) goto function_error_1011523;
    (void)(v2019);
    }
    int64_t v2020;
    if ((gubid_error = gubid_lib_6_fn_12(local_1011555, INT64_C(8), &v2020))) goto function_error_1011523;
    int64_t v2021 = (v2020 == 0);
    if (v2021 != 0) {
    int64_t v2114;
    if ((gubid_error = gubid_fn_1012221(p0, p1, p2, p3, p4, p5, p6, &v2114))) goto function_error_1011523;
    *result = v2114;
    return 0;
    } else {
    }
    int64_t v2115;
    if ((gubid_error = gubid_lib_6_fn_28(local_1011555, INT64_C(16), &v2115))) goto function_error_1011523;
    int64_t local_1011634 = v2115;
    (void)local_1011634;
    int64_t v2116;
    if ((gubid_error = gubid_lib_6_fn_28(local_1011555, INT64_C(24), &v2116))) goto function_error_1011523;
    int64_t local_1011642 = v2116;
    (void)local_1011642;
    int64_t v2117;
    if ((gubid_error = gubid_multiply(local_1011634, INT64_C(1000), &v2117))) goto function_error_1011523;
    int64_t v2118;
    if ((gubid_error = gubid_add(v2117, local_1011642, &v2118))) goto function_error_1011523;
    int64_t local_1011655 = v2118;
    (void)local_1011655;
    int64_t v2119;
    if ((gubid_error = gubid_lib_6_fn_28(local_1011555, INT64_C(32), &v2119))) goto function_error_1011523;
    int64_t local_1011663 = v2119;
    (void)local_1011663;
    int64_t v2120 = (local_1011634 < INT64_C(1000));
    if (v2120 != 0) {
    } else {
    int64_t v2121;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\153\156\157\167\156\040\163\164\141\156\144\141\162\144\040\146\165\156\143\164\151\157\156", 25}), &v2121))) goto function_error_1011523;
    (void)(v2121);
    }
    int64_t v2122;
    if ((gubid_error = gubid_fn_1001299(&v2122))) goto function_error_1011523;
    int64_t local_1011686 = v2122;
    (void)local_1011686;
    int64_t v2123;
    if ((gubid_error = gubid_fn_1009892(local_1011686, local_1011634, local_1011642, &v2123))) goto function_error_1011523;
    (void)(v2123);
    int64_t v2124;
    if ((gubid_error = gubid_fn_1001299(&v2124))) goto function_error_1011523;
    int64_t local_1011698 = v2124;
    (void)local_1011698;
    gubid_bytes v2125;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\151\156\164\066\064\137\164\040", 15}), &v2125))) goto function_error_1011523;
    int64_t v2126;
    if ((gubid_error = gubid_fn_1001154(local_1011698, v2125, &v2126))) goto function_error_1011523;
    (void)(v2126);
    int64_t v2127;
    if ((gubid_error = gubid_fn_1009892(local_1011698, local_1011634, local_1011642, &v2127))) goto function_error_1011523;
    (void)(v2127);
    int64_t local_1011718 = INT64_C(0);
    (void)local_1011718;
    int64_t local_1011721 = INT64_C(1);
    (void)local_1011721;
    int64_t local_1011724 = INT64_C(0);
    (void)local_1011724;
    int64_t v2128 = (local_1011634 == INT64_C(1));
    if (v2128 != 0) {
    int64_t v2129;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v2129))) goto function_error_1011523;
    int64_t v2130 = (v2129 == INT64_C(0));
    if (v2130 != 0) {
    } else {
    int64_t v2131;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\163\164\141\156\144\141\162\144\040\146\165\156\143\164\151\157\156\040\144\157\145\163\040\156\157\164\040\163\165\160\160\157\162\164\040\141\040\164\171\160\145\144\040\160\162\157\164\157\164\171\160\145", 57}), &v2131))) goto function_error_1011523;
    (void)(v2131);
    }
    int64_t v2132;
    if ((gubid_error = gubid_multiply(local_1011634, INT64_C(1000), &v2132))) goto function_error_1011523;
    int64_t v2133;
    if ((gubid_error = gubid_fn_1009961(p0, p1, v2132, local_1011663, &v2133))) goto function_error_1011523;
    (void)(v2133);
    } else {
    int64_t v2134 = (local_1011642 < INT64_C(1000));
    if (v2134 != 0) {
    } else {
    int64_t v2135;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\153\156\157\167\156\040\163\164\141\156\144\141\162\144\040\146\165\156\143\164\151\157\156", 25}), &v2135))) goto function_error_1011523;
    (void)(v2135);
    }
    int64_t v2136;
    if ((gubid_error = gubid_fn_1009961(p0, p1, local_1011655, local_1011663, &v2136))) goto function_error_1011523;
    (void)(v2136);
    int64_t v2227;
    if ((gubid_error = gubid_fn_1008523(local_1011655, &v2227))) goto function_error_1011523;
    int64_t local_1011811 = v2227;
    (void)local_1011811;
    if (local_1011811 != 0) {
    } else {
    int64_t v2228;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\153\156\157\167\156\040\163\164\141\156\144\141\162\144\040\146\165\156\143\164\151\157\156", 25}), &v2228))) goto function_error_1011523;
    (void)(v2228);
    }
    int64_t v2229;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v2229))) goto function_error_1011523;
    int64_t v2230 = (v2229 == INT64_C(1));
    if (v2230 != 0) {
    } else {
    int64_t v2231;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\145\144\147\145\040\163\150\141\160\145", 22}), &v2231))) goto function_error_1011523;
    (void)(v2231);
    }
    int64_t v2232;
    if ((gubid_error = gubid_fn_1002503(p0, p1, INT64_C(0), INT64_C(1), &v2232))) goto function_error_1011523;
    (void)(v2232);
    int64_t v2233;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v2233))) goto function_error_1011523;
    int64_t local_1011869 = v2233;
    (void)local_1011869;
    int64_t v2234;
    if ((gubid_error = gubid_fn_1004734(p0, local_1011869, INT64_C(1), &v2234))) goto function_error_1011523;
    local_1011718 = v2234;
    (void)local_1011718;
    int64_t v2235;
    if ((gubid_error = gubid_fn_1004557(p0, local_1011869, &v2235))) goto function_error_1011523;
    local_1011721 = v2235;
    (void)local_1011721;
    int64_t v2236;
    if ((gubid_error = gubid_fn_1001623(p0, local_1011718, &v2236))) goto function_error_1011523;
    local_1011724 = v2236;
    (void)local_1011724;
    int64_t v2237;
    if ((gubid_error = gubid_fn_1003551(local_1011721, &v2237))) goto function_error_1011523;
    int64_t local_1011898 = v2237;
    (void)local_1011898;
    int64_t local_1011901 = INT64_C(4);
    (void)local_1011901;
    int64_t local_1011904 = INT64_C(0);
    (void)local_1011904;
    if (0) goto loop_continue_2238;
    if (0) goto loop_break_2238;
    for (;;) {
    loop_continue_2238: ;
    int64_t v2239 = (local_1011904 < local_1011724);
    if (v2239 == 0) break;
    int64_t v2240;
    if ((gubid_error = gubid_fn_1001665(p0, local_1011718, local_1011904, &v2240))) goto function_error_1011523;
    int64_t v2241;
    if ((gubid_error = gubid_fn_1003527(p0, v2240, &v2241))) goto function_error_1011523;
    int64_t local_1011940 = v2241;
    (void)local_1011940;
    int64_t v2242;
    if ((gubid_error = gubid_fn_1003551(local_1011940, &v2242))) goto function_error_1011523;
    int64_t v2243;
    if ((gubid_error = gubid_multiply(v2242, local_1011901, &v2243))) goto function_error_1011523;
    int64_t v2244;
    if ((gubid_error = gubid_add(local_1011898, v2243, &v2244))) goto function_error_1011523;
    local_1011898 = v2244;
    (void)local_1011898;
    int64_t v2245;
    if ((gubid_error = gubid_multiply(local_1011901, INT64_C(4), &v2245))) goto function_error_1011523;
    local_1011901 = v2245;
    (void)local_1011901;
    int64_t v2246;
    if ((gubid_error = gubid_fn_1003715(local_1011698, local_1011940, &v2246))) goto function_error_1011523;
    (void)(v2246);
    gubid_bytes v2247;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v2247))) goto function_error_1011523;
    int64_t v2248;
    if ((gubid_error = gubid_fn_1001154(local_1011698, v2247, &v2248))) goto function_error_1011523;
    (void)(v2248);
    int64_t v2249;
    if ((gubid_error = gubid_add(local_1011904, INT64_C(1), &v2249))) goto function_error_1011523;
    local_1011904 = v2249;
    (void)local_1011904;
    }
    loop_break_2238: ;
    int64_t v2250 = (local_1011898 == local_1011811);
    if (v2250 != 0) {
    } else {
    int64_t v2251;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\145\170\164\145\162\156\141\154\040\146\165\156\143\164\151\157\156\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\163\151\147\156\141\164\165\162\145", 51}), &v2251))) goto function_error_1011523;
    (void)(v2251);
    }
    }
    int64_t v2252;
    if ((gubid_error = gubid_fn_1003715(local_1011698, local_1011721, &v2252))) goto function_error_1011523;
    (void)(v2252);
    gubid_bytes v2253;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\052\162\145\163\165\154\164\051\073\012", 11}), &v2253))) goto function_error_1011523;
    int64_t v2254;
    if ((gubid_error = gubid_fn_1001154(local_1011698, v2253, &v2254))) goto function_error_1011523;
    (void)(v2254);
    int64_t v2255;
    if ((gubid_error = gubid_fn_1016002(p0, local_1011634, local_1011642, INT64_C(1), local_1011698, &v2255))) goto function_error_1011523;
    (void)(v2255);
    int64_t v2256;
    if ((gubid_error = gubid_fn_1012055(p0, local_1011686, p2, local_1011718, local_1011721, p3, p4, p5, p6, &v2256))) goto function_error_1011523;
    *result = v2256;
    return 0;
    function_error_1011523: return gubid_error;
}

static int64_t gubid_fn_1012055(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1012055;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    int64_t local_1012076 = INT64_C(0);
    (void)local_1012076;
    if (p3 != 0) {
    int64_t v2098;
    if ((gubid_error = gubid_fn_1001623(p0, p3, &v2098))) goto function_error_1012055;
    local_1012076 = v2098;
    (void)local_1012076;
    } else {
    }
    int64_t v2099;
    if ((gubid_error = gubid_fn_1002764(p0, p2, INT64_C(8), &v2099))) goto function_error_1012055;
    int64_t local_1012101 = v2099;
    (void)local_1012101;
    int64_t v2100 = (local_1012101 == local_1012076);
    if (v2100 != 0) {
    } else {
    int64_t v2101;
    if ((gubid_error = gubid_fn_1001036(p2, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\141\162\147\165\155\145\156\164\040\143\157\165\156\164", 24}), &v2101))) goto function_error_1012055;
    (void)(v2101);
    }
    int64_t local_1012123 = INT64_C(0);
    (void)local_1012123;
    if (0) goto loop_continue_2102;
    if (0) goto loop_break_2102;
    for (;;) {
    loop_continue_2102: ;
    int64_t v2103 = (local_1012123 < local_1012076);
    if (v2103 == 0) break;
    int64_t v2104;
    if ((gubid_error = gubid_fn_1001665(p0, p2, local_1012123, &v2104))) goto function_error_1012055;
    int64_t v2105;
    if ((gubid_error = gubid_fn_1001665(p0, p3, local_1012123, &v2105))) goto function_error_1012055;
    int64_t v2106;
    if ((gubid_error = gubid_fn_1012972(p0, v2104, v2105, p5, p6, p7, p8, &v2106))) goto function_error_1012055;
    int64_t v2107;
    if ((gubid_error = gubid_fn_1001245(p1, v2106, &v2107))) goto function_error_1012055;
    (void)(v2107);
    gubid_bytes v2108;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v2108))) goto function_error_1012055;
    int64_t v2109;
    if ((gubid_error = gubid_fn_1001154(p1, v2108, &v2109))) goto function_error_1012055;
    (void)(v2109);
    int64_t v2110;
    if ((gubid_error = gubid_add(local_1012123, INT64_C(1), &v2110))) goto function_error_1012055;
    local_1012123 = v2110;
    (void)local_1012123;
    }
    loop_break_2102: ;
    int64_t v2111;
    if ((gubid_error = gubid_fn_1005238(p0, p1, p6, p4, &v2111))) goto function_error_1012055;
    int64_t local_1012207 = v2111;
    (void)local_1012207;
    int64_t v2112;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), p4, &v2112))) goto function_error_1012055;
    (void)(v2112);
    *result = local_1012207;
    return 0;
    function_error_1012055: return gubid_error;
}

static int64_t gubid_fn_1012221(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1012221;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    int64_t v2022;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v2022))) goto function_error_1012221;
    int64_t local_1012245 = v2022;
    (void)local_1012245;
    int64_t v2023;
    if ((gubid_error = gubid_lib_6_fn_28(local_1012245, INT64_C(16), &v2023))) goto function_error_1012221;
    int64_t local_1012253 = v2023;
    (void)local_1012253;
    int64_t v2024;
    if ((gubid_error = gubid_lib_6_fn_28(local_1012245, INT64_C(24), &v2024))) goto function_error_1012221;
    int64_t local_1012261 = v2024;
    (void)local_1012261;
    int64_t v2025;
    if ((gubid_error = gubid_fn_1001299(&v2025))) goto function_error_1012221;
    int64_t local_1012265 = v2025;
    (void)local_1012265;
    int64_t v2026;
    if ((gubid_error = gubid_fn_1009892(local_1012265, local_1012253, local_1012261, &v2026))) goto function_error_1012221;
    (void)(v2026);
    int64_t v2027;
    if ((gubid_error = gubid_fn_1001299(&v2027))) goto function_error_1012221;
    int64_t local_1012277 = v2027;
    (void)local_1012277;
    gubid_bytes v2028;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\151\156\164\066\064\137\164\040", 15}), &v2028))) goto function_error_1012221;
    int64_t v2029;
    if ((gubid_error = gubid_fn_1001154(local_1012277, v2028, &v2029))) goto function_error_1012221;
    (void)(v2029);
    int64_t v2030;
    if ((gubid_error = gubid_fn_1009892(local_1012277, local_1012253, local_1012261, &v2030))) goto function_error_1012221;
    (void)(v2030);
    int64_t local_1012297 = INT64_C(0);
    (void)local_1012297;
    int64_t local_1012300 = INT64_C(1);
    (void)local_1012300;
    int64_t v2031;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v2031))) goto function_error_1012221;
    int64_t local_1012306 = v2031;
    (void)local_1012306;
    int64_t v2032;
    if ((gubid_error = gubid_lib_7_fn_5(local_1012306, local_1012253, &v2032))) goto function_error_1012221;
    (void)(v2032);
    int64_t v2033;
    if ((gubid_error = gubid_lib_7_fn_5(local_1012306, local_1012261, &v2033))) goto function_error_1012221;
    (void)(v2033);
    int64_t v2034;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v2034))) goto function_error_1012221;
    if (v2034 != 0) {
    int64_t v2035;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v2035))) goto function_error_1012221;
    int64_t v2036 = (v2035 == INT64_C(1));
    if (v2036 != 0) {
    } else {
    int64_t v2037;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\145\144\147\145\040\163\150\141\160\145", 22}), &v2037))) goto function_error_1012221;
    (void)(v2037);
    }
    int64_t v2038;
    if ((gubid_error = gubid_fn_1002503(p0, p1, INT64_C(0), INT64_C(1), &v2038))) goto function_error_1012221;
    (void)(v2038);
    int64_t v2039;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v2039))) goto function_error_1012221;
    int64_t local_1012375 = v2039;
    (void)local_1012375;
    int64_t v2040;
    if ((gubid_error = gubid_fn_1004734(p0, local_1012375, INT64_C(1), &v2040))) goto function_error_1012221;
    local_1012297 = v2040;
    (void)local_1012297;
    int64_t v2041;
    if ((gubid_error = gubid_fn_1004557(p0, local_1012375, &v2041))) goto function_error_1012221;
    local_1012300 = v2041;
    (void)local_1012300;
    int64_t local_1012394 = INT64_C(0);
    (void)local_1012394;
    if (0) goto loop_continue_2042;
    if (0) goto loop_break_2042;
    for (;;) {
    loop_continue_2042: ;
    int64_t v2043;
    if ((gubid_error = gubid_fn_1001623(p0, local_1012297, &v2043))) goto function_error_1012221;
    int64_t v2044 = (local_1012394 < v2043);
    if (v2044 == 0) break;
    int64_t v2045;
    if ((gubid_error = gubid_fn_1001665(p0, local_1012297, local_1012394, &v2045))) goto function_error_1012221;
    int64_t v2046;
    if ((gubid_error = gubid_fn_1003527(p0, v2045, &v2046))) goto function_error_1012221;
    int64_t local_1012435 = v2046;
    (void)local_1012435;
    int64_t v2047;
    if ((gubid_error = gubid_fn_1003850(p0, local_1012435, INT64_C(0), &v2047))) goto function_error_1012221;
    (void)(v2047);
    int64_t v2056;
    if ((gubid_error = gubid_fn_1004317(p0, local_1012435, &v2056))) goto function_error_1012221;
    if (v2056 != 0) {
    int64_t v2057;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(22), &v2057))) goto function_error_1012221;
    (void)(v2057);
    } else {
    }
    int64_t v2058;
    if ((gubid_error = gubid_fn_1003715(local_1012277, local_1012435, &v2058))) goto function_error_1012221;
    (void)(v2058);
    gubid_bytes v2059;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v2059))) goto function_error_1012221;
    int64_t v2060;
    if ((gubid_error = gubid_fn_1001154(local_1012277, v2059, &v2060))) goto function_error_1012221;
    (void)(v2060);
    int64_t v2061;
    if ((gubid_error = gubid_lib_7_fn_5(local_1012306, local_1012435, &v2061))) goto function_error_1012221;
    (void)(v2061);
    int64_t v2062;
    if ((gubid_error = gubid_add(local_1012394, INT64_C(1), &v2062))) goto function_error_1012221;
    local_1012394 = v2062;
    (void)local_1012394;
    }
    loop_break_2042: ;
    int64_t v2063;
    if ((gubid_error = gubid_fn_1003850(p0, local_1012300, INT64_C(0), &v2063))) goto function_error_1012221;
    (void)(v2063);
    int64_t v2064;
    if ((gubid_error = gubid_fn_1004317(p0, local_1012300, &v2064))) goto function_error_1012221;
    if (v2064 != 0) {
    int64_t v2065;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(22), &v2065))) goto function_error_1012221;
    (void)(v2065);
    } else {
    }
    } else {
    }
    int64_t v2066;
    if ((gubid_error = gubid_fn_1003715(local_1012277, local_1012300, &v2066))) goto function_error_1012221;
    (void)(v2066);
    gubid_bytes v2067;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\052\162\145\163\165\154\164\051\073\012", 11}), &v2067))) goto function_error_1012221;
    int64_t v2068;
    if ((gubid_error = gubid_fn_1001154(local_1012277, v2067, &v2068))) goto function_error_1012221;
    (void)(v2068);
    int64_t v2069;
    if ((gubid_error = gubid_lib_7_fn_5(local_1012306, local_1012300, &v2069))) goto function_error_1012221;
    (void)(v2069);
    int64_t v2096;
    if ((gubid_error = gubid_fn_1012587(p0, p1, local_1012306, &v2096))) goto function_error_1012221;
    (void)(v2096);
    int64_t v2097;
    if ((gubid_error = gubid_fn_1016002(p0, local_1012253, local_1012261, INT64_C(0), local_1012277, &v2097))) goto function_error_1012221;
    (void)(v2097);
    int64_t v2113;
    if ((gubid_error = gubid_fn_1012055(p0, local_1012265, p2, local_1012297, local_1012300, p3, p4, p5, p6, &v2113))) goto function_error_1012221;
    *result = v2113;
    return 0;
    function_error_1012221: return gubid_error;
}

static int64_t gubid_fn_1012587(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1012587;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v2070;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(320), &v2070))) goto function_error_1012587;
    int64_t local_1012607 = v2070;
    (void)local_1012607;
    int64_t local_1012610 = INT64_C(1);
    (void)local_1012610;
    int64_t local_1012613 = INT64_C(0);
    (void)local_1012613;
    if (0) goto loop_continue_2071;
    if (0) goto loop_break_2071;
    for (;;) {
    loop_continue_2071: ;
    int64_t v2072;
    if ((gubid_error = gubid_lib_7_fn_2(local_1012607, &v2072))) goto function_error_1012587;
    int64_t v2073 = (local_1012613 < v2072);
    if (v2073 == 0) break;
    int64_t v2074;
    if ((gubid_error = gubid_lib_7_fn_3(local_1012607, local_1012613, &v2074))) goto function_error_1012587;
    int64_t local_1012645 = v2074;
    (void)local_1012645;
    int64_t v2075;
    if ((gubid_error = gubid_lib_7_fn_3(local_1012645, INT64_C(0), &v2075))) goto function_error_1012587;
    int64_t v2076;
    if ((gubid_error = gubid_lib_7_fn_3(p2, INT64_C(0), &v2076))) goto function_error_1012587;
    int64_t v2077 = (v2075 == v2076);
    int64_t v2078 = (v2077 != 0);
    if (v2078) {
    int64_t v2079;
    if ((gubid_error = gubid_lib_7_fn_3(local_1012645, INT64_C(1), &v2079))) goto function_error_1012587;
    int64_t v2080;
    if ((gubid_error = gubid_lib_7_fn_3(p2, INT64_C(1), &v2080))) goto function_error_1012587;
    int64_t v2081 = (v2079 == v2080);
    v2078 = (v2081 != 0);
    }
    if (v2078 != 0) {
    local_1012610 = INT64_C(0);
    (void)local_1012610;
    int64_t v2082;
    if ((gubid_error = gubid_lib_7_fn_2(local_1012645, &v2082))) goto function_error_1012587;
    int64_t local_1012696 = v2082;
    (void)local_1012696;
    int64_t v2083;
    if ((gubid_error = gubid_lib_7_fn_2(p2, &v2083))) goto function_error_1012587;
    int64_t v2084 = (v2083 == local_1012696);
    if (v2084 != 0) {
    } else {
    int64_t v2085;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\143\157\156\146\154\151\143\164\151\156\147\040\163\151\147\156\141\164\165\162\145\163\040\146\157\162\040\141\156\040\145\170\164\145\162\156\141\154\040\146\165\156\143\164\151\157\156", 47}), &v2085))) goto function_error_1012587;
    (void)(v2085);
    }
    int64_t local_1012721 = INT64_C(2);
    (void)local_1012721;
    if (0) goto loop_continue_2086;
    if (0) goto loop_break_2086;
    for (;;) {
    loop_continue_2086: ;
    int64_t v2087 = (local_1012721 < local_1012696);
    if (v2087 == 0) break;
    int64_t v2088;
    if ((gubid_error = gubid_lib_7_fn_3(local_1012645, local_1012721, &v2088))) goto function_error_1012587;
    int64_t v2089;
    if ((gubid_error = gubid_lib_7_fn_3(p2, local_1012721, &v2089))) goto function_error_1012587;
    int64_t v2090 = (v2088 == v2089);
    if (v2090 != 0) {
    } else {
    int64_t v2091;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\143\157\156\146\154\151\143\164\151\156\147\040\163\151\147\156\141\164\165\162\145\163\040\146\157\162\040\141\156\040\145\170\164\145\162\156\141\154\040\146\165\156\143\164\151\157\156", 47}), &v2091))) goto function_error_1012587;
    (void)(v2091);
    }
    int64_t v2092;
    if ((gubid_error = gubid_add(local_1012721, INT64_C(1), &v2092))) goto function_error_1012587;
    local_1012721 = v2092;
    (void)local_1012721;
    }
    loop_break_2086: ;
    } else {
    }
    int64_t v2093;
    if ((gubid_error = gubid_add(local_1012613, INT64_C(1), &v2093))) goto function_error_1012587;
    local_1012613 = v2093;
    (void)local_1012613;
    }
    loop_break_2071: ;
    if (local_1012610 != 0) {
    int64_t v2094;
    if ((gubid_error = gubid_lib_7_fn_5(local_1012607, p2, &v2094))) goto function_error_1012587;
    (void)(v2094);
    } else {
    int64_t v2095;
    if ((gubid_error = gubid_lib_7_fn_10(p2, &v2095))) goto function_error_1012587;
    (void)(v2095);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1012587: return gubid_error;
}

static int64_t gubid_fn_1012809(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1012809;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v857;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(17), INT64_C(2), INT64_C(0), INT64_C(0), &v857))) goto function_error_1012809;
    (void)(v857);
    int64_t v858;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v858))) goto function_error_1012809;
    int64_t local_1012845 = v858;
    (void)local_1012845;
    int64_t v859;
    if ((gubid_error = gubid_fn_1001623(p0, p2, &v859))) goto function_error_1012809;
    int64_t local_1012853 = v859;
    (void)local_1012853;
    int64_t local_1012856 = (-INT64_C(1));
    (void)local_1012856;
    int64_t local_1012859 = INT64_C(0);
    (void)local_1012859;
    if (0) goto loop_continue_860;
    if (0) goto loop_break_860;
    for (;;) {
    loop_continue_860: ;
    int64_t v861 = (local_1012859 < local_1012853);
    if (v861 == 0) break;
    int64_t v862;
    if ((gubid_error = gubid_fn_1001665(p0, p2, local_1012859, &v862))) goto function_error_1012809;
    int64_t v863 = (v862 == local_1012845);
    if (v863 != 0) {
    local_1012856 = local_1012859;
    (void)local_1012856;
    } else {
    }
    int64_t v864;
    if ((gubid_error = gubid_add(local_1012859, INT64_C(1), &v864))) goto function_error_1012809;
    local_1012859 = v864;
    (void)local_1012859;
    }
    loop_break_860: ;
    int64_t v865 = ((-INT64_C(1)) < local_1012856);
    if (v865 != 0) {
    } else {
    int64_t v866;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\162\147\165\155\145\156\164\040\166\141\154\165\145\040\157\165\164\040\157\146\040\163\143\157\160\145", 27}), &v866))) goto function_error_1012809;
    (void)(v866);
    }
    int64_t v867;
    if ((gubid_error = gubid_fn_1001299(&v867))) goto function_error_1012809;
    int64_t local_1012932 = v867;
    (void)local_1012932;
    gubid_bytes v868;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\160", 1}), &v868))) goto function_error_1012809;
    int64_t v869;
    if ((gubid_error = gubid_fn_1001154(local_1012932, v868, &v869))) goto function_error_1012809;
    (void)(v869);
    gubid_text v870;
    if ((gubid_error = gubid_lib_84_fn_6(local_1012856, &v870))) goto function_error_1012809;
    gubid_bytes v871;
    if ((gubid_error = gubid_lib_3_fn_10(v870, &v871))) goto function_error_1012809;
    int64_t v872;
    if ((gubid_error = gubid_fn_1001154(local_1012932, v871, &v872))) goto function_error_1012809;
    (void)(v872);
    int64_t v873;
    if ((gubid_error = gubid_fn_1003527(p0, local_1012845, &v873))) goto function_error_1012809;
    int64_t v874;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), v873, &v874))) goto function_error_1012809;
    (void)(v874);
    *result = local_1012932;
    return 0;
    function_error_1012809: return gubid_error;
}

static int64_t gubid_fn_1012972(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1012972;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    int64_t v1736;
    if ((gubid_error = gubid_fn_1003527(p0, p2, &v1736))) goto function_error_1012972;
    int64_t v1737;
    if ((gubid_error = gubid_fn_1013016(p0, p1, p2, v1736, p3, p4, p5, p6, &v1737))) goto function_error_1012972;
    *result = v1737;
    return 0;
    function_error_1012972: return gubid_error;
}

static int64_t gubid_fn_1013016(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1013016;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    int64_t v1446;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(6), INT64_C(2), INT64_C(1), INT64_C(0), &v1446))) goto function_error_1013016;
    (void)(v1446);
    int64_t v1447;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v1447))) goto function_error_1013016;
    int64_t v1448 = (v1447 == p2);
    if (v1448 != 0) {
    } else {
    int64_t v1449;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\141\162\147\165\155\145\156\164\040\162\145\146\145\162\163\040\164\157\040\164\150\145\040\167\162\157\156\147\040\144\145\146\151\156\151\164\151\157\156", 43}), &v1449))) goto function_error_1013016;
    (void)(v1449);
    }
    int64_t v1450;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v1450))) goto function_error_1013016;
    int64_t v1451;
    if ((gubid_error = gubid_fn_1013615(p0, v1450, p4, p5, p6, p7, &v1451))) goto function_error_1013016;
    int64_t local_1013096 = v1451;
    (void)local_1013096;
    int64_t v1452;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v1452))) goto function_error_1013016;
    int64_t v1453 = (v1452 == p3);
    if (v1453 != 0) {
    } else {
    int64_t v1454;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\141\162\147\165\155\145\156\164\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\164\171\160\145", 37}), &v1454))) goto function_error_1013016;
    (void)(v1454);
    }
    *result = local_1013096;
    return 0;
    function_error_1013016: return gubid_error;
}

static int64_t gubid_fn_1013126(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1013126;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    int64_t v1586;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(14), INT64_C(2), INT64_C(1), INT64_C(0), &v1586))) goto function_error_1013126;
    (void)(v1586);
    int64_t v1587;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v1587))) goto function_error_1013126;
    int64_t local_1013165 = v1587;
    (void)local_1013165;
    int64_t v1588;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v1588))) goto function_error_1013126;
    int64_t local_1013175 = v1588;
    (void)local_1013175;
    int64_t v1589 = (local_1013165 == INT64_C(113));
    if (v1589 != 0) {
    int64_t v1677;
    if ((gubid_error = gubid_fn_1014439(p0, local_1013165, local_1013175, INT64_C(0), p2, p3, p4, p5, &v1677))) goto function_error_1013126;
    *result = v1677;
    return 0;
    } else {
    }
    int64_t v1678 = (local_1013165 == INT64_C(116));
    if (v1678 != 0) {
    int64_t v1679;
    if ((gubid_error = gubid_fn_1014439(p0, local_1013165, local_1013175, INT64_C(1), p2, p3, p4, p5, &v1679))) goto function_error_1013126;
    *result = v1679;
    return 0;
    } else {
    }
    int64_t v1680 = (local_1013165 == INT64_C(124));
    if (v1680 != 0) {
    int64_t v1722;
    if ((gubid_error = gubid_fn_1014979(p0, local_1013165, local_1013175, INT64_C(0), p2, p3, p4, p5, &v1722))) goto function_error_1013126;
    *result = v1722;
    return 0;
    } else {
    }
    int64_t v1723 = (local_1013165 == INT64_C(126));
    if (v1723 != 0) {
    int64_t v1724;
    if ((gubid_error = gubid_fn_1014979(p0, local_1013165, local_1013175, INT64_C(1), p2, p3, p4, p5, &v1724))) goto function_error_1013126;
    *result = v1724;
    return 0;
    } else {
    }
    int64_t v2010;
    if ((gubid_error = gubid_fn_1007016(p0, local_1013165, local_1013175, p2, p3, p4, p5, &v2010))) goto function_error_1013126;
    int64_t local_1013329 = v2010;
    (void)local_1013329;
    if (local_1013329 != 0) {
    int64_t v2011;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), INT64_C(1), &v2011))) goto function_error_1013126;
    (void)(v2011);
    *result = local_1013329;
    return 0;
    } else {
    }
    int64_t v2012;
    if ((gubid_error = gubid_fn_1001703(p0, local_1013165, &v2012))) goto function_error_1013126;
    int64_t local_1013357 = v2012;
    (void)local_1013357;
    int64_t v2013 = (local_1013357 == INT64_C(16));
    if (v2013 != 0) {
    int64_t v2257;
    if ((gubid_error = gubid_fn_1011523(p0, local_1013165, local_1013175, p2, p3, p4, p5, &v2257))) goto function_error_1013126;
    *result = v2257;
    return 0;
    } else {
    }
    int64_t v2258 = (local_1013357 == INT64_C(13));
    if (v2258 != 0) {
    } else {
    int64_t v2259;
    if ((gubid_error = gubid_fn_1001036(local_1013165, ((gubid_text){(const unsigned char *)"\143\141\154\154\163\040\157\146\040\164\150\151\163\040\146\165\156\143\164\151\157\156\040\141\162\145\040\156\157\164\040\163\165\160\160\157\162\164\145\144\040\171\145\164", 44}), &v2259))) goto function_error_1013126;
    (void)(v2259);
    }
    int64_t v2260;
    if ((gubid_error = gubid_fn_1024079(p0, local_1013165, &v2260))) goto function_error_1013126;
    (void)(v2260);
    int64_t v2261;
    if ((gubid_error = gubid_fn_1001665(p0, local_1013165, INT64_C(0), &v2261))) goto function_error_1013126;
    int64_t v2262;
    if ((gubid_error = gubid_fn_1004734(p0, v2261, INT64_C(1), &v2262))) goto function_error_1013126;
    int64_t local_1013431 = v2262;
    (void)local_1013431;
    int64_t v2263;
    if ((gubid_error = gubid_fn_1002764(p0, local_1013175, INT64_C(8), &v2263))) goto function_error_1013126;
    int64_t local_1013441 = v2263;
    (void)local_1013441;
    int64_t v2264;
    if ((gubid_error = gubid_fn_1001623(p0, local_1013431, &v2264))) goto function_error_1013126;
    int64_t v2265 = (local_1013441 == v2264);
    if (v2265 != 0) {
    } else {
    int64_t v2266;
    if ((gubid_error = gubid_fn_1001036(local_1013175, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\141\162\147\165\155\145\156\164\040\143\157\165\156\164", 24}), &v2266))) goto function_error_1013126;
    (void)(v2266);
    }
    int64_t v2267;
    if ((gubid_error = gubid_fn_1001299(&v2267))) goto function_error_1013126;
    int64_t local_1013469 = v2267;
    (void)local_1013469;
    gubid_bytes v2268;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\146\156\137", 9}), &v2268))) goto function_error_1013126;
    int64_t v2269;
    if ((gubid_error = gubid_fn_1001154(local_1013469, v2268, &v2269))) goto function_error_1013126;
    (void)(v2269);
    gubid_text v2270;
    if ((gubid_error = gubid_lib_84_fn_6(local_1013165, &v2270))) goto function_error_1013126;
    gubid_bytes v2271;
    if ((gubid_error = gubid_lib_3_fn_10(v2270, &v2271))) goto function_error_1013126;
    int64_t v2272;
    if ((gubid_error = gubid_fn_1001154(local_1013469, v2271, &v2272))) goto function_error_1013126;
    (void)(v2272);
    gubid_bytes v2273;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v2273))) goto function_error_1013126;
    int64_t v2274;
    if ((gubid_error = gubid_fn_1001154(local_1013469, v2273, &v2274))) goto function_error_1013126;
    (void)(v2274);
    int64_t local_1013502 = INT64_C(0);
    (void)local_1013502;
    if (0) goto loop_continue_2275;
    if (0) goto loop_break_2275;
    for (;;) {
    loop_continue_2275: ;
    int64_t v2276 = (local_1013502 < local_1013441);
    if (v2276 == 0) break;
    int64_t v2277;
    if ((gubid_error = gubid_fn_1001665(p0, local_1013175, local_1013502, &v2277))) goto function_error_1013126;
    int64_t v2278;
    if ((gubid_error = gubid_fn_1001665(p0, local_1013431, local_1013502, &v2278))) goto function_error_1013126;
    int64_t v2279;
    if ((gubid_error = gubid_fn_1012972(p0, v2277, v2278, p2, p3, p4, p5, &v2279))) goto function_error_1013126;
    int64_t v2280;
    if ((gubid_error = gubid_fn_1001245(local_1013469, v2279, &v2280))) goto function_error_1013126;
    (void)(v2280);
    gubid_bytes v2281;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v2281))) goto function_error_1013126;
    int64_t v2282;
    if ((gubid_error = gubid_fn_1001154(local_1013469, v2281, &v2282))) goto function_error_1013126;
    (void)(v2282);
    int64_t v2283;
    if ((gubid_error = gubid_add(local_1013502, INT64_C(1), &v2283))) goto function_error_1013126;
    local_1013502 = v2283;
    (void)local_1013502;
    }
    loop_break_2275: ;
    int64_t v2284;
    if ((gubid_error = gubid_fn_1001665(p0, local_1013165, INT64_C(0), &v2284))) goto function_error_1013126;
    int64_t v2285;
    if ((gubid_error = gubid_fn_1004557(p0, v2284, &v2285))) goto function_error_1013126;
    int64_t local_1013589 = v2285;
    (void)local_1013589;
    int64_t v2286;
    if ((gubid_error = gubid_fn_1005238(p0, local_1013469, p3, local_1013589, &v2286))) goto function_error_1013126;
    int64_t local_1013601 = v2286;
    (void)local_1013601;
    int64_t v2287;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), local_1013589, &v2287))) goto function_error_1013126;
    (void)(v2287);
    *result = local_1013601;
    return 0;
    function_error_1013126: return gubid_error;
}

static int64_t gubid_fn_1013615(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1013615;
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
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\145\170\160\162\145\163\163\151\157\156\040\156\145\163\164\151\156\147\040\145\170\143\145\145\144\163\040\164\150\145\040\154\151\155\151\164\040\157\146\040\061\060\060", 43}), &v777))) goto function_error_1013615;
    (void)(v777);
    }
    int64_t v778;
    if ((gubid_error = gubid_fn_1001703(p0, p1, &v778))) goto function_error_1013615;
    int64_t local_1013657 = v778;
    (void)local_1013657;
    int64_t v779 = (local_1013657 == INT64_C(15));
    if (v779 != 0) {
    int64_t v780;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), INT64_C(1), &v780))) goto function_error_1013615;
    (void)(v780);
    int64_t v809;
    if ((gubid_error = gubid_fn_1008048(p0, p1, &v809))) goto function_error_1013615;
    *result = v809;
    return 0;
    } else {
    }
    int64_t v810 = (local_1013657 == INT64_C(18));
    if (v810 != 0) {
    int64_t v853;
    if ((gubid_error = gubid_fn_1008324(p0, p1, INT64_C(18), INT64_C(5), INT64_C(5), &v853))) goto function_error_1013615;
    *result = v853;
    return 0;
    } else {
    }
    int64_t v854 = (local_1013657 == INT64_C(28));
    if (v854 != 0) {
    int64_t v855;
    if ((gubid_error = gubid_fn_1008324(p0, p1, INT64_C(28), INT64_C(10), INT64_C(15), &v855))) goto function_error_1013615;
    *result = v855;
    return 0;
    } else {
    }
    int64_t v856 = (local_1013657 == INT64_C(17));
    if (v856 != 0) {
    int64_t v875;
    if ((gubid_error = gubid_fn_1012809(p0, p1, p2, &v875))) goto function_error_1013615;
    *result = v875;
    return 0;
    } else {
    }
    int64_t v876 = (local_1013657 == INT64_C(27));
    if (v876 != 0) {
    int64_t v893;
    if ((gubid_error = gubid_fn_1019718(p0, p1, &v893))) goto function_error_1013615;
    *result = v893;
    return 0;
    } else {
    }
    int64_t v894 = (local_1013657 == INT64_C(32));
    if (v894 != 0) {
    int64_t v999;
    if ((gubid_error = gubid_add(p5, INT64_C(1), &v999))) goto function_error_1013615;
    int64_t v1000;
    if ((gubid_error = gubid_fn_1017744(p0, p1, p2, p3, p4, v999, &v1000))) goto function_error_1013615;
    *result = v1000;
    return 0;
    } else {
    }
    int64_t v1001 = (local_1013657 == INT64_C(20));
    if (v1001 != 0) {
    int64_t v1030;
    if ((gubid_error = gubid_add(p5, INT64_C(1), &v1030))) goto function_error_1013615;
    int64_t v1031;
    if ((gubid_error = gubid_fn_1017928(p0, p1, p2, p3, p4, v1030, &v1031))) goto function_error_1013615;
    *result = v1031;
    return 0;
    } else {
    }
    int64_t v1032 = (local_1013657 == INT64_C(21));
    if (v1032 != 0) {
    int64_t v1170;
    if ((gubid_error = gubid_add(p5, INT64_C(1), &v1170))) goto function_error_1013615;
    int64_t v1171;
    if ((gubid_error = gubid_fn_1018133(p0, p1, p2, p3, p4, v1170, &v1171))) goto function_error_1013615;
    *result = v1171;
    return 0;
    } else {
    }
    int64_t v1172 = (local_1013657 == INT64_C(31));
    if (v1172 != 0) {
    int64_t v1517;
    if ((gubid_error = gubid_add(p5, INT64_C(1), &v1517))) goto function_error_1013615;
    int64_t v1518;
    if ((gubid_error = gubid_fn_1016319(p0, p1, p2, p3, p4, v1517, &v1518))) goto function_error_1013615;
    *result = v1518;
    return 0;
    } else {
    }
    int64_t v1519 = (local_1013657 == INT64_C(30));
    if (v1519 != 0) {
    int64_t v1582;
    if ((gubid_error = gubid_add(p5, INT64_C(1), &v1582))) goto function_error_1013615;
    int64_t v1583;
    if ((gubid_error = gubid_fn_1014007(p0, p1, p2, p3, p4, v1582, &v1583))) goto function_error_1013615;
    *result = v1583;
    return 0;
    } else {
    }
    int64_t v1584 = (local_1013657 == INT64_C(14));
    if (v1584 != 0) {
    } else {
    int64_t v1585;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\145\170\160\162\145\163\163\151\157\156\040\151\163\040\156\157\164\040\163\165\160\160\157\162\164\145\144\040\171\145\164", 36}), &v1585))) goto function_error_1013615;
    (void)(v1585);
    }
    int64_t v2288;
    if ((gubid_error = gubid_add(p5, INT64_C(1), &v2288))) goto function_error_1013615;
    int64_t v2289;
    if ((gubid_error = gubid_fn_1013126(p0, p1, p2, p3, p4, v2288, &v2289))) goto function_error_1013615;
    *result = v2289;
    return 0;
    function_error_1013615: return gubid_error;
}

static int64_t gubid_fn_1014007(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1014007;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    int64_t v1520;
    if ((gubid_error = gubid_fn_1002429(p0, p1, INT64_C(30), &v1520))) goto function_error_1014007;
    (void)(v1520);
    int64_t v1521;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v1521))) goto function_error_1014007;
    int64_t local_1014038 = v1521;
    (void)local_1014038;
    if (local_1014038 != 0) {
    } else {
    int64_t v1522;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\141\147\147\162\145\147\141\164\145\040\166\141\154\165\145\040\150\141\163\040\156\157\040\164\171\160\145", 31}), &v1522))) goto function_error_1014007;
    (void)(v1522);
    }
    int64_t v1523;
    if ((gubid_error = gubid_fn_1002503(p0, p1, INT64_C(0), INT64_C(2), &v1523))) goto function_error_1014007;
    (void)(v1523);
    int64_t local_1014065 = INT64_C(1);
    (void)local_1014065;
    if (0) goto loop_continue_1524;
    if (0) goto loop_break_1524;
    for (;;) {
    loop_continue_1524: ;
    int64_t v1525 = (local_1014065 < local_1014038);
    if (v1525 == 0) break;
    int64_t v1526;
    if ((gubid_error = gubid_fn_1002503(p0, p1, local_1014065, INT64_C(1), &v1526))) goto function_error_1014007;
    (void)(v1526);
    int64_t v1527;
    if ((gubid_error = gubid_add(local_1014065, INT64_C(1), &v1527))) goto function_error_1014007;
    local_1014065 = v1527;
    (void)local_1014065;
    }
    loop_break_1524: ;
    int64_t v1528;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v1528))) goto function_error_1014007;
    int64_t local_1014113 = v1528;
    (void)local_1014113;
    int64_t v1529;
    if ((gubid_error = gubid_fn_1003850(p0, local_1014113, INT64_C(0), &v1529))) goto function_error_1014007;
    (void)(v1529);
    int64_t v1530;
    if ((gubid_error = gubid_fn_1003694(local_1014113, &v1530))) goto function_error_1014007;
    if (v1530 != 0) {
    } else {
    int64_t v1531;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\156\040\141\147\147\162\145\147\141\164\145\040\164\171\160\145\040\151\163\040\162\145\161\165\151\162\145\144", 29}), &v1531))) goto function_error_1014007;
    (void)(v1531);
    }
    int64_t v1532;
    if ((gubid_error = gubid_fn_1001623(p0, local_1014113, &v1532))) goto function_error_1014007;
    int64_t local_1014146 = v1532;
    (void)local_1014146;
    int64_t v1533;
    if ((gubid_error = gubid_add(local_1014146, INT64_C(1), &v1533))) goto function_error_1014007;
    int64_t v1534 = (v1533 == local_1014038);
    if (v1534 != 0) {
    } else {
    int64_t v1535;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\146\151\145\154\144\040\143\157\165\156\164", 21}), &v1535))) goto function_error_1014007;
    (void)(v1535);
    }
    int64_t v1536;
    if ((gubid_error = gubid_fn_1004827(p0, &v1536))) goto function_error_1014007;
    int64_t local_1014176 = v1536;
    (void)local_1014176;
    gubid_bytes v1537;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v1537))) goto function_error_1014007;
    int64_t v1538;
    if ((gubid_error = gubid_fn_1001154(p3, v1537, &v1538))) goto function_error_1014007;
    (void)(v1538);
    int64_t v1539;
    if ((gubid_error = gubid_fn_1003715(p3, local_1014113, &v1539))) goto function_error_1014007;
    (void)(v1539);
    gubid_bytes v1540;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\166", 2}), &v1540))) goto function_error_1014007;
    int64_t v1541;
    if ((gubid_error = gubid_fn_1001154(p3, v1540, &v1541))) goto function_error_1014007;
    (void)(v1541);
    gubid_text v1542;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014176, &v1542))) goto function_error_1014007;
    gubid_bytes v1543;
    if ((gubid_error = gubid_lib_3_fn_10(v1542, &v1543))) goto function_error_1014007;
    int64_t v1544;
    if ((gubid_error = gubid_fn_1001154(p3, v1543, &v1544))) goto function_error_1014007;
    (void)(v1544);
    gubid_bytes v1545;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1545))) goto function_error_1014007;
    int64_t v1546;
    if ((gubid_error = gubid_fn_1001154(p3, v1545, &v1546))) goto function_error_1014007;
    (void)(v1546);
    int64_t v1547 = (local_1014146 == INT64_C(0));
    if (v1547 != 0) {
    gubid_bytes v1548;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\166", 5}), &v1548))) goto function_error_1014007;
    int64_t v1549;
    if ((gubid_error = gubid_fn_1001154(p3, v1548, &v1549))) goto function_error_1014007;
    (void)(v1549);
    gubid_text v1550;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014176, &v1550))) goto function_error_1014007;
    gubid_bytes v1551;
    if ((gubid_error = gubid_lib_3_fn_10(v1550, &v1551))) goto function_error_1014007;
    int64_t v1552;
    if ((gubid_error = gubid_fn_1001154(p3, v1551, &v1552))) goto function_error_1014007;
    (void)(v1552);
    gubid_bytes v1553;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\056\137\145\155\160\164\171\040\075\040\060\073\012", 13}), &v1553))) goto function_error_1014007;
    int64_t v1554;
    if ((gubid_error = gubid_fn_1001154(p3, v1553, &v1554))) goto function_error_1014007;
    (void)(v1554);
    } else {
    }
    int64_t local_1014267 = INT64_C(0);
    (void)local_1014267;
    if (0) goto loop_continue_1555;
    if (0) goto loop_break_1555;
    for (;;) {
    loop_continue_1555: ;
    int64_t v1556 = (local_1014267 < local_1014146);
    if (v1556 == 0) break;
    int64_t v1557;
    if ((gubid_error = gubid_add(local_1014267, INT64_C(1), &v1557))) goto function_error_1014007;
    int64_t v1558;
    if ((gubid_error = gubid_fn_1001665(p0, p1, v1557, &v1558))) goto function_error_1014007;
    int64_t v1559;
    if ((gubid_error = gubid_fn_1013615(p0, v1558, p2, p3, p4, p5, &v1559))) goto function_error_1014007;
    int64_t local_1014316 = v1559;
    (void)local_1014316;
    int64_t v1560;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v1560))) goto function_error_1014007;
    int64_t v1561;
    if ((gubid_error = gubid_fn_1001665(p0, local_1014113, local_1014267, &v1561))) goto function_error_1014007;
    int64_t v1562 = (v1560 == v1561);
    if (v1562 != 0) {
    } else {
    int64_t v1563;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\040\146\151\145\154\144\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\164\171\160\145", 32}), &v1563))) goto function_error_1014007;
    (void)(v1563);
    }
    gubid_bytes v1564;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\166", 5}), &v1564))) goto function_error_1014007;
    int64_t v1565;
    if ((gubid_error = gubid_fn_1001154(p3, v1564, &v1565))) goto function_error_1014007;
    (void)(v1565);
    gubid_text v1566;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014176, &v1566))) goto function_error_1014007;
    gubid_bytes v1567;
    if ((gubid_error = gubid_lib_3_fn_10(v1566, &v1567))) goto function_error_1014007;
    int64_t v1568;
    if ((gubid_error = gubid_fn_1001154(p3, v1567, &v1568))) goto function_error_1014007;
    (void)(v1568);
    gubid_bytes v1569;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\056\146", 2}), &v1569))) goto function_error_1014007;
    int64_t v1570;
    if ((gubid_error = gubid_fn_1001154(p3, v1569, &v1570))) goto function_error_1014007;
    (void)(v1570);
    gubid_text v1571;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014267, &v1571))) goto function_error_1014007;
    gubid_bytes v1572;
    if ((gubid_error = gubid_lib_3_fn_10(v1571, &v1572))) goto function_error_1014007;
    int64_t v1573;
    if ((gubid_error = gubid_fn_1001154(p3, v1572, &v1573))) goto function_error_1014007;
    (void)(v1573);
    gubid_bytes v1574;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1574))) goto function_error_1014007;
    int64_t v1575;
    if ((gubid_error = gubid_fn_1001154(p3, v1574, &v1575))) goto function_error_1014007;
    (void)(v1575);
    int64_t v1576;
    if ((gubid_error = gubid_fn_1001245(p3, local_1014316, &v1576))) goto function_error_1014007;
    (void)(v1576);
    gubid_bytes v1577;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1577))) goto function_error_1014007;
    int64_t v1578;
    if ((gubid_error = gubid_fn_1001154(p3, v1577, &v1578))) goto function_error_1014007;
    (void)(v1578);
    int64_t v1579;
    if ((gubid_error = gubid_add(local_1014267, INT64_C(1), &v1579))) goto function_error_1014007;
    local_1014267 = v1579;
    (void)local_1014267;
    }
    loop_break_1555: ;
    int64_t v1580;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), local_1014113, &v1580))) goto function_error_1014007;
    (void)(v1580);
    int64_t v1581;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1014176, &v1581))) goto function_error_1014007;
    *result = v1581;
    return 0;
    function_error_1014007: return gubid_error;
}

static int64_t gubid_fn_1014439(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1014439;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    int64_t v1590;
    if ((gubid_error = gubid_add(INT64_C(2), p3, &v1590))) goto function_error_1014439;
    int64_t local_1014464 = v1590;
    (void)local_1014464;
    int64_t v1595;
    if ((gubid_error = gubid_fn_1020542(p0, p1, p2, local_1014464, &v1595))) goto function_error_1014439;
    (void)(v1595);
    int64_t local_1014477 = INT64_C(114);
    (void)local_1014477;
    int64_t local_1014480 = INT64_C(115);
    (void)local_1014480;
    if (p3 != 0) {
    local_1014477 = INT64_C(117);
    (void)local_1014477;
    local_1014480 = INT64_C(118);
    (void)local_1014480;
    } else {
    }
    int64_t v1603;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(0), local_1014477, &v1603))) goto function_error_1014439;
    int64_t local_1014504 = v1603;
    (void)local_1014504;
    int64_t v1604;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(1), local_1014480, &v1604))) goto function_error_1014439;
    int64_t local_1014516 = v1604;
    (void)local_1014516;
    int64_t local_1014519 = INT64_C(0);
    (void)local_1014519;
    if (p3 != 0) {
    int64_t v1605;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(2), INT64_C(119), &v1605))) goto function_error_1014439;
    local_1014519 = v1605;
    (void)local_1014519;
    } else {
    }
    int64_t v1606;
    if ((gubid_error = gubid_fn_1013615(p0, local_1014504, p4, p5, p6, p7, &v1606))) goto function_error_1014439;
    int64_t local_1014554 = v1606;
    (void)local_1014554;
    int64_t v1607;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v1607))) goto function_error_1014439;
    int64_t local_1014562 = v1607;
    (void)local_1014562;
    int64_t v1608;
    if ((gubid_error = gubid_fn_1003694(local_1014562, &v1608))) goto function_error_1014439;
    if (v1608 != 0) {
    } else {
    int64_t v1609;
    if ((gubid_error = gubid_fn_1001036(p2, ((gubid_text){(const unsigned char *)"\141\156\040\141\147\147\162\145\147\141\164\145\040\166\141\154\165\145\040\151\163\040\162\145\161\165\151\162\145\144", 30}), &v1609))) goto function_error_1014439;
    (void)(v1609);
    }
    int64_t v1610;
    if ((gubid_error = gubid_fn_1002624(p0, local_1014516, INT64_C(15), INT64_C(0), INT64_C(0), INT64_C(0), &v1610))) goto function_error_1014439;
    (void)(v1610);
    int64_t v1611;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v1611))) goto function_error_1014439;
    int64_t local_1014601 = v1611;
    (void)local_1014601;
    int64_t v1612;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v1612))) goto function_error_1014439;
    int64_t v1613;
    if ((gubid_error = gubid_fn_1000824(v1612, local_1014601, INT64_C(4), local_1014516, &v1613))) goto function_error_1014439;
    int64_t local_1014618 = v1613;
    (void)local_1014618;
    int64_t v1614 = (INT64_C(0) < local_1014618);
    if (v1614 != 0) {
    } else {
    int64_t v1615;
    if ((gubid_error = gubid_fn_1001036(local_1014516, ((gubid_text){(const unsigned char *)"\164\150\145\040\141\147\147\162\145\147\141\164\145\040\151\156\144\145\170\040\150\141\163\040\156\157\040\166\141\154\165\145", 32}), &v1615))) goto function_error_1014439;
    (void)(v1615);
    }
    int64_t v1616;
    if ((gubid_error = gubid_fn_1000888(local_1014601, INT64_C(8), INT64_C(16), &v1616))) goto function_error_1014439;
    int64_t local_1014647 = v1616;
    (void)local_1014647;
    int64_t v1617 = ((-INT64_C(1)) < local_1014647);
    int64_t v1618 = (v1617 != 0);
    if (v1618) {
    int64_t v1619;
    if ((gubid_error = gubid_fn_1001623(p0, local_1014562, &v1619))) goto function_error_1014439;
    int64_t v1620 = (local_1014647 < v1619);
    v1618 = (v1620 != 0);
    }
    if (v1618 != 0) {
    } else {
    int64_t v1621;
    if ((gubid_error = gubid_fn_1001036(local_1014516, ((gubid_text){(const unsigned char *)"\156\157\040\146\151\145\154\144\040\141\164\040\164\150\151\163\040\151\156\144\145\170", 22}), &v1621))) goto function_error_1014439;
    (void)(v1621);
    }
    int64_t v1622;
    if ((gubid_error = gubid_fn_1001665(p0, local_1014562, local_1014647, &v1622))) goto function_error_1014439;
    int64_t local_1014691 = v1622;
    (void)local_1014691;
    int64_t v1623;
    if ((gubid_error = gubid_fn_1004827(p0, &v1623))) goto function_error_1014439;
    int64_t local_1014697 = v1623;
    (void)local_1014697;
    if (p3 != 0) {
    gubid_bytes v1624;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v1624))) goto function_error_1014439;
    int64_t v1625;
    if ((gubid_error = gubid_fn_1001154(p5, v1624, &v1625))) goto function_error_1014439;
    (void)(v1625);
    int64_t v1626;
    if ((gubid_error = gubid_fn_1003715(p5, local_1014562, &v1626))) goto function_error_1014439;
    (void)(v1626);
    gubid_bytes v1627;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\166", 2}), &v1627))) goto function_error_1014439;
    int64_t v1628;
    if ((gubid_error = gubid_fn_1001154(p5, v1627, &v1628))) goto function_error_1014439;
    (void)(v1628);
    gubid_text v1629;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014697, &v1629))) goto function_error_1014439;
    gubid_bytes v1630;
    if ((gubid_error = gubid_lib_3_fn_10(v1629, &v1630))) goto function_error_1014439;
    int64_t v1631;
    if ((gubid_error = gubid_fn_1001154(p5, v1630, &v1631))) goto function_error_1014439;
    (void)(v1631);
    gubid_bytes v1632;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1632))) goto function_error_1014439;
    int64_t v1633;
    if ((gubid_error = gubid_fn_1001154(p5, v1632, &v1633))) goto function_error_1014439;
    (void)(v1633);
    int64_t v1634;
    if ((gubid_error = gubid_fn_1001245(p5, local_1014554, &v1634))) goto function_error_1014439;
    (void)(v1634);
    gubid_bytes v1635;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1635))) goto function_error_1014439;
    int64_t v1636;
    if ((gubid_error = gubid_fn_1001154(p5, v1635, &v1636))) goto function_error_1014439;
    (void)(v1636);
    int64_t v1637;
    if ((gubid_error = gubid_fn_1013615(p0, local_1014519, p4, p5, p6, p7, &v1637))) goto function_error_1014439;
    int64_t local_1014781 = v1637;
    (void)local_1014781;
    int64_t v1638;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v1638))) goto function_error_1014439;
    int64_t v1639 = (v1638 == local_1014691);
    if (v1639 != 0) {
    } else {
    int64_t v1640;
    if ((gubid_error = gubid_fn_1001036(p2, ((gubid_text){(const unsigned char *)"\141\040\146\151\145\154\144\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\164\171\160\145", 32}), &v1640))) goto function_error_1014439;
    (void)(v1640);
    }
    gubid_bytes v1641;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\166", 5}), &v1641))) goto function_error_1014439;
    int64_t v1642;
    if ((gubid_error = gubid_fn_1001154(p5, v1641, &v1642))) goto function_error_1014439;
    (void)(v1642);
    gubid_text v1643;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014697, &v1643))) goto function_error_1014439;
    gubid_bytes v1644;
    if ((gubid_error = gubid_lib_3_fn_10(v1643, &v1644))) goto function_error_1014439;
    int64_t v1645;
    if ((gubid_error = gubid_fn_1001154(p5, v1644, &v1645))) goto function_error_1014439;
    (void)(v1645);
    gubid_bytes v1646;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\056\146", 2}), &v1646))) goto function_error_1014439;
    int64_t v1647;
    if ((gubid_error = gubid_fn_1001154(p5, v1646, &v1647))) goto function_error_1014439;
    (void)(v1647);
    gubid_text v1648;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014647, &v1648))) goto function_error_1014439;
    gubid_bytes v1649;
    if ((gubid_error = gubid_lib_3_fn_10(v1648, &v1649))) goto function_error_1014439;
    int64_t v1650;
    if ((gubid_error = gubid_fn_1001154(p5, v1649, &v1650))) goto function_error_1014439;
    (void)(v1650);
    gubid_bytes v1651;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1651))) goto function_error_1014439;
    int64_t v1652;
    if ((gubid_error = gubid_fn_1001154(p5, v1651, &v1652))) goto function_error_1014439;
    (void)(v1652);
    int64_t v1653;
    if ((gubid_error = gubid_fn_1001245(p5, local_1014781, &v1653))) goto function_error_1014439;
    (void)(v1653);
    gubid_bytes v1654;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1654))) goto function_error_1014439;
    int64_t v1655;
    if ((gubid_error = gubid_fn_1001154(p5, v1654, &v1655))) goto function_error_1014439;
    (void)(v1655);
    int64_t v1656;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), local_1014562, &v1656))) goto function_error_1014439;
    (void)(v1656);
    } else {
    gubid_bytes v1657;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v1657))) goto function_error_1014439;
    int64_t v1658;
    if ((gubid_error = gubid_fn_1001154(p5, v1657, &v1658))) goto function_error_1014439;
    (void)(v1658);
    int64_t v1659;
    if ((gubid_error = gubid_fn_1003715(p5, local_1014691, &v1659))) goto function_error_1014439;
    (void)(v1659);
    gubid_bytes v1660;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\166", 2}), &v1660))) goto function_error_1014439;
    int64_t v1661;
    if ((gubid_error = gubid_fn_1001154(p5, v1660, &v1661))) goto function_error_1014439;
    (void)(v1661);
    gubid_text v1662;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014697, &v1662))) goto function_error_1014439;
    gubid_bytes v1663;
    if ((gubid_error = gubid_lib_3_fn_10(v1662, &v1663))) goto function_error_1014439;
    int64_t v1664;
    if ((gubid_error = gubid_fn_1001154(p5, v1663, &v1664))) goto function_error_1014439;
    (void)(v1664);
    gubid_bytes v1665;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1665))) goto function_error_1014439;
    int64_t v1666;
    if ((gubid_error = gubid_fn_1001154(p5, v1665, &v1666))) goto function_error_1014439;
    (void)(v1666);
    int64_t v1667;
    if ((gubid_error = gubid_fn_1001245(p5, local_1014554, &v1667))) goto function_error_1014439;
    (void)(v1667);
    gubid_bytes v1668;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\056\146", 2}), &v1668))) goto function_error_1014439;
    int64_t v1669;
    if ((gubid_error = gubid_fn_1001154(p5, v1668, &v1669))) goto function_error_1014439;
    (void)(v1669);
    gubid_text v1670;
    if ((gubid_error = gubid_lib_84_fn_6(local_1014647, &v1670))) goto function_error_1014439;
    gubid_bytes v1671;
    if ((gubid_error = gubid_lib_3_fn_10(v1670, &v1671))) goto function_error_1014439;
    int64_t v1672;
    if ((gubid_error = gubid_fn_1001154(p5, v1671, &v1672))) goto function_error_1014439;
    (void)(v1672);
    gubid_bytes v1673;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1673))) goto function_error_1014439;
    int64_t v1674;
    if ((gubid_error = gubid_fn_1001154(p5, v1673, &v1674))) goto function_error_1014439;
    (void)(v1674);
    int64_t v1675;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), local_1014691, &v1675))) goto function_error_1014439;
    (void)(v1675);
    }
    int64_t v1676;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1014697, &v1676))) goto function_error_1014439;
    *result = v1676;
    return 0;
    function_error_1014439: return gubid_error;
}

static int64_t gubid_fn_1014979(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1014979;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    int64_t v1681;
    if ((gubid_error = gubid_fn_1020542(p0, p1, p2, INT64_C(1), &v1681))) goto function_error_1014979;
    (void)(v1681);
    int64_t local_1015009 = INT64_C(125);
    (void)local_1015009;
    if (p3 != 0) {
    local_1015009 = INT64_C(127);
    (void)local_1015009;
    } else {
    }
    int64_t v1682;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(0), local_1015009, &v1682))) goto function_error_1014979;
    int64_t local_1015031 = v1682;
    (void)local_1015031;
    int64_t v1683;
    if ((gubid_error = gubid_fn_1013615(p0, local_1015031, p4, p5, p6, p7, &v1683))) goto function_error_1014979;
    int64_t local_1015047 = v1683;
    (void)local_1015047;
    int64_t v1684;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v1684))) goto function_error_1014979;
    int64_t v1685 = (v1684 == INT64_C(123));
    if (v1685 != 0) {
    } else {
    int64_t v1686;
    if ((gubid_error = gubid_fn_1001036(p2, ((gubid_text){(const unsigned char *)"\141\156\040\157\160\164\151\157\156\141\154\040\146\151\154\145\040\150\141\156\144\154\145\040\151\163\040\162\145\161\165\151\162\145\144", 35}), &v1686))) goto function_error_1014979;
    (void)(v1686);
    }
    int64_t v1687;
    if ((gubid_error = gubid_fn_1004827(p0, &v1687))) goto function_error_1014979;
    int64_t local_1015077 = v1687;
    (void)local_1015077;
    if (p3 != 0) {
    int64_t v1688;
    if ((gubid_error = gubid_fn_1003850(p0, INT64_C(122), INT64_C(0), &v1688))) goto function_error_1014979;
    (void)(v1688);
    gubid_bytes v1689;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050\041", 9}), &v1689))) goto function_error_1014979;
    int64_t v1690;
    if ((gubid_error = gubid_fn_1001154(p5, v1689, &v1690))) goto function_error_1014979;
    (void)(v1690);
    int64_t v1695;
    if ((gubid_error = gubid_fn_1001195(p5, local_1015047, &v1695))) goto function_error_1014979;
    (void)(v1695);
    gubid_bytes v1696;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\040\173\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\111\116\124\066\064\137\103\050\061\066\051\073\040", 31}), &v1696))) goto function_error_1014979;
    int64_t v1697;
    if ((gubid_error = gubid_fn_1001154(p5, v1696, &v1697))) goto function_error_1014979;
    (void)(v1697);
    int64_t v1698;
    if ((gubid_error = gubid_fn_1005160(p0, p5, &v1698))) goto function_error_1014979;
    (void)(v1698);
    gubid_bytes v1699;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040\175\012\040\040\040\040\151\156\164\066\064\137\164\040\166", 17}), &v1699))) goto function_error_1014979;
    int64_t v1700;
    if ((gubid_error = gubid_fn_1001154(p5, v1699, &v1700))) goto function_error_1014979;
    (void)(v1700);
    gubid_text v1701;
    if ((gubid_error = gubid_lib_84_fn_6(local_1015077, &v1701))) goto function_error_1014979;
    gubid_bytes v1702;
    if ((gubid_error = gubid_lib_3_fn_10(v1701, &v1702))) goto function_error_1014979;
    int64_t v1703;
    if ((gubid_error = gubid_fn_1001154(p5, v1702, &v1703))) goto function_error_1014979;
    (void)(v1703);
    gubid_bytes v1704;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1704))) goto function_error_1014979;
    int64_t v1705;
    if ((gubid_error = gubid_fn_1001154(p5, v1704, &v1705))) goto function_error_1014979;
    (void)(v1705);
    int64_t v1706;
    if ((gubid_error = gubid_fn_1001245(p5, local_1015047, &v1706))) goto function_error_1014979;
    (void)(v1706);
    gubid_bytes v1707;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1707))) goto function_error_1014979;
    int64_t v1708;
    if ((gubid_error = gubid_fn_1001154(p5, v1707, &v1708))) goto function_error_1014979;
    (void)(v1708);
    int64_t v1709;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), INT64_C(122), &v1709))) goto function_error_1014979;
    (void)(v1709);
    } else {
    gubid_bytes v1710;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\156\164\066\064\137\164\040\166", 13}), &v1710))) goto function_error_1014979;
    int64_t v1711;
    if ((gubid_error = gubid_fn_1001154(p5, v1710, &v1711))) goto function_error_1014979;
    (void)(v1711);
    gubid_text v1712;
    if ((gubid_error = gubid_lib_84_fn_6(local_1015077, &v1712))) goto function_error_1014979;
    gubid_bytes v1713;
    if ((gubid_error = gubid_lib_3_fn_10(v1712, &v1713))) goto function_error_1014979;
    int64_t v1714;
    if ((gubid_error = gubid_fn_1001154(p5, v1713, &v1714))) goto function_error_1014979;
    (void)(v1714);
    gubid_bytes v1715;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\050", 4}), &v1715))) goto function_error_1014979;
    int64_t v1716;
    if ((gubid_error = gubid_fn_1001154(p5, v1715, &v1716))) goto function_error_1014979;
    (void)(v1716);
    int64_t v1717;
    if ((gubid_error = gubid_fn_1001245(p5, local_1015047, &v1717))) goto function_error_1014979;
    (void)(v1717);
    gubid_bytes v1718;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\041\075\040\060\051\073\012", 8}), &v1718))) goto function_error_1014979;
    int64_t v1719;
    if ((gubid_error = gubid_fn_1001154(p5, v1718, &v1719))) goto function_error_1014979;
    (void)(v1719);
    int64_t v1720;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), INT64_C(1), &v1720))) goto function_error_1014979;
    (void)(v1720);
    }
    int64_t v1721;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1015077, &v1721))) goto function_error_1014979;
    *result = v1721;
    return 0;
    function_error_1014979: return gubid_error;
}

static int64_t gubid_fn_1015240(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1015240;
    (void)p0;
    int64_t local_1015253 = INT64_C(0);
    (void)local_1015253;
    int64_t v1193 = (p0 == INT64_C(5001));
    if (v1193 != 0) {
    local_1015253 = INT64_C(12);
    (void)local_1015253;
    } else {
    }
    int64_t v1194 = (p0 == INT64_C(5002));
    if (v1194 != 0) {
    local_1015253 = INT64_C(33);
    (void)local_1015253;
    } else {
    }
    int64_t v1195 = (p0 == INT64_C(5003));
    if (v1195 != 0) {
    local_1015253 = INT64_C(97);
    (void)local_1015253;
    } else {
    }
    int64_t v1196 = (p0 == INT64_C(5004));
    if (v1196 != 0) {
    local_1015253 = INT64_C(609);
    (void)local_1015253;
    } else {
    }
    int64_t v1197 = (p0 == INT64_C(5005));
    if (v1197 != 0) {
    local_1015253 = INT64_C(4705);
    (void)local_1015253;
    } else {
    }
    int64_t v1198 = (p0 == INT64_C(5006));
    if (v1198 != 0) {
    local_1015253 = INT64_C(39009);
    (void)local_1015253;
    } else {
    }
    int64_t v1199 = (p0 == INT64_C(5007));
    if (v1199 != 0) {
    local_1015253 = INT64_C(33);
    (void)local_1015253;
    } else {
    }
    int64_t v1200 = (p0 == INT64_C(5008));
    if (v1200 != 0) {
    local_1015253 = INT64_C(97);
    (void)local_1015253;
    } else {
    }
    int64_t v1201 = (p0 == INT64_C(6001));
    if (v1201 != 0) {
    local_1015253 = INT64_C(86);
    (void)local_1015253;
    } else {
    }
    int64_t v1202 = (p0 == INT64_C(6002));
    if (v1202 != 0) {
    local_1015253 = INT64_C(49);
    (void)local_1015253;
    } else {
    }
    int64_t v1203 = (p0 == INT64_C(6003));
    if (v1203 != 0) {
    local_1015253 = INT64_C(627);
    (void)local_1015253;
    } else {
    }
    int64_t v1204 = (p0 == INT64_C(6004));
    if (v1204 != 0) {
    local_1015253 = INT64_C(1649);
    (void)local_1015253;
    } else {
    }
    int64_t v1205 = (p0 == INT64_C(6005));
    if (v1205 != 0) {
    local_1015253 = INT64_C(49);
    (void)local_1015253;
    } else {
    }
    int64_t v1206 = (p0 == INT64_C(6006));
    if (v1206 != 0) {
    local_1015253 = INT64_C(113);
    (void)local_1015253;
    } else {
    }
    int64_t v1207 = (p0 == INT64_C(6007));
    if (v1207 != 0) {
    local_1015253 = INT64_C(49);
    (void)local_1015253;
    } else {
    }
    int64_t v1208 = (p0 == INT64_C(6008));
    if (v1208 != 0) {
    local_1015253 = INT64_C(113);
    (void)local_1015253;
    } else {
    }
    int64_t v1209 = (p0 == INT64_C(6009));
    if (v1209 != 0) {
    local_1015253 = INT64_C(49);
    (void)local_1015253;
    } else {
    }
    int64_t v1210 = (p0 == INT64_C(6010));
    if (v1210 != 0) {
    local_1015253 = INT64_C(13);
    (void)local_1015253;
    } else {
    }
    int64_t v1211 = (p0 == INT64_C(6011));
    if (v1211 != 0) {
    local_1015253 = INT64_C(41);
    (void)local_1015253;
    } else {
    }
    int64_t v1212 = (p0 == INT64_C(6012));
    if (v1212 != 0) {
    local_1015253 = INT64_C(105);
    (void)local_1015253;
    } else {
    }
    int64_t v1213 = (p0 == INT64_C(6013));
    if (v1213 != 0) {
    local_1015253 = INT64_C(617);
    (void)local_1015253;
    } else {
    }
    int64_t v1214 = (p0 == INT64_C(6014));
    if (v1214 != 0) {
    local_1015253 = INT64_C(4713);
    (void)local_1015253;
    } else {
    }
    int64_t v1215 = (p0 == INT64_C(6015));
    if (v1215 != 0) {
    local_1015253 = INT64_C(39529);
    (void)local_1015253;
    } else {
    }
    int64_t v1216 = (p0 == INT64_C(6016));
    if (v1216 != 0) {
    local_1015253 = INT64_C(105);
    (void)local_1015253;
    } else {
    }
    int64_t v1217 = (p0 == INT64_C(6017));
    if (v1217 != 0) {
    local_1015253 = INT64_C(41);
    (void)local_1015253;
    } else {
    }
    int64_t v1218 = (p0 == INT64_C(6018));
    if (v1218 != 0) {
    local_1015253 = INT64_C(39537);
    (void)local_1015253;
    } else {
    }
    int64_t v1219 = (p0 == INT64_C(6019));
    if (v1219 != 0) {
    local_1015253 = INT64_C(39537);
    (void)local_1015253;
    } else {
    }
    int64_t v1220 = (p0 == INT64_C(6020));
    if (v1220 != 0) {
    local_1015253 = INT64_C(1641);
    (void)local_1015253;
    } else {
    }
    int64_t v1221 = (p0 == INT64_C(6021));
    if (v1221 != 0) {
    local_1015253 = INT64_C(49);
    (void)local_1015253;
    } else {
    }
    int64_t v1222 = (p0 == INT64_C(6022));
    if (v1222 != 0) {
    local_1015253 = INT64_C(599473);
    (void)local_1015253;
    } else {
    }
    int64_t v1223 = (p0 == INT64_C(6023));
    if (v1223 != 0) {
    local_1015253 = INT64_C(75185);
    (void)local_1015253;
    } else {
    }
    int64_t v1224 = (p0 == INT64_C(6024));
    if (v1224 != 0) {
    local_1015253 = INT64_C(75185);
    (void)local_1015253;
    } else {
    }
    int64_t v1225 = (p0 == INT64_C(6025));
    if (v1225 != 0) {
    local_1015253 = INT64_C(9399);
    (void)local_1015253;
    } else {
    }
    *result = local_1015253;
    return 0;
    function_error_1015240: return gubid_error;
}

static int64_t gubid_fn_1015754(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1015754;
    (void)p0;
    int64_t local_1015767 = INT64_C(0);
    (void)local_1015767;
    int64_t v1425 = (p0 == INT64_C(1));
    if (v1425 != 0) {
    local_1015767 = INT64_C(1);
    (void)local_1015767;
    } else {
    }
    int64_t v1426 = (p0 == INT64_C(2));
    if (v1426 != 0) {
    local_1015767 = INT64_C(5);
    (void)local_1015767;
    } else {
    }
    int64_t v1427 = (p0 == INT64_C(3));
    if (v1427 != 0) {
    local_1015767 = INT64_C(15);
    (void)local_1015767;
    } else {
    }
    int64_t v1428 = (p0 == INT64_C(4));
    if (v1428 != 0) {
    local_1015767 = INT64_C(120);
    (void)local_1015767;
    } else {
    }
    int64_t v1429 = (p0 == INT64_C(5));
    if (v1429 != 0) {
    local_1015767 = INT64_C(121);
    (void)local_1015767;
    } else {
    }
    int64_t v1430 = (p0 == INT64_C(6));
    if (v1430 != 0) {
    local_1015767 = INT64_C(122);
    (void)local_1015767;
    } else {
    }
    int64_t v1431 = (p0 == INT64_C(7));
    if (v1431 != 0) {
    local_1015767 = INT64_C(123);
    (void)local_1015767;
    } else {
    }
    *result = local_1015767;
    return 0;
    function_error_1015754: return gubid_error;
}

static int64_t gubid_fn_1015878(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1015878;
    (void)p0;
    int64_t local_1015891 = INT64_C(0);
    (void)local_1015891;
    int64_t v1398 = (p0 == INT64_C(1));
    if (v1398 != 0) {
    local_1015891 = INT64_C(1);
    (void)local_1015891;
    } else {
    }
    int64_t v1399 = (p0 == INT64_C(2));
    if (v1399 != 0) {
    local_1015891 = INT64_C(5);
    (void)local_1015891;
    } else {
    }
    int64_t v1400 = (p0 == INT64_C(3));
    if (v1400 != 0) {
    local_1015891 = INT64_C(15);
    (void)local_1015891;
    } else {
    }
    int64_t v1401 = (p0 == INT64_C(4));
    if (v1401 != 0) {
    local_1015891 = INT64_C(1);
    (void)local_1015891;
    } else {
    }
    int64_t v1402 = (p0 == INT64_C(5));
    if (v1402 != 0) {
    local_1015891 = INT64_C(1);
    (void)local_1015891;
    } else {
    }
    int64_t v1403 = (p0 == INT64_C(6));
    if (v1403 != 0) {
    local_1015891 = INT64_C(1);
    (void)local_1015891;
    } else {
    }
    int64_t v1404 = (p0 == INT64_C(7));
    if (v1404 != 0) {
    local_1015891 = INT64_C(1);
    (void)local_1015891;
    } else {
    }
    *result = local_1015891;
    return 0;
    function_error_1015878: return gubid_error;
}

static int64_t gubid_fn_1016002(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1016002;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    int64_t v1465;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(264), &v1465))) goto function_error_1016002;
    int64_t local_1016024 = v1465;
    (void)local_1016024;
    int64_t v1466;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(192), &v1466))) goto function_error_1016002;
    int64_t local_1016032 = v1466;
    (void)local_1016032;
    int64_t v1467;
    if ((gubid_error = gubid_lib_7_fn_21(local_1016024, p1, &v1467))) goto function_error_1016002;
    int64_t local_1016040 = v1467;
    (void)local_1016040;
    int64_t local_1016043 = INT64_C(1);
    (void)local_1016043;
    if (0) goto loop_continue_1468;
    if (0) goto loop_break_1468;
    for (;;) {
    loop_continue_1468: ;
    if (local_1016043 == 0) break;
    int64_t v1469;
    if ((gubid_error = gubid_lib_7_fn_2(local_1016024, &v1469))) goto function_error_1016002;
    int64_t v1470 = (local_1016040 < v1469);
    if (v1470 != 0) {
    int64_t v1471;
    if ((gubid_error = gubid_lib_7_fn_3(local_1016024, local_1016040, &v1471))) goto function_error_1016002;
    int64_t v1472 = (v1471 == p1);
    int64_t v1473 = (v1472 != 0);
    if (v1473) {
    int64_t v1474;
    if ((gubid_error = gubid_lib_7_fn_3(local_1016032, local_1016040, &v1474))) goto function_error_1016002;
    int64_t v1475 = (v1474 < p2);
    v1473 = (v1475 != 0);
    }
    if (v1473 != 0) {
    int64_t v1476;
    if ((gubid_error = gubid_add(local_1016040, INT64_C(1), &v1476))) goto function_error_1016002;
    local_1016040 = v1476;
    (void)local_1016040;
    } else {
    local_1016043 = INT64_C(0);
    (void)local_1016043;
    }
    } else {
    local_1016043 = INT64_C(0);
    (void)local_1016043;
    }
    }
    loop_break_1468: ;
    int64_t local_1016122 = INT64_C(1);
    (void)local_1016122;
    int64_t v1477;
    if ((gubid_error = gubid_lib_7_fn_2(local_1016024, &v1477))) goto function_error_1016002;
    int64_t v1478 = (local_1016040 < v1477);
    if (v1478 != 0) {
    int64_t v1479;
    if ((gubid_error = gubid_lib_7_fn_3(local_1016024, local_1016040, &v1479))) goto function_error_1016002;
    int64_t v1480 = (v1479 == p1);
    int64_t v1481 = (v1480 != 0);
    if (v1481) {
    int64_t v1482;
    if ((gubid_error = gubid_lib_7_fn_3(local_1016032, local_1016040, &v1482))) goto function_error_1016002;
    int64_t v1483 = (v1482 == p2);
    v1481 = (v1483 != 0);
    }
    if (v1481 != 0) {
    local_1016122 = INT64_C(0);
    (void)local_1016122;
    } else {
    }
    } else {
    }
    if (local_1016122 != 0) {
    int64_t v1484;
    if ((gubid_error = gubid_lib_7_fn_12(local_1016024, local_1016040, p1, &v1484))) goto function_error_1016002;
    (void)(v1484);
    int64_t v1485;
    if ((gubid_error = gubid_lib_7_fn_12(local_1016032, local_1016040, p2, &v1485))) goto function_error_1016002;
    (void)(v1485);
    int64_t v1486;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(200), &v1486))) goto function_error_1016002;
    int64_t v1487;
    if ((gubid_error = gubid_lib_7_fn_12(v1486, local_1016040, p4, &v1487))) goto function_error_1016002;
    (void)(v1487);
    } else {
    int64_t v1488;
    if ((gubid_error = gubid_lib_6_fn_17(p4, &v1488))) goto function_error_1016002;
    (void)(v1488);
    }
    if (p3 != 0) {
    int64_t v1489;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(272), &v1489))) goto function_error_1016002;
    int64_t v1490;
    if ((gubid_error = gubid_fn_1016239(v1489, p1, &v1490))) goto function_error_1016002;
    (void)(v1490);
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1016002: return gubid_error;
}

static int64_t gubid_fn_1016239(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1016239;
    (void)p0;
    (void)p1;
    int64_t v358;
    if ((gubid_error = gubid_lib_7_fn_21(p0, p1, &v358))) goto function_error_1016239;
    int64_t local_1016258 = v358;
    (void)local_1016258;
    int64_t local_1016261 = INT64_C(1);
    (void)local_1016261;
    int64_t v359;
    if ((gubid_error = gubid_lib_7_fn_2(p0, &v359))) goto function_error_1016239;
    int64_t v360 = (local_1016258 < v359);
    if (v360 != 0) {
    int64_t v361;
    if ((gubid_error = gubid_lib_7_fn_3(p0, local_1016258, &v361))) goto function_error_1016239;
    int64_t v362 = (v361 == p1);
    if (v362 != 0) {
    local_1016261 = INT64_C(0);
    (void)local_1016261;
    } else {
    }
    } else {
    }
    if (local_1016261 != 0) {
    int64_t v363;
    if ((gubid_error = gubid_lib_7_fn_12(p0, local_1016258, p1, &v363))) goto function_error_1016239;
    (void)(v363);
    } else {
    }
    *result = local_1016261;
    return 0;
    function_error_1016239: return gubid_error;
}

static int64_t gubid_fn_1016319(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1016319;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    int64_t v1173;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(31), INT64_C(2), INT64_C(1), INT64_C(0), &v1173))) goto function_error_1016319;
    (void)(v1173);
    int64_t v1174;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v1174))) goto function_error_1016319;
    int64_t local_1016358 = v1174;
    (void)local_1016358;
    int64_t v1175;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v1175))) goto function_error_1016319;
    int64_t local_1016368 = v1175;
    (void)local_1016368;
    int64_t v1176;
    if ((gubid_error = gubid_fn_1002429(p0, local_1016358, INT64_C(16), &v1176))) goto function_error_1016319;
    (void)(v1176);
    int64_t v1177;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v1177))) goto function_error_1016319;
    int64_t local_1016384 = v1177;
    (void)local_1016384;
    int64_t v1178;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v1178))) goto function_error_1016319;
    int64_t v1179;
    if ((gubid_error = gubid_fn_1000824(v1178, local_1016384, INT64_C(7), local_1016358, &v1179))) goto function_error_1016319;
    int64_t local_1016401 = v1179;
    (void)local_1016401;
    int64_t v1180 = (INT64_C(0) < local_1016401);
    int64_t v1181 = (v1180 != 0);
    if (v1181) {
    int64_t v1182;
    if ((gubid_error = gubid_lib_6_fn_12(local_1016384, INT64_C(8), &v1182))) goto function_error_1016319;
    v1181 = (v1182 != 0);
    }
    if (v1181 != 0) {
    } else {
    int64_t v1183;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\040\143\150\145\143\153\145\144\040\143\141\154\154\040\162\145\161\165\151\162\145\163\040\141\040\163\164\141\156\144\141\162\144\040\146\165\156\143\164\151\157\156", 43}), &v1183))) goto function_error_1016319;
    (void)(v1183);
    }
    int64_t v1184;
    if ((gubid_error = gubid_lib_6_fn_28(local_1016384, INT64_C(16), &v1184))) goto function_error_1016319;
    int64_t local_1016438 = v1184;
    (void)local_1016438;
    int64_t v1185;
    if ((gubid_error = gubid_lib_6_fn_28(local_1016384, INT64_C(24), &v1185))) goto function_error_1016319;
    int64_t local_1016446 = v1185;
    (void)local_1016446;
    int64_t v1186;
    if ((gubid_error = gubid_multiply(local_1016438, INT64_C(1000), &v1186))) goto function_error_1016319;
    int64_t v1187;
    if ((gubid_error = gubid_add(v1186, local_1016446, &v1187))) goto function_error_1016319;
    int64_t local_1016459 = v1187;
    (void)local_1016459;
    int64_t v1188;
    if ((gubid_error = gubid_lib_6_fn_28(local_1016384, INT64_C(32), &v1188))) goto function_error_1016319;
    int64_t local_1016467 = v1188;
    (void)local_1016467;
    int64_t v1189 = (local_1016438 < INT64_C(1000));
    int64_t v1190 = (v1189 != 0);
    if (v1190) {
    int64_t v1191 = (local_1016446 < INT64_C(1000));
    v1190 = (v1191 != 0);
    }
    if (v1190 != 0) {
    } else {
    int64_t v1192;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\146\165\156\143\164\151\157\156\040\143\141\156\156\157\164\040\142\145\040\143\141\154\154\145\144\040\143\150\145\143\153\145\144", 38}), &v1192))) goto function_error_1016319;
    (void)(v1192);
    }
    int64_t v1226;
    if ((gubid_error = gubid_fn_1015240(local_1016459, &v1226))) goto function_error_1016319;
    int64_t local_1016502 = v1226;
    (void)local_1016502;
    if (local_1016502 != 0) {
    } else {
    int64_t v1227;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\146\165\156\143\164\151\157\156\040\143\141\156\156\157\164\040\142\145\040\143\141\154\154\145\144\040\143\150\145\143\153\145\144", 38}), &v1227))) goto function_error_1016319;
    (void)(v1227);
    }
    int64_t v1228 = (local_1016459 == INT64_C(6001));
    if (v1228 != 0) {
    int64_t v1229;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1229))) goto function_error_1016319;
    (void)(v1229);
    } else {
    }
    int64_t v1230 = (local_1016459 == INT64_C(6002));
    if (v1230 != 0) {
    int64_t v1231;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1231))) goto function_error_1016319;
    (void)(v1231);
    } else {
    }
    int64_t v1232 = (local_1016459 == INT64_C(6003));
    if (v1232 != 0) {
    int64_t v1233;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1233))) goto function_error_1016319;
    (void)(v1233);
    } else {
    }
    int64_t v1234 = (local_1016459 == INT64_C(6004));
    if (v1234 != 0) {
    int64_t v1235;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1235))) goto function_error_1016319;
    (void)(v1235);
    } else {
    }
    int64_t v1236 = (local_1016459 == INT64_C(6005));
    if (v1236 != 0) {
    int64_t v1237;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1237))) goto function_error_1016319;
    (void)(v1237);
    } else {
    }
    int64_t v1238 = (local_1016459 == INT64_C(6006));
    if (v1238 != 0) {
    int64_t v1239;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1239))) goto function_error_1016319;
    (void)(v1239);
    } else {
    }
    int64_t v1240 = (local_1016459 == INT64_C(6007));
    if (v1240 != 0) {
    int64_t v1241;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1241))) goto function_error_1016319;
    (void)(v1241);
    } else {
    }
    int64_t v1242 = (local_1016459 == INT64_C(6008));
    if (v1242 != 0) {
    int64_t v1243;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1243))) goto function_error_1016319;
    (void)(v1243);
    } else {
    }
    int64_t v1244 = (local_1016459 == INT64_C(6009));
    if (v1244 != 0) {
    int64_t v1245;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1245))) goto function_error_1016319;
    (void)(v1245);
    } else {
    }
    int64_t v1246 = (local_1016459 == INT64_C(6018));
    if (v1246 != 0) {
    int64_t v1247;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1247))) goto function_error_1016319;
    (void)(v1247);
    } else {
    }
    int64_t v1248 = (local_1016459 == INT64_C(6019));
    if (v1248 != 0) {
    int64_t v1249;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1249))) goto function_error_1016319;
    (void)(v1249);
    } else {
    }
    int64_t v1250 = (local_1016459 == INT64_C(6020));
    if (v1250 != 0) {
    int64_t v1251;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(18), &v1251))) goto function_error_1016319;
    (void)(v1251);
    } else {
    }
    int64_t v1252 = (local_1016459 == INT64_C(6021));
    if (v1252 != 0) {
    int64_t v1253;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(19), &v1253))) goto function_error_1016319;
    (void)(v1253);
    } else {
    }
    int64_t v1254 = (local_1016459 == INT64_C(6022));
    if (v1254 != 0) {
    int64_t v1255;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(20), &v1255))) goto function_error_1016319;
    (void)(v1255);
    } else {
    }
    int64_t v1256 = (local_1016459 == INT64_C(6023));
    if (v1256 != 0) {
    int64_t v1257;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(20), &v1257))) goto function_error_1016319;
    (void)(v1257);
    } else {
    }
    int64_t v1258 = (local_1016459 == INT64_C(6024));
    if (v1258 != 0) {
    int64_t v1259;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(20), &v1259))) goto function_error_1016319;
    (void)(v1259);
    } else {
    }
    int64_t v1260 = (local_1016459 == INT64_C(6025));
    if (v1260 != 0) {
    int64_t v1261;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(21), &v1261))) goto function_error_1016319;
    (void)(v1261);
    } else {
    }
    int64_t v1367;
    if ((gubid_error = gubid_fn_1009961(p0, local_1016358, local_1016459, local_1016467, &v1367))) goto function_error_1016319;
    (void)(v1367);
    int64_t v1368;
    if ((gubid_error = gubid_fn_1001623(p0, local_1016358, &v1368))) goto function_error_1016319;
    int64_t v1369 = (v1368 == INT64_C(1));
    if (v1369 != 0) {
    } else {
    int64_t v1370;
    if ((gubid_error = gubid_fn_1001036(local_1016358, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\145\144\147\145\040\163\150\141\160\145", 22}), &v1370))) goto function_error_1016319;
    (void)(v1370);
    }
    int64_t v1371;
    if ((gubid_error = gubid_fn_1002503(p0, local_1016358, INT64_C(0), INT64_C(1), &v1371))) goto function_error_1016319;
    (void)(v1371);
    int64_t v1372;
    if ((gubid_error = gubid_fn_1001665(p0, local_1016358, INT64_C(0), &v1372))) goto function_error_1016319;
    int64_t local_1016927 = v1372;
    (void)local_1016927;
    int64_t v1373;
    if ((gubid_error = gubid_fn_1004734(p0, local_1016927, INT64_C(1), &v1373))) goto function_error_1016319;
    int64_t local_1016937 = v1373;
    (void)local_1016937;
    int64_t v1374;
    if ((gubid_error = gubid_fn_1001623(p0, local_1016937, &v1374))) goto function_error_1016319;
    int64_t local_1016945 = v1374;
    (void)local_1016945;
    int64_t v1375;
    if ((gubid_error = gubid_remainder(local_1016502, INT64_C(8), &v1375))) goto function_error_1016319;
    int64_t local_1016953 = v1375;
    (void)local_1016953;
    int64_t v1376;
    if ((gubid_error = gubid_fn_1001299(&v1376))) goto function_error_1016319;
    int64_t local_1016957 = v1376;
    (void)local_1016957;
    int64_t v1389;
    if ((gubid_error = gubid_fn_1009892(local_1016957, local_1016438, local_1016446, &v1389))) goto function_error_1016319;
    (void)(v1389);
    int64_t v1390;
    if ((gubid_error = gubid_fn_1001299(&v1390))) goto function_error_1016319;
    int64_t local_1016969 = v1390;
    (void)local_1016969;
    gubid_bytes v1391;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\151\156\164\066\064\137\164\040", 15}), &v1391))) goto function_error_1016319;
    int64_t v1392;
    if ((gubid_error = gubid_fn_1001154(local_1016969, v1391, &v1392))) goto function_error_1016319;
    (void)(v1392);
    int64_t v1393;
    if ((gubid_error = gubid_fn_1009892(local_1016969, local_1016438, local_1016446, &v1393))) goto function_error_1016319;
    (void)(v1393);
    int64_t v1394;
    if ((gubid_error = gubid_divide(local_1016502, INT64_C(8), &v1394))) goto function_error_1016319;
    int64_t local_1016994 = v1394;
    (void)local_1016994;
    int64_t local_1016997 = INT64_C(0);
    (void)local_1016997;
    if (0) goto loop_continue_1395;
    if (0) goto loop_break_1395;
    for (;;) {
    loop_continue_1395: ;
    int64_t v1396 = (local_1016997 < local_1016945);
    if (v1396 == 0) break;
    if (local_1016994 != 0) {
    } else {
    int64_t v1397;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\150\145\143\153\145\144\040\146\165\156\143\164\151\157\156\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\160\162\157\164\157\164\171\160\145", 50}), &v1397))) goto function_error_1016319;
    (void)(v1397);
    }
    int64_t v1405;
    if ((gubid_error = gubid_remainder(local_1016994, INT64_C(8), &v1405))) goto function_error_1016319;
    int64_t v1406;
    if ((gubid_error = gubid_fn_1015878(v1405, &v1406))) goto function_error_1016319;
    int64_t local_1017043 = v1406;
    (void)local_1017043;
    int64_t v1407;
    if ((gubid_error = gubid_fn_1001665(p0, local_1016937, local_1016997, &v1407))) goto function_error_1016319;
    int64_t v1408;
    if ((gubid_error = gubid_fn_1003527(p0, v1407, &v1408))) goto function_error_1016319;
    int64_t v1409 = (v1408 == local_1017043);
    if (v1409 != 0) {
    } else {
    int64_t v1410;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\150\145\143\153\145\144\040\146\165\156\143\164\151\157\156\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\160\162\157\164\157\164\171\160\145", 50}), &v1410))) goto function_error_1016319;
    (void)(v1410);
    }
    int64_t v1411;
    if ((gubid_error = gubid_fn_1003715(local_1016969, local_1017043, &v1411))) goto function_error_1016319;
    (void)(v1411);
    gubid_bytes v1412;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v1412))) goto function_error_1016319;
    int64_t v1413;
    if ((gubid_error = gubid_fn_1001154(local_1016969, v1412, &v1413))) goto function_error_1016319;
    (void)(v1413);
    int64_t v1414;
    if ((gubid_error = gubid_divide(local_1016994, INT64_C(8), &v1414))) goto function_error_1016319;
    local_1016994 = v1414;
    (void)local_1016994;
    int64_t v1415;
    if ((gubid_error = gubid_add(local_1016997, INT64_C(1), &v1415))) goto function_error_1016319;
    local_1016997 = v1415;
    (void)local_1016997;
    }
    loop_break_1395: ;
    int64_t v1416 = (local_1016994 == INT64_C(0));
    if (v1416 != 0) {
    } else {
    int64_t v1417;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\150\145\143\153\145\144\040\146\165\156\143\164\151\157\156\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\160\162\157\164\157\164\171\160\145", 50}), &v1417))) goto function_error_1016319;
    (void)(v1417);
    }
    int64_t v1418;
    if ((gubid_error = gubid_fn_1015878(local_1016953, &v1418))) goto function_error_1016319;
    int64_t local_1017128 = v1418;
    (void)local_1017128;
    int64_t v1419;
    if ((gubid_error = gubid_fn_1004557(p0, local_1016927, &v1419))) goto function_error_1016319;
    int64_t v1420 = (v1419 == local_1017128);
    if (v1420 != 0) {
    } else {
    int64_t v1421;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\150\145\143\153\145\144\040\146\165\156\143\164\151\157\156\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\160\162\157\164\157\164\171\160\145", 50}), &v1421))) goto function_error_1016319;
    (void)(v1421);
    }
    int64_t v1422;
    if ((gubid_error = gubid_fn_1003715(local_1016969, local_1017128, &v1422))) goto function_error_1016319;
    (void)(v1422);
    gubid_bytes v1423;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\052\162\145\163\165\154\164\051\073\012", 11}), &v1423))) goto function_error_1016319;
    int64_t v1424;
    if ((gubid_error = gubid_fn_1001154(local_1016969, v1423, &v1424))) goto function_error_1016319;
    (void)(v1424);
    int64_t v1432;
    if ((gubid_error = gubid_fn_1015754(local_1016953, &v1432))) goto function_error_1016319;
    int64_t local_1017173 = v1432;
    (void)local_1017173;
    int64_t v1433;
    if ((gubid_error = gubid_fn_1002764(p0, local_1016368, INT64_C(8), &v1433))) goto function_error_1016319;
    int64_t local_1017183 = v1433;
    (void)local_1017183;
    int64_t v1434 = (local_1017183 == local_1016945);
    if (v1434 != 0) {
    } else {
    int64_t v1435;
    if ((gubid_error = gubid_fn_1001036(local_1016368, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\141\162\147\165\155\145\156\164\040\143\157\165\156\164", 24}), &v1435))) goto function_error_1016319;
    (void)(v1435);
    }
    int64_t v1436;
    if ((gubid_error = gubid_fn_1003850(p0, local_1017173, INT64_C(0), &v1436))) goto function_error_1016319;
    (void)(v1436);
    int64_t v1437;
    if ((gubid_error = gubid_divide(local_1016502, INT64_C(8), &v1437))) goto function_error_1016319;
    int64_t local_1017218 = v1437;
    (void)local_1017218;
    if (0) goto loop_continue_1438;
    if (0) goto loop_break_1438;
    for (;;) {
    loop_continue_1438: ;
    if (local_1017218 == 0) break;
    int64_t v1439;
    if ((gubid_error = gubid_remainder(local_1017218, INT64_C(8), &v1439))) goto function_error_1016319;
    int64_t v1440;
    if ((gubid_error = gubid_fn_1015754(v1439, &v1440))) goto function_error_1016319;
    int64_t v1441;
    if ((gubid_error = gubid_fn_1003850(p0, v1440, INT64_C(0), &v1441))) goto function_error_1016319;
    (void)(v1441);
    int64_t v1442;
    if ((gubid_error = gubid_divide(local_1017218, INT64_C(8), &v1442))) goto function_error_1016319;
    local_1017218 = v1442;
    (void)local_1017218;
    }
    loop_break_1438: ;
    int64_t v1443;
    if ((gubid_error = gubid_divide(local_1016502, INT64_C(8), &v1443))) goto function_error_1016319;
    int64_t local_1017265 = v1443;
    (void)local_1017265;
    int64_t local_1017268 = INT64_C(0);
    (void)local_1017268;
    if (0) goto loop_continue_1444;
    if (0) goto loop_break_1444;
    for (;;) {
    loop_continue_1444: ;
    int64_t v1445 = (local_1017268 < local_1016945);
    if (v1445 == 0) break;
    int64_t v1455;
    if ((gubid_error = gubid_fn_1001665(p0, local_1016368, local_1017268, &v1455))) goto function_error_1016319;
    int64_t v1456;
    if ((gubid_error = gubid_fn_1001665(p0, local_1016937, local_1017268, &v1456))) goto function_error_1016319;
    int64_t v1457;
    if ((gubid_error = gubid_remainder(local_1017265, INT64_C(8), &v1457))) goto function_error_1016319;
    int64_t v1458;
    if ((gubid_error = gubid_fn_1015754(v1457, &v1458))) goto function_error_1016319;
    int64_t v1459;
    if ((gubid_error = gubid_fn_1013016(p0, v1455, v1456, v1458, p2, p3, p4, p5, &v1459))) goto function_error_1016319;
    int64_t v1460;
    if ((gubid_error = gubid_fn_1001245(local_1016957, v1459, &v1460))) goto function_error_1016319;
    (void)(v1460);
    gubid_bytes v1461;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v1461))) goto function_error_1016319;
    int64_t v1462;
    if ((gubid_error = gubid_fn_1001154(local_1016957, v1461, &v1462))) goto function_error_1016319;
    (void)(v1462);
    int64_t v1463;
    if ((gubid_error = gubid_divide(local_1017265, INT64_C(8), &v1463))) goto function_error_1016319;
    local_1017265 = v1463;
    (void)local_1017265;
    int64_t v1464;
    if ((gubid_error = gubid_add(local_1017268, INT64_C(1), &v1464))) goto function_error_1016319;
    local_1017268 = v1464;
    (void)local_1017268;
    }
    loop_break_1444: ;
    int64_t v1491;
    if ((gubid_error = gubid_fn_1016002(p0, local_1016438, local_1016446, INT64_C(1), local_1016969, &v1491))) goto function_error_1016319;
    (void)(v1491);
    int64_t v1515;
    if ((gubid_error = gubid_fn_1005238(p0, local_1016957, p3, local_1017173, &v1515))) goto function_error_1016319;
    int64_t local_1017381 = v1515;
    (void)local_1017381;
    int64_t v1516;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), local_1017173, &v1516))) goto function_error_1016319;
    (void)(v1516);
    *result = local_1017381;
    return 0;
    function_error_1016319: return gubid_error;
}

static int64_t gubid_fn_1017395(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1017395;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v898 = (p2 < INT64_C(101));
    if (v898 != 0) {
    } else {
    int64_t v899;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\143\171\143\154\151\143\040\157\162\040\164\157\157\040\144\145\145\160\040\145\170\143\145\160\164\151\157\156\040\164\171\160\145\040\150\151\145\162\141\162\143\150\171", 43}), &v899))) goto function_error_1017395;
    (void)(v899);
    }
    int64_t v900;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(312), &v900))) goto function_error_1017395;
    int64_t v901 = (v900 != 0);
    if (v901) {
    int64_t v902 = (INT64_C(999999) < p1);
    v901 = (v902 != 0);
    }
    int64_t v903 = (v901 == 0);
    if (v903 != 0) {
    } else {
    int64_t v904;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\163\145\162\040\145\170\143\145\160\164\151\157\156\040\164\171\160\145\163\040\143\141\156\156\157\164\040\143\162\157\163\163\040\154\151\142\162\141\162\171\040\142\157\165\156\144\141\162\151\145\163", 52}), &v904))) goto function_error_1017395;
    (void)(v904);
    }
    int64_t v905;
    if ((gubid_error = gubid_fn_1002429(p0, p1, INT64_C(19), &v905))) goto function_error_1017395;
    (void)(v905);
    int64_t v906;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(216), &v906))) goto function_error_1017395;
    int64_t local_1017474 = v906;
    (void)local_1017474;
    int64_t v907;
    if ((gubid_error = gubid_fn_1001623(p0, p1, &v907))) goto function_error_1017395;
    int64_t local_1017482 = v907;
    (void)local_1017482;
    int64_t v908 = (p1 < INT64_C(1000000));
    if (v908 != 0) {
    int64_t v909;
    if ((gubid_error = gubid_lib_7_fn_19(local_1017474, p1, &v909))) goto function_error_1017395;
    if (v909 != 0) {
    } else {
    int64_t v910;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\040\162\145\163\145\162\166\145\144\040\111\104\040\151\163\040\165\163\145\144\040\151\156\143\157\162\162\145\143\164\154\171", 33}), &v910))) goto function_error_1017395;
    (void)(v910);
    }
    int64_t v911 = (local_1017482 == INT64_C(0));
    if (v911 != 0) {
    } else {
    int64_t v912;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\145\144\147\145\040\163\150\141\160\145", 22}), &v912))) goto function_error_1017395;
    (void)(v912);
    }
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v913 = (local_1017482 < INT64_C(2));
    if (v913 != 0) {
    } else {
    int64_t v914;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\145\170\143\145\160\164\151\157\156\040\164\171\160\145\163\040\163\165\160\160\157\162\164\040\141\164\040\155\157\163\164\040\157\156\145\040\160\141\162\145\156\164", 42}), &v914))) goto function_error_1017395;
    (void)(v914);
    }
    int64_t local_1017559 = INT64_C(6);
    (void)local_1017559;
    if (local_1017482 != 0) {
    int64_t v915;
    if ((gubid_error = gubid_fn_1002503(p0, p1, INT64_C(0), INT64_C(2), &v915))) goto function_error_1017395;
    (void)(v915);
    int64_t v916;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v916))) goto function_error_1017395;
    local_1017559 = v916;
    (void)local_1017559;
    } else {
    }
    int64_t v917 = (local_1017559 < INT64_C(1000000));
    int64_t v918 = (v917 != 0);
    if (v918) {
    int64_t v919;
    if ((gubid_error = gubid_lib_7_fn_19(local_1017474, local_1017559, &v919))) goto function_error_1017395;
    v918 = (v919 != 0);
    }
    if (v918 != 0) {
    int64_t v920;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v920))) goto function_error_1017395;
    int64_t v921;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v921))) goto function_error_1017395;
    int64_t v922;
    if ((gubid_error = gubid_fn_1000824(v920, v921, INT64_C(2), local_1017559, &v922))) goto function_error_1017395;
    int64_t v923 = (INT64_C(0) < v922);
    if (v923 != 0) {
    int64_t v924;
    if ((gubid_error = gubid_add(p2, INT64_C(1), &v924))) goto function_error_1017395;
    int64_t v925;
    if ((gubid_error = gubid_fn_1017395(p0, local_1017559, v924, &v925))) goto function_error_1017395;
    (void)(v925);
    } else {
    }
    } else {
    int64_t v926;
    if ((gubid_error = gubid_add(p2, INT64_C(1), &v926))) goto function_error_1017395;
    int64_t v927;
    if ((gubid_error = gubid_fn_1017395(p0, local_1017559, v926, &v927))) goto function_error_1017395;
    (void)(v927);
    }
    int64_t v928;
    if ((gubid_error = gubid_lib_7_fn_21(local_1017474, p1, &v928))) goto function_error_1017395;
    int64_t local_1017675 = v928;
    (void)local_1017675;
    int64_t local_1017678 = INT64_C(0);
    (void)local_1017678;
    int64_t v929;
    if ((gubid_error = gubid_lib_7_fn_2(local_1017474, &v929))) goto function_error_1017395;
    int64_t v930 = (local_1017675 < v929);
    if (v930 != 0) {
    int64_t v931;
    if ((gubid_error = gubid_lib_7_fn_3(local_1017474, local_1017675, &v931))) goto function_error_1017395;
    int64_t v932 = (v931 == p1);
    local_1017678 = v932;
    (void)local_1017678;
    } else {
    }
    int64_t v933 = (local_1017678 == 0);
    if (v933 != 0) {
    int64_t v934;
    if ((gubid_error = gubid_lib_7_fn_12(local_1017474, local_1017675, p1, &v934))) goto function_error_1017395;
    (void)(v934);
    int64_t v935;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(224), &v935))) goto function_error_1017395;
    int64_t v936;
    if ((gubid_error = gubid_lib_7_fn_12(v935, local_1017675, local_1017559, &v936))) goto function_error_1017395;
    (void)(v936);
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1017395: return gubid_error;
}

static int64_t gubid_fn_1017744(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1017744;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    int64_t v895;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(32), INT64_C(1), INT64_C(2), INT64_C(0), &v895))) goto function_error_1017744;
    (void)(v895);
    int64_t v896;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v896))) goto function_error_1017744;
    int64_t local_1017783 = v896;
    (void)local_1017783;
    int64_t v897;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v897))) goto function_error_1017744;
    int64_t local_1017793 = v897;
    (void)local_1017793;
    int64_t v937;
    if ((gubid_error = gubid_fn_1017395(p0, local_1017793, INT64_C(0), &v937))) goto function_error_1017744;
    (void)(v937);
    int64_t v938;
    if ((gubid_error = gubid_fn_1013615(p0, local_1017783, p2, p3, p4, p5, &v938))) goto function_error_1017744;
    int64_t local_1017817 = v938;
    (void)local_1017817;
    int64_t v939;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v939))) goto function_error_1017744;
    int64_t v940 = (v939 == INT64_C(1));
    if (v940 != 0) {
    } else {
    int64_t v941;
    if ((gubid_error = gubid_fn_1001036(local_1017783, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\157\156\144\151\164\151\157\156\040\155\165\163\164\040\142\145\040\151\156\164\066\064", 27}), &v941))) goto function_error_1017744;
    (void)(v941);
    }
    gubid_bytes v942;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050\041\050", 10}), &v942))) goto function_error_1017744;
    int64_t v943;
    if ((gubid_error = gubid_fn_1001154(p3, v942, &v943))) goto function_error_1017744;
    (void)(v943);
    int64_t v949;
    if ((gubid_error = gubid_fn_1001245(p3, local_1017817, &v949))) goto function_error_1017744;
    (void)(v949);
    gubid_bytes v950;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051\040\173\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\111\116\124\066\064\137\103\050", 27}), &v950))) goto function_error_1017744;
    int64_t v951;
    if ((gubid_error = gubid_fn_1001154(p3, v950, &v951))) goto function_error_1017744;
    (void)(v951);
    gubid_text v952;
    if ((gubid_error = gubid_lib_84_fn_6(local_1017793, &v952))) goto function_error_1017744;
    gubid_bytes v953;
    if ((gubid_error = gubid_lib_3_fn_10(v952, &v953))) goto function_error_1017744;
    int64_t v954;
    if ((gubid_error = gubid_fn_1001154(p3, v953, &v954))) goto function_error_1017744;
    (void)(v954);
    gubid_bytes v955;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\040", 3}), &v955))) goto function_error_1017744;
    int64_t v956;
    if ((gubid_error = gubid_fn_1001154(p3, v955, &v956))) goto function_error_1017744;
    (void)(v956);
    int64_t v992;
    if ((gubid_error = gubid_fn_1005160(p0, p3, &v992))) goto function_error_1017744;
    (void)(v992);
    gubid_bytes v993;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040\175\012", 4}), &v993))) goto function_error_1017744;
    int64_t v994;
    if ((gubid_error = gubid_fn_1001154(p3, v993, &v994))) goto function_error_1017744;
    (void)(v994);
    int64_t v995;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), INT64_C(1), &v995))) goto function_error_1017744;
    (void)(v995);
    int64_t v996;
    if ((gubid_error = gubid_fn_1001299(&v996))) goto function_error_1017744;
    int64_t local_1017913 = v996;
    (void)local_1017913;
    gubid_bytes v997;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\111\116\124\066\064\137\103\050\060\051", 10}), &v997))) goto function_error_1017744;
    int64_t v998;
    if ((gubid_error = gubid_fn_1001154(local_1017913, v997, &v998))) goto function_error_1017744;
    (void)(v998);
    *result = local_1017913;
    return 0;
    function_error_1017744: return gubid_error;
}

static int64_t gubid_fn_1017928(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1017928;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    int64_t v1002;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(20), INT64_C(2), INT64_C(2), INT64_C(0), &v1002))) goto function_error_1017928;
    (void)(v1002);
    int64_t v1003;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v1003))) goto function_error_1017928;
    int64_t local_1017967 = v1003;
    (void)local_1017967;
    int64_t v1004;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v1004))) goto function_error_1017928;
    int64_t local_1017977 = v1004;
    (void)local_1017977;
    int64_t v1005;
    if ((gubid_error = gubid_fn_1017395(p0, local_1017967, INT64_C(0), &v1005))) goto function_error_1017928;
    (void)(v1005);
    int64_t v1006;
    if ((gubid_error = gubid_fn_1003551(local_1017977, &v1006))) goto function_error_1017928;
    if (v1006 != 0) {
    } else {
    int64_t v1007;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\164\171\160\145\040\151\163\040\156\157\164\040\163\165\160\160\157\162\164\145\144\040\171\145\164", 30}), &v1007))) goto function_error_1017928;
    (void)(v1007);
    }
    int64_t v1008;
    if ((gubid_error = gubid_fn_1002624(p0, local_1017977, INT64_C(1), INT64_C(0), INT64_C(0), INT64_C(0), &v1008))) goto function_error_1017928;
    (void)(v1008);
    gubid_bytes v1009;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\111\116\124\066\064\137\103\050", 26}), &v1009))) goto function_error_1017928;
    int64_t v1010;
    if ((gubid_error = gubid_fn_1001154(p3, v1009, &v1010))) goto function_error_1017928;
    (void)(v1010);
    gubid_text v1011;
    if ((gubid_error = gubid_lib_84_fn_6(local_1017967, &v1011))) goto function_error_1017928;
    gubid_bytes v1012;
    if ((gubid_error = gubid_lib_3_fn_10(v1011, &v1012))) goto function_error_1017928;
    int64_t v1013;
    if ((gubid_error = gubid_fn_1001154(p3, v1012, &v1013))) goto function_error_1017928;
    (void)(v1013);
    gubid_bytes v1014;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\040", 3}), &v1014))) goto function_error_1017928;
    int64_t v1015;
    if ((gubid_error = gubid_fn_1001154(p3, v1014, &v1015))) goto function_error_1017928;
    (void)(v1015);
    int64_t v1016;
    if ((gubid_error = gubid_fn_1005160(p0, p3, &v1016))) goto function_error_1017928;
    (void)(v1016);
    gubid_bytes v1017;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1017))) goto function_error_1017928;
    int64_t v1018;
    if ((gubid_error = gubid_fn_1001154(p3, v1017, &v1018))) goto function_error_1017928;
    (void)(v1018);
    int64_t v1019;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), local_1017977, &v1019))) goto function_error_1017928;
    (void)(v1019);
    int64_t v1020 = (local_1017977 == INT64_C(1));
    if (v1020 != 0) {
    int64_t v1021;
    if ((gubid_error = gubid_fn_1001299(&v1021))) goto function_error_1017928;
    int64_t local_1018086 = v1021;
    (void)local_1018086;
    gubid_bytes v1022;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\111\116\124\066\064\137\103\050\060\051", 10}), &v1022))) goto function_error_1017928;
    int64_t v1023;
    if ((gubid_error = gubid_fn_1001154(local_1018086, v1022, &v1023))) goto function_error_1017928;
    (void)(v1023);
    *result = local_1018086;
    return 0;
    } else {
    }
    int64_t v1024;
    if ((gubid_error = gubid_fn_1001299(&v1024))) goto function_error_1017928;
    int64_t local_1018103 = v1024;
    (void)local_1018103;
    gubid_bytes v1025;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050\050", 2}), &v1025))) goto function_error_1017928;
    int64_t v1026;
    if ((gubid_error = gubid_fn_1001154(local_1018103, v1025, &v1026))) goto function_error_1017928;
    (void)(v1026);
    int64_t v1027;
    if ((gubid_error = gubid_fn_1003715(local_1018103, local_1017977, &v1027))) goto function_error_1017928;
    (void)(v1027);
    gubid_bytes v1028;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\173\116\125\114\114\054\040\060\175\051", 11}), &v1028))) goto function_error_1017928;
    int64_t v1029;
    if ((gubid_error = gubid_fn_1001154(local_1018103, v1028, &v1029))) goto function_error_1017928;
    (void)(v1029);
    *result = local_1018103;
    return 0;
    function_error_1017928: return gubid_error;
}

static int64_t gubid_fn_1018133(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1018133;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    int64_t v1033;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(21), INT64_C(1), INT64_C(1), INT64_C(1), &v1033))) goto function_error_1018133;
    (void)(v1033);
    int64_t v1034;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v1034))) goto function_error_1018133;
    int64_t local_1018172 = v1034;
    (void)local_1018172;
    int64_t v1035;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v1035))) goto function_error_1018133;
    int64_t local_1018182 = v1035;
    (void)local_1018182;
    int64_t v1036;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(2), &v1036))) goto function_error_1018133;
    int64_t local_1018192 = v1036;
    (void)local_1018192;
    int64_t v1037;
    if ((gubid_error = gubid_fn_1002764(p0, local_1018182, INT64_C(22), &v1037))) goto function_error_1018133;
    int64_t local_1018202 = v1037;
    (void)local_1018202;
    if (local_1018202 != 0) {
    } else {
    int64_t v1038;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\162\171\040\162\145\161\165\151\162\145\163\040\141\164\040\154\145\141\163\164\040\157\156\145\040\143\141\164\143\150\040\143\154\141\165\163\145", 38}), &v1038))) goto function_error_1018133;
    (void)(v1038);
    }
    int64_t v1042;
    if ((gubid_error = gubid_fn_1004827(p0, &v1042))) goto function_error_1018133;
    int64_t local_1018222 = v1042;
    (void)local_1018222;
    int64_t v1043;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(128), &v1043))) goto function_error_1018133;
    int64_t local_1018230 = v1043;
    (void)local_1018230;
    int64_t v1044;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(136), &v1044))) goto function_error_1018133;
    int64_t local_1018238 = v1044;
    (void)local_1018238;
    int64_t v1045;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(1), local_1018222, &v1045))) goto function_error_1018133;
    (void)(v1045);
    int64_t v1046;
    if ((gubid_error = gubid_fn_1001299(&v1046))) goto function_error_1018133;
    int64_t local_1018250 = v1046;
    (void)local_1018250;
    int64_t v1047;
    if ((gubid_error = gubid_fn_1013615(p0, local_1018172, p2, local_1018250, p4, p5, &v1047))) goto function_error_1018133;
    int64_t local_1018266 = v1047;
    (void)local_1018266;
    int64_t v1048;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v1048))) goto function_error_1018133;
    int64_t local_1018274 = v1048;
    (void)local_1018274;
    gubid_bytes v1049;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v1049))) goto function_error_1018133;
    int64_t v1050;
    if ((gubid_error = gubid_fn_1001154(p3, v1049, &v1050))) goto function_error_1018133;
    (void)(v1050);
    int64_t v1051;
    if ((gubid_error = gubid_fn_1003715(p3, local_1018274, &v1051))) goto function_error_1018133;
    (void)(v1051);
    gubid_bytes v1052;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\166", 2}), &v1052))) goto function_error_1018133;
    int64_t v1053;
    if ((gubid_error = gubid_fn_1001154(p3, v1052, &v1053))) goto function_error_1018133;
    (void)(v1053);
    gubid_text v1054;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018222, &v1054))) goto function_error_1018133;
    gubid_bytes v1055;
    if ((gubid_error = gubid_lib_3_fn_10(v1054, &v1055))) goto function_error_1018133;
    int64_t v1056;
    if ((gubid_error = gubid_fn_1001154(p3, v1055, &v1056))) goto function_error_1018133;
    (void)(v1056);
    int64_t v1057 = (local_1018274 == INT64_C(1));
    int64_t v1058 = (v1057 != 0);
    if (!v1058) {
    int64_t v1059;
    if ((gubid_error = gubid_fn_1003615(local_1018274, &v1059))) goto function_error_1018133;
    v1058 = (v1059 != 0);
    }
    if (v1058 != 0) {
    gubid_bytes v1060;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\060", 4}), &v1060))) goto function_error_1018133;
    int64_t v1061;
    if ((gubid_error = gubid_fn_1001154(p3, v1060, &v1061))) goto function_error_1018133;
    (void)(v1061);
    } else {
    int64_t v1062;
    if ((gubid_error = gubid_fn_1003694(local_1018274, &v1062))) goto function_error_1018133;
    int64_t v1063 = (v1062 == 0);
    if (v1063 != 0) {
    gubid_bytes v1064;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\173\116\125\114\114\054\040\060\175", 12}), &v1064))) goto function_error_1018133;
    int64_t v1065;
    if ((gubid_error = gubid_fn_1001154(p3, v1064, &v1065))) goto function_error_1018133;
    (void)(v1065);
    } else {
    }
    }
    gubid_bytes v1066;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040\151\146\040\050\060\051\040\147\157\164\157\040\143\141\164\143\150\137", 20}), &v1066))) goto function_error_1018133;
    int64_t v1067;
    if ((gubid_error = gubid_fn_1001154(p3, v1066, &v1067))) goto function_error_1018133;
    (void)(v1067);
    gubid_text v1068;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018222, &v1068))) goto function_error_1018133;
    gubid_bytes v1069;
    if ((gubid_error = gubid_lib_3_fn_10(v1068, &v1069))) goto function_error_1018133;
    int64_t v1070;
    if ((gubid_error = gubid_fn_1001154(p3, v1069, &v1070))) goto function_error_1018133;
    (void)(v1070);
    gubid_bytes v1071;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040\151\146\040\050\060\051\040\147\157\164\157\040\141\146\164\145\162\137\146\151\156\141\154\154\171\137", 28}), &v1071))) goto function_error_1018133;
    int64_t v1072;
    if ((gubid_error = gubid_fn_1001154(p3, v1071, &v1072))) goto function_error_1018133;
    (void)(v1072);
    gubid_text v1073;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018222, &v1073))) goto function_error_1018133;
    gubid_bytes v1074;
    if ((gubid_error = gubid_lib_3_fn_10(v1073, &v1074))) goto function_error_1018133;
    int64_t v1075;
    if ((gubid_error = gubid_fn_1001154(p3, v1074, &v1075))) goto function_error_1018133;
    (void)(v1075);
    gubid_bytes v1076;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1076))) goto function_error_1018133;
    int64_t v1077;
    if ((gubid_error = gubid_fn_1001154(p3, v1076, &v1077))) goto function_error_1018133;
    (void)(v1077);
    int64_t v1078;
    if ((gubid_error = gubid_fn_1001245(p3, local_1018250, &v1078))) goto function_error_1018133;
    (void)(v1078);
    gubid_bytes v1079;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\166", 5}), &v1079))) goto function_error_1018133;
    int64_t v1080;
    if ((gubid_error = gubid_fn_1001154(p3, v1079, &v1080))) goto function_error_1018133;
    (void)(v1080);
    gubid_text v1081;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018222, &v1081))) goto function_error_1018133;
    gubid_bytes v1082;
    if ((gubid_error = gubid_lib_3_fn_10(v1081, &v1082))) goto function_error_1018133;
    int64_t v1083;
    if ((gubid_error = gubid_fn_1001154(p3, v1082, &v1083))) goto function_error_1018133;
    (void)(v1083);
    gubid_bytes v1084;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1084))) goto function_error_1018133;
    int64_t v1085;
    if ((gubid_error = gubid_fn_1001154(p3, v1084, &v1085))) goto function_error_1018133;
    (void)(v1085);
    int64_t v1086;
    if ((gubid_error = gubid_fn_1001245(p3, local_1018266, &v1086))) goto function_error_1018133;
    (void)(v1086);
    gubid_bytes v1087;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\147\157\164\157\040\146\151\156\141\154\154\171\137", 19}), &v1087))) goto function_error_1018133;
    int64_t v1088;
    if ((gubid_error = gubid_fn_1001154(p3, v1087, &v1088))) goto function_error_1018133;
    (void)(v1088);
    gubid_text v1089;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018222, &v1089))) goto function_error_1018133;
    gubid_bytes v1090;
    if ((gubid_error = gubid_lib_3_fn_10(v1089, &v1090))) goto function_error_1018133;
    int64_t v1091;
    if ((gubid_error = gubid_fn_1001154(p3, v1090, &v1091))) goto function_error_1018133;
    (void)(v1091);
    gubid_bytes v1092;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\143\141\164\143\150\137", 12}), &v1092))) goto function_error_1018133;
    int64_t v1093;
    if ((gubid_error = gubid_fn_1001154(p3, v1092, &v1093))) goto function_error_1018133;
    (void)(v1093);
    gubid_text v1094;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018222, &v1094))) goto function_error_1018133;
    gubid_bytes v1095;
    if ((gubid_error = gubid_lib_3_fn_10(v1094, &v1095))) goto function_error_1018133;
    int64_t v1096;
    if ((gubid_error = gubid_fn_1001154(p3, v1095, &v1096))) goto function_error_1018133;
    (void)(v1096);
    gubid_bytes v1097;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012", 4}), &v1097))) goto function_error_1018133;
    int64_t v1098;
    if ((gubid_error = gubid_fn_1001154(p3, v1097, &v1098))) goto function_error_1018133;
    (void)(v1098);
    int64_t v1099;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(208), INT64_C(1), &v1099))) goto function_error_1018133;
    (void)(v1099);
    int64_t local_1018518 = INT64_C(0);
    (void)local_1018518;
    if (0) goto loop_continue_1100;
    if (0) goto loop_break_1100;
    for (;;) {
    loop_continue_1100: ;
    int64_t v1101 = (local_1018518 < local_1018202);
    if (v1101 == 0) break;
    int64_t v1102;
    if ((gubid_error = gubid_fn_1001665(p0, local_1018182, local_1018518, &v1102))) goto function_error_1018133;
    int64_t local_1018549 = v1102;
    (void)local_1018549;
    int64_t v1103;
    if ((gubid_error = gubid_fn_1002624(p0, local_1018549, INT64_C(23), INT64_C(2), INT64_C(1), INT64_C(0), &v1103))) goto function_error_1018133;
    (void)(v1103);
    int64_t v1104;
    if ((gubid_error = gubid_fn_1001665(p0, local_1018549, INT64_C(0), &v1104))) goto function_error_1018133;
    int64_t local_1018573 = v1104;
    (void)local_1018573;
    int64_t v1105;
    if ((gubid_error = gubid_fn_1001665(p0, local_1018549, INT64_C(1), &v1105))) goto function_error_1018133;
    int64_t local_1018583 = v1105;
    (void)local_1018583;
    int64_t v1106;
    if ((gubid_error = gubid_fn_1017395(p0, local_1018573, INT64_C(0), &v1106))) goto function_error_1018133;
    (void)(v1106);
    gubid_bytes v1107;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050\147\165\142\151\144\137\151\163\137\141\050\147\165\142\151\144\137\145\162\162\157\162\054\040\111\116\124\066\064\137\103\050", 40}), &v1107))) goto function_error_1018133;
    int64_t v1108;
    if ((gubid_error = gubid_fn_1001154(p3, v1107, &v1108))) goto function_error_1018133;
    (void)(v1108);
    gubid_text v1109;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018573, &v1109))) goto function_error_1018133;
    gubid_bytes v1110;
    if ((gubid_error = gubid_lib_3_fn_10(v1109, &v1110))) goto function_error_1018133;
    int64_t v1111;
    if ((gubid_error = gubid_fn_1001154(p3, v1110, &v1111))) goto function_error_1018133;
    (void)(v1111);
    gubid_bytes v1112;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051\051\040\173\012\040\040\040\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\060\073\012", 27}), &v1112))) goto function_error_1018133;
    int64_t v1113;
    if ((gubid_error = gubid_fn_1001154(p3, v1112, &v1113))) goto function_error_1018133;
    (void)(v1113);
    int64_t v1114;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(2), local_1018222, &v1114))) goto function_error_1018133;
    (void)(v1114);
    int64_t v1115;
    if ((gubid_error = gubid_fn_1013615(p0, local_1018583, p2, p3, p4, p5, &v1115))) goto function_error_1018133;
    int64_t local_1018645 = v1115;
    (void)local_1018645;
    int64_t v1116;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v1116))) goto function_error_1018133;
    int64_t v1117 = (v1116 == local_1018274);
    if (v1117 != 0) {
    } else {
    int64_t v1118;
    if ((gubid_error = gubid_fn_1001036(local_1018583, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\141\164\143\150\040\162\145\163\165\154\164\040\164\171\160\145\040\144\157\145\163\040\156\157\164\040\155\141\164\143\150", 36}), &v1118))) goto function_error_1018133;
    (void)(v1118);
    }
    gubid_bytes v1119;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\166", 5}), &v1119))) goto function_error_1018133;
    int64_t v1120;
    if ((gubid_error = gubid_fn_1001154(p3, v1119, &v1120))) goto function_error_1018133;
    (void)(v1120);
    gubid_text v1121;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018222, &v1121))) goto function_error_1018133;
    gubid_bytes v1122;
    if ((gubid_error = gubid_lib_3_fn_10(v1121, &v1122))) goto function_error_1018133;
    int64_t v1123;
    if ((gubid_error = gubid_fn_1001154(p3, v1122, &v1123))) goto function_error_1018133;
    (void)(v1123);
    gubid_bytes v1124;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v1124))) goto function_error_1018133;
    int64_t v1125;
    if ((gubid_error = gubid_fn_1001154(p3, v1124, &v1125))) goto function_error_1018133;
    (void)(v1125);
    int64_t v1126;
    if ((gubid_error = gubid_fn_1001245(p3, local_1018645, &v1126))) goto function_error_1018133;
    (void)(v1126);
    gubid_bytes v1127;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\147\157\164\157\040\146\151\156\141\154\154\171\137", 19}), &v1127))) goto function_error_1018133;
    int64_t v1128;
    if ((gubid_error = gubid_fn_1001154(p3, v1127, &v1128))) goto function_error_1018133;
    (void)(v1128);
    gubid_text v1129;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018222, &v1129))) goto function_error_1018133;
    gubid_bytes v1130;
    if ((gubid_error = gubid_lib_3_fn_10(v1129, &v1130))) goto function_error_1018133;
    int64_t v1131;
    if ((gubid_error = gubid_fn_1001154(p3, v1130, &v1131))) goto function_error_1018133;
    (void)(v1131);
    gubid_bytes v1132;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\175\012", 8}), &v1132))) goto function_error_1018133;
    int64_t v1133;
    if ((gubid_error = gubid_fn_1001154(p3, v1132, &v1133))) goto function_error_1018133;
    (void)(v1133);
    int64_t v1134;
    if ((gubid_error = gubid_add(local_1018518, INT64_C(1), &v1134))) goto function_error_1018133;
    local_1018518 = v1134;
    (void)local_1018518;
    }
    loop_break_1100: ;
    gubid_bytes v1135;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\146\151\156\141\154\154\171\137", 12}), &v1135))) goto function_error_1018133;
    int64_t v1136;
    if ((gubid_error = gubid_fn_1001154(p3, v1135, &v1136))) goto function_error_1018133;
    (void)(v1136);
    gubid_text v1137;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018222, &v1137))) goto function_error_1018133;
    gubid_bytes v1138;
    if ((gubid_error = gubid_lib_3_fn_10(v1137, &v1138))) goto function_error_1018133;
    int64_t v1139;
    if ((gubid_error = gubid_fn_1001154(p3, v1138, &v1139))) goto function_error_1018133;
    (void)(v1139);
    gubid_bytes v1140;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\151\156\164\066\064\137\164\040\160\162\145\166\151\157\165\163\137", 25}), &v1140))) goto function_error_1018133;
    int64_t v1141;
    if ((gubid_error = gubid_fn_1001154(p3, v1140, &v1141))) goto function_error_1018133;
    (void)(v1141);
    gubid_text v1142;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018222, &v1142))) goto function_error_1018133;
    gubid_bytes v1143;
    if ((gubid_error = gubid_lib_3_fn_10(v1142, &v1143))) goto function_error_1018133;
    int64_t v1144;
    if ((gubid_error = gubid_fn_1001154(p3, v1143, &v1144))) goto function_error_1018133;
    (void)(v1144);
    gubid_bytes v1145;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\147\165\142\151\144\137\145\162\162\157\162\073\012\040\040\040\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\060\073\012", 37}), &v1145))) goto function_error_1018133;
    int64_t v1146;
    if ((gubid_error = gubid_fn_1001154(p3, v1145, &v1146))) goto function_error_1018133;
    (void)(v1146);
    int64_t v1147;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(3), local_1018222, &v1147))) goto function_error_1018133;
    (void)(v1147);
    int64_t v1148;
    if ((gubid_error = gubid_fn_1013615(p0, local_1018192, p2, p3, p4, p5, &v1148))) goto function_error_1018133;
    int64_t local_1018817 = v1148;
    (void)local_1018817;
    gubid_bytes v1149;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\050\166\157\151\144\051\050", 11}), &v1149))) goto function_error_1018133;
    int64_t v1150;
    if ((gubid_error = gubid_fn_1001154(p3, v1149, &v1150))) goto function_error_1018133;
    (void)(v1150);
    int64_t v1151;
    if ((gubid_error = gubid_fn_1001245(p3, local_1018817, &v1151))) goto function_error_1018133;
    (void)(v1151);
    gubid_bytes v1152;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\012\040\040\040\040\141\146\164\145\162\137\146\151\156\141\154\154\171\137", 21}), &v1152))) goto function_error_1018133;
    int64_t v1153;
    if ((gubid_error = gubid_fn_1001154(p3, v1152, &v1153))) goto function_error_1018133;
    (void)(v1153);
    gubid_text v1154;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018222, &v1154))) goto function_error_1018133;
    gubid_bytes v1155;
    if ((gubid_error = gubid_lib_3_fn_10(v1154, &v1155))) goto function_error_1018133;
    int64_t v1156;
    if ((gubid_error = gubid_fn_1001154(p3, v1155, &v1156))) goto function_error_1018133;
    (void)(v1156);
    gubid_bytes v1157;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\151\146\040\050\041\147\165\142\151\144\137\145\162\162\157\162\051\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\160\162\145\166\151\157\165\163\137", 49}), &v1157))) goto function_error_1018133;
    int64_t v1158;
    if ((gubid_error = gubid_fn_1001154(p3, v1157, &v1158))) goto function_error_1018133;
    (void)(v1158);
    gubid_text v1159;
    if ((gubid_error = gubid_lib_84_fn_6(local_1018222, &v1159))) goto function_error_1018133;
    gubid_bytes v1160;
    if ((gubid_error = gubid_lib_3_fn_10(v1159, &v1160))) goto function_error_1018133;
    int64_t v1161;
    if ((gubid_error = gubid_fn_1001154(p3, v1160, &v1161))) goto function_error_1018133;
    (void)(v1161);
    gubid_bytes v1162;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\147\165\142\151\144\137\145\162\162\157\162\051\040\147\157\164\157\040", 28}), &v1162))) goto function_error_1018133;
    int64_t v1163;
    if ((gubid_error = gubid_fn_1001154(p3, v1162, &v1163))) goto function_error_1018133;
    (void)(v1163);
    int64_t v1164;
    if ((gubid_error = gubid_fn_1004932(p3, local_1018230, local_1018238, &v1164))) goto function_error_1018133;
    (void)(v1164);
    gubid_bytes v1165;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v1165))) goto function_error_1018133;
    int64_t v1166;
    if ((gubid_error = gubid_fn_1001154(p3, v1165, &v1166))) goto function_error_1018133;
    (void)(v1166);
    int64_t v1167;
    if ((gubid_error = gubid_fn_1005204(p0, local_1018230, local_1018238, &v1167))) goto function_error_1018133;
    (void)(v1167);
    int64_t v1168;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), local_1018274, &v1168))) goto function_error_1018133;
    (void)(v1168);
    int64_t v1169;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\166", 1}), local_1018222, &v1169))) goto function_error_1018133;
    *result = v1169;
    return 0;
    function_error_1018133: return gubid_error;
}

static int64_t gubid_fn_1018927(int64_t p0, int64_t p1, gubid_text p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1018927;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v2384 = (p1 == INT64_C(0));
    if (v2384 != 0) {
    gubid_bytes v2385;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\163\143\157\160\145\137", 6}), &v2385))) goto function_error_1018927;
    int64_t v2386;
    if ((gubid_error = gubid_fn_1001154(p0, v2385, &v2386))) goto function_error_1018927;
    (void)(v2386);
    } else {
    }
    int64_t v2387 = (p1 == INT64_C(1));
    if (v2387 != 0) {
    gubid_bytes v2388;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\163\164\141\164\145\155\145\156\164\137", 10}), &v2388))) goto function_error_1018927;
    int64_t v2389;
    if ((gubid_error = gubid_fn_1001154(p0, v2388, &v2389))) goto function_error_1018927;
    (void)(v2389);
    } else {
    }
    gubid_bytes v2390;
    if ((gubid_error = gubid_lib_3_fn_10(p2, &v2390))) goto function_error_1018927;
    int64_t v2391;
    if ((gubid_error = gubid_fn_1001154(p0, v2390, &v2391))) goto function_error_1018927;
    (void)(v2391);
    gubid_text v2392;
    if ((gubid_error = gubid_lib_84_fn_6(p3, &v2392))) goto function_error_1018927;
    gubid_bytes v2393;
    if ((gubid_error = gubid_lib_3_fn_10(v2392, &v2393))) goto function_error_1018927;
    int64_t v2394;
    if ((gubid_error = gubid_fn_1001154(p0, v2393, &v2394))) goto function_error_1018927;
    (void)(v2394);
    *result = INT64_C(0);
    return 0;
    function_error_1018927: return gubid_error;
}

static int64_t gubid_fn_1019011(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1019011;
    (void)p0;
    (void)p1;
    int64_t v2411 = (p1 == 0);
    if (v2411 != 0) {
    gubid_bytes v2412;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\162\145\164\165\162\156\040\060\073", 9}), &v2412))) goto function_error_1019011;
    int64_t v2413;
    if ((gubid_error = gubid_fn_1001154(p0, v2412, &v2413))) goto function_error_1019011;
    (void)(v2413);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2414;
    if ((gubid_error = gubid_remainder(p1, INT64_C(2), &v2414))) goto function_error_1019011;
    if (v2414 != 0) {
    gubid_bytes v2415;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\157\164\157\040\154\157\157\160\137\142\162\145\141\153\137", 16}), &v2415))) goto function_error_1019011;
    int64_t v2416;
    if ((gubid_error = gubid_fn_1001154(p0, v2415, &v2416))) goto function_error_1019011;
    (void)(v2416);
    } else {
    gubid_bytes v2417;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\157\164\157\040\154\157\157\160\137\143\157\156\164\151\156\165\145\137", 19}), &v2417))) goto function_error_1019011;
    int64_t v2418;
    if ((gubid_error = gubid_fn_1001154(p0, v2417, &v2418))) goto function_error_1019011;
    (void)(v2418);
    }
    int64_t v2419;
    if ((gubid_error = gubid_subtract(p1, INT64_C(1), &v2419))) goto function_error_1019011;
    int64_t v2420;
    if ((gubid_error = gubid_divide(v2419, INT64_C(2), &v2420))) goto function_error_1019011;
    gubid_text v2421;
    if ((gubid_error = gubid_lib_84_fn_6(v2420, &v2421))) goto function_error_1019011;
    gubid_bytes v2422;
    if ((gubid_error = gubid_lib_3_fn_10(v2421, &v2422))) goto function_error_1019011;
    int64_t v2423;
    if ((gubid_error = gubid_fn_1001154(p0, v2422, &v2423))) goto function_error_1019011;
    (void)(v2423);
    gubid_bytes v2424;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073", 1}), &v2424))) goto function_error_1019011;
    int64_t v2425;
    if ((gubid_error = gubid_fn_1001154(p0, v2424, &v2425))) goto function_error_1019011;
    (void)(v2425);
    *result = INT64_C(0);
    return 0;
    function_error_1019011: return gubid_error;
}

static int64_t gubid_fn_1019114(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1019114;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    gubid_bytes v2367;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v2367))) goto function_error_1019114;
    int64_t v2368;
    if ((gubid_error = gubid_fn_1001154(p1, v2367, &v2368))) goto function_error_1019114;
    (void)(v2368);
    int64_t v2369;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v2369))) goto function_error_1019114;
    int64_t v2370 = (p3 < v2369);
    if (v2370 != 0) {
    int64_t v2371;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(144), &v2371))) goto function_error_1019114;
    int64_t local_1019177 = v2371;
    (void)local_1019177;
    int64_t v2372;
    if ((gubid_error = gubid_multiply(p2, INT64_C(1000), &v2372))) goto function_error_1019114;
    int64_t v2373;
    if ((gubid_error = gubid_add(v2372, p3, &v2373))) goto function_error_1019114;
    int64_t local_1019190 = v2373;
    (void)local_1019190;
    int64_t v2374;
    if ((gubid_error = gubid_lib_7_fn_2(local_1019177, &v2374))) goto function_error_1019114;
    int64_t local_1019196 = v2374;
    (void)local_1019196;
    int64_t local_1019199 = INT64_C(0);
    (void)local_1019199;
    if (0) goto loop_continue_2375;
    if (0) goto loop_break_2375;
    for (;;) {
    loop_continue_2375: ;
    int64_t v2376;
    if ((gubid_error = gubid_lib_7_fn_2(local_1019177, &v2376))) goto function_error_1019114;
    int64_t v2377 = (local_1019199 < v2376);
    if (v2377 == 0) break;
    int64_t v2378;
    if ((gubid_error = gubid_lib_7_fn_3(local_1019177, local_1019199, &v2378))) goto function_error_1019114;
    int64_t v2379 = (v2378 == local_1019190);
    if (v2379 != 0) {
    local_1019196 = local_1019199;
    (void)local_1019196;
    } else {
    }
    int64_t v2380;
    if ((gubid_error = gubid_add(local_1019199, INT64_C(1), &v2380))) goto function_error_1019114;
    local_1019199 = v2380;
    (void)local_1019199;
    }
    loop_break_2375: ;
    int64_t v2381;
    if ((gubid_error = gubid_lib_7_fn_2(local_1019177, &v2381))) goto function_error_1019114;
    int64_t v2382 = (local_1019196 == v2381);
    if (v2382 != 0) {
    int64_t v2383;
    if ((gubid_error = gubid_lib_7_fn_5(local_1019177, local_1019190, &v2383))) goto function_error_1019114;
    (void)(v2383);
    } else {
    }
    int64_t v2395;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(160), &v2395))) goto function_error_1019114;
    int64_t v2396;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(168), &v2396))) goto function_error_1019114;
    int64_t v2397;
    if ((gubid_error = gubid_fn_1018927(p1, v2395, ((gubid_text){(const unsigned char *)"\146\154\157\167\137", 5}), v2396, &v2397))) goto function_error_1019114;
    (void)(v2397);
    gubid_bytes v2398;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v2398))) goto function_error_1019114;
    int64_t v2399;
    if ((gubid_error = gubid_fn_1001154(p1, v2398, &v2399))) goto function_error_1019114;
    (void)(v2399);
    int64_t v2400;
    if ((gubid_error = gubid_add(local_1019196, INT64_C(1), &v2400))) goto function_error_1019114;
    gubid_text v2401;
    if ((gubid_error = gubid_lib_84_fn_6(v2400, &v2401))) goto function_error_1019114;
    gubid_bytes v2402;
    if ((gubid_error = gubid_lib_3_fn_10(v2401, &v2402))) goto function_error_1019114;
    int64_t v2403;
    if ((gubid_error = gubid_fn_1001154(p1, v2402, &v2403))) goto function_error_1019114;
    (void)(v2403);
    gubid_bytes v2404;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040\147\157\164\157\040", 7}), &v2404))) goto function_error_1019114;
    int64_t v2405;
    if ((gubid_error = gubid_fn_1001154(p1, v2404, &v2405))) goto function_error_1019114;
    (void)(v2405);
    int64_t v2406;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(160), &v2406))) goto function_error_1019114;
    int64_t v2407;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(168), &v2407))) goto function_error_1019114;
    int64_t v2408;
    if ((gubid_error = gubid_fn_1018927(p1, v2406, ((gubid_text){(const unsigned char *)"\146\151\156\151\163\150\137", 7}), v2407, &v2408))) goto function_error_1019114;
    (void)(v2408);
    gubid_bytes v2409;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2409))) goto function_error_1019114;
    int64_t v2410;
    if ((gubid_error = gubid_fn_1001154(p1, v2409, &v2410))) goto function_error_1019114;
    (void)(v2410);
    } else {
    int64_t v2426;
    if ((gubid_error = gubid_fn_1019011(p1, p2, &v2426))) goto function_error_1019114;
    (void)(v2426);
    gubid_bytes v2427;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012", 1}), &v2427))) goto function_error_1019114;
    int64_t v2428;
    if ((gubid_error = gubid_fn_1001154(p1, v2427, &v2428))) goto function_error_1019114;
    (void)(v2428);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1019114: return gubid_error;
}

static int64_t gubid_fn_1019362(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1019362;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    gubid_bytes v2703;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012\040\040\040\040", 10}), &v2703))) goto function_error_1019362;
    int64_t v2704;
    if ((gubid_error = gubid_fn_1001154(p1, v2703, &v2704))) goto function_error_1019362;
    (void)(v2704);
    int64_t v2705;
    if ((gubid_error = gubid_fn_1004932(p1, p5, p3, &v2705))) goto function_error_1019362;
    (void)(v2705);
    gubid_bytes v2706;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\151\146\040\050\147\165\142\151\144\137\145\162\162\157\162\051\040", 25}), &v2706))) goto function_error_1019362;
    int64_t v2707;
    if ((gubid_error = gubid_fn_1001154(p1, v2706, &v2707))) goto function_error_1019362;
    (void)(v2707);
    gubid_bytes v2708;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\157\164\157\040", 5}), &v2708))) goto function_error_1019362;
    int64_t v2709;
    if ((gubid_error = gubid_fn_1001154(p1, v2708, &v2709))) goto function_error_1019362;
    (void)(v2709);
    int64_t v2710;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(128), &v2710))) goto function_error_1019362;
    int64_t v2711;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(136), &v2711))) goto function_error_1019362;
    int64_t v2712;
    if ((gubid_error = gubid_fn_1004932(p1, v2710, v2711, &v2712))) goto function_error_1019362;
    (void)(v2712);
    gubid_bytes v2713;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050", 10}), &v2713))) goto function_error_1019362;
    int64_t v2714;
    if ((gubid_error = gubid_fn_1001154(p1, v2713, &v2714))) goto function_error_1019362;
    (void)(v2714);
    int64_t v2715;
    if ((gubid_error = gubid_fn_1018927(p1, p2, ((gubid_text){(const unsigned char *)"\160\162\145\166\151\157\165\163\137\145\162\162\157\162\137", 15}), p3, &v2715))) goto function_error_1019362;
    (void)(v2715);
    gubid_bytes v2716;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\040\173\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040", 18}), &v2716))) goto function_error_1019362;
    int64_t v2717;
    if ((gubid_error = gubid_fn_1001154(p1, v2716, &v2717))) goto function_error_1019362;
    (void)(v2717);
    int64_t v2718;
    if ((gubid_error = gubid_fn_1018927(p1, p2, ((gubid_text){(const unsigned char *)"\160\162\145\166\151\157\165\163\137\145\162\162\157\162\137", 15}), p3, &v2718))) goto function_error_1019362;
    (void)(v2718);
    gubid_bytes v2719;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040", 2}), &v2719))) goto function_error_1019362;
    int64_t v2720;
    if ((gubid_error = gubid_fn_1001154(p1, v2719, &v2720))) goto function_error_1019362;
    (void)(v2720);
    gubid_bytes v2721;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\157\164\157\040", 5}), &v2721))) goto function_error_1019362;
    int64_t v2722;
    if ((gubid_error = gubid_fn_1001154(p1, v2721, &v2722))) goto function_error_1019362;
    (void)(v2722);
    int64_t v2723;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(128), &v2723))) goto function_error_1019362;
    int64_t v2724;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(136), &v2724))) goto function_error_1019362;
    int64_t v2725;
    if ((gubid_error = gubid_fn_1004932(p1, v2723, v2724, &v2725))) goto function_error_1019362;
    (void)(v2725);
    gubid_bytes v2726;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\040\175\012\040\040\040\040\050\166\157\151\144\051", 14}), &v2726))) goto function_error_1019362;
    int64_t v2727;
    if ((gubid_error = gubid_fn_1001154(p1, v2726, &v2727))) goto function_error_1019362;
    (void)(v2727);
    int64_t v2728;
    if ((gubid_error = gubid_fn_1018927(p1, p2, ((gubid_text){(const unsigned char *)"\146\154\157\167\137", 5}), p3, &v2728))) goto function_error_1019362;
    (void)(v2728);
    gubid_bytes v2729;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2729))) goto function_error_1019362;
    int64_t v2730;
    if ((gubid_error = gubid_fn_1001154(p1, v2729, &v2730))) goto function_error_1019362;
    (void)(v2730);
    int64_t local_1019535 = INT64_C(0);
    (void)local_1019535;
    if (0) goto loop_continue_2731;
    if (0) goto loop_break_2731;
    for (;;) {
    loop_continue_2731: ;
    int64_t v2732;
    if ((gubid_error = gubid_lib_7_fn_2(p4, &v2732))) goto function_error_1019362;
    int64_t v2733 = (local_1019535 < v2732);
    if (v2733 == 0) break;
    int64_t v2734;
    if ((gubid_error = gubid_lib_7_fn_3(p4, local_1019535, &v2734))) goto function_error_1019362;
    int64_t local_1019567 = v2734;
    (void)local_1019567;
    gubid_bytes v2735;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050", 8}), &v2735))) goto function_error_1019362;
    int64_t v2736;
    if ((gubid_error = gubid_fn_1001154(p1, v2735, &v2736))) goto function_error_1019362;
    (void)(v2736);
    int64_t v2737;
    if ((gubid_error = gubid_fn_1018927(p1, p2, ((gubid_text){(const unsigned char *)"\146\154\157\167\137", 5}), p3, &v2737))) goto function_error_1019362;
    (void)(v2737);
    gubid_bytes v2738;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\075\040", 4}), &v2738))) goto function_error_1019362;
    int64_t v2739;
    if ((gubid_error = gubid_fn_1001154(p1, v2738, &v2739))) goto function_error_1019362;
    (void)(v2739);
    int64_t v2740;
    if ((gubid_error = gubid_add(local_1019535, INT64_C(1), &v2740))) goto function_error_1019362;
    gubid_text v2741;
    if ((gubid_error = gubid_lib_84_fn_6(v2740, &v2741))) goto function_error_1019362;
    gubid_bytes v2742;
    if ((gubid_error = gubid_lib_3_fn_10(v2741, &v2742))) goto function_error_1019362;
    int64_t v2743;
    if ((gubid_error = gubid_fn_1001154(p1, v2742, &v2743))) goto function_error_1019362;
    (void)(v2743);
    gubid_bytes v2744;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\040\173\012", 4}), &v2744))) goto function_error_1019362;
    int64_t v2745;
    if ((gubid_error = gubid_fn_1001154(p1, v2744, &v2745))) goto function_error_1019362;
    (void)(v2745);
    int64_t v2746;
    if ((gubid_error = gubid_divide(local_1019567, INT64_C(1000), &v2746))) goto function_error_1019362;
    int64_t v2747;
    if ((gubid_error = gubid_remainder(local_1019567, INT64_C(1000), &v2747))) goto function_error_1019362;
    int64_t v2748;
    if ((gubid_error = gubid_fn_1019114(p0, p1, v2746, v2747, &v2748))) goto function_error_1019362;
    (void)(v2748);
    gubid_bytes v2749;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012", 6}), &v2749))) goto function_error_1019362;
    int64_t v2750;
    if ((gubid_error = gubid_fn_1001154(p1, v2749, &v2750))) goto function_error_1019362;
    (void)(v2750);
    int64_t v2751;
    if ((gubid_error = gubid_add(local_1019535, INT64_C(1), &v2751))) goto function_error_1019362;
    local_1019535 = v2751;
    (void)local_1019535;
    }
    loop_break_2731: ;
    gubid_bytes v2752;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012", 6}), &v2752))) goto function_error_1019362;
    int64_t v2753;
    if ((gubid_error = gubid_fn_1001154(p1, v2752, &v2753))) goto function_error_1019362;
    (void)(v2753);
    int64_t v2754;
    if ((gubid_error = gubid_lib_7_fn_10(p4, &v2754))) goto function_error_1019362;
    (void)(v2754);
    *result = INT64_C(0);
    return 0;
    function_error_1019362: return gubid_error;
}

static int64_t gubid_fn_1019676(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1019676;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v879;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v879))) goto function_error_1019676;
    int64_t v880;
    if ((gubid_error = gubid_lib_7_fn_19(v879, p2, &v880))) goto function_error_1019676;
    if (v880 != 0) {
    } else {
    int64_t v881;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\166\141\162\151\141\142\154\145\040\151\163\040\157\165\164\040\157\146\040\163\143\157\160\145", 28}), &v881))) goto function_error_1019676;
    (void)(v881);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1019676: return gubid_error;
}

static int64_t gubid_fn_1019718(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1019718;
    (void)p0;
    (void)p1;
    int64_t v877;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(27), INT64_C(2), INT64_C(0), INT64_C(0), &v877))) goto function_error_1019718;
    (void)(v877);
    int64_t v878;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v878))) goto function_error_1019718;
    int64_t local_1019753 = v878;
    (void)local_1019753;
    int64_t v882;
    if ((gubid_error = gubid_fn_1019676(p0, p1, local_1019753, &v882))) goto function_error_1019718;
    (void)(v882);
    int64_t v883;
    if ((gubid_error = gubid_fn_1003527(p0, local_1019753, &v883))) goto function_error_1019718;
    int64_t v884;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(184), v883, &v884))) goto function_error_1019718;
    (void)(v884);
    int64_t v892;
    if ((gubid_error = gubid_fn_1004903(((gubid_text){(const unsigned char *)"\154\157\143\141\154\137", 6}), local_1019753, &v892))) goto function_error_1019718;
    *result = v892;
    return 0;
    function_error_1019718: return gubid_error;
}

static int64_t gubid_fn_1019785(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1019785;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    int64_t v767;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(25), INT64_C(1), INT64_C(1), INT64_C(0), &v767))) goto function_error_1019785;
    (void)(v767);
    int64_t v768;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v768))) goto function_error_1019785;
    int64_t local_1019823 = v768;
    (void)local_1019823;
    int64_t v769;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v769))) goto function_error_1019785;
    int64_t local_1019833 = v769;
    (void)local_1019833;
    int64_t v770;
    if ((gubid_error = gubid_fn_1002624(p0, local_1019823, INT64_C(24), INT64_C(2), INT64_C(0), INT64_C(0), &v770))) goto function_error_1019785;
    (void)(v770);
    int64_t v771;
    if ((gubid_error = gubid_fn_1004412(p0, local_1019823, &v771))) goto function_error_1019785;
    int64_t local_1019855 = v771;
    (void)local_1019855;
    int64_t v772;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(88), &v772))) goto function_error_1019785;
    int64_t v773;
    if ((gubid_error = gubid_lib_7_fn_19(v772, local_1019823, &v773))) goto function_error_1019785;
    int64_t v774 = (v773 == 0);
    if (v774 != 0) {
    } else {
    int64_t v775;
    if ((gubid_error = gubid_fn_1001036(local_1019823, ((gubid_text){(const unsigned char *)"\164\150\145\040\166\141\162\151\141\142\154\145\040\151\163\040\144\145\143\154\141\162\145\144\040\164\167\151\143\145", 30}), &v775))) goto function_error_1019785;
    (void)(v775);
    }
    int64_t v2290;
    if ((gubid_error = gubid_fn_1013615(p0, local_1019833, p2, p3, p4, INT64_C(0), &v2290))) goto function_error_1019785;
    int64_t local_1019898 = v2290;
    (void)local_1019898;
    int64_t v2291;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v2291))) goto function_error_1019785;
    int64_t v2292 = (v2291 == local_1019855);
    if (v2292 != 0) {
    } else {
    int64_t v2293;
    if ((gubid_error = gubid_fn_1001036(local_1019833, ((gubid_text){(const unsigned char *)"\164\150\145\040\151\156\151\164\151\141\154\040\166\141\154\165\145\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\164\171\160\145", 42}), &v2293))) goto function_error_1019785;
    (void)(v2293);
    }
    int64_t v2294;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(88), &v2294))) goto function_error_1019785;
    int64_t v2295;
    if ((gubid_error = gubid_lib_7_fn_5(v2294, local_1019823, &v2295))) goto function_error_1019785;
    (void)(v2295);
    int64_t v2296;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v2296))) goto function_error_1019785;
    int64_t v2297;
    if ((gubid_error = gubid_lib_7_fn_5(v2296, local_1019823, &v2297))) goto function_error_1019785;
    (void)(v2297);
    gubid_bytes v2298;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v2298))) goto function_error_1019785;
    int64_t v2299;
    if ((gubid_error = gubid_fn_1001154(p3, v2298, &v2299))) goto function_error_1019785;
    (void)(v2299);
    int64_t v2300;
    if ((gubid_error = gubid_fn_1003715(p3, local_1019855, &v2300))) goto function_error_1019785;
    (void)(v2300);
    gubid_bytes v2301;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040", 1}), &v2301))) goto function_error_1019785;
    int64_t v2302;
    if ((gubid_error = gubid_fn_1001154(p3, v2301, &v2302))) goto function_error_1019785;
    (void)(v2302);
    int64_t v2303;
    if ((gubid_error = gubid_fn_1004864(p3, ((gubid_text){(const unsigned char *)"\154\157\143\141\154\137", 6}), local_1019823, &v2303))) goto function_error_1019785;
    (void)(v2303);
    gubid_bytes v2304;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v2304))) goto function_error_1019785;
    int64_t v2305;
    if ((gubid_error = gubid_fn_1001154(p3, v2304, &v2305))) goto function_error_1019785;
    (void)(v2305);
    int64_t v2306;
    if ((gubid_error = gubid_fn_1001245(p3, local_1019898, &v2306))) goto function_error_1019785;
    (void)(v2306);
    gubid_bytes v2307;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2307))) goto function_error_1019785;
    int64_t v2308;
    if ((gubid_error = gubid_fn_1001154(p3, v2307, &v2308))) goto function_error_1019785;
    (void)(v2308);
    gubid_bytes v2309;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\050\166\157\151\144\051", 10}), &v2309))) goto function_error_1019785;
    int64_t v2310;
    if ((gubid_error = gubid_fn_1001154(p3, v2309, &v2310))) goto function_error_1019785;
    (void)(v2310);
    int64_t v2311;
    if ((gubid_error = gubid_fn_1004864(p3, ((gubid_text){(const unsigned char *)"\154\157\143\141\154\137", 6}), local_1019823, &v2311))) goto function_error_1019785;
    (void)(v2311);
    gubid_bytes v2312;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2312))) goto function_error_1019785;
    int64_t v2313;
    if ((gubid_error = gubid_fn_1001154(p3, v2312, &v2313))) goto function_error_1019785;
    (void)(v2313);
    *result = INT64_C(0);
    return 0;
    function_error_1019785: return gubid_error;
}

static int64_t gubid_fn_1020032(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1020032;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    int64_t v2316;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(26), INT64_C(2), INT64_C(1), INT64_C(0), &v2316))) goto function_error_1020032;
    (void)(v2316);
    int64_t v2317;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v2317))) goto function_error_1020032;
    int64_t local_1020070 = v2317;
    (void)local_1020070;
    int64_t v2318;
    if ((gubid_error = gubid_fn_1019676(p0, p1, local_1020070, &v2318))) goto function_error_1020032;
    (void)(v2318);
    int64_t v2319;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v2319))) goto function_error_1020032;
    int64_t v2320;
    if ((gubid_error = gubid_fn_1013615(p0, v2319, p2, p3, p4, INT64_C(0), &v2320))) goto function_error_1020032;
    int64_t local_1020101 = v2320;
    (void)local_1020101;
    int64_t v2321;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v2321))) goto function_error_1020032;
    int64_t v2322;
    if ((gubid_error = gubid_fn_1003527(p0, local_1020070, &v2322))) goto function_error_1020032;
    int64_t v2323 = (v2321 == v2322);
    if (v2323 != 0) {
    } else {
    int64_t v2324;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\166\141\154\165\145\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\164\171\160\145", 34}), &v2324))) goto function_error_1020032;
    (void)(v2324);
    }
    gubid_bytes v2325;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v2325))) goto function_error_1020032;
    int64_t v2326;
    if ((gubid_error = gubid_fn_1001154(p3, v2325, &v2326))) goto function_error_1020032;
    (void)(v2326);
    int64_t v2327;
    if ((gubid_error = gubid_fn_1004864(p3, ((gubid_text){(const unsigned char *)"\154\157\143\141\154\137", 6}), local_1020070, &v2327))) goto function_error_1020032;
    (void)(v2327);
    gubid_bytes v2328;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040", 3}), &v2328))) goto function_error_1020032;
    int64_t v2329;
    if ((gubid_error = gubid_fn_1001154(p3, v2328, &v2329))) goto function_error_1020032;
    (void)(v2329);
    int64_t v2330;
    if ((gubid_error = gubid_fn_1001245(p3, local_1020101, &v2330))) goto function_error_1020032;
    (void)(v2330);
    gubid_bytes v2331;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2331))) goto function_error_1020032;
    int64_t v2332;
    if ((gubid_error = gubid_fn_1001154(p3, v2331, &v2332))) goto function_error_1020032;
    (void)(v2332);
    gubid_bytes v2333;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\050\166\157\151\144\051", 10}), &v2333))) goto function_error_1020032;
    int64_t v2334;
    if ((gubid_error = gubid_fn_1001154(p3, v2333, &v2334))) goto function_error_1020032;
    (void)(v2334);
    int64_t v2335;
    if ((gubid_error = gubid_fn_1004864(p3, ((gubid_text){(const unsigned char *)"\154\157\143\141\154\137", 6}), local_1020070, &v2335))) goto function_error_1020032;
    (void)(v2335);
    gubid_bytes v2336;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2336))) goto function_error_1020032;
    int64_t v2337;
    if ((gubid_error = gubid_fn_1001154(p3, v2336, &v2337))) goto function_error_1020032;
    (void)(v2337);
    *result = INT64_C(0);
    return 0;
    function_error_1020032: return gubid_error;
}

static int64_t gubid_fn_1020203(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t p9, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1020203;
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
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\142\154\157\143\153\040\156\145\163\164\151\156\147\040\145\170\143\145\145\144\163\040\164\150\145\040\154\151\155\151\164\040\157\146\040\061\060\060", 38}), &v748))) goto function_error_1020203;
    (void)(v748);
    }
    int64_t v749;
    if ((gubid_error = gubid_fn_1002764(p0, p1, INT64_C(4), &v749))) goto function_error_1020203;
    int64_t local_1020251 = v749;
    (void)local_1020251;
    if (p8 != 0) {
    int64_t v750 = (INT64_C(0) < local_1020251);
    if (v750 != 0) {
    } else {
    int64_t v751;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\146\165\156\143\164\151\157\156\040\142\157\144\171\040\151\163\040\145\155\160\164\171", 26}), &v751))) goto function_error_1020203;
    (void)(v751);
    }
    int64_t v752 = (local_1020251 == INT64_C(1));
    int64_t v753 = (v752 == 0);
    if (v753 != 0) {
    int64_t v754;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(5), &v754))) goto function_error_1020203;
    (void)(v754);
    } else {
    }
    int64_t v755;
    if ((gubid_error = gubid_subtract(local_1020251, INT64_C(1), &v755))) goto function_error_1020203;
    int64_t v756;
    if ((gubid_error = gubid_fn_1001665(p0, p1, v755, &v756))) goto function_error_1020203;
    int64_t local_1020317 = v756;
    (void)local_1020317;
    int64_t v757;
    if ((gubid_error = gubid_fn_1002624(p0, local_1020317, INT64_C(14), INT64_C(2), INT64_C(1), INT64_C(0), &v757))) goto function_error_1020203;
    (void)(v757);
    int64_t v758;
    if ((gubid_error = gubid_fn_1001665(p0, local_1020317, INT64_C(0), &v758))) goto function_error_1020203;
    int64_t v759 = (v758 == p5);
    if (v759 != 0) {
    } else {
    int64_t v760;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\142\154\157\143\153\040\155\165\163\164\040\145\156\144\040\167\151\164\150\040\151\164\163\040\146\165\156\143\164\151\157\156\047\163\040\162\145\164\165\162\156", 45}), &v760))) goto function_error_1020203;
    (void)(v760);
    }
    } else {
    }
    int64_t v761;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v761))) goto function_error_1020203;
    int64_t v762;
    if ((gubid_error = gubid_lib_7_fn_2(v761, &v762))) goto function_error_1020203;
    int64_t local_1020368 = v762;
    (void)local_1020368;
    int64_t local_1020371 = INT64_C(0);
    (void)local_1020371;
    if (0) goto loop_continue_763;
    if (0) goto loop_break_763;
    for (;;) {
    loop_continue_763: ;
    int64_t v764 = (local_1020371 < local_1020251);
    if (v764 == 0) break;
    int64_t v2887;
    if ((gubid_error = gubid_fn_1001665(p0, p1, local_1020371, &v2887))) goto function_error_1020203;
    int64_t v2888;
    if ((gubid_error = gubid_fn_1023182(p0, v2887, p2, p3, p4, p5, p6, p7, &v2888))) goto function_error_1020203;
    (void)(v2888);
    int64_t v2889;
    if ((gubid_error = gubid_add(local_1020371, INT64_C(1), &v2889))) goto function_error_1020203;
    local_1020371 = v2889;
    (void)local_1020371;
    }
    loop_break_763: ;
    int64_t v2890 = (p9 == 0);
    if (v2890 != 0) {
    int64_t v2891;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v2891))) goto function_error_1020203;
    int64_t v2892;
    if ((gubid_error = gubid_lib_7_fn_7(v2891, local_1020368, &v2892))) goto function_error_1020203;
    (void)(v2892);
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1020203: return gubid_error;
}

static int64_t gubid_fn_1020452(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1020452;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v1596;
    if ((gubid_error = gubid_fn_1002624(p0, p3, INT64_C(5), INT64_C(0), INT64_C(0), INT64_C(0), &v1596))) goto function_error_1020452;
    (void)(v1596);
    int64_t v1597;
    if ((gubid_error = gubid_fn_1001665(p0, p1, p2, &v1597))) goto function_error_1020452;
    int64_t local_1020489 = v1597;
    (void)local_1020489;
    int64_t v1598;
    if ((gubid_error = gubid_fn_1002624(p0, local_1020489, INT64_C(6), INT64_C(2), INT64_C(1), INT64_C(0), &v1598))) goto function_error_1020452;
    (void)(v1598);
    int64_t v1599;
    if ((gubid_error = gubid_fn_1001665(p0, local_1020489, INT64_C(0), &v1599))) goto function_error_1020452;
    int64_t v1600 = (v1599 == p3);
    if (v1600 != 0) {
    } else {
    int64_t v1601;
    if ((gubid_error = gubid_fn_1001036(local_1020489, ((gubid_text){(const unsigned char *)"\164\150\145\040\141\162\147\165\155\145\156\164\040\162\145\146\145\162\163\040\164\157\040\164\150\145\040\167\162\157\156\147\040\144\145\146\151\156\151\164\151\157\156", 43}), &v1601))) goto function_error_1020452;
    (void)(v1601);
    }
    int64_t v1602;
    if ((gubid_error = gubid_fn_1001665(p0, local_1020489, INT64_C(1), &v1602))) goto function_error_1020452;
    *result = v1602;
    return 0;
    function_error_1020452: return gubid_error;
}

static int64_t gubid_fn_1020542(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1020542;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v1591;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(2), INT64_C(0), INT64_C(0), INT64_C(0), &v1591))) goto function_error_1020542;
    (void)(v1591);
    int64_t v1592;
    if ((gubid_error = gubid_fn_1002764(p0, p2, INT64_C(8), &v1592))) goto function_error_1020542;
    int64_t v1593 = (v1592 == p3);
    if (v1593 != 0) {
    } else {
    int64_t v1594;
    if ((gubid_error = gubid_fn_1001036(p2, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\141\162\147\165\155\145\156\164\040\143\157\165\156\164", 24}), &v1594))) goto function_error_1020542;
    (void)(v1594);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1020542: return gubid_error;
}

static int64_t gubid_fn_1020601(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1020601;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    int64_t v2455;
    if ((gubid_error = gubid_fn_1020542(p0, p1, p2, INT64_C(3), &v2455))) goto function_error_1020601;
    (void)(v2455);
    int64_t v2456;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(0), INT64_C(20), &v2456))) goto function_error_1020601;
    int64_t local_1020641 = v2456;
    (void)local_1020641;
    int64_t v2457;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(1), INT64_C(21), &v2457))) goto function_error_1020601;
    int64_t local_1020653 = v2457;
    (void)local_1020653;
    int64_t v2458;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(2), INT64_C(22), &v2458))) goto function_error_1020601;
    int64_t local_1020665 = v2458;
    (void)local_1020665;
    int64_t v2459;
    if ((gubid_error = gubid_fn_1013615(p0, local_1020641, p3, p4, p5, INT64_C(0), &v2459))) goto function_error_1020601;
    int64_t local_1020681 = v2459;
    (void)local_1020681;
    int64_t v2460;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v2460))) goto function_error_1020601;
    int64_t v2461 = (v2460 == INT64_C(1));
    if (v2461 != 0) {
    } else {
    int64_t v2462;
    if ((gubid_error = gubid_fn_1001036(local_1020641, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\157\156\144\151\164\151\157\156\040\155\165\163\164\040\142\145\040\151\156\164\066\064", 27}), &v2462))) goto function_error_1020601;
    (void)(v2462);
    }
    gubid_bytes v2463;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050", 8}), &v2463))) goto function_error_1020601;
    int64_t v2464;
    if ((gubid_error = gubid_fn_1001154(p4, v2463, &v2464))) goto function_error_1020601;
    (void)(v2464);
    int64_t v2465;
    if ((gubid_error = gubid_fn_1001245(p4, local_1020681, &v2465))) goto function_error_1020601;
    (void)(v2465);
    gubid_bytes v2466;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\041\075\040\060\051\040\173\012", 9}), &v2466))) goto function_error_1020601;
    int64_t v2467;
    if ((gubid_error = gubid_fn_1001154(p4, v2466, &v2467))) goto function_error_1020601;
    (void)(v2467);
    int64_t v2468;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2468))) goto function_error_1020601;
    int64_t v2469;
    if ((gubid_error = gubid_fn_1020203(p0, local_1020653, p3, p4, p5, p6, p7, v2468, INT64_C(0), INT64_C(0), &v2469))) goto function_error_1020601;
    (void)(v2469);
    gubid_bytes v2470;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\040\145\154\163\145\040\173\012", 13}), &v2470))) goto function_error_1020601;
    int64_t v2471;
    if ((gubid_error = gubid_fn_1001154(p4, v2470, &v2471))) goto function_error_1020601;
    (void)(v2471);
    int64_t v2472;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2472))) goto function_error_1020601;
    int64_t v2473;
    if ((gubid_error = gubid_fn_1020203(p0, local_1020665, p3, p4, p5, p6, p7, v2472, INT64_C(0), INT64_C(0), &v2473))) goto function_error_1020601;
    (void)(v2473);
    gubid_bytes v2474;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012", 6}), &v2474))) goto function_error_1020601;
    int64_t v2475;
    if ((gubid_error = gubid_fn_1001154(p4, v2474, &v2475))) goto function_error_1020601;
    (void)(v2475);
    *result = INT64_C(0);
    return 0;
    function_error_1020601: return gubid_error;
}

static int64_t gubid_fn_1020807(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1020807;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v2483 = (p1 == p2);
    int64_t v2484 = (v2483 == 0);
    int64_t v2485 = (v2484 != 0);
    if (v2485) {
    int64_t v2486 = (p1 == p3);
    int64_t v2487 = (v2486 == 0);
    v2485 = (v2487 != 0);
    }
    if (v2485 != 0) {
    } else {
    int64_t v2488;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\154\157\157\160\040\146\165\156\143\164\151\157\156\163\040\155\165\163\164\040\142\145\040\144\151\163\164\151\156\143\164", 31}), &v2488))) goto function_error_1020807;
    (void)(v2488);
    }
    int64_t v2489;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(96), &v2489))) goto function_error_1020807;
    int64_t v2490 = (p1 == v2489);
    int64_t v2491 = (v2490 == 0);
    int64_t v2492 = (v2491 != 0);
    if (v2492) {
    int64_t v2493;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(104), &v2493))) goto function_error_1020807;
    int64_t v2494 = (p1 == v2493);
    int64_t v2495 = (v2494 == 0);
    v2492 = (v2495 != 0);
    }
    if (v2492 != 0) {
    } else {
    int64_t v2496;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\154\157\157\160\040\146\165\156\143\164\151\157\156\163\040\155\165\163\164\040\142\145\040\144\151\163\164\151\156\143\164", 31}), &v2496))) goto function_error_1020807;
    (void)(v2496);
    }
    int64_t v2497;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(12), INT64_C(1), INT64_C(0), INT64_C(0), &v2497))) goto function_error_1020807;
    (void)(v2497);
    int64_t v2498;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v2498))) goto function_error_1020807;
    int64_t v2499;
    if ((gubid_error = gubid_fn_1004734(p0, v2498, INT64_C(0), &v2499))) goto function_error_1020807;
    int64_t local_1020931 = v2499;
    (void)local_1020931;
    int64_t v2500;
    if ((gubid_error = gubid_fn_1001623(p0, local_1020931, &v2500))) goto function_error_1020807;
    int64_t v2501 = (v2500 == INT64_C(0));
    if (v2501 != 0) {
    } else {
    int64_t v2502;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\163\151\147\156\141\164\165\162\145", 21}), &v2502))) goto function_error_1020807;
    (void)(v2502);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1020807: return gubid_error;
}

static int64_t gubid_fn_1020961(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1020961;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    int64_t v2523;
    if ((gubid_error = gubid_fn_1013615(p0, p1, p2, p3, p4, INT64_C(0), &v2523))) goto function_error_1020961;
    int64_t local_1020991 = v2523;
    (void)local_1020991;
    int64_t v2524;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(184), &v2524))) goto function_error_1020961;
    int64_t v2525 = (v2524 == INT64_C(1));
    if (v2525 != 0) {
    } else {
    int64_t v2526;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\157\156\144\151\164\151\157\156\040\155\165\163\164\040\142\145\040\151\156\164\066\064", 27}), &v2526))) goto function_error_1020961;
    (void)(v2526);
    }
    gubid_bytes v2527;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050", 8}), &v2527))) goto function_error_1020961;
    int64_t v2528;
    if ((gubid_error = gubid_fn_1001154(p3, v2527, &v2528))) goto function_error_1020961;
    (void)(v2528);
    int64_t v2529;
    if ((gubid_error = gubid_fn_1001245(p3, local_1020991, &v2529))) goto function_error_1020961;
    (void)(v2529);
    gubid_bytes v2530;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\075\040\060\051\040\142\162\145\141\153\073\012", 14}), &v2530))) goto function_error_1020961;
    int64_t v2531;
    if ((gubid_error = gubid_fn_1001154(p3, v2530, &v2531))) goto function_error_1020961;
    (void)(v2531);
    *result = INT64_C(0);
    return 0;
    function_error_1020961: return gubid_error;
}

static int64_t gubid_fn_1021045(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1021045;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    int64_t v2478;
    if ((gubid_error = gubid_fn_1020542(p0, p1, p2, INT64_C(4), &v2478))) goto function_error_1021045;
    (void)(v2478);
    int64_t v2479;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(0), INT64_C(24), &v2479))) goto function_error_1021045;
    int64_t local_1021085 = v2479;
    (void)local_1021085;
    int64_t v2480;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(1), INT64_C(25), &v2480))) goto function_error_1021045;
    int64_t local_1021097 = v2480;
    (void)local_1021097;
    int64_t v2481;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(2), INT64_C(32), &v2481))) goto function_error_1021045;
    int64_t local_1021109 = v2481;
    (void)local_1021109;
    int64_t v2482;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(3), INT64_C(33), &v2482))) goto function_error_1021045;
    int64_t local_1021121 = v2482;
    (void)local_1021121;
    int64_t v2503;
    if ((gubid_error = gubid_fn_1020807(p0, local_1021109, local_1021121, p6, &v2503))) goto function_error_1021045;
    (void)(v2503);
    int64_t v2504;
    if ((gubid_error = gubid_fn_1020807(p0, local_1021121, local_1021109, p6, &v2504))) goto function_error_1021045;
    (void)(v2504);
    int64_t v2505;
    if ((gubid_error = gubid_fn_1004827(p0, &v2505))) goto function_error_1021045;
    int64_t local_1021147 = v2505;
    (void)local_1021147;
    gubid_bytes v2506;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\154\157\157\160\137\143\157\156\164\151\156\165\145\137", 30}), &v2506))) goto function_error_1021045;
    int64_t v2507;
    if ((gubid_error = gubid_fn_1001154(p4, v2506, &v2507))) goto function_error_1021045;
    (void)(v2507);
    gubid_text v2508;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021147, &v2508))) goto function_error_1021045;
    gubid_bytes v2509;
    if ((gubid_error = gubid_lib_3_fn_10(v2508, &v2509))) goto function_error_1021045;
    int64_t v2510;
    if ((gubid_error = gubid_fn_1001154(p4, v2509, &v2510))) goto function_error_1021045;
    (void)(v2510);
    gubid_bytes v2511;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\154\157\157\160\137\142\162\145\141\153\137", 29}), &v2511))) goto function_error_1021045;
    int64_t v2512;
    if ((gubid_error = gubid_fn_1001154(p4, v2511, &v2512))) goto function_error_1021045;
    (void)(v2512);
    gubid_text v2513;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021147, &v2513))) goto function_error_1021045;
    gubid_bytes v2514;
    if ((gubid_error = gubid_lib_3_fn_10(v2513, &v2514))) goto function_error_1021045;
    int64_t v2515;
    if ((gubid_error = gubid_fn_1001154(p4, v2514, &v2515))) goto function_error_1021045;
    (void)(v2515);
    gubid_bytes v2516;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\146\157\162\040\050\073\073\051\040\173\012\040\040\040\040\154\157\157\160\137\143\157\156\164\151\156\165\145\137", 35}), &v2516))) goto function_error_1021045;
    int64_t v2517;
    if ((gubid_error = gubid_fn_1001154(p4, v2516, &v2517))) goto function_error_1021045;
    (void)(v2517);
    gubid_text v2518;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021147, &v2518))) goto function_error_1021045;
    gubid_bytes v2519;
    if ((gubid_error = gubid_lib_3_fn_10(v2518, &v2519))) goto function_error_1021045;
    int64_t v2520;
    if ((gubid_error = gubid_fn_1001154(p4, v2519, &v2520))) goto function_error_1021045;
    (void)(v2520);
    gubid_bytes v2521;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012", 4}), &v2521))) goto function_error_1021045;
    int64_t v2522;
    if ((gubid_error = gubid_fn_1001154(p4, v2521, &v2522))) goto function_error_1021045;
    (void)(v2522);
    int64_t v2532;
    if ((gubid_error = gubid_fn_1020961(p0, local_1021085, p3, p4, p5, &v2532))) goto function_error_1021045;
    (void)(v2532);
    int64_t v2533;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(96), &v2533))) goto function_error_1021045;
    int64_t local_1021239 = v2533;
    (void)local_1021239;
    int64_t v2534;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(104), &v2534))) goto function_error_1021045;
    int64_t local_1021247 = v2534;
    (void)local_1021247;
    int64_t v2535;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(112), &v2535))) goto function_error_1021045;
    int64_t local_1021255 = v2535;
    (void)local_1021255;
    int64_t v2536;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(120), &v2536))) goto function_error_1021045;
    int64_t local_1021263 = v2536;
    (void)local_1021263;
    int64_t v2537;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(96), local_1021109, &v2537))) goto function_error_1021045;
    (void)(v2537);
    int64_t v2538;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(104), local_1021121, &v2538))) goto function_error_1021045;
    (void)(v2538);
    int64_t v2539;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(112), local_1021147, &v2539))) goto function_error_1021045;
    (void)(v2539);
    int64_t v2540;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v2540))) goto function_error_1021045;
    int64_t v2541;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(120), v2540, &v2541))) goto function_error_1021045;
    (void)(v2541);
    int64_t v2542;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2542))) goto function_error_1021045;
    int64_t v2543;
    if ((gubid_error = gubid_fn_1020203(p0, local_1021097, p3, p4, p5, p6, p7, v2542, INT64_C(0), INT64_C(0), &v2543))) goto function_error_1021045;
    (void)(v2543);
    int64_t v2544;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(96), local_1021239, &v2544))) goto function_error_1021045;
    (void)(v2544);
    int64_t v2545;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(104), local_1021247, &v2545))) goto function_error_1021045;
    (void)(v2545);
    int64_t v2546;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(112), local_1021255, &v2546))) goto function_error_1021045;
    (void)(v2546);
    int64_t v2547;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(120), local_1021263, &v2547))) goto function_error_1021045;
    (void)(v2547);
    gubid_bytes v2548;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012\040\040\040\040\154\157\157\160\137\142\162\145\141\153\137", 21}), &v2548))) goto function_error_1021045;
    int64_t v2549;
    if ((gubid_error = gubid_fn_1001154(p4, v2548, &v2549))) goto function_error_1021045;
    (void)(v2549);
    gubid_text v2550;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021147, &v2550))) goto function_error_1021045;
    gubid_bytes v2551;
    if ((gubid_error = gubid_lib_3_fn_10(v2550, &v2551))) goto function_error_1021045;
    int64_t v2552;
    if ((gubid_error = gubid_fn_1001154(p4, v2551, &v2552))) goto function_error_1021045;
    (void)(v2552);
    gubid_bytes v2553;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012", 4}), &v2553))) goto function_error_1021045;
    int64_t v2554;
    if ((gubid_error = gubid_fn_1001154(p4, v2553, &v2554))) goto function_error_1021045;
    (void)(v2554);
    *result = INT64_C(0);
    return 0;
    function_error_1021045: return gubid_error;
}

static int64_t gubid_fn_1021395(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1021395;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    int64_t v2557;
    if ((gubid_error = gubid_fn_1020542(p0, p1, p2, INT64_C(6), &v2557))) goto function_error_1021395;
    (void)(v2557);
    int64_t v2558;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(0), INT64_C(67), &v2558))) goto function_error_1021395;
    int64_t local_1021435 = v2558;
    (void)local_1021435;
    int64_t v2559;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(1), INT64_C(68), &v2559))) goto function_error_1021395;
    int64_t local_1021447 = v2559;
    (void)local_1021447;
    int64_t v2560;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(2), INT64_C(69), &v2560))) goto function_error_1021395;
    int64_t local_1021459 = v2560;
    (void)local_1021459;
    int64_t v2561;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(3), INT64_C(70), &v2561))) goto function_error_1021395;
    int64_t local_1021471 = v2561;
    (void)local_1021471;
    int64_t v2562;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(4), INT64_C(71), &v2562))) goto function_error_1021395;
    int64_t local_1021483 = v2562;
    (void)local_1021483;
    int64_t v2563;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(5), INT64_C(72), &v2563))) goto function_error_1021395;
    int64_t local_1021495 = v2563;
    (void)local_1021495;
    int64_t v2564;
    if ((gubid_error = gubid_fn_1020807(p0, local_1021483, local_1021495, p6, &v2564))) goto function_error_1021395;
    (void)(v2564);
    int64_t v2565;
    if ((gubid_error = gubid_fn_1020807(p0, local_1021495, local_1021483, p6, &v2565))) goto function_error_1021395;
    (void)(v2565);
    int64_t v2566;
    if ((gubid_error = gubid_fn_1004827(p0, &v2566))) goto function_error_1021395;
    int64_t local_1021521 = v2566;
    (void)local_1021521;
    gubid_bytes v2567;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\173\012", 6}), &v2567))) goto function_error_1021395;
    int64_t v2568;
    if ((gubid_error = gubid_fn_1001154(p4, v2567, &v2568))) goto function_error_1021395;
    (void)(v2568);
    int64_t v2569;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v2569))) goto function_error_1021395;
    int64_t v2570;
    if ((gubid_error = gubid_lib_7_fn_2(v2569, &v2570))) goto function_error_1021395;
    int64_t local_1021541 = v2570;
    (void)local_1021541;
    int64_t v2571;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2571))) goto function_error_1021395;
    int64_t v2572;
    if ((gubid_error = gubid_fn_1020203(p0, local_1021435, p3, p4, p5, p6, p7, v2571, INT64_C(0), INT64_C(1), &v2572))) goto function_error_1021395;
    (void)(v2572);
    gubid_bytes v2573;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\154\157\157\160\137\143\157\156\164\151\156\165\145\137", 30}), &v2573))) goto function_error_1021395;
    int64_t v2574;
    if ((gubid_error = gubid_fn_1001154(p4, v2573, &v2574))) goto function_error_1021395;
    (void)(v2574);
    gubid_text v2575;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021521, &v2575))) goto function_error_1021395;
    gubid_bytes v2576;
    if ((gubid_error = gubid_lib_3_fn_10(v2575, &v2576))) goto function_error_1021395;
    int64_t v2577;
    if ((gubid_error = gubid_fn_1001154(p4, v2576, &v2577))) goto function_error_1021395;
    (void)(v2577);
    gubid_bytes v2578;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\154\157\157\160\137\142\162\145\141\153\137", 29}), &v2578))) goto function_error_1021395;
    int64_t v2579;
    if ((gubid_error = gubid_fn_1001154(p4, v2578, &v2579))) goto function_error_1021395;
    (void)(v2579);
    gubid_text v2580;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021521, &v2580))) goto function_error_1021395;
    gubid_bytes v2581;
    if ((gubid_error = gubid_lib_3_fn_10(v2580, &v2581))) goto function_error_1021395;
    int64_t v2582;
    if ((gubid_error = gubid_fn_1001154(p4, v2581, &v2582))) goto function_error_1021395;
    (void)(v2582);
    gubid_bytes v2583;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\146\157\162\040\050\073\073\051\040\173\012", 17}), &v2583))) goto function_error_1021395;
    int64_t v2584;
    if ((gubid_error = gubid_fn_1001154(p4, v2583, &v2584))) goto function_error_1021395;
    (void)(v2584);
    int64_t v2585;
    if ((gubid_error = gubid_fn_1020961(p0, local_1021459, p3, p4, p5, &v2585))) goto function_error_1021395;
    (void)(v2585);
    int64_t v2586;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(96), &v2586))) goto function_error_1021395;
    int64_t local_1021639 = v2586;
    (void)local_1021639;
    int64_t v2587;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(104), &v2587))) goto function_error_1021395;
    int64_t local_1021647 = v2587;
    (void)local_1021647;
    int64_t v2588;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(112), &v2588))) goto function_error_1021395;
    int64_t local_1021655 = v2588;
    (void)local_1021655;
    int64_t v2589;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(120), &v2589))) goto function_error_1021395;
    int64_t local_1021663 = v2589;
    (void)local_1021663;
    int64_t v2590;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(96), local_1021483, &v2590))) goto function_error_1021395;
    (void)(v2590);
    int64_t v2591;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(104), local_1021495, &v2591))) goto function_error_1021395;
    (void)(v2591);
    int64_t v2592;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(112), local_1021521, &v2592))) goto function_error_1021395;
    (void)(v2592);
    int64_t v2593;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v2593))) goto function_error_1021395;
    int64_t v2594;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(120), v2593, &v2594))) goto function_error_1021395;
    (void)(v2594);
    int64_t v2595;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2595))) goto function_error_1021395;
    int64_t v2596;
    if ((gubid_error = gubid_fn_1020203(p0, local_1021471, p3, p4, p5, p6, p7, v2595, INT64_C(0), INT64_C(0), &v2596))) goto function_error_1021395;
    (void)(v2596);
    int64_t v2597;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(96), INT64_C(0), &v2597))) goto function_error_1021395;
    (void)(v2597);
    int64_t v2598;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(104), INT64_C(0), &v2598))) goto function_error_1021395;
    (void)(v2598);
    gubid_bytes v2599;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\154\157\157\160\137\143\157\156\164\151\156\165\145\137", 18}), &v2599))) goto function_error_1021395;
    int64_t v2600;
    if ((gubid_error = gubid_fn_1001154(p4, v2599, &v2600))) goto function_error_1021395;
    (void)(v2600);
    gubid_text v2601;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021521, &v2601))) goto function_error_1021395;
    gubid_bytes v2602;
    if ((gubid_error = gubid_lib_3_fn_10(v2601, &v2602))) goto function_error_1021395;
    int64_t v2603;
    if ((gubid_error = gubid_fn_1001154(p4, v2602, &v2603))) goto function_error_1021395;
    (void)(v2603);
    gubid_bytes v2604;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012", 4}), &v2604))) goto function_error_1021395;
    int64_t v2605;
    if ((gubid_error = gubid_fn_1001154(p4, v2604, &v2605))) goto function_error_1021395;
    (void)(v2605);
    int64_t v2606;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2606))) goto function_error_1021395;
    int64_t v2607;
    if ((gubid_error = gubid_fn_1020203(p0, local_1021447, p3, p4, p5, p6, p7, v2606, INT64_C(0), INT64_C(0), &v2607))) goto function_error_1021395;
    (void)(v2607);
    int64_t v2608;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(96), local_1021639, &v2608))) goto function_error_1021395;
    (void)(v2608);
    int64_t v2609;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(104), local_1021647, &v2609))) goto function_error_1021395;
    (void)(v2609);
    int64_t v2610;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(112), local_1021655, &v2610))) goto function_error_1021395;
    (void)(v2610);
    int64_t v2611;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(120), local_1021663, &v2611))) goto function_error_1021395;
    (void)(v2611);
    gubid_bytes v2612;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012\040\040\040\040\154\157\157\160\137\142\162\145\141\153\137", 21}), &v2612))) goto function_error_1021395;
    int64_t v2613;
    if ((gubid_error = gubid_fn_1001154(p4, v2612, &v2613))) goto function_error_1021395;
    (void)(v2613);
    gubid_text v2614;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021521, &v2614))) goto function_error_1021395;
    gubid_bytes v2615;
    if ((gubid_error = gubid_lib_3_fn_10(v2614, &v2615))) goto function_error_1021395;
    int64_t v2616;
    if ((gubid_error = gubid_fn_1001154(p4, v2615, &v2616))) goto function_error_1021395;
    (void)(v2616);
    gubid_bytes v2617;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\175\012", 10}), &v2617))) goto function_error_1021395;
    int64_t v2618;
    if ((gubid_error = gubid_fn_1001154(p4, v2617, &v2618))) goto function_error_1021395;
    (void)(v2618);
    int64_t v2619;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v2619))) goto function_error_1021395;
    int64_t v2620;
    if ((gubid_error = gubid_lib_7_fn_7(v2619, local_1021541, &v2620))) goto function_error_1021395;
    (void)(v2620);
    *result = INT64_C(0);
    return 0;
    function_error_1021395: return gubid_error;
}

static int64_t gubid_fn_1021879(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1021879;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    int64_t v2623;
    if ((gubid_error = gubid_fn_1020542(p0, p1, p2, INT64_C(2), &v2623))) goto function_error_1021879;
    (void)(v2623);
    int64_t v2624;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(0), INT64_C(47), &v2624))) goto function_error_1021879;
    int64_t local_1021919 = v2624;
    (void)local_1021919;
    int64_t v2625;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(1), INT64_C(48), &v2625))) goto function_error_1021879;
    int64_t local_1021931 = v2625;
    (void)local_1021931;
    int64_t v2626;
    if ((gubid_error = gubid_fn_1004827(p0, &v2626))) goto function_error_1021879;
    int64_t local_1021937 = v2626;
    (void)local_1021937;
    int64_t v2627;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(128), &v2627))) goto function_error_1021879;
    int64_t local_1021945 = v2627;
    (void)local_1021945;
    int64_t v2628;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(136), &v2628))) goto function_error_1021879;
    int64_t local_1021953 = v2628;
    (void)local_1021953;
    int64_t v2629;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(144), &v2629))) goto function_error_1021879;
    int64_t local_1021961 = v2629;
    (void)local_1021961;
    int64_t v2630;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v2630))) goto function_error_1021879;
    int64_t local_1021969 = v2630;
    (void)local_1021969;
    int64_t v2631;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(160), &v2631))) goto function_error_1021879;
    int64_t local_1021977 = v2631;
    (void)local_1021977;
    int64_t v2632;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(168), &v2632))) goto function_error_1021879;
    int64_t local_1021985 = v2632;
    (void)local_1021985;
    int64_t v2633;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v2633))) goto function_error_1021879;
    int64_t local_1021991 = v2633;
    (void)local_1021991;
    int64_t v2634;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(144), local_1021991, &v2634))) goto function_error_1021879;
    (void)(v2634);
    int64_t v2635;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v2635))) goto function_error_1021879;
    int64_t v2636;
    if ((gubid_error = gubid_add(v2635, INT64_C(1), &v2636))) goto function_error_1021879;
    int64_t v2637;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(152), v2636, &v2637))) goto function_error_1021879;
    (void)(v2637);
    int64_t v2638;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(160), INT64_C(0), &v2638))) goto function_error_1021879;
    (void)(v2638);
    int64_t v2639;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(168), local_1021937, &v2639))) goto function_error_1021879;
    (void)(v2639);
    gubid_bytes v2640;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\173\012\040\040\040\040\151\156\164\066\064\137\164\040\163\143\157\160\145\137\160\162\145\166\151\157\165\163\137\145\162\162\157\162\137", 39}), &v2640))) goto function_error_1021879;
    int64_t v2641;
    if ((gubid_error = gubid_fn_1001154(p4, v2640, &v2641))) goto function_error_1021879;
    (void)(v2641);
    gubid_text v2642;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021937, &v2642))) goto function_error_1021879;
    gubid_bytes v2643;
    if ((gubid_error = gubid_lib_3_fn_10(v2642, &v2643))) goto function_error_1021879;
    int64_t v2644;
    if ((gubid_error = gubid_fn_1001154(p4, v2643, &v2644))) goto function_error_1021879;
    (void)(v2644);
    gubid_bytes v2645;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\060\073\040\151\156\164\040\163\143\157\160\145\137\146\154\157\167\137", 21}), &v2645))) goto function_error_1021879;
    int64_t v2646;
    if ((gubid_error = gubid_fn_1001154(p4, v2645, &v2646))) goto function_error_1021879;
    (void)(v2646);
    gubid_text v2647;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021937, &v2647))) goto function_error_1021879;
    gubid_bytes v2648;
    if ((gubid_error = gubid_lib_3_fn_10(v2647, &v2648))) goto function_error_1021879;
    int64_t v2649;
    if ((gubid_error = gubid_fn_1001154(p4, v2648, &v2649))) goto function_error_1021879;
    (void)(v2649);
    gubid_bytes v2650;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\060\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\163\143\157\160\145\137\142\157\144\171\137\145\162\162\157\162\137", 39}), &v2650))) goto function_error_1021879;
    int64_t v2651;
    if ((gubid_error = gubid_fn_1001154(p4, v2650, &v2651))) goto function_error_1021879;
    (void)(v2651);
    gubid_text v2652;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021937, &v2652))) goto function_error_1021879;
    gubid_bytes v2653;
    if ((gubid_error = gubid_lib_3_fn_10(v2652, &v2653))) goto function_error_1021879;
    int64_t v2654;
    if ((gubid_error = gubid_fn_1001154(p4, v2653, &v2654))) goto function_error_1021879;
    (void)(v2654);
    gubid_bytes v2655;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\163\143\157\160\145\137\146\151\156\151\163\150\137", 31}), &v2655))) goto function_error_1021879;
    int64_t v2656;
    if ((gubid_error = gubid_fn_1001154(p4, v2655, &v2656))) goto function_error_1021879;
    (void)(v2656);
    gubid_text v2657;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021937, &v2657))) goto function_error_1021879;
    gubid_bytes v2658;
    if ((gubid_error = gubid_lib_3_fn_10(v2657, &v2658))) goto function_error_1021879;
    int64_t v2659;
    if ((gubid_error = gubid_fn_1001154(p4, v2658, &v2659))) goto function_error_1021879;
    (void)(v2659);
    gubid_bytes v2660;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\163\143\157\160\145\137\143\154\145\141\156\165\160\137\145\162\162\157\162\137", 38}), &v2660))) goto function_error_1021879;
    int64_t v2661;
    if ((gubid_error = gubid_fn_1001154(p4, v2660, &v2661))) goto function_error_1021879;
    (void)(v2661);
    gubid_text v2662;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021937, &v2662))) goto function_error_1021879;
    gubid_bytes v2663;
    if ((gubid_error = gubid_lib_3_fn_10(v2662, &v2663))) goto function_error_1021879;
    int64_t v2664;
    if ((gubid_error = gubid_fn_1001154(p4, v2663, &v2664))) goto function_error_1021879;
    (void)(v2664);
    gubid_bytes v2665;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\173\012", 8}), &v2665))) goto function_error_1021879;
    int64_t v2666;
    if ((gubid_error = gubid_fn_1001154(p4, v2665, &v2666))) goto function_error_1021879;
    (void)(v2666);
    int64_t v2667;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(4), local_1021937, &v2667))) goto function_error_1021879;
    (void)(v2667);
    int64_t v2668;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2668))) goto function_error_1021879;
    int64_t v2669;
    if ((gubid_error = gubid_fn_1020203(p0, local_1021919, p3, p4, p5, p6, p7, v2668, INT64_C(0), INT64_C(0), &v2669))) goto function_error_1021879;
    (void)(v2669);
    int64_t v2670;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(144), local_1021961, &v2670))) goto function_error_1021879;
    (void)(v2670);
    int64_t v2671;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(152), local_1021969, &v2671))) goto function_error_1021879;
    (void)(v2671);
    int64_t v2672;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(160), local_1021977, &v2672))) goto function_error_1021879;
    (void)(v2672);
    int64_t v2673;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(168), local_1021985, &v2673))) goto function_error_1021879;
    (void)(v2673);
    gubid_bytes v2674;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012\040\040\040\040\147\157\164\157\040\163\143\157\160\145\137\146\151\156\151\163\150\137", 28}), &v2674))) goto function_error_1021879;
    int64_t v2675;
    if ((gubid_error = gubid_fn_1001154(p4, v2674, &v2675))) goto function_error_1021879;
    (void)(v2675);
    gubid_text v2676;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021937, &v2676))) goto function_error_1021879;
    gubid_bytes v2677;
    if ((gubid_error = gubid_lib_3_fn_10(v2676, &v2677))) goto function_error_1021879;
    int64_t v2678;
    if ((gubid_error = gubid_fn_1001154(p4, v2677, &v2678))) goto function_error_1021879;
    (void)(v2678);
    gubid_bytes v2679;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\163\143\157\160\145\137\142\157\144\171\137\145\162\162\157\162\137", 23}), &v2679))) goto function_error_1021879;
    int64_t v2680;
    if ((gubid_error = gubid_fn_1001154(p4, v2679, &v2680))) goto function_error_1021879;
    (void)(v2680);
    gubid_text v2681;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021937, &v2681))) goto function_error_1021879;
    gubid_bytes v2682;
    if ((gubid_error = gubid_lib_3_fn_10(v2681, &v2682))) goto function_error_1021879;
    int64_t v2683;
    if ((gubid_error = gubid_fn_1001154(p4, v2682, &v2683))) goto function_error_1021879;
    (void)(v2683);
    gubid_bytes v2684;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\163\143\157\160\145\137\160\162\145\166\151\157\165\163\137\145\162\162\157\162\137", 29}), &v2684))) goto function_error_1021879;
    int64_t v2685;
    if ((gubid_error = gubid_fn_1001154(p4, v2684, &v2685))) goto function_error_1021879;
    (void)(v2685);
    gubid_text v2686;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021937, &v2686))) goto function_error_1021879;
    gubid_bytes v2687;
    if ((gubid_error = gubid_lib_3_fn_10(v2686, &v2687))) goto function_error_1021879;
    int64_t v2688;
    if ((gubid_error = gubid_fn_1001154(p4, v2687, &v2688))) goto function_error_1021879;
    (void)(v2688);
    gubid_bytes v2689;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\147\165\142\151\144\137\145\162\162\157\162\073\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\060\073\012\040\040\040\040\163\143\157\160\145\137\146\151\156\151\163\150\137", 50}), &v2689))) goto function_error_1021879;
    int64_t v2690;
    if ((gubid_error = gubid_fn_1001154(p4, v2689, &v2690))) goto function_error_1021879;
    (void)(v2690);
    gubid_text v2691;
    if ((gubid_error = gubid_lib_84_fn_6(local_1021937, &v2691))) goto function_error_1021879;
    gubid_bytes v2692;
    if ((gubid_error = gubid_lib_3_fn_10(v2691, &v2692))) goto function_error_1021879;
    int64_t v2693;
    if ((gubid_error = gubid_fn_1001154(p4, v2692, &v2693))) goto function_error_1021879;
    (void)(v2693);
    gubid_bytes v2694;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\173\012", 10}), &v2694))) goto function_error_1021879;
    int64_t v2695;
    if ((gubid_error = gubid_fn_1001154(p4, v2694, &v2695))) goto function_error_1021879;
    (void)(v2695);
    int64_t v2696;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(5), local_1021937, &v2696))) goto function_error_1021879;
    (void)(v2696);
    int64_t v2697;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(176), &v2697))) goto function_error_1021879;
    int64_t local_1022323 = v2697;
    (void)local_1022323;
    int64_t v2698;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(176), INT64_C(1), &v2698))) goto function_error_1021879;
    (void)(v2698);
    int64_t v2699;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2699))) goto function_error_1021879;
    int64_t v2700;
    if ((gubid_error = gubid_fn_1020203(p0, local_1021931, p3, p4, p5, p6, p7, v2699, INT64_C(0), INT64_C(0), &v2700))) goto function_error_1021879;
    (void)(v2700);
    int64_t v2701;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(176), local_1022323, &v2701))) goto function_error_1021879;
    (void)(v2701);
    int64_t v2702;
    if ((gubid_error = gubid_fn_1005204(p0, local_1021945, local_1021953, &v2702))) goto function_error_1021879;
    (void)(v2702);
    int64_t v2755;
    if ((gubid_error = gubid_fn_1019362(p0, p4, INT64_C(0), local_1021937, local_1021991, INT64_C(5), &v2755))) goto function_error_1021879;
    (void)(v2755);
    *result = INT64_C(0);
    return 0;
    function_error_1021879: return gubid_error;
}

static int64_t gubid_fn_1022394(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t p8, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1022394;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    (void)p8;
    int64_t v2758;
    if ((gubid_error = gubid_fn_1020542(p0, p1, p2, INT64_C(3), &v2758))) goto function_error_1022394;
    (void)(v2758);
    int64_t v2759;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(0), INT64_C(110), &v2759))) goto function_error_1022394;
    int64_t local_1022434 = v2759;
    (void)local_1022434;
    int64_t v2760;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(1), INT64_C(111), &v2760))) goto function_error_1022394;
    int64_t local_1022446 = v2760;
    (void)local_1022446;
    int64_t v2761;
    if ((gubid_error = gubid_fn_1020452(p0, p2, INT64_C(2), INT64_C(112), &v2761))) goto function_error_1022394;
    int64_t local_1022458 = v2761;
    (void)local_1022458;
    int64_t v2762;
    if ((gubid_error = gubid_fn_1002764(p0, local_1022446, INT64_C(22), &v2762))) goto function_error_1022394;
    int64_t local_1022468 = v2762;
    (void)local_1022468;
    if (local_1022468 != 0) {
    } else {
    int64_t v2763;
    if ((gubid_error = gubid_fn_1001036(local_1022446, ((gubid_text){(const unsigned char *)"\164\162\171\040\162\145\161\165\151\162\145\163\040\141\164\040\154\145\141\163\164\040\157\156\145\040\143\141\164\143\150\040\143\154\141\165\163\145", 38}), &v2763))) goto function_error_1022394;
    (void)(v2763);
    }
    int64_t v2764;
    if ((gubid_error = gubid_fn_1004827(p0, &v2764))) goto function_error_1022394;
    int64_t local_1022488 = v2764;
    (void)local_1022488;
    int64_t v2765;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(128), &v2765))) goto function_error_1022394;
    int64_t local_1022496 = v2765;
    (void)local_1022496;
    int64_t v2766;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(136), &v2766))) goto function_error_1022394;
    int64_t local_1022504 = v2766;
    (void)local_1022504;
    int64_t v2767;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(144), &v2767))) goto function_error_1022394;
    int64_t local_1022512 = v2767;
    (void)local_1022512;
    int64_t v2768;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v2768))) goto function_error_1022394;
    int64_t local_1022520 = v2768;
    (void)local_1022520;
    int64_t v2769;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(160), &v2769))) goto function_error_1022394;
    int64_t local_1022528 = v2769;
    (void)local_1022528;
    int64_t v2770;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(168), &v2770))) goto function_error_1022394;
    int64_t local_1022536 = v2770;
    (void)local_1022536;
    int64_t v2771;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v2771))) goto function_error_1022394;
    int64_t local_1022542 = v2771;
    (void)local_1022542;
    int64_t v2772;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(144), local_1022542, &v2772))) goto function_error_1022394;
    (void)(v2772);
    int64_t v2773;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v2773))) goto function_error_1022394;
    int64_t v2774;
    if ((gubid_error = gubid_add(v2773, INT64_C(1), &v2774))) goto function_error_1022394;
    int64_t v2775;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(152), v2774, &v2775))) goto function_error_1022394;
    (void)(v2775);
    int64_t v2776;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(160), INT64_C(1), &v2776))) goto function_error_1022394;
    (void)(v2776);
    int64_t v2777;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(168), local_1022488, &v2777))) goto function_error_1022394;
    (void)(v2777);
    gubid_bytes v2778;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\173\012\040\040\040\040\151\156\164\066\064\137\164\040\163\164\141\164\145\155\145\156\164\137\160\162\145\166\151\157\165\163\137\145\162\162\157\162\137", 43}), &v2778))) goto function_error_1022394;
    int64_t v2779;
    if ((gubid_error = gubid_fn_1001154(p4, v2778, &v2779))) goto function_error_1022394;
    (void)(v2779);
    gubid_text v2780;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022488, &v2780))) goto function_error_1022394;
    gubid_bytes v2781;
    if ((gubid_error = gubid_lib_3_fn_10(v2780, &v2781))) goto function_error_1022394;
    int64_t v2782;
    if ((gubid_error = gubid_fn_1001154(p4, v2781, &v2782))) goto function_error_1022394;
    (void)(v2782);
    gubid_bytes v2783;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\060\073\040\151\156\164\040\163\164\141\164\145\155\145\156\164\137\146\154\157\167\137", 25}), &v2783))) goto function_error_1022394;
    int64_t v2784;
    if ((gubid_error = gubid_fn_1001154(p4, v2783, &v2784))) goto function_error_1022394;
    (void)(v2784);
    gubid_text v2785;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022488, &v2785))) goto function_error_1022394;
    gubid_bytes v2786;
    if ((gubid_error = gubid_lib_3_fn_10(v2785, &v2786))) goto function_error_1022394;
    int64_t v2787;
    if ((gubid_error = gubid_fn_1001154(p4, v2786, &v2787))) goto function_error_1022394;
    (void)(v2787);
    gubid_bytes v2788;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\060\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\163\164\141\164\145\155\145\156\164\137\143\141\164\143\150\137", 38}), &v2788))) goto function_error_1022394;
    int64_t v2789;
    if ((gubid_error = gubid_fn_1001154(p4, v2788, &v2789))) goto function_error_1022394;
    (void)(v2789);
    gubid_text v2790;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022488, &v2790))) goto function_error_1022394;
    gubid_bytes v2791;
    if ((gubid_error = gubid_lib_3_fn_10(v2790, &v2791))) goto function_error_1022394;
    int64_t v2792;
    if ((gubid_error = gubid_fn_1001154(p4, v2791, &v2792))) goto function_error_1022394;
    (void)(v2792);
    gubid_bytes v2793;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\163\164\141\164\145\155\145\156\164\137\143\141\164\143\150\137\145\162\162\157\162\137", 40}), &v2793))) goto function_error_1022394;
    int64_t v2794;
    if ((gubid_error = gubid_fn_1001154(p4, v2793, &v2794))) goto function_error_1022394;
    (void)(v2794);
    gubid_text v2795;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022488, &v2795))) goto function_error_1022394;
    gubid_bytes v2796;
    if ((gubid_error = gubid_lib_3_fn_10(v2795, &v2796))) goto function_error_1022394;
    int64_t v2797;
    if ((gubid_error = gubid_fn_1001154(p4, v2796, &v2797))) goto function_error_1022394;
    (void)(v2797);
    gubid_bytes v2798;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\163\164\141\164\145\155\145\156\164\137\146\151\156\151\163\150\137", 35}), &v2798))) goto function_error_1022394;
    int64_t v2799;
    if ((gubid_error = gubid_fn_1001154(p4, v2798, &v2799))) goto function_error_1022394;
    (void)(v2799);
    gubid_text v2800;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022488, &v2800))) goto function_error_1022394;
    gubid_bytes v2801;
    if ((gubid_error = gubid_lib_3_fn_10(v2800, &v2801))) goto function_error_1022394;
    int64_t v2802;
    if ((gubid_error = gubid_fn_1001154(p4, v2801, &v2802))) goto function_error_1022394;
    (void)(v2802);
    gubid_bytes v2803;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\151\146\040\050\060\051\040\147\157\164\157\040\163\164\141\164\145\155\145\156\164\137\146\151\156\141\154\154\171\137\145\162\162\157\162\137", 42}), &v2803))) goto function_error_1022394;
    int64_t v2804;
    if ((gubid_error = gubid_fn_1001154(p4, v2803, &v2804))) goto function_error_1022394;
    (void)(v2804);
    gubid_text v2805;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022488, &v2805))) goto function_error_1022394;
    gubid_bytes v2806;
    if ((gubid_error = gubid_lib_3_fn_10(v2805, &v2806))) goto function_error_1022394;
    int64_t v2807;
    if ((gubid_error = gubid_fn_1001154(p4, v2806, &v2807))) goto function_error_1022394;
    (void)(v2807);
    gubid_bytes v2808;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\173\012", 8}), &v2808))) goto function_error_1022394;
    int64_t v2809;
    if ((gubid_error = gubid_fn_1001154(p4, v2808, &v2809))) goto function_error_1022394;
    (void)(v2809);
    int64_t v2810;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(6), local_1022488, &v2810))) goto function_error_1022394;
    (void)(v2810);
    int64_t v2811;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2811))) goto function_error_1022394;
    int64_t v2812;
    if ((gubid_error = gubid_fn_1020203(p0, local_1022434, p3, p4, p5, p6, p7, v2811, INT64_C(0), INT64_C(0), &v2812))) goto function_error_1022394;
    (void)(v2812);
    gubid_bytes v2813;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012\040\040\040\040\147\157\164\157\040\163\164\141\164\145\155\145\156\164\137\146\151\156\151\163\150\137", 32}), &v2813))) goto function_error_1022394;
    int64_t v2814;
    if ((gubid_error = gubid_fn_1001154(p4, v2813, &v2814))) goto function_error_1022394;
    (void)(v2814);
    gubid_text v2815;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022488, &v2815))) goto function_error_1022394;
    gubid_bytes v2816;
    if ((gubid_error = gubid_lib_3_fn_10(v2815, &v2816))) goto function_error_1022394;
    int64_t v2817;
    if ((gubid_error = gubid_fn_1001154(p4, v2816, &v2817))) goto function_error_1022394;
    (void)(v2817);
    gubid_bytes v2818;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\163\164\141\164\145\155\145\156\164\137\143\141\164\143\150\137", 22}), &v2818))) goto function_error_1022394;
    int64_t v2819;
    if ((gubid_error = gubid_fn_1001154(p4, v2818, &v2819))) goto function_error_1022394;
    (void)(v2819);
    gubid_text v2820;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022488, &v2820))) goto function_error_1022394;
    gubid_bytes v2821;
    if ((gubid_error = gubid_lib_3_fn_10(v2820, &v2821))) goto function_error_1022394;
    int64_t v2822;
    if ((gubid_error = gubid_fn_1001154(p4, v2821, &v2822))) goto function_error_1022394;
    (void)(v2822);
    gubid_bytes v2823;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012", 4}), &v2823))) goto function_error_1022394;
    int64_t v2824;
    if ((gubid_error = gubid_fn_1001154(p4, v2823, &v2824))) goto function_error_1022394;
    (void)(v2824);
    int64_t v2825;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(208), INT64_C(1), &v2825))) goto function_error_1022394;
    (void)(v2825);
    int64_t local_1022816 = INT64_C(0);
    (void)local_1022816;
    if (0) goto loop_continue_2826;
    if (0) goto loop_break_2826;
    for (;;) {
    loop_continue_2826: ;
    int64_t v2827 = (local_1022816 < local_1022468);
    if (v2827 == 0) break;
    int64_t v2828;
    if ((gubid_error = gubid_fn_1001665(p0, local_1022446, local_1022816, &v2828))) goto function_error_1022394;
    int64_t local_1022847 = v2828;
    (void)local_1022847;
    int64_t v2829;
    if ((gubid_error = gubid_fn_1002624(p0, local_1022847, INT64_C(23), INT64_C(2), INT64_C(1), INT64_C(0), &v2829))) goto function_error_1022394;
    (void)(v2829);
    int64_t v2830;
    if ((gubid_error = gubid_fn_1001665(p0, local_1022847, INT64_C(0), &v2830))) goto function_error_1022394;
    int64_t local_1022871 = v2830;
    (void)local_1022871;
    int64_t v2831;
    if ((gubid_error = gubid_fn_1001665(p0, local_1022847, INT64_C(1), &v2831))) goto function_error_1022394;
    int64_t local_1022881 = v2831;
    (void)local_1022881;
    int64_t v2832;
    if ((gubid_error = gubid_fn_1017395(p0, local_1022871, INT64_C(0), &v2832))) goto function_error_1022394;
    (void)(v2832);
    gubid_bytes v2833;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050\147\165\142\151\144\137\151\163\137\141\050\147\165\142\151\144\137\145\162\162\157\162\054\040\111\116\124\066\064\137\103\050", 40}), &v2833))) goto function_error_1022394;
    int64_t v2834;
    if ((gubid_error = gubid_fn_1001154(p4, v2833, &v2834))) goto function_error_1022394;
    (void)(v2834);
    gubid_text v2835;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022871, &v2835))) goto function_error_1022394;
    gubid_bytes v2836;
    if ((gubid_error = gubid_lib_3_fn_10(v2835, &v2836))) goto function_error_1022394;
    int64_t v2837;
    if ((gubid_error = gubid_fn_1001154(p4, v2836, &v2837))) goto function_error_1022394;
    (void)(v2837);
    gubid_bytes v2838;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051\051\040\173\012\040\040\040\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\060\073\012\040\040\040\040\173\012", 33}), &v2838))) goto function_error_1022394;
    int64_t v2839;
    if ((gubid_error = gubid_fn_1001154(p4, v2838, &v2839))) goto function_error_1022394;
    (void)(v2839);
    int64_t v2840;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(7), local_1022488, &v2840))) goto function_error_1022394;
    (void)(v2840);
    int64_t v2841;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2841))) goto function_error_1022394;
    int64_t v2842;
    if ((gubid_error = gubid_fn_1020203(p0, local_1022881, p3, p4, p5, p6, p7, v2841, INT64_C(0), INT64_C(0), &v2842))) goto function_error_1022394;
    (void)(v2842);
    gubid_bytes v2843;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\175\012\040\040\040\040\147\157\164\157\040\163\164\141\164\145\155\145\156\164\137\146\151\156\151\163\150\137", 32}), &v2843))) goto function_error_1022394;
    int64_t v2844;
    if ((gubid_error = gubid_fn_1001154(p4, v2843, &v2844))) goto function_error_1022394;
    (void)(v2844);
    gubid_text v2845;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022488, &v2845))) goto function_error_1022394;
    gubid_bytes v2846;
    if ((gubid_error = gubid_lib_3_fn_10(v2845, &v2846))) goto function_error_1022394;
    int64_t v2847;
    if ((gubid_error = gubid_fn_1001154(p4, v2846, &v2847))) goto function_error_1022394;
    (void)(v2847);
    gubid_bytes v2848;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012\040\040\040\040\175\012", 8}), &v2848))) goto function_error_1022394;
    int64_t v2849;
    if ((gubid_error = gubid_fn_1001154(p4, v2848, &v2849))) goto function_error_1022394;
    (void)(v2849);
    int64_t v2850;
    if ((gubid_error = gubid_add(local_1022816, INT64_C(1), &v2850))) goto function_error_1022394;
    local_1022816 = v2850;
    (void)local_1022816;
    }
    loop_break_2826: ;
    gubid_bytes v2851;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\163\164\141\164\145\155\145\156\164\137\143\141\164\143\150\137\145\162\162\157\162\137", 26}), &v2851))) goto function_error_1022394;
    int64_t v2852;
    if ((gubid_error = gubid_fn_1001154(p4, v2851, &v2852))) goto function_error_1022394;
    (void)(v2852);
    gubid_text v2853;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022488, &v2853))) goto function_error_1022394;
    gubid_bytes v2854;
    if ((gubid_error = gubid_lib_3_fn_10(v2853, &v2854))) goto function_error_1022394;
    int64_t v2855;
    if ((gubid_error = gubid_fn_1001154(p4, v2854, &v2855))) goto function_error_1022394;
    (void)(v2855);
    gubid_bytes v2856;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\163\164\141\164\145\155\145\156\164\137\160\162\145\166\151\157\165\163\137\145\162\162\157\162\137", 33}), &v2856))) goto function_error_1022394;
    int64_t v2857;
    if ((gubid_error = gubid_fn_1001154(p4, v2856, &v2857))) goto function_error_1022394;
    (void)(v2857);
    gubid_text v2858;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022488, &v2858))) goto function_error_1022394;
    gubid_bytes v2859;
    if ((gubid_error = gubid_lib_3_fn_10(v2858, &v2859))) goto function_error_1022394;
    int64_t v2860;
    if ((gubid_error = gubid_fn_1001154(p4, v2859, &v2860))) goto function_error_1022394;
    (void)(v2860);
    gubid_bytes v2861;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\075\040\147\165\142\151\144\137\145\162\162\157\162\073\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\060\073\012\040\040\040\040\163\164\141\164\145\155\145\156\164\137\146\151\156\151\163\150\137", 54}), &v2861))) goto function_error_1022394;
    int64_t v2862;
    if ((gubid_error = gubid_fn_1001154(p4, v2861, &v2862))) goto function_error_1022394;
    (void)(v2862);
    gubid_text v2863;
    if ((gubid_error = gubid_lib_84_fn_6(local_1022488, &v2863))) goto function_error_1022394;
    gubid_bytes v2864;
    if ((gubid_error = gubid_lib_3_fn_10(v2863, &v2864))) goto function_error_1022394;
    int64_t v2865;
    if ((gubid_error = gubid_fn_1001154(p4, v2864, &v2865))) goto function_error_1022394;
    (void)(v2865);
    gubid_bytes v2866;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\073\012\040\040\040\040\173\012", 10}), &v2866))) goto function_error_1022394;
    int64_t v2867;
    if ((gubid_error = gubid_fn_1001154(p4, v2866, &v2867))) goto function_error_1022394;
    (void)(v2867);
    int64_t v2868;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(144), local_1022512, &v2868))) goto function_error_1022394;
    (void)(v2868);
    int64_t v2869;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(152), local_1022520, &v2869))) goto function_error_1022394;
    (void)(v2869);
    int64_t v2870;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(160), local_1022528, &v2870))) goto function_error_1022394;
    (void)(v2870);
    int64_t v2871;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(168), local_1022536, &v2871))) goto function_error_1022394;
    (void)(v2871);
    int64_t v2872;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(8), local_1022488, &v2872))) goto function_error_1022394;
    (void)(v2872);
    int64_t v2873;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(176), &v2873))) goto function_error_1022394;
    int64_t local_1023111 = v2873;
    (void)local_1023111;
    int64_t v2874;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(176), INT64_C(1), &v2874))) goto function_error_1022394;
    (void)(v2874);
    int64_t v2875;
    if ((gubid_error = gubid_add(p8, INT64_C(1), &v2875))) goto function_error_1022394;
    int64_t v2876;
    if ((gubid_error = gubid_fn_1020203(p0, local_1022458, p3, p4, p5, p6, p7, v2875, INT64_C(0), INT64_C(0), &v2876))) goto function_error_1022394;
    (void)(v2876);
    int64_t v2877;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(176), local_1023111, &v2877))) goto function_error_1022394;
    (void)(v2877);
    int64_t v2878;
    if ((gubid_error = gubid_fn_1005204(p0, local_1022496, local_1022504, &v2878))) goto function_error_1022394;
    (void)(v2878);
    int64_t v2879;
    if ((gubid_error = gubid_fn_1019362(p0, p4, INT64_C(1), local_1022488, local_1022542, INT64_C(8), &v2879))) goto function_error_1022394;
    (void)(v2879);
    *result = INT64_C(0);
    return 0;
    function_error_1022394: return gubid_error;
}

static int64_t gubid_fn_1023182(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t p5, int64_t p6, int64_t p7, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1023182;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    (void)p5;
    (void)p6;
    (void)p7;
    int64_t v765;
    if ((gubid_error = gubid_fn_1001703(p0, p1, &v765))) goto function_error_1023182;
    int64_t local_1023207 = v765;
    (void)local_1023207;
    int64_t v766 = (local_1023207 == INT64_C(25));
    if (v766 != 0) {
    int64_t v2314;
    if ((gubid_error = gubid_fn_1019785(p0, p1, p2, p3, p4, &v2314))) goto function_error_1023182;
    (void)(v2314);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2315 = (local_1023207 == INT64_C(26));
    if (v2315 != 0) {
    int64_t v2338;
    if ((gubid_error = gubid_fn_1020032(p0, p1, p2, p3, p4, &v2338))) goto function_error_1023182;
    (void)(v2338);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2339 = (local_1023207 == INT64_C(32));
    int64_t v2340 = (v2339 != 0);
    if (!v2340) {
    int64_t v2341 = (local_1023207 == INT64_C(31));
    v2340 = (v2341 != 0);
    }
    if (v2340 != 0) {
    int64_t v2342;
    if ((gubid_error = gubid_fn_1013615(p0, p1, p2, p3, p4, INT64_C(0), &v2342))) goto function_error_1023182;
    int64_t local_1023304 = v2342;
    (void)local_1023304;
    gubid_bytes v2343;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\050\166\157\151\144\051\050", 11}), &v2343))) goto function_error_1023182;
    int64_t v2344;
    if ((gubid_error = gubid_fn_1001154(p3, v2343, &v2344))) goto function_error_1023182;
    (void)(v2344);
    int64_t v2345;
    if ((gubid_error = gubid_fn_1001245(p3, local_1023304, &v2345))) goto function_error_1023182;
    (void)(v2345);
    gubid_bytes v2346;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\012", 3}), &v2346))) goto function_error_1023182;
    int64_t v2347;
    if ((gubid_error = gubid_fn_1001154(p3, v2346, &v2347))) goto function_error_1023182;
    (void)(v2347);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2348 = (local_1023207 == INT64_C(14));
    if (v2348 != 0) {
    } else {
    int64_t v2349;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\164\150\151\163\040\163\164\141\164\145\155\145\156\164\040\151\163\040\156\157\164\040\163\165\160\160\157\162\164\145\144\040\171\145\164", 35}), &v2349))) goto function_error_1023182;
    (void)(v2349);
    }
    int64_t v2350;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(14), INT64_C(2), INT64_C(1), INT64_C(0), &v2350))) goto function_error_1023182;
    (void)(v2350);
    int64_t v2351;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v2351))) goto function_error_1023182;
    int64_t local_1023375 = v2351;
    (void)local_1023375;
    int64_t v2352;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v2352))) goto function_error_1023182;
    int64_t local_1023385 = v2352;
    (void)local_1023385;
    int64_t v2353 = (local_1023375 == p5);
    if (v2353 != 0) {
    int64_t v2354;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(176), &v2354))) goto function_error_1023182;
    int64_t v2355 = (v2354 == 0);
    if (v2355 != 0) {
    } else {
    int64_t v2356;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\040\146\151\156\141\154\040\142\154\157\143\153\040\143\141\156\156\157\164\040\162\145\164\165\162\156\040\157\162\040\154\145\141\166\145\040\141\040\154\157\157\160", 43}), &v2356))) goto function_error_1023182;
    (void)(v2356);
    }
    int64_t v2357;
    if ((gubid_error = gubid_fn_1002764(p0, local_1023385, INT64_C(8), &v2357))) goto function_error_1023182;
    int64_t local_1023430 = v2357;
    (void)local_1023430;
    int64_t v2358 = (local_1023430 == INT64_C(1));
    if (v2358 != 0) {
    } else {
    int64_t v2359;
    if ((gubid_error = gubid_fn_1001036(local_1023385, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\141\162\147\165\155\145\156\164\040\143\157\165\156\164", 24}), &v2359))) goto function_error_1023182;
    (void)(v2359);
    }
    int64_t v2360;
    if ((gubid_error = gubid_fn_1001665(p0, local_1023385, INT64_C(0), &v2360))) goto function_error_1023182;
    int64_t v2361;
    if ((gubid_error = gubid_fn_1012972(p0, v2360, p6, p2, p3, p4, INT64_C(1), &v2361))) goto function_error_1023182;
    int64_t local_1023474 = v2361;
    (void)local_1023474;
    gubid_bytes v2362;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\052\162\145\163\165\154\164\040\075\040", 14}), &v2362))) goto function_error_1023182;
    int64_t v2363;
    if ((gubid_error = gubid_fn_1001154(p3, v2362, &v2363))) goto function_error_1023182;
    (void)(v2363);
    int64_t v2364;
    if ((gubid_error = gubid_fn_1001245(p3, local_1023474, &v2364))) goto function_error_1023182;
    (void)(v2364);
    gubid_bytes v2365;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2365))) goto function_error_1023182;
    int64_t v2366;
    if ((gubid_error = gubid_fn_1001154(p3, v2365, &v2366))) goto function_error_1023182;
    (void)(v2366);
    int64_t v2429;
    if ((gubid_error = gubid_fn_1019114(p0, p3, INT64_C(0), INT64_C(0), &v2429))) goto function_error_1023182;
    (void)(v2429);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2430;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(96), &v2430))) goto function_error_1023182;
    int64_t v2431 = (local_1023375 == v2430);
    int64_t v2432 = (v2431 != 0);
    if (!v2432) {
    int64_t v2433;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(104), &v2433))) goto function_error_1023182;
    int64_t v2434 = (local_1023375 == v2433);
    v2432 = (v2434 != 0);
    }
    if (v2432 != 0) {
    int64_t v2435;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(176), &v2435))) goto function_error_1023182;
    int64_t v2436 = (v2435 == 0);
    if (v2436 != 0) {
    } else {
    int64_t v2437;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\141\040\146\151\156\141\154\040\142\154\157\143\153\040\143\141\156\156\157\164\040\162\145\164\165\162\156\040\157\162\040\154\145\141\166\145\040\141\040\154\157\157\160", 43}), &v2437))) goto function_error_1023182;
    (void)(v2437);
    }
    int64_t v2438;
    if ((gubid_error = gubid_fn_1002764(p0, local_1023385, INT64_C(8), &v2438))) goto function_error_1023182;
    int64_t local_1023577 = v2438;
    (void)local_1023577;
    int64_t v2439 = (local_1023577 == INT64_C(0));
    if (v2439 != 0) {
    } else {
    int64_t v2440;
    if ((gubid_error = gubid_fn_1001036(local_1023385, ((gubid_text){(const unsigned char *)"\151\156\143\157\162\162\145\143\164\040\141\162\147\165\155\145\156\164\040\143\157\165\156\164", 24}), &v2440))) goto function_error_1023182;
    (void)(v2440);
    }
    int64_t v2441;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(96), &v2441))) goto function_error_1023182;
    int64_t v2442 = (local_1023375 == v2441);
    int64_t v2443 = (v2442 == 0);
    int64_t local_1023612 = v2443;
    (void)local_1023612;
    int64_t v2444;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(112), &v2444))) goto function_error_1023182;
    int64_t v2445;
    if ((gubid_error = gubid_multiply(v2444, INT64_C(2), &v2445))) goto function_error_1023182;
    int64_t v2446;
    if ((gubid_error = gubid_add(v2445, INT64_C(1), &v2446))) goto function_error_1023182;
    int64_t v2447;
    if ((gubid_error = gubid_add(v2446, local_1023612, &v2447))) goto function_error_1023182;
    int64_t v2448;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(120), &v2448))) goto function_error_1023182;
    int64_t v2449;
    if ((gubid_error = gubid_fn_1019114(p0, p3, v2447, v2448, &v2449))) goto function_error_1023182;
    (void)(v2449);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2450;
    if ((gubid_error = gubid_fn_1001703(p0, local_1023375, &v2450))) goto function_error_1023182;
    int64_t v2451 = (v2450 == INT64_C(12));
    int64_t v2452 = (v2451 == 0);
    if (v2452 != 0) {
    } else {
    int64_t v2453;
    if ((gubid_error = gubid_fn_1001036(local_1023375, ((gubid_text){(const unsigned char *)"\164\150\145\040\143\157\156\164\162\157\154\040\146\165\156\143\164\151\157\156\040\151\163\040\157\165\164\040\157\146\040\163\143\157\160\145", 36}), &v2453))) goto function_error_1023182;
    (void)(v2453);
    }
    int64_t v2454 = (local_1023375 == INT64_C(19));
    if (v2454 != 0) {
    int64_t v2476;
    if ((gubid_error = gubid_fn_1020601(p0, local_1023375, local_1023385, p2, p3, p4, p5, p6, p7, &v2476))) goto function_error_1023182;
    (void)(v2476);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2477 = (local_1023375 == INT64_C(23));
    if (v2477 != 0) {
    int64_t v2555;
    if ((gubid_error = gubid_fn_1021045(p0, local_1023375, local_1023385, p2, p3, p4, p5, p6, p7, &v2555))) goto function_error_1023182;
    (void)(v2555);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2556 = (local_1023375 == INT64_C(66));
    if (v2556 != 0) {
    int64_t v2621;
    if ((gubid_error = gubid_fn_1021395(p0, local_1023375, local_1023385, p2, p3, p4, p5, p6, p7, &v2621))) goto function_error_1023182;
    (void)(v2621);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2622 = (local_1023375 == INT64_C(46));
    if (v2622 != 0) {
    int64_t v2756;
    if ((gubid_error = gubid_fn_1021879(p0, local_1023375, local_1023385, p2, p3, p4, p5, p6, p7, &v2756))) goto function_error_1023182;
    (void)(v2756);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2757 = (local_1023375 == INT64_C(109));
    if (v2757 != 0) {
    int64_t v2880;
    if ((gubid_error = gubid_fn_1022394(p0, local_1023375, local_1023385, p2, p3, p4, p5, p6, p7, &v2880))) goto function_error_1023182;
    (void)(v2880);
    *result = INT64_C(0);
    return 0;
    } else {
    }
    int64_t v2881;
    if ((gubid_error = gubid_fn_1013615(p0, p1, p2, p3, p4, INT64_C(0), &v2881))) goto function_error_1023182;
    int64_t local_1023879 = v2881;
    (void)local_1023879;
    gubid_bytes v2882;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\050\166\157\151\144\051\050", 11}), &v2882))) goto function_error_1023182;
    int64_t v2883;
    if ((gubid_error = gubid_fn_1001154(p3, v2882, &v2883))) goto function_error_1023182;
    (void)(v2883);
    int64_t v2884;
    if ((gubid_error = gubid_fn_1001245(p3, local_1023879, &v2884))) goto function_error_1023182;
    (void)(v2884);
    gubid_bytes v2885;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\012", 3}), &v2885))) goto function_error_1023182;
    int64_t v2886;
    if ((gubid_error = gubid_fn_1001154(p3, v2885, &v2886))) goto function_error_1023182;
    (void)(v2886);
    *result = INT64_C(0);
    return 0;
    function_error_1023182: return gubid_error;
}

static int64_t gubid_fn_1023909(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1023909;
    (void)p0;
    (void)p1;
    (void)p2;
    gubid_bytes v682;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\163\164\141\164\151\143\040\151\156\164\066\064\137\164\040\147\165\142\151\144\137\146\156\137", 24}), &v682))) goto function_error_1023909;
    int64_t v683;
    if ((gubid_error = gubid_fn_1001154(p1, v682, &v683))) goto function_error_1023909;
    (void)(v683);
    gubid_text v684;
    if ((gubid_error = gubid_lib_84_fn_6(p2, &v684))) goto function_error_1023909;
    gubid_bytes v685;
    if ((gubid_error = gubid_lib_3_fn_10(v684, &v685))) goto function_error_1023909;
    int64_t v686;
    if ((gubid_error = gubid_fn_1001154(p1, v685, &v686))) goto function_error_1023909;
    (void)(v686);
    gubid_bytes v687;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v687))) goto function_error_1023909;
    int64_t v688;
    if ((gubid_error = gubid_fn_1001154(p1, v687, &v688))) goto function_error_1023909;
    (void)(v688);
    int64_t v691;
    if ((gubid_error = gubid_fn_1004526(p0, p2, &v691))) goto function_error_1023909;
    int64_t local_1023959 = v691;
    (void)local_1023959;
    int64_t v692;
    if ((gubid_error = gubid_fn_1001623(p0, local_1023959, &v692))) goto function_error_1023909;
    int64_t local_1023967 = v692;
    (void)local_1023967;
    int64_t local_1023970 = INT64_C(0);
    (void)local_1023970;
    if (0) goto loop_continue_693;
    if (0) goto loop_break_693;
    for (;;) {
    loop_continue_693: ;
    int64_t v694 = (local_1023970 < local_1023967);
    if (v694 == 0) break;
    int64_t v713;
    if ((gubid_error = gubid_fn_1001665(p0, local_1023959, local_1023970, &v713))) goto function_error_1023909;
    int64_t v714;
    if ((gubid_error = gubid_fn_1003527(p0, v713, &v714))) goto function_error_1023909;
    int64_t v715;
    if ((gubid_error = gubid_fn_1003715(p1, v714, &v715))) goto function_error_1023909;
    (void)(v715);
    gubid_bytes v716;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\160", 2}), &v716))) goto function_error_1023909;
    int64_t v717;
    if ((gubid_error = gubid_fn_1001154(p1, v716, &v717))) goto function_error_1023909;
    (void)(v717);
    gubid_text v718;
    if ((gubid_error = gubid_lib_84_fn_6(local_1023970, &v718))) goto function_error_1023909;
    gubid_bytes v719;
    if ((gubid_error = gubid_lib_3_fn_10(v718, &v719))) goto function_error_1023909;
    int64_t v720;
    if ((gubid_error = gubid_fn_1001154(p1, v719, &v720))) goto function_error_1023909;
    (void)(v720);
    gubid_bytes v721;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v721))) goto function_error_1023909;
    int64_t v722;
    if ((gubid_error = gubid_fn_1001154(p1, v721, &v722))) goto function_error_1023909;
    (void)(v722);
    int64_t v723;
    if ((gubid_error = gubid_add(local_1023970, INT64_C(1), &v723))) goto function_error_1023909;
    local_1023970 = v723;
    (void)local_1023970;
    }
    loop_break_693: ;
    int64_t v724;
    if ((gubid_error = gubid_fn_1001665(p0, p2, INT64_C(0), &v724))) goto function_error_1023909;
    int64_t v725;
    if ((gubid_error = gubid_fn_1004557(p0, v724, &v725))) goto function_error_1023909;
    int64_t v726;
    if ((gubid_error = gubid_fn_1003715(p1, v725, &v726))) goto function_error_1023909;
    (void)(v726);
    gubid_bytes v727;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\052\162\145\163\165\154\164\051", 9}), &v727))) goto function_error_1023909;
    int64_t v728;
    if ((gubid_error = gubid_fn_1001154(p1, v727, &v728))) goto function_error_1023909;
    (void)(v728);
    *result = INT64_C(0);
    return 0;
    function_error_1023909: return gubid_error;
}

static int64_t gubid_fn_1024079(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1024079;
    (void)p0;
    (void)p1;
    int64_t v408;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(48), &v408))) goto function_error_1024079;
    int64_t local_1024098 = v408;
    (void)local_1024098;
    int64_t v409;
    if ((gubid_error = gubid_lib_7_fn_21(local_1024098, p1, &v409))) goto function_error_1024079;
    int64_t local_1024106 = v409;
    (void)local_1024106;
    int64_t v410;
    if ((gubid_error = gubid_lib_7_fn_2(local_1024098, &v410))) goto function_error_1024079;
    int64_t v411 = (local_1024106 < v410);
    if (v411 != 0) {
    int64_t v412;
    if ((gubid_error = gubid_lib_7_fn_3(local_1024098, local_1024106, &v412))) goto function_error_1024079;
    int64_t v413 = (v412 == p1);
    if (v413 != 0) {
    *result = INT64_C(0);
    return 0;
    } else {
    }
    } else {
    }
    int64_t v414;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(72), &v414))) goto function_error_1024079;
    int64_t local_1024152 = v414;
    (void)local_1024152;
    int64_t v415 = (local_1024152 < INT64_C(100));
    if (v415 != 0) {
    } else {
    int64_t v416;
    if ((gubid_error = gubid_fn_1001036(p1, ((gubid_text){(const unsigned char *)"\146\165\156\143\164\151\157\156\040\143\141\154\154\040\156\145\163\164\151\156\147\040\145\170\143\145\145\144\163\040\164\150\145\040\154\151\155\151\164\040\157\146\040\061\060\060", 46}), &v416))) goto function_error_1024079;
    (void)(v416);
    }
    int64_t v417;
    if ((gubid_error = gubid_add(local_1024152, INT64_C(1), &v417))) goto function_error_1024079;
    int64_t v418;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(72), v417, &v418))) goto function_error_1024079;
    (void)(v418);
    int64_t v512;
    if ((gubid_error = gubid_fn_1002624(p0, p1, INT64_C(13), INT64_C(1), INT64_C(1), INT64_C(1), &v512))) goto function_error_1024079;
    (void)(v512);
    int64_t v517;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v517))) goto function_error_1024079;
    int64_t local_1024208 = v517;
    (void)local_1024208;
    int64_t v518;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(1), &v518))) goto function_error_1024079;
    int64_t local_1024218 = v518;
    (void)local_1024218;
    int64_t v519;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(2), &v519))) goto function_error_1024079;
    int64_t local_1024228 = v519;
    (void)local_1024228;
    int64_t v614;
    if ((gubid_error = gubid_fn_1004734(p0, local_1024208, INT64_C(1), &v614))) goto function_error_1024079;
    int64_t local_1024238 = v614;
    (void)local_1024238;
    int64_t v615;
    if ((gubid_error = gubid_fn_1001623(p0, local_1024238, &v615))) goto function_error_1024079;
    int64_t local_1024246 = v615;
    (void)local_1024246;
    if (local_1024246 != 0) {
    int64_t v616;
    if ((gubid_error = gubid_fn_1001773(p0, local_1024208, INT64_C(3), &v616))) goto function_error_1024079;
    (void)(v616);
    } else {
    }
    int64_t v617;
    if ((gubid_error = gubid_fn_1002624(p0, local_1024228, INT64_C(12), INT64_C(1), INT64_C(0), INT64_C(0), &v617))) goto function_error_1024079;
    (void)(v617);
    int64_t v618;
    if ((gubid_error = gubid_fn_1001665(p0, local_1024228, INT64_C(0), &v618))) goto function_error_1024079;
    int64_t v619;
    if ((gubid_error = gubid_fn_1004734(p0, v618, INT64_C(0), &v619))) goto function_error_1024079;
    int64_t local_1024293 = v619;
    (void)local_1024293;
    int64_t v620;
    if ((gubid_error = gubid_fn_1001623(p0, local_1024293, &v620))) goto function_error_1024079;
    int64_t v621 = (v620 == INT64_C(1));
    if (v621 != 0) {
    } else {
    int64_t v622;
    if ((gubid_error = gubid_fn_1001036(local_1024228, ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\163\151\147\156\141\164\165\162\145", 21}), &v622))) goto function_error_1024079;
    (void)(v622);
    }
    int64_t v623;
    if ((gubid_error = gubid_fn_1001665(p0, local_1024293, INT64_C(0), &v623))) goto function_error_1024079;
    int64_t local_1024327 = v623;
    (void)local_1024327;
    int64_t v624 = (INT64_C(999999) < local_1024327);
    if (v624 != 0) {
    } else {
    int64_t v625;
    if ((gubid_error = gubid_fn_1001036(local_1024327, ((gubid_text){(const unsigned char *)"\164\150\145\040\162\145\164\165\162\156\040\146\165\156\143\164\151\157\156\040\155\165\163\164\040\150\141\166\145\040\151\164\163\040\157\167\156\040\141\162\147\165\155\145\156\164\040\144\145\146\151\156\151\164\151\157\156", 57}), &v625))) goto function_error_1024079;
    (void)(v625);
    }
    int64_t v626;
    if ((gubid_error = gubid_fn_1003527(p0, local_1024327, &v626))) goto function_error_1024079;
    int64_t v630;
    if ((gubid_error = gubid_fn_1004557(p0, local_1024208, &v630))) goto function_error_1024079;
    int64_t v631 = (v626 == v630);
    if (v631 != 0) {
    } else {
    int64_t v632;
    if ((gubid_error = gubid_fn_1001036(local_1024327, ((gubid_text){(const unsigned char *)"\164\150\145\040\162\145\164\165\162\156\040\146\165\156\143\164\151\157\156\040\150\141\163\040\141\156\040\151\156\143\157\155\160\141\164\151\142\154\145\040\164\171\160\145", 44}), &v632))) goto function_error_1024079;
    (void)(v632);
    }
    int64_t v634;
    if ((gubid_error = gubid_fn_1001299(&v634))) goto function_error_1024079;
    int64_t local_1024379 = v634;
    (void)local_1024379;
    int64_t v635;
    if ((gubid_error = gubid_lib_7_fn_12(local_1024098, local_1024106, p1, &v635))) goto function_error_1024079;
    (void)(v635);
    int64_t v636;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(56), &v636))) goto function_error_1024079;
    int64_t v637;
    if ((gubid_error = gubid_lib_7_fn_12(v636, local_1024106, local_1024379, &v637))) goto function_error_1024079;
    (void)(v637);
    int64_t v638;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v638))) goto function_error_1024079;
    int64_t local_1024408 = v638;
    (void)local_1024408;
    int64_t v639;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(88), &v639))) goto function_error_1024079;
    int64_t local_1024416 = v639;
    (void)local_1024416;
    int64_t v640;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(96), &v640))) goto function_error_1024079;
    int64_t local_1024424 = v640;
    (void)local_1024424;
    int64_t v641;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(104), &v641))) goto function_error_1024079;
    int64_t local_1024432 = v641;
    (void)local_1024432;
    int64_t v642;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(112), &v642))) goto function_error_1024079;
    int64_t local_1024440 = v642;
    (void)local_1024440;
    int64_t v643;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(120), &v643))) goto function_error_1024079;
    int64_t local_1024448 = v643;
    (void)local_1024448;
    int64_t v644;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(128), &v644))) goto function_error_1024079;
    int64_t local_1024456 = v644;
    (void)local_1024456;
    int64_t v645;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(136), &v645))) goto function_error_1024079;
    int64_t local_1024464 = v645;
    (void)local_1024464;
    int64_t v646;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(144), &v646))) goto function_error_1024079;
    int64_t local_1024472 = v646;
    (void)local_1024472;
    int64_t v647;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(152), &v647))) goto function_error_1024079;
    int64_t local_1024480 = v647;
    (void)local_1024480;
    int64_t v648;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(160), &v648))) goto function_error_1024079;
    int64_t local_1024488 = v648;
    (void)local_1024488;
    int64_t v649;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(168), &v649))) goto function_error_1024079;
    int64_t local_1024496 = v649;
    (void)local_1024496;
    int64_t v650;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(176), &v650))) goto function_error_1024079;
    int64_t local_1024504 = v650;
    (void)local_1024504;
    int64_t v651;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v651))) goto function_error_1024079;
    int64_t v652;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(80), v651, &v652))) goto function_error_1024079;
    (void)(v652);
    int64_t v653;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v653))) goto function_error_1024079;
    int64_t v654;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(88), v653, &v654))) goto function_error_1024079;
    (void)(v654);
    int64_t v655;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(96), INT64_C(0), &v655))) goto function_error_1024079;
    (void)(v655);
    int64_t v656;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(104), INT64_C(0), &v656))) goto function_error_1024079;
    (void)(v656);
    int64_t v657;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(112), INT64_C(0), &v657))) goto function_error_1024079;
    (void)(v657);
    int64_t v658;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(120), INT64_C(0), &v658))) goto function_error_1024079;
    (void)(v658);
    int64_t v659;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(128), INT64_C(0), &v659))) goto function_error_1024079;
    (void)(v659);
    int64_t v660;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(136), INT64_C(0), &v660))) goto function_error_1024079;
    (void)(v660);
    int64_t v661;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(144), INT64_C(0), &v661))) goto function_error_1024079;
    (void)(v661);
    int64_t v662;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(152), INT64_C(0), &v662))) goto function_error_1024079;
    (void)(v662);
    int64_t v663;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(160), INT64_C(0), &v663))) goto function_error_1024079;
    (void)(v663);
    int64_t v664;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(168), INT64_C(0), &v664))) goto function_error_1024079;
    (void)(v664);
    int64_t v665;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(176), INT64_C(0), &v665))) goto function_error_1024079;
    (void)(v665);
    int64_t v668;
    if ((gubid_error = gubid_fn_1005204(p0, INT64_C(0), p1, &v668))) goto function_error_1024079;
    (void)(v668);
    int64_t v729;
    if ((gubid_error = gubid_fn_1023909(p0, local_1024379, p1, &v729))) goto function_error_1024079;
    (void)(v729);
    gubid_bytes v730;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\173\012\040\040\040\040\151\156\164\066\064\137\164\040\147\165\142\151\144\137\145\162\162\157\162\040\075\040\060\073\040\151\146\040\050\060\051\040\147\157\164\157\040\146\165\156\143\164\151\157\156\137\145\162\162\157\162\137", 59}), &v730))) goto function_error_1024079;
    int64_t v731;
    if ((gubid_error = gubid_fn_1001154(local_1024379, v730, &v731))) goto function_error_1024079;
    (void)(v731);
    gubid_text v732;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v732))) goto function_error_1024079;
    gubid_bytes v733;
    if ((gubid_error = gubid_lib_3_fn_10(v732, &v733))) goto function_error_1024079;
    int64_t v734;
    if ((gubid_error = gubid_fn_1001154(local_1024379, v733, &v734))) goto function_error_1024079;
    (void)(v734);
    gubid_bytes v735;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v735))) goto function_error_1024079;
    int64_t v736;
    if ((gubid_error = gubid_fn_1001154(local_1024379, v735, &v736))) goto function_error_1024079;
    (void)(v736);
    int64_t local_1024663 = INT64_C(0);
    (void)local_1024663;
    if (0) goto loop_continue_737;
    if (0) goto loop_break_737;
    for (;;) {
    loop_continue_737: ;
    int64_t v738 = (local_1024663 < local_1024246);
    if (v738 == 0) break;
    gubid_bytes v739;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\050\166\157\151\144\051\160", 11}), &v739))) goto function_error_1024079;
    int64_t v740;
    if ((gubid_error = gubid_fn_1001154(local_1024379, v739, &v740))) goto function_error_1024079;
    (void)(v740);
    gubid_text v741;
    if ((gubid_error = gubid_lib_84_fn_6(local_1024663, &v741))) goto function_error_1024079;
    gubid_bytes v742;
    if ((gubid_error = gubid_lib_3_fn_10(v741, &v742))) goto function_error_1024079;
    int64_t v743;
    if ((gubid_error = gubid_fn_1001154(local_1024379, v742, &v743))) goto function_error_1024079;
    (void)(v743);
    gubid_bytes v744;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v744))) goto function_error_1024079;
    int64_t v745;
    if ((gubid_error = gubid_fn_1001154(local_1024379, v744, &v745))) goto function_error_1024079;
    (void)(v745);
    int64_t v746;
    if ((gubid_error = gubid_add(local_1024663, INT64_C(1), &v746))) goto function_error_1024079;
    local_1024663 = v746;
    (void)local_1024663;
    }
    loop_break_737: ;
    int64_t v2893;
    if ((gubid_error = gubid_fn_1020203(p0, local_1024218, local_1024238, local_1024379, p1, local_1024228, local_1024327, INT64_C(0), INT64_C(1), INT64_C(0), &v2893))) goto function_error_1024079;
    (void)(v2893);
    gubid_bytes v2894;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\146\165\156\143\164\151\157\156\137\145\162\162\157\162\137", 19}), &v2894))) goto function_error_1024079;
    int64_t v2895;
    if ((gubid_error = gubid_fn_1001154(local_1024379, v2894, &v2895))) goto function_error_1024079;
    (void)(v2895);
    gubid_text v2896;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v2896))) goto function_error_1024079;
    gubid_bytes v2897;
    if ((gubid_error = gubid_lib_3_fn_10(v2896, &v2897))) goto function_error_1024079;
    int64_t v2898;
    if ((gubid_error = gubid_fn_1001154(local_1024379, v2897, &v2898))) goto function_error_1024079;
    (void)(v2898);
    gubid_bytes v2899;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\072\040\162\145\164\165\162\156\040\147\165\142\151\144\137\145\162\162\157\162\073\012\175\012", 24}), &v2899))) goto function_error_1024079;
    int64_t v2900;
    if ((gubid_error = gubid_fn_1001154(local_1024379, v2899, &v2900))) goto function_error_1024079;
    (void)(v2900);
    int64_t v2901;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(80), &v2901))) goto function_error_1024079;
    int64_t v2902;
    if ((gubid_error = gubid_lib_7_fn_10(v2901, &v2902))) goto function_error_1024079;
    (void)(v2902);
    int64_t v2903;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(88), &v2903))) goto function_error_1024079;
    int64_t v2904;
    if ((gubid_error = gubid_lib_7_fn_10(v2903, &v2904))) goto function_error_1024079;
    (void)(v2904);
    int64_t v2905;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(80), local_1024408, &v2905))) goto function_error_1024079;
    (void)(v2905);
    int64_t v2906;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(88), local_1024416, &v2906))) goto function_error_1024079;
    (void)(v2906);
    int64_t v2907;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(96), local_1024424, &v2907))) goto function_error_1024079;
    (void)(v2907);
    int64_t v2908;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(104), local_1024432, &v2908))) goto function_error_1024079;
    (void)(v2908);
    int64_t v2909;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(112), local_1024440, &v2909))) goto function_error_1024079;
    (void)(v2909);
    int64_t v2910;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(120), local_1024448, &v2910))) goto function_error_1024079;
    (void)(v2910);
    int64_t v2911;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(128), local_1024456, &v2911))) goto function_error_1024079;
    (void)(v2911);
    int64_t v2912;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(136), local_1024464, &v2912))) goto function_error_1024079;
    (void)(v2912);
    int64_t v2913;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(144), local_1024472, &v2913))) goto function_error_1024079;
    (void)(v2913);
    int64_t v2914;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(152), local_1024480, &v2914))) goto function_error_1024079;
    (void)(v2914);
    int64_t v2915;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(160), local_1024488, &v2915))) goto function_error_1024079;
    (void)(v2915);
    int64_t v2916;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(168), local_1024496, &v2916))) goto function_error_1024079;
    (void)(v2916);
    int64_t v2917;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(176), local_1024504, &v2917))) goto function_error_1024079;
    (void)(v2917);
    int64_t v2918;
    if ((gubid_error = gubid_lib_9_fn_15(p0, INT64_C(72), local_1024152, &v2918))) goto function_error_1024079;
    (void)(v2918);
    *result = INT64_C(0);
    return 0;
    function_error_1024079: return gubid_error;
}

static int64_t gubid_fn_1024909(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1024909;
    (void)p0;
    (void)p1;
    int64_t v3029;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(272), &v3029))) goto function_error_1024909;
    int64_t local_1024928 = v3029;
    (void)local_1024928;
    int64_t v3030;
    if ((gubid_error = gubid_lib_7_fn_21(local_1024928, p1, &v3030))) goto function_error_1024909;
    int64_t local_1024936 = v3030;
    (void)local_1024936;
    int64_t local_1024939 = INT64_C(0);
    (void)local_1024939;
    int64_t v3031;
    if ((gubid_error = gubid_lib_7_fn_2(local_1024928, &v3031))) goto function_error_1024909;
    int64_t v3032 = (local_1024936 < v3031);
    if (v3032 != 0) {
    int64_t v3033;
    if ((gubid_error = gubid_lib_7_fn_3(local_1024928, local_1024936, &v3033))) goto function_error_1024909;
    int64_t v3034 = (v3033 == p1);
    local_1024939 = v3034;
    (void)local_1024939;
    } else {
    }
    *result = local_1024939;
    return 0;
    function_error_1024909: return gubid_error;
}

static int64_t gubid_fn_1024973(int64_t p0, int64_t p1, gubid_text p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1024973;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v3623;
    if ((gubid_error = gubid_fn_1024909(p0, INT64_C(2), &v3623))) goto function_error_1024973;
    if (v3623 != 0) {
    gubid_bytes v3624;
    if ((gubid_error = gubid_lib_3_fn_10(p2, &v3624))) goto function_error_1024973;
    int64_t v3625;
    if ((gubid_error = gubid_fn_1001154(p1, v3624, &v3625))) goto function_error_1024973;
    (void)(v3625);
    gubid_bytes v3626;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\151\157\137\143\154\145\141\156\165\160\050\051\073\012", 20}), &v3626))) goto function_error_1024973;
    int64_t v3627;
    if ((gubid_error = gubid_fn_1001154(p1, v3626, &v3627))) goto function_error_1024973;
    (void)(v3627);
    } else {
    }
    int64_t v3628;
    if ((gubid_error = gubid_fn_1024909(p0, INT64_C(3), &v3628))) goto function_error_1024973;
    if (v3628 != 0) {
    gubid_bytes v3629;
    if ((gubid_error = gubid_lib_3_fn_10(p2, &v3629))) goto function_error_1024973;
    int64_t v3630;
    if ((gubid_error = gubid_fn_1001154(p1, v3629, &v3630))) goto function_error_1024973;
    (void)(v3630);
    gubid_bytes v3631;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\142\171\164\145\163\137\143\154\145\141\156\165\160\050\051\073\012", 23}), &v3631))) goto function_error_1024973;
    int64_t v3632;
    if ((gubid_error = gubid_fn_1001154(p1, v3631, &v3632))) goto function_error_1024973;
    (void)(v3632);
    } else {
    }
    int64_t v3633;
    if ((gubid_error = gubid_fn_1024909(p0, INT64_C(4), &v3633))) goto function_error_1024973;
    if (v3633 != 0) {
    gubid_bytes v3634;
    if ((gubid_error = gubid_lib_3_fn_10(p2, &v3634))) goto function_error_1024973;
    int64_t v3635;
    if ((gubid_error = gubid_fn_1001154(p1, v3634, &v3635))) goto function_error_1024973;
    (void)(v3635);
    gubid_bytes v3636;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\142\151\156\141\162\171\137\146\151\154\145\137\143\154\145\141\156\165\160\050\051\073\012", 29}), &v3636))) goto function_error_1024973;
    int64_t v3637;
    if ((gubid_error = gubid_fn_1001154(p1, v3636, &v3637))) goto function_error_1024973;
    (void)(v3637);
    } else {
    }
    int64_t v3638;
    if ((gubid_error = gubid_fn_1024909(p0, INT64_C(5), &v3638))) goto function_error_1024973;
    if (v3638 != 0) {
    gubid_bytes v3639;
    if ((gubid_error = gubid_lib_3_fn_10(p2, &v3639))) goto function_error_1024973;
    int64_t v3640;
    if ((gubid_error = gubid_fn_1001154(p1, v3639, &v3640))) goto function_error_1024973;
    (void)(v3640);
    gubid_bytes v3641;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\156\165\155\145\162\151\143\137\142\165\146\146\145\162\137\143\154\145\141\156\165\160\050\051\073\012", 32}), &v3641))) goto function_error_1024973;
    int64_t v3642;
    if ((gubid_error = gubid_fn_1001154(p1, v3641, &v3642))) goto function_error_1024973;
    (void)(v3642);
    } else {
    }
    int64_t v3643;
    if ((gubid_error = gubid_fn_1024909(p0, INT64_C(6), &v3643))) goto function_error_1024973;
    if (v3643 != 0) {
    gubid_bytes v3644;
    if ((gubid_error = gubid_lib_3_fn_10(p2, &v3644))) goto function_error_1024973;
    int64_t v3645;
    if ((gubid_error = gubid_fn_1001154(p1, v3644, &v3645))) goto function_error_1024973;
    (void)(v3645);
    gubid_bytes v3646;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\160\157\163\151\164\151\157\156\145\144\137\146\151\154\145\137\143\154\145\141\156\165\160\050\051\073\012", 33}), &v3646))) goto function_error_1024973;
    int64_t v3647;
    if ((gubid_error = gubid_fn_1001154(p1, v3646, &v3647))) goto function_error_1024973;
    (void)(v3647);
    } else {
    }
    int64_t v3648;
    if ((gubid_error = gubid_fn_1024909(p0, INT64_C(84), &v3648))) goto function_error_1024973;
    if (v3648 != 0) {
    gubid_bytes v3649;
    if ((gubid_error = gubid_lib_3_fn_10(p2, &v3649))) goto function_error_1024973;
    int64_t v3650;
    if ((gubid_error = gubid_fn_1001154(p1, v3649, &v3650))) goto function_error_1024973;
    (void)(v3650);
    gubid_bytes v3651;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\147\165\142\151\144\137\160\162\157\143\145\163\163\137\143\154\145\141\156\165\160\050\051\073\012", 25}), &v3651))) goto function_error_1024973;
    int64_t v3652;
    if ((gubid_error = gubid_fn_1001154(p1, v3651, &v3652))) goto function_error_1024973;
    (void)(v3652);
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1024973: return gubid_error;
}

static int64_t gubid_fn_1025177(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1025177;
    (void)p0;
    (void)p1;
    (void)p2;
    gubid_bytes v2944;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\164\171\160\145\144\145\146\040\163\164\162\165\143\164\040\173\040", 17}), &v2944))) goto function_error_1025177;
    int64_t v2945;
    if ((gubid_error = gubid_fn_1001154(p1, v2944, &v2945))) goto function_error_1025177;
    (void)(v2945);
    int64_t v2946;
    if ((gubid_error = gubid_fn_1001623(p0, p2, &v2946))) goto function_error_1025177;
    int64_t local_1025206 = v2946;
    (void)local_1025206;
    int64_t v2947 = (local_1025206 == INT64_C(0));
    if (v2947 != 0) {
    gubid_bytes v2948;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\165\156\163\151\147\156\145\144\040\143\150\141\162\040\137\145\155\160\164\171\073", 21}), &v2948))) goto function_error_1025177;
    int64_t v2949;
    if ((gubid_error = gubid_fn_1001154(p1, v2948, &v2949))) goto function_error_1025177;
    (void)(v2949);
    } else {
    }
    int64_t local_1025231 = INT64_C(0);
    (void)local_1025231;
    if (0) goto loop_continue_2950;
    if (0) goto loop_break_2950;
    for (;;) {
    loop_continue_2950: ;
    int64_t v2951 = (local_1025231 < local_1025206);
    if (v2951 == 0) break;
    if (local_1025231 != 0) {
    gubid_bytes v2952;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040", 1}), &v2952))) goto function_error_1025177;
    int64_t v2953;
    if ((gubid_error = gubid_fn_1001154(p1, v2952, &v2953))) goto function_error_1025177;
    (void)(v2953);
    } else {
    }
    int64_t v2954;
    if ((gubid_error = gubid_fn_1001665(p0, p2, local_1025231, &v2954))) goto function_error_1025177;
    int64_t v2955;
    if ((gubid_error = gubid_fn_1003715(p1, v2954, &v2955))) goto function_error_1025177;
    (void)(v2955);
    gubid_bytes v2956;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\146", 2}), &v2956))) goto function_error_1025177;
    int64_t v2957;
    if ((gubid_error = gubid_fn_1001154(p1, v2956, &v2957))) goto function_error_1025177;
    (void)(v2957);
    gubid_text v2958;
    if ((gubid_error = gubid_lib_84_fn_6(local_1025231, &v2958))) goto function_error_1025177;
    gubid_bytes v2959;
    if ((gubid_error = gubid_lib_3_fn_10(v2958, &v2959))) goto function_error_1025177;
    int64_t v2960;
    if ((gubid_error = gubid_fn_1001154(p1, v2959, &v2960))) goto function_error_1025177;
    (void)(v2960);
    gubid_bytes v2961;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073", 1}), &v2961))) goto function_error_1025177;
    int64_t v2962;
    if ((gubid_error = gubid_fn_1001154(p1, v2961, &v2962))) goto function_error_1025177;
    (void)(v2962);
    int64_t v2963;
    if ((gubid_error = gubid_add(local_1025231, INT64_C(1), &v2963))) goto function_error_1025177;
    local_1025231 = v2963;
    (void)local_1025231;
    }
    loop_break_2950: ;
    gubid_bytes v2964;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\175\040\147\165\142\151\144\137\141\147\147\162\145\147\141\164\145\137", 19}), &v2964))) goto function_error_1025177;
    int64_t v2965;
    if ((gubid_error = gubid_fn_1001154(p1, v2964, &v2965))) goto function_error_1025177;
    (void)(v2965);
    gubid_text v2966;
    if ((gubid_error = gubid_lib_84_fn_6(p2, &v2966))) goto function_error_1025177;
    gubid_bytes v2967;
    if ((gubid_error = gubid_lib_3_fn_10(v2966, &v2967))) goto function_error_1025177;
    int64_t v2968;
    if ((gubid_error = gubid_fn_1001154(p1, v2967, &v2968))) goto function_error_1025177;
    (void)(v2968);
    gubid_bytes v2969;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v2969))) goto function_error_1025177;
    int64_t v2970;
    if ((gubid_error = gubid_fn_1001154(p1, v2969, &v2970))) goto function_error_1025177;
    (void)(v2970);
    *result = INT64_C(0);
    return 0;
    function_error_1025177: return gubid_error;
}

static int64_t gubid_fn_1025355(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1025355;
    (void)p0;
    int64_t v2937;
    if ((gubid_error = gubid_fn_1001299(&v2937))) goto function_error_1025355;
    int64_t local_1025369 = v2937;
    (void)local_1025369;
    gubid_bytes v2938;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\043\151\156\143\154\165\144\145\040\074\163\164\144\151\156\164\056\150\076\012\043\151\156\143\154\165\144\145\040\074\163\164\144\144\145\146\056\150\076\012\043\151\156\143\154\165\144\145\040\074\151\156\164\164\171\160\145\163\056\150\076\012\043\151\156\143\154\165\144\145\040\074\163\164\144\151\157\056\150\076\012\164\171\160\145\144\145\146\040\163\164\162\165\143\164\040\173\040\143\157\156\163\164\040\165\156\163\151\147\156\145\144\040\143\150\141\162\040\052\144\141\164\141\073\040\163\151\172\145\137\164\040\154\145\156\147\164\150\073\040\175\040\147\165\142\151\144\137\164\145\170\164\073\012\164\171\160\145\144\145\146\040\163\164\162\165\143\164\040\173\040\143\157\156\163\164\040\165\156\163\151\147\156\145\144\040\143\150\141\162\040\052\144\141\164\141\073\040\163\151\172\145\137\164\040\154\145\156\147\164\150\073\040\175\040\147\165\142\151\144\137\142\171\164\145\163\073\012", 228}), &v2938))) goto function_error_1025355;
    int64_t v2939;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v2938, &v2939))) goto function_error_1025355;
    (void)(v2939);
    int64_t v2940;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(232), &v2940))) goto function_error_1025355;
    int64_t local_1025386 = v2940;
    (void)local_1025386;
    int64_t local_1025389 = INT64_C(0);
    (void)local_1025389;
    if (0) goto loop_continue_2941;
    if (0) goto loop_break_2941;
    for (;;) {
    loop_continue_2941: ;
    int64_t v2942;
    if ((gubid_error = gubid_lib_7_fn_2(local_1025386, &v2942))) goto function_error_1025355;
    int64_t v2943 = (local_1025389 < v2942);
    if (v2943 == 0) break;
    int64_t v2971;
    if ((gubid_error = gubid_lib_7_fn_3(local_1025386, local_1025389, &v2971))) goto function_error_1025355;
    int64_t v2972;
    if ((gubid_error = gubid_fn_1025177(p0, local_1025369, v2971, &v2972))) goto function_error_1025355;
    (void)(v2972);
    int64_t v2973;
    if ((gubid_error = gubid_add(local_1025389, INT64_C(1), &v2973))) goto function_error_1025355;
    local_1025389 = v2973;
    (void)local_1025389;
    }
    loop_break_2941: ;
    int64_t v2974;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(328), &v2974))) goto function_error_1025355;
    if (v2974 != 0) {
    gubid_bytes v2975;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\141\144\144\050\151\156\164\066\064\137\164\040\141\054\040\151\156\164\066\064\137\164\040\142\054\040\151\156\164\066\064\137\164\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\151\146\040\050\050\142\040\076\040\060\040\046\046\040\141\040\076\040\111\116\124\066\064\137\115\101\130\040\055\040\142\051\040\174\174\040\050\142\040\074\040\060\040\046\046\040\141\040\074\040\111\116\124\066\064\137\115\111\116\040\055\040\142\051\051\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\052\162\145\163\165\154\164\040\075\040\141\040\053\040\142\073\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 180}), &v2975))) goto function_error_1025355;
    int64_t v2976;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v2975, &v2976))) goto function_error_1025355;
    (void)(v2976);
    } else {
    }
    int64_t v2977;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(336), &v2977))) goto function_error_1025355;
    if (v2977 != 0) {
    gubid_bytes v2978;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\141\142\163\157\154\165\164\145\050\151\156\164\066\064\137\164\040\141\054\040\151\156\164\066\064\137\164\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\151\146\040\050\141\040\075\075\040\111\116\124\066\064\137\115\111\116\051\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\052\162\145\163\165\154\164\040\075\040\141\040\074\040\060\040\077\040\055\141\040\072\040\141\073\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 137}), &v2978))) goto function_error_1025355;
    int64_t v2979;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v2978, &v2979))) goto function_error_1025355;
    (void)(v2979);
    } else {
    }
    int64_t v2980;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(344), &v2980))) goto function_error_1025355;
    if (v2980 != 0) {
    gubid_bytes v2981;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\144\151\166\151\144\145\050\151\156\164\066\064\137\164\040\141\054\040\151\156\164\066\064\137\164\040\142\054\040\151\156\164\066\064\137\164\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\151\146\040\050\041\142\051\040\162\145\164\165\162\156\040\064\071\073\012\040\040\040\040\151\146\040\050\141\040\075\075\040\111\116\124\066\064\137\115\111\116\040\046\046\040\142\040\075\075\040\055\061\051\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\052\162\145\163\165\154\164\040\075\040\141\040\057\040\142\073\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 171}), &v2981))) goto function_error_1025355;
    int64_t v2982;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v2981, &v2982))) goto function_error_1025355;
    (void)(v2982);
    } else {
    }
    int64_t v2983;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(352), &v2983))) goto function_error_1025355;
    if (v2983 != 0) {
    gubid_bytes v2984;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\155\165\154\164\151\160\154\171\050\151\156\164\066\064\137\164\040\141\054\040\151\156\164\066\064\137\164\040\142\054\040\151\156\164\066\064\137\164\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\151\146\040\050\050\141\040\076\040\060\040\046\046\040\142\040\076\040\060\040\046\046\040\141\040\076\040\111\116\124\066\064\137\115\101\130\040\057\040\142\051\040\174\174\012\040\040\040\040\040\040\040\040\050\141\040\076\040\060\040\046\046\040\142\040\074\040\060\040\046\046\040\142\040\074\040\111\116\124\066\064\137\115\111\116\040\057\040\141\051\040\174\174\012\040\040\040\040\040\040\040\040\050\141\040\074\040\060\040\046\046\040\142\040\076\040\060\040\046\046\040\141\040\074\040\111\116\124\066\064\137\115\111\116\040\057\040\142\051\040\174\174\012\040\040\040\040\040\040\040\040\050\141\040\074\040\060\040\046\046\040\142\040\074\040\060\040\046\046\040\141\040\074\040\111\116\124\066\064\137\115\101\130\040\057\040\142\051\051\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\052\162\145\163\165\154\164\040\075\040\141\040\052\040\142\073\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 309}), &v2984))) goto function_error_1025355;
    int64_t v2985;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v2984, &v2985))) goto function_error_1025355;
    (void)(v2985);
    } else {
    }
    int64_t v2986;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(360), &v2986))) goto function_error_1025355;
    if (v2986 != 0) {
    gubid_bytes v2987;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\156\145\147\141\164\145\050\151\156\164\066\064\137\164\040\141\054\040\151\156\164\066\064\137\164\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\151\146\040\050\141\040\075\075\040\111\116\124\066\064\137\115\111\116\051\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\052\162\145\163\165\154\164\040\075\040\055\141\073\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 123}), &v2987))) goto function_error_1025355;
    int64_t v2988;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v2987, &v2988))) goto function_error_1025355;
    (void)(v2988);
    } else {
    }
    int64_t v2989;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(368), &v2989))) goto function_error_1025355;
    if (v2989 != 0) {
    gubid_bytes v2990;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\162\145\155\141\151\156\144\145\162\050\151\156\164\066\064\137\164\040\141\054\040\151\156\164\066\064\137\164\040\142\054\040\151\156\164\066\064\137\164\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\151\146\040\050\041\142\051\040\162\145\164\165\162\156\040\064\071\073\012\040\040\040\040\052\162\145\163\165\154\164\040\075\040\050\141\040\075\075\040\111\116\124\066\064\137\115\111\116\040\046\046\040\142\040\075\075\040\055\061\051\040\077\040\060\040\072\040\141\040\045\040\142\073\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 163}), &v2990))) goto function_error_1025355;
    int64_t v2991;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v2990, &v2991))) goto function_error_1025355;
    (void)(v2991);
    } else {
    }
    int64_t v2992;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(376), &v2992))) goto function_error_1025355;
    if (v2992 != 0) {
    gubid_bytes v2993;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\163\165\142\164\162\141\143\164\050\151\156\164\066\064\137\164\040\141\054\040\151\156\164\066\064\137\164\040\142\054\040\151\156\164\066\064\137\164\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\151\146\040\050\050\142\040\076\040\060\040\046\046\040\141\040\074\040\111\116\124\066\064\137\115\111\116\040\053\040\142\051\040\174\174\040\050\142\040\074\040\060\040\046\046\040\141\040\076\040\111\116\124\066\064\137\115\101\130\040\053\040\142\051\051\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\052\162\145\163\165\154\164\040\075\040\141\040\055\040\142\073\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 185}), &v2993))) goto function_error_1025355;
    int64_t v2994;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v2993, &v2994))) goto function_error_1025355;
    (void)(v2994);
    } else {
    }
    int64_t v2995;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(208), &v2995))) goto function_error_1025355;
    if (v2995 != 0) {
    gubid_bytes v2996;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\163\164\141\164\151\143\040\151\156\164\040\147\165\142\151\144\137\151\163\137\141\050\151\156\164\066\064\137\164\040\166\141\154\165\145\054\040\151\156\164\066\064\137\164\040\145\170\160\145\143\164\145\144\051\040\173\012\040\040\040\040\151\146\040\050\166\141\154\165\145\040\075\075\040\061\051\040\166\141\154\165\145\040\075\040\111\116\124\066\064\137\103\050\067\051\073\012\040\040\040\040\167\150\151\154\145\040\050\166\141\154\165\145\051\040\173\012\040\040\040\040\040\040\040\040\151\146\040\050\166\141\154\165\145\040\075\075\040\145\170\160\145\143\164\145\144\051\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\040\040\040\040\163\167\151\164\143\150\040\050\166\141\154\165\145\051\040\173\012", 183}), &v2996))) goto function_error_1025355;
    int64_t v2997;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v2996, &v2997))) goto function_error_1025355;
    (void)(v2997);
    int64_t v2998;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(216), &v2998))) goto function_error_1025355;
    int64_t local_1025617 = v2998;
    (void)local_1025617;
    int64_t local_1025620 = INT64_C(0);
    (void)local_1025620;
    if (0) goto loop_continue_2999;
    if (0) goto loop_break_2999;
    for (;;) {
    loop_continue_2999: ;
    int64_t v3000;
    if ((gubid_error = gubid_lib_7_fn_2(local_1025617, &v3000))) goto function_error_1025355;
    int64_t v3001 = (local_1025620 < v3000);
    if (v3001 == 0) break;
    gubid_bytes v3002;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\040\040\040\040\143\141\163\145\040\111\116\124\066\064\137\103\050", 21}), &v3002))) goto function_error_1025355;
    int64_t v3003;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3002, &v3003))) goto function_error_1025355;
    (void)(v3003);
    int64_t v3004;
    if ((gubid_error = gubid_lib_7_fn_3(local_1025617, local_1025620, &v3004))) goto function_error_1025355;
    gubid_text v3005;
    if ((gubid_error = gubid_lib_84_fn_6(v3004, &v3005))) goto function_error_1025355;
    gubid_bytes v3006;
    if ((gubid_error = gubid_lib_3_fn_10(v3005, &v3006))) goto function_error_1025355;
    int64_t v3007;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3006, &v3007))) goto function_error_1025355;
    (void)(v3007);
    gubid_bytes v3008;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\072\040\166\141\154\165\145\040\075\040\111\116\124\066\064\137\103\050", 19}), &v3008))) goto function_error_1025355;
    int64_t v3009;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3008, &v3009))) goto function_error_1025355;
    (void)(v3009);
    int64_t v3010;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(224), &v3010))) goto function_error_1025355;
    int64_t v3011;
    if ((gubid_error = gubid_lib_7_fn_3(v3010, local_1025620, &v3011))) goto function_error_1025355;
    gubid_text v3012;
    if ((gubid_error = gubid_lib_84_fn_6(v3011, &v3012))) goto function_error_1025355;
    gubid_bytes v3013;
    if ((gubid_error = gubid_lib_3_fn_10(v3012, &v3013))) goto function_error_1025355;
    int64_t v3014;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3013, &v3014))) goto function_error_1025355;
    (void)(v3014);
    gubid_bytes v3015;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\073\040\142\162\145\141\153\073\012", 10}), &v3015))) goto function_error_1025355;
    int64_t v3016;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3015, &v3016))) goto function_error_1025355;
    (void)(v3016);
    int64_t v3017;
    if ((gubid_error = gubid_add(local_1025620, INT64_C(1), &v3017))) goto function_error_1025355;
    local_1025620 = v3017;
    (void)local_1025620;
    }
    loop_break_2999: ;
    gubid_bytes v3018;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\040\040\040\040\144\145\146\141\165\154\164\072\040\162\145\164\165\162\156\040\060\073\012\040\040\040\040\040\040\040\040\175\012\040\040\040\040\175\012\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 59}), &v3018))) goto function_error_1025355;
    int64_t v3019;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3018, &v3019))) goto function_error_1025355;
    (void)(v3019);
    } else {
    }
    gubid_bytes v3020;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012", 1}), &v3020))) goto function_error_1025355;
    int64_t v3021;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3020, &v3021))) goto function_error_1025355;
    (void)(v3021);
    int64_t v3022;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(200), &v3022))) goto function_error_1025355;
    int64_t local_1025743 = v3022;
    (void)local_1025743;
    int64_t local_1025746 = INT64_C(0);
    (void)local_1025746;
    if (0) goto loop_continue_3023;
    if (0) goto loop_break_3023;
    for (;;) {
    loop_continue_3023: ;
    int64_t v3024;
    if ((gubid_error = gubid_lib_7_fn_2(local_1025743, &v3024))) goto function_error_1025355;
    int64_t v3025 = (local_1025746 < v3024);
    if (v3025 == 0) break;
    int64_t v3026;
    if ((gubid_error = gubid_lib_7_fn_3(local_1025743, local_1025746, &v3026))) goto function_error_1025355;
    int64_t v3027;
    if ((gubid_error = gubid_fn_1001245(local_1025369, v3026, &v3027))) goto function_error_1025355;
    (void)(v3027);
    int64_t v3028;
    if ((gubid_error = gubid_add(local_1025746, INT64_C(1), &v3028))) goto function_error_1025355;
    local_1025746 = v3028;
    (void)local_1025746;
    }
    loop_break_3023: ;
    int64_t v3035;
    if ((gubid_error = gubid_fn_1024909(p0, INT64_C(2), &v3035))) goto function_error_1025355;
    if (v3035 != 0) {
    gubid_bytes v3036;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\166\157\151\144\040\147\165\142\151\144\137\151\157\137\143\154\145\141\156\165\160\050\166\157\151\144\051\073\012", 36}), &v3036))) goto function_error_1025355;
    int64_t v3037;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3036, &v3037))) goto function_error_1025355;
    (void)(v3037);
    } else {
    }
    int64_t v3038;
    if ((gubid_error = gubid_fn_1024909(p0, INT64_C(3), &v3038))) goto function_error_1025355;
    if (v3038 != 0) {
    gubid_bytes v3039;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\166\157\151\144\040\147\165\142\151\144\137\142\171\164\145\163\137\143\154\145\141\156\165\160\050\166\157\151\144\051\073\012", 39}), &v3039))) goto function_error_1025355;
    int64_t v3040;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3039, &v3040))) goto function_error_1025355;
    (void)(v3040);
    } else {
    }
    int64_t v3041;
    if ((gubid_error = gubid_fn_1024909(p0, INT64_C(4), &v3041))) goto function_error_1025355;
    if (v3041 != 0) {
    gubid_bytes v3042;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\166\157\151\144\040\147\165\142\151\144\137\142\151\156\141\162\171\137\146\151\154\145\137\143\154\145\141\156\165\160\050\166\157\151\144\051\073\012", 45}), &v3042))) goto function_error_1025355;
    int64_t v3043;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3042, &v3043))) goto function_error_1025355;
    (void)(v3043);
    } else {
    }
    int64_t v3044;
    if ((gubid_error = gubid_fn_1024909(p0, INT64_C(5), &v3044))) goto function_error_1025355;
    if (v3044 != 0) {
    gubid_bytes v3045;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\166\157\151\144\040\147\165\142\151\144\137\156\165\155\145\162\151\143\137\142\165\146\146\145\162\137\143\154\145\141\156\165\160\050\166\157\151\144\051\073\012", 48}), &v3045))) goto function_error_1025355;
    int64_t v3046;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3045, &v3046))) goto function_error_1025355;
    (void)(v3046);
    } else {
    }
    int64_t v3047;
    if ((gubid_error = gubid_fn_1024909(p0, INT64_C(6), &v3047))) goto function_error_1025355;
    if (v3047 != 0) {
    gubid_bytes v3048;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\166\157\151\144\040\147\165\142\151\144\137\160\157\163\151\164\151\157\156\145\144\137\146\151\154\145\137\143\154\145\141\156\165\160\050\166\157\151\144\051\073\012", 49}), &v3048))) goto function_error_1025355;
    int64_t v3049;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3048, &v3049))) goto function_error_1025355;
    (void)(v3049);
    } else {
    }
    int64_t v3050;
    if ((gubid_error = gubid_fn_1024909(p0, INT64_C(84), &v3050))) goto function_error_1025355;
    if (v3050 != 0) {
    gubid_bytes v3051;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\145\170\164\145\162\156\040\166\157\151\144\040\147\165\142\151\144\137\160\162\157\143\145\163\163\137\143\154\145\141\156\165\160\050\166\157\151\144\051\073\012", 41}), &v3051))) goto function_error_1025355;
    int64_t v3052;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3051, &v3052))) goto function_error_1025355;
    (void)(v3052);
    } else {
    }
    int64_t v3053;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(48), &v3053))) goto function_error_1025355;
    int64_t local_1025928 = v3053;
    (void)local_1025928;
    int64_t v3054;
    if ((gubid_error = gubid_lib_7_fn_2(local_1025928, &v3054))) goto function_error_1025355;
    int64_t local_1025934 = v3054;
    (void)local_1025934;
    int64_t local_1025937 = INT64_C(0);
    (void)local_1025937;
    if (0) goto loop_continue_3055;
    if (0) goto loop_break_3055;
    for (;;) {
    loop_continue_3055: ;
    int64_t v3056 = (local_1025937 < local_1025934);
    if (v3056 == 0) break;
    int64_t v3057;
    if ((gubid_error = gubid_lib_7_fn_3(local_1025928, local_1025937, &v3057))) goto function_error_1025355;
    int64_t v3058;
    if ((gubid_error = gubid_fn_1023909(p0, local_1025369, v3057, &v3058))) goto function_error_1025355;
    (void)(v3058);
    gubid_bytes v3059;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\073\012", 2}), &v3059))) goto function_error_1025355;
    int64_t v3060;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3059, &v3060))) goto function_error_1025355;
    (void)(v3060);
    int64_t v3061;
    if ((gubid_error = gubid_add(local_1025937, INT64_C(1), &v3061))) goto function_error_1025355;
    local_1025937 = v3061;
    (void)local_1025937;
    }
    loop_break_3055: ;
    gubid_bytes v3062;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012", 1}), &v3062))) goto function_error_1025355;
    int64_t v3063;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3062, &v3063))) goto function_error_1025355;
    (void)(v3063);
    int64_t local_1025999 = INT64_C(0);
    (void)local_1025999;
    if (0) goto loop_continue_3064;
    if (0) goto loop_break_3064;
    for (;;) {
    loop_continue_3064: ;
    int64_t v3065 = (local_1025999 < local_1025934);
    if (v3065 == 0) break;
    if (local_1025999 != 0) {
    gubid_bytes v3066;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012", 1}), &v3066))) goto function_error_1025355;
    int64_t v3067;
    if ((gubid_error = gubid_fn_1001154(local_1025369, v3066, &v3067))) goto function_error_1025355;
    (void)(v3067);
    } else {
    }
    int64_t v3068;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(56), &v3068))) goto function_error_1025355;
    int64_t v3069;
    if ((gubid_error = gubid_lib_7_fn_3(v3068, local_1025999, &v3069))) goto function_error_1025355;
    int64_t v3070;
    if ((gubid_error = gubid_fn_1001245(local_1025369, v3069, &v3070))) goto function_error_1025355;
    (void)(v3070);
    int64_t v3071;
    if ((gubid_error = gubid_add(local_1025999, INT64_C(1), &v3071))) goto function_error_1025355;
    local_1025999 = v3071;
    (void)local_1025999;
    }
    loop_break_3064: ;
    *result = local_1025369;
    return 0;
    function_error_1025355: return gubid_error;
}

static int64_t gubid_fn_1026066(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1026066;
    (void)p0;
    (void)p1;
    (void)p2;
    gubid_bytes v3611;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\151\156\164\040\155\141\151\156\050\166\157\151\144\051\040\173\012\040\040\040\040\151\156\164\066\064\137\164\040\162\145\163\165\154\164\073\012\040\040\040\040\151\156\164\066\064\137\164\040\145\162\162\157\162\040\075\040\147\165\142\151\144\137\146\156\137", 67}), &v3611))) goto function_error_1026066;
    int64_t v3612;
    if ((gubid_error = gubid_fn_1001154(p1, v3611, &v3612))) goto function_error_1026066;
    (void)(v3612);
    gubid_text v3613;
    if ((gubid_error = gubid_lib_84_fn_6(p2, &v3613))) goto function_error_1026066;
    gubid_bytes v3614;
    if ((gubid_error = gubid_lib_3_fn_10(v3613, &v3614))) goto function_error_1026066;
    int64_t v3615;
    if ((gubid_error = gubid_fn_1001154(p1, v3614, &v3615))) goto function_error_1026066;
    (void)(v3615);
    gubid_bytes v3616;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050\046\162\145\163\165\154\164\051\073\012\040\040\040\040\151\146\040\050\145\162\162\157\162\051\040\173\012\040\040\040\040\040\040\040\040\151\146\040\050\145\162\162\157\162\040\075\075\040\061\040\174\174\040\145\162\162\157\162\040\075\075\040\111\116\124\066\064\137\103\050", 71}), &v3616))) goto function_error_1026066;
    int64_t v3617;
    if ((gubid_error = gubid_fn_1001154(p1, v3616, &v3617))) goto function_error_1026066;
    (void)(v3617);
    gubid_text v3618;
    if ((gubid_error = gubid_lib_84_fn_6(INT64_C(7), &v3618))) goto function_error_1026066;
    gubid_bytes v3619;
    if ((gubid_error = gubid_lib_3_fn_10(v3618, &v3619))) goto function_error_1026066;
    int64_t v3620;
    if ((gubid_error = gubid_fn_1001154(p1, v3619, &v3620))) goto function_error_1026066;
    (void)(v3620);
    gubid_bytes v3621;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\051\051\012\040\040\040\040\040\040\040\040\040\040\040\040\146\160\165\164\163\050\042\107\125\102\111\104\040\145\162\162\157\162\072\040\151\156\164\066\064\040\157\166\145\162\146\154\157\167\134\156\042\054\040\163\164\144\145\162\162\051\073\012\040\040\040\040\040\040\040\040\145\154\163\145\040\146\160\162\151\156\164\146\050\163\164\144\145\162\162\054\040\042\107\125\102\111\104\040\145\162\162\157\162\072\040\145\170\143\145\160\164\151\157\156\040\045\042\040\120\122\111\144\066\064\040\042\134\156\042\054\040\145\162\162\157\162\051\073\012", 140}), &v3621))) goto function_error_1026066;
    int64_t v3622;
    if ((gubid_error = gubid_fn_1001154(p1, v3621, &v3622))) goto function_error_1026066;
    (void)(v3622);
    int64_t v3653;
    if ((gubid_error = gubid_fn_1024973(p0, p1, ((gubid_text){(const unsigned char *)"\040\040\040\040\040\040\040\040", 8}), &v3653))) goto function_error_1026066;
    (void)(v3653);
    gubid_bytes v3654;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\040\040\040\040\057\052\040\147\165\142\151\144\040\144\145\160\145\156\144\145\156\143\171\040\143\154\145\141\156\165\160\040\052\057\012\040\040\040\040\040\040\040\040\162\145\164\165\162\156\040\061\073\012\040\040\040\040\175\012", 63}), &v3654))) goto function_error_1026066;
    int64_t v3655;
    if ((gubid_error = gubid_fn_1001154(p1, v3654, &v3655))) goto function_error_1026066;
    (void)(v3655);
    int64_t v3656;
    if ((gubid_error = gubid_fn_1024909(p0, INT64_C(84), &v3656))) goto function_error_1026066;
    if (v3656 != 0) {
    gubid_bytes v3657;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\151\146\040\050\162\145\163\165\154\164\040\074\040\060\040\174\174\040\162\145\163\165\154\164\040\076\040\062\065\065\051\040\173\012\040\040\040\040\040\040\040\040\146\160\162\151\156\164\146\050\163\164\144\145\162\162\054\040\042\107\125\102\111\104\040\145\162\162\157\162\072\040\145\170\151\164\040\163\164\141\164\165\163\040\045\042\040\120\122\111\144\066\064\040\042\040\151\163\040\157\165\164\163\151\144\145\040\060\056\056\062\065\065\134\156\042\054\040\162\145\163\165\154\164\051\073\012\040\040\040\040\040\040\040\040\162\145\163\165\154\164\040\075\040\061\073\012\040\040\040\040\175\012", 157}), &v3657))) goto function_error_1026066;
    int64_t v3658;
    if ((gubid_error = gubid_fn_1001154(p1, v3657, &v3658))) goto function_error_1026066;
    (void)(v3658);
    } else {
    gubid_bytes v3659;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\160\162\151\156\164\146\050\042\045\042\040\120\122\111\144\066\064\040\042\134\156\042\054\040\162\145\163\165\154\164\051\073\012", 37}), &v3659))) goto function_error_1026066;
    int64_t v3660;
    if ((gubid_error = gubid_fn_1001154(p1, v3659, &v3660))) goto function_error_1026066;
    (void)(v3660);
    }
    int64_t v3661;
    if ((gubid_error = gubid_fn_1024973(p0, p1, ((gubid_text){(const unsigned char *)"\040\040\040\040", 4}), &v3661))) goto function_error_1026066;
    (void)(v3661);
    gubid_bytes v3662;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\057\052\040\147\165\142\151\144\040\144\145\160\145\156\144\145\156\143\171\040\143\154\145\141\156\165\160\040\052\057\012", 35}), &v3662))) goto function_error_1026066;
    int64_t v3663;
    if ((gubid_error = gubid_fn_1001154(p1, v3662, &v3663))) goto function_error_1026066;
    (void)(v3663);
    int64_t v3664;
    if ((gubid_error = gubid_fn_1024909(p0, INT64_C(84), &v3664))) goto function_error_1026066;
    if (v3664 != 0) {
    gubid_bytes v3665;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\162\145\164\165\162\156\040\050\151\156\164\051\162\145\163\165\154\164\073\012\175\012", 26}), &v3665))) goto function_error_1026066;
    int64_t v3666;
    if ((gubid_error = gubid_fn_1001154(p1, v3665, &v3666))) goto function_error_1026066;
    (void)(v3666);
    } else {
    gubid_bytes v3667;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\040\040\040\162\145\164\165\162\156\040\060\073\012\175\012", 16}), &v3667))) goto function_error_1026066;
    int64_t v3668;
    if ((gubid_error = gubid_fn_1001154(p1, v3667, &v3668))) goto function_error_1026066;
    (void)(v3668);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1026066: return gubid_error;
}

static int64_t gubid_fn_1026231(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1026231;
    (void)p0;
    (void)p1;
    int64_t v3204;
    if ((gubid_error = gubid_fn_1001076(p0, INT64_C(1), &v3204))) goto function_error_1026231;
    int64_t local_1026250 = v3204;
    (void)local_1026250;
    int64_t v3205;
    if ((gubid_error = gubid_add(local_1026250, INT64_C(8), &v3205))) goto function_error_1026231;
    int64_t v3206;
    if ((gubid_error = gubid_lib_6_fn_13(p0, v3205, p1, &v3206))) goto function_error_1026231;
    (void)(v3206);
    *result = INT64_C(0);
    return 0;
    function_error_1026231: return gubid_error;
}

static int64_t gubid_fn_1026269(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1026269;
    (void)p0;
    (void)p1;
    int64_t v3148;
    if ((gubid_error = gubid_lib_6_fn_12(p0, p1, &v3148))) goto function_error_1026269;
    int64_t local_1026288 = v3148;
    (void)local_1026288;
    int64_t v3149 = (local_1026288 < INT64_C(128));
    if (v3149 != 0) {
    int64_t v3150;
    if ((gubid_error = gubid_multiply(local_1026288, INT64_C(8), &v3150))) goto function_error_1026269;
    int64_t v3151;
    if ((gubid_error = gubid_add(v3150, INT64_C(1), &v3151))) goto function_error_1026269;
    *result = v3151;
    return 0;
    } else {
    }
    int64_t local_1026318 = INT64_C(2);
    (void)local_1026318;
    int64_t v3152;
    if ((gubid_error = gubid_subtract(local_1026288, INT64_C(192), &v3152))) goto function_error_1026269;
    int64_t local_1026326 = v3152;
    (void)local_1026326;
    int64_t v3153 = (INT64_C(223) < local_1026288);
    if (v3153 != 0) {
    local_1026318 = INT64_C(3);
    (void)local_1026318;
    int64_t v3154;
    if ((gubid_error = gubid_subtract(local_1026288, INT64_C(224), &v3154))) goto function_error_1026269;
    local_1026326 = v3154;
    (void)local_1026326;
    } else {
    }
    int64_t v3155 = (INT64_C(239) < local_1026288);
    if (v3155 != 0) {
    local_1026318 = INT64_C(4);
    (void)local_1026318;
    int64_t v3156;
    if ((gubid_error = gubid_subtract(local_1026288, INT64_C(240), &v3156))) goto function_error_1026269;
    local_1026326 = v3156;
    (void)local_1026326;
    } else {
    }
    int64_t local_1026373 = INT64_C(1);
    (void)local_1026373;
    if (0) goto loop_continue_3157;
    if (0) goto loop_break_3157;
    for (;;) {
    loop_continue_3157: ;
    int64_t v3158 = (local_1026373 < local_1026318);
    if (v3158 == 0) break;
    int64_t v3159;
    if ((gubid_error = gubid_multiply(local_1026326, INT64_C(64), &v3159))) goto function_error_1026269;
    int64_t v3160;
    if ((gubid_error = gubid_add(p1, local_1026373, &v3160))) goto function_error_1026269;
    int64_t v3161;
    if ((gubid_error = gubid_lib_6_fn_12(p0, v3160, &v3161))) goto function_error_1026269;
    int64_t v3162;
    if ((gubid_error = gubid_subtract(v3161, INT64_C(128), &v3162))) goto function_error_1026269;
    int64_t v3163;
    if ((gubid_error = gubid_add(v3159, v3162, &v3163))) goto function_error_1026269;
    local_1026326 = v3163;
    (void)local_1026326;
    int64_t v3164;
    if ((gubid_error = gubid_add(local_1026373, INT64_C(1), &v3164))) goto function_error_1026269;
    local_1026373 = v3164;
    (void)local_1026373;
    }
    loop_break_3157: ;
    int64_t v3165;
    if ((gubid_error = gubid_multiply(local_1026326, INT64_C(8), &v3165))) goto function_error_1026269;
    int64_t v3166;
    if ((gubid_error = gubid_add(v3165, local_1026318, &v3166))) goto function_error_1026269;
    *result = v3166;
    return 0;
    function_error_1026269: return gubid_error;
}

static int64_t gubid_fn_1026444(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1026444;
    (void)p0;
    int64_t local_1026457 = INT64_C(0);
    (void)local_1026457;
    int64_t v3171 = (INT64_C(8) < p0);
    int64_t v3172 = (v3171 != 0);
    if (v3172) {
    int64_t v3173 = (p0 < INT64_C(14));
    v3172 = (v3173 != 0);
    }
    if (v3172 != 0) {
    local_1026457 = INT64_C(1);
    (void)local_1026457;
    } else {
    }
    int64_t v3174 = (INT64_C(27) < p0);
    int64_t v3175 = (v3174 != 0);
    if (v3175) {
    int64_t v3176 = (p0 < INT64_C(33));
    v3175 = (v3176 != 0);
    }
    if (v3175 != 0) {
    local_1026457 = INT64_C(1);
    (void)local_1026457;
    } else {
    }
    int64_t v3177 = (INT64_C(132) < p0);
    int64_t v3178 = (v3177 != 0);
    if (v3178) {
    int64_t v3179 = (p0 < INT64_C(134));
    v3178 = (v3179 != 0);
    }
    if (v3178 != 0) {
    local_1026457 = INT64_C(1);
    (void)local_1026457;
    } else {
    }
    int64_t v3180 = (INT64_C(159) < p0);
    int64_t v3181 = (v3180 != 0);
    if (v3181) {
    int64_t v3182 = (p0 < INT64_C(161));
    v3181 = (v3182 != 0);
    }
    if (v3181 != 0) {
    local_1026457 = INT64_C(1);
    (void)local_1026457;
    } else {
    }
    int64_t v3183 = (INT64_C(5759) < p0);
    int64_t v3184 = (v3183 != 0);
    if (v3184) {
    int64_t v3185 = (p0 < INT64_C(5761));
    v3184 = (v3185 != 0);
    }
    if (v3184 != 0) {
    local_1026457 = INT64_C(1);
    (void)local_1026457;
    } else {
    }
    int64_t v3186 = (INT64_C(8191) < p0);
    int64_t v3187 = (v3186 != 0);
    if (v3187) {
    int64_t v3188 = (p0 < INT64_C(8203));
    v3187 = (v3188 != 0);
    }
    if (v3187 != 0) {
    local_1026457 = INT64_C(1);
    (void)local_1026457;
    } else {
    }
    int64_t v3189 = (INT64_C(8231) < p0);
    int64_t v3190 = (v3189 != 0);
    if (v3190) {
    int64_t v3191 = (p0 < INT64_C(8234));
    v3190 = (v3191 != 0);
    }
    if (v3190 != 0) {
    local_1026457 = INT64_C(1);
    (void)local_1026457;
    } else {
    }
    int64_t v3192 = (INT64_C(8238) < p0);
    int64_t v3193 = (v3192 != 0);
    if (v3193) {
    int64_t v3194 = (p0 < INT64_C(8240));
    v3193 = (v3194 != 0);
    }
    if (v3193 != 0) {
    local_1026457 = INT64_C(1);
    (void)local_1026457;
    } else {
    }
    int64_t v3195 = (INT64_C(8286) < p0);
    int64_t v3196 = (v3195 != 0);
    if (v3196) {
    int64_t v3197 = (p0 < INT64_C(8288));
    v3196 = (v3197 != 0);
    }
    if (v3196 != 0) {
    local_1026457 = INT64_C(1);
    (void)local_1026457;
    } else {
    }
    int64_t v3198 = (INT64_C(12287) < p0);
    int64_t v3199 = (v3198 != 0);
    if (v3199) {
    int64_t v3200 = (p0 < INT64_C(12289));
    v3199 = (v3200 != 0);
    }
    if (v3199 != 0) {
    local_1026457 = INT64_C(1);
    (void)local_1026457;
    } else {
    }
    *result = local_1026457;
    return 0;
    function_error_1026444: return gubid_error;
}

static int64_t gubid_fn_1026713(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1026713;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v3140;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v3140))) goto function_error_1026713;
    int64_t local_1026733 = v3140;
    (void)local_1026733;
    int64_t v3141;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v3141))) goto function_error_1026713;
    int64_t v3142;
    if ((gubid_error = gubid_fn_1000824(v3141, local_1026733, INT64_C(2), p2, &v3142))) goto function_error_1026713;
    int64_t local_1026750 = v3142;
    (void)local_1026750;
    int64_t local_1026753 = INT64_C(0);
    (void)local_1026753;
    int64_t v3143 = (INT64_C(0) < local_1026750);
    if (v3143 != 0) {
    int64_t v3144;
    if ((gubid_error = gubid_lib_6_fn_28(local_1026733, INT64_C(24), &v3144))) goto function_error_1026713;
    local_1026753 = v3144;
    (void)local_1026753;
    } else {
    }
    int64_t v3145;
    if ((gubid_error = gubid_fn_1001299(&v3145))) goto function_error_1026713;
    int64_t local_1026777 = v3145;
    (void)local_1026777;
    int64_t local_1026780 = INT64_C(0);
    (void)local_1026780;
    int64_t local_1026783 = INT64_C(0);
    (void)local_1026783;
    int64_t local_1026786 = INT64_C(0);
    (void)local_1026786;
    if (0) goto loop_continue_3146;
    if (0) goto loop_break_3146;
    for (;;) {
    loop_continue_3146: ;
    int64_t v3147 = (local_1026780 < local_1026753);
    if (v3147 == 0) break;
    int64_t v3167;
    if ((gubid_error = gubid_add(INT64_C(32), local_1026780, &v3167))) goto function_error_1026713;
    int64_t v3168;
    if ((gubid_error = gubid_fn_1026269(local_1026733, v3167, &v3168))) goto function_error_1026713;
    int64_t local_1026820 = v3168;
    (void)local_1026820;
    int64_t v3169;
    if ((gubid_error = gubid_divide(local_1026820, INT64_C(8), &v3169))) goto function_error_1026713;
    int64_t local_1026828 = v3169;
    (void)local_1026828;
    int64_t v3170;
    if ((gubid_error = gubid_remainder(local_1026820, INT64_C(8), &v3170))) goto function_error_1026713;
    int64_t local_1026836 = v3170;
    (void)local_1026836;
    int64_t v3201;
    if ((gubid_error = gubid_fn_1026444(local_1026828, &v3201))) goto function_error_1026713;
    if (v3201 != 0) {
    int64_t v3202;
    if ((gubid_error = gubid_lib_6_fn_28(local_1026777, INT64_C(0), &v3202))) goto function_error_1026713;
    int64_t v3203 = (INT64_C(0) < v3202);
    local_1026783 = v3203;
    (void)local_1026783;
    } else {
    if (local_1026783 != 0) {
    int64_t v3207;
    if ((gubid_error = gubid_fn_1026231(local_1026777, INT64_C(32), &v3207))) goto function_error_1026713;
    (void)(v3207);
    local_1026783 = INT64_C(0);
    (void)local_1026783;
    local_1026786 = INT64_C(32);
    (void)local_1026786;
    } else {
    }
    int64_t v3208 = (local_1026828 == INT64_C(47));
    int64_t v3209 = (v3208 != 0);
    if (v3209) {
    int64_t v3210 = (local_1026786 == INT64_C(42));
    v3209 = (v3210 != 0);
    }
    if (v3209 != 0) {
    int64_t v3211;
    if ((gubid_error = gubid_fn_1026231(local_1026777, INT64_C(32), &v3211))) goto function_error_1026713;
    (void)(v3211);
    } else {
    }
    int64_t local_1026909 = INT64_C(0);
    (void)local_1026909;
    if (0) goto loop_continue_3212;
    if (0) goto loop_break_3212;
    for (;;) {
    loop_continue_3212: ;
    int64_t v3213 = (local_1026909 < local_1026836);
    if (v3213 == 0) break;
    int64_t v3214;
    if ((gubid_error = gubid_add(INT64_C(32), local_1026780, &v3214))) goto function_error_1026713;
    int64_t v3215;
    if ((gubid_error = gubid_add(v3214, local_1026909, &v3215))) goto function_error_1026713;
    int64_t v3216;
    if ((gubid_error = gubid_lib_6_fn_12(local_1026733, v3215, &v3216))) goto function_error_1026713;
    int64_t v3217;
    if ((gubid_error = gubid_fn_1026231(local_1026777, v3216, &v3217))) goto function_error_1026713;
    (void)(v3217);
    int64_t v3218;
    if ((gubid_error = gubid_add(local_1026909, INT64_C(1), &v3218))) goto function_error_1026713;
    local_1026909 = v3218;
    (void)local_1026909;
    }
    loop_break_3212: ;
    local_1026786 = local_1026828;
    (void)local_1026786;
    }
    int64_t v3219;
    if ((gubid_error = gubid_add(local_1026780, local_1026836, &v3219))) goto function_error_1026713;
    local_1026780 = v3219;
    (void)local_1026780;
    }
    loop_break_3146: ;
    int64_t v3220;
    if ((gubid_error = gubid_lib_6_fn_28(local_1026777, INT64_C(0), &v3220))) goto function_error_1026713;
    if (v3220 != 0) {
    gubid_bytes v3221;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\057\052\040", 4}), &v3221))) goto function_error_1026713;
    int64_t v3222;
    if ((gubid_error = gubid_fn_1001154(p1, v3221, &v3222))) goto function_error_1026713;
    (void)(v3222);
    int64_t v3223;
    if ((gubid_error = gubid_fn_1001245(p1, local_1026777, &v3223))) goto function_error_1026713;
    (void)(v3223);
    gubid_bytes v3224;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\052\057", 3}), &v3224))) goto function_error_1026713;
    int64_t v3225;
    if ((gubid_error = gubid_fn_1001154(p1, v3224, &v3225))) goto function_error_1026713;
    (void)(v3225);
    } else {
    int64_t v3226;
    if ((gubid_error = gubid_lib_6_fn_17(local_1026777, &v3226))) goto function_error_1026713;
    (void)(v3226);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1026713: return gubid_error;
}

static int64_t gubid_fn_1027014(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1027014;
    (void)p0;
    (void)p1;
    gubid_bytes v3503;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\134\165", 2}), &v3503))) goto function_error_1027014;
    int64_t v3504;
    if ((gubid_error = gubid_fn_1001154(p0, v3503, &v3504))) goto function_error_1027014;
    (void)(v3504);
    int64_t local_1027037 = INT64_C(4096);
    (void)local_1027037;
    if (0) goto loop_continue_3505;
    if (0) goto loop_break_3505;
    for (;;) {
    loop_continue_3505: ;
    if (local_1027037 == 0) break;
    int64_t v3506;
    if ((gubid_error = gubid_divide(p1, local_1027037, &v3506))) goto function_error_1027014;
    int64_t v3507;
    if ((gubid_error = gubid_remainder(v3506, INT64_C(16), &v3507))) goto function_error_1027014;
    int64_t local_1027066 = v3507;
    (void)local_1027066;
    int64_t v3508 = (local_1027066 < INT64_C(10));
    if (v3508 != 0) {
    int64_t v3509;
    if ((gubid_error = gubid_add(local_1027066, INT64_C(48), &v3509))) goto function_error_1027014;
    int64_t v3510;
    if ((gubid_error = gubid_fn_1026231(p0, v3509, &v3510))) goto function_error_1027014;
    (void)(v3510);
    } else {
    int64_t v3511;
    if ((gubid_error = gubid_add(local_1027066, INT64_C(87), &v3511))) goto function_error_1027014;
    int64_t v3512;
    if ((gubid_error = gubid_fn_1026231(p0, v3511, &v3512))) goto function_error_1027014;
    (void)(v3512);
    }
    int64_t v3513;
    if ((gubid_error = gubid_divide(local_1027037, INT64_C(16), &v3513))) goto function_error_1027014;
    local_1027037 = v3513;
    (void)local_1027037;
    }
    loop_break_3505: ;
    *result = INT64_C(0);
    return 0;
    function_error_1027014: return gubid_error;
}

static int64_t gubid_fn_1027114(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1027114;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    gubid_bytes v3481;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\042", 1}), &v3481))) goto function_error_1027114;
    int64_t v3482;
    if ((gubid_error = gubid_fn_1001154(p0, v3481, &v3482))) goto function_error_1027114;
    (void)(v3482);
    int64_t local_1027139 = INT64_C(0);
    (void)local_1027139;
    if (0) goto loop_continue_3483;
    if (0) goto loop_break_3483;
    for (;;) {
    loop_continue_3483: ;
    int64_t v3484 = (local_1027139 < p3);
    if (v3484 == 0) break;
    int64_t v3485;
    if ((gubid_error = gubid_add(p2, local_1027139, &v3485))) goto function_error_1027114;
    int64_t v3486;
    if ((gubid_error = gubid_fn_1026269(p1, v3485, &v3486))) goto function_error_1027114;
    int64_t local_1027173 = v3486;
    (void)local_1027173;
    int64_t v3487;
    if ((gubid_error = gubid_divide(local_1027173, INT64_C(8), &v3487))) goto function_error_1027114;
    int64_t local_1027181 = v3487;
    (void)local_1027181;
    int64_t v3488 = (INT64_C(31) < local_1027181);
    int64_t v3489 = (v3488 != 0);
    if (v3489) {
    int64_t v3490 = (local_1027181 < INT64_C(127));
    v3489 = (v3490 != 0);
    }
    int64_t local_1027199 = v3489;
    (void)local_1027199;
    int64_t local_1027202 = INT64_C(0);
    (void)local_1027202;
    int64_t v3491 = (local_1027181 == INT64_C(34));
    if (v3491 != 0) {
    local_1027202 = INT64_C(34);
    (void)local_1027202;
    } else {
    }
    int64_t v3492 = (local_1027181 == INT64_C(92));
    if (v3492 != 0) {
    local_1027202 = INT64_C(92);
    (void)local_1027202;
    } else {
    }
    int64_t v3493 = (local_1027181 == INT64_C(10));
    if (v3493 != 0) {
    local_1027202 = INT64_C(110);
    (void)local_1027202;
    } else {
    }
    int64_t v3494 = (local_1027181 == INT64_C(13));
    if (v3494 != 0) {
    local_1027202 = INT64_C(114);
    (void)local_1027202;
    } else {
    }
    int64_t v3495 = (local_1027181 == INT64_C(9));
    if (v3495 != 0) {
    local_1027202 = INT64_C(116);
    (void)local_1027202;
    } else {
    }
    int64_t v3496 = (local_1027181 == INT64_C(8));
    if (v3496 != 0) {
    local_1027202 = INT64_C(98);
    (void)local_1027202;
    } else {
    }
    int64_t v3497 = (local_1027181 == INT64_C(12));
    if (v3497 != 0) {
    local_1027202 = INT64_C(102);
    (void)local_1027202;
    } else {
    }
    if (local_1027202 != 0) {
    int64_t v3498;
    if ((gubid_error = gubid_fn_1026231(p0, INT64_C(92), &v3498))) goto function_error_1027114;
    (void)(v3498);
    int64_t v3499;
    if ((gubid_error = gubid_fn_1026231(p0, local_1027202, &v3499))) goto function_error_1027114;
    (void)(v3499);
    } else {
    if (local_1027199 != 0) {
    int64_t v3500;
    if ((gubid_error = gubid_fn_1026231(p0, local_1027181, &v3500))) goto function_error_1027114;
    (void)(v3500);
    } else {
    int64_t v3501 = (INT64_C(65535) < local_1027181);
    if (v3501 != 0) {
    int64_t v3502;
    if ((gubid_error = gubid_subtract(local_1027181, INT64_C(65536), &v3502))) goto function_error_1027114;
    int64_t local_1027362 = v3502;
    (void)local_1027362;
    int64_t v3514;
    if ((gubid_error = gubid_divide(local_1027362, INT64_C(1024), &v3514))) goto function_error_1027114;
    int64_t v3515;
    if ((gubid_error = gubid_add(INT64_C(55296), v3514, &v3515))) goto function_error_1027114;
    int64_t v3516;
    if ((gubid_error = gubid_fn_1027014(p0, v3515, &v3516))) goto function_error_1027114;
    (void)(v3516);
    int64_t v3517;
    if ((gubid_error = gubid_remainder(local_1027362, INT64_C(1024), &v3517))) goto function_error_1027114;
    int64_t v3518;
    if ((gubid_error = gubid_add(INT64_C(56320), v3517, &v3518))) goto function_error_1027114;
    int64_t v3519;
    if ((gubid_error = gubid_fn_1027014(p0, v3518, &v3519))) goto function_error_1027114;
    (void)(v3519);
    } else {
    int64_t v3520;
    if ((gubid_error = gubid_fn_1027014(p0, local_1027181, &v3520))) goto function_error_1027114;
    (void)(v3520);
    }
    }
    }
    int64_t v3521;
    if ((gubid_error = gubid_remainder(local_1027173, INT64_C(8), &v3521))) goto function_error_1027114;
    int64_t v3522;
    if ((gubid_error = gubid_add(local_1027139, v3521, &v3522))) goto function_error_1027114;
    local_1027139 = v3522;
    (void)local_1027139;
    }
    loop_break_3483: ;
    gubid_bytes v3523;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\042", 1}), &v3523))) goto function_error_1027114;
    int64_t v3524;
    if ((gubid_error = gubid_fn_1001154(p0, v3523, &v3524))) goto function_error_1027114;
    (void)(v3524);
    *result = INT64_C(0);
    return 0;
    function_error_1027114: return gubid_error;
}

static int64_t gubid_fn_1027427(int64_t p0, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1027427;
    (void)p0;
    int64_t v3303;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v3303))) goto function_error_1027427;
    int64_t local_1027443 = v3303;
    (void)local_1027443;
    int64_t v3304;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v3304))) goto function_error_1027427;
    int64_t local_1027449 = v3304;
    (void)local_1027449;
    int64_t v3305;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(280), &v3305))) goto function_error_1027427;
    int64_t local_1027457 = v3305;
    (void)local_1027457;
    int64_t local_1027460 = INT64_C(0);
    (void)local_1027460;
    if (0) goto loop_continue_3306;
    if (0) goto loop_break_3306;
    for (;;) {
    loop_continue_3306: ;
    int64_t v3307;
    if ((gubid_error = gubid_lib_7_fn_2(local_1027457, &v3307))) goto function_error_1027427;
    int64_t v3308 = (local_1027460 < v3307);
    if (v3308 == 0) break;
    int64_t v3309;
    if ((gubid_error = gubid_lib_7_fn_3(local_1027457, local_1027460, &v3309))) goto function_error_1027427;
    int64_t v3310;
    if ((gubid_error = gubid_lib_7_fn_5(local_1027449, v3309, &v3310))) goto function_error_1027427;
    (void)(v3310);
    int64_t v3311;
    if ((gubid_error = gubid_add(local_1027460, INT64_C(1), &v3311))) goto function_error_1027427;
    local_1027460 = v3311;
    (void)local_1027460;
    }
    loop_break_3306: ;
    if (0) goto loop_continue_3312;
    if (0) goto loop_break_3312;
    for (;;) {
    loop_continue_3312: ;
    int64_t v3313;
    if ((gubid_error = gubid_lib_7_fn_2(local_1027449, &v3313))) goto function_error_1027427;
    if (v3313 == 0) break;
    int64_t v3314;
    if ((gubid_error = gubid_lib_7_fn_2(local_1027449, &v3314))) goto function_error_1027427;
    int64_t v3315;
    if ((gubid_error = gubid_subtract(v3314, INT64_C(1), &v3315))) goto function_error_1027427;
    int64_t local_1027532 = v3315;
    (void)local_1027532;
    int64_t v3316;
    if ((gubid_error = gubid_lib_7_fn_3(local_1027449, local_1027532, &v3316))) goto function_error_1027427;
    int64_t local_1027540 = v3316;
    (void)local_1027540;
    int64_t v3317;
    if ((gubid_error = gubid_lib_7_fn_7(local_1027449, local_1027532, &v3317))) goto function_error_1027427;
    (void)(v3317);
    int64_t v3318;
    if ((gubid_error = gubid_fn_1016239(local_1027443, local_1027540, &v3318))) goto function_error_1027427;
    if (v3318 != 0) {
    int64_t v3319;
    if ((gubid_error = gubid_fn_1001623(p0, local_1027540, &v3319))) goto function_error_1027427;
    int64_t local_1027567 = v3319;
    (void)local_1027567;
    int64_t local_1027570 = INT64_C(0);
    (void)local_1027570;
    if (0) goto loop_continue_3320;
    if (0) goto loop_break_3320;
    for (;;) {
    loop_continue_3320: ;
    int64_t v3321 = (local_1027570 < local_1027567);
    if (v3321 == 0) break;
    int64_t v3322;
    if ((gubid_error = gubid_fn_1001665(p0, local_1027540, local_1027570, &v3322))) goto function_error_1027427;
    int64_t v3323;
    if ((gubid_error = gubid_lib_7_fn_5(local_1027449, v3322, &v3323))) goto function_error_1027427;
    (void)(v3323);
    int64_t v3324;
    if ((gubid_error = gubid_add(local_1027570, INT64_C(1), &v3324))) goto function_error_1027427;
    local_1027570 = v3324;
    (void)local_1027570;
    }
    loop_break_3320: ;
    } else {
    }
    }
    loop_break_3312: ;
    int64_t v3325;
    if ((gubid_error = gubid_lib_7_fn_10(local_1027449, &v3325))) goto function_error_1027427;
    (void)(v3325);
    *result = local_1027443;
    return 0;
    function_error_1027427: return gubid_error;
}

static int64_t gubid_fn_1027621(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1027621;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v3302;
    if ((gubid_error = gubid_fn_1001299(&v3302))) goto function_error_1027621;
    int64_t local_1027637 = v3302;
    (void)local_1027637;
    int64_t v3326;
    if ((gubid_error = gubid_fn_1027427(p0, &v3326))) goto function_error_1027621;
    int64_t local_1027643 = v3326;
    (void)local_1027643;
    int64_t v3327;
    if ((gubid_error = gubid_lib_7_fn_2(local_1027643, &v3327))) goto function_error_1027621;
    int64_t local_1027649 = v3327;
    (void)local_1027649;
    int64_t v3328;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(8), &v3328))) goto function_error_1027621;
    int64_t local_1027657 = v3328;
    (void)local_1027657;
    gubid_bytes v3329;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\173\042\142\165\156\144\154\145\137\166\145\162\163\151\157\156\042\072\156\165\154\154\054\042\145\144\147\145\163\042\072\133", 32}), &v3329))) goto function_error_1027621;
    int64_t v3330;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3329, &v3330))) goto function_error_1027621;
    (void)(v3330);
    int64_t local_1027669 = INT64_C(0);
    (void)local_1027669;
    int64_t local_1027672 = INT64_C(0);
    (void)local_1027672;
    if (0) goto loop_continue_3331;
    if (0) goto loop_break_3331;
    for (;;) {
    loop_continue_3331: ;
    int64_t v3332 = (local_1027672 < local_1027649);
    if (v3332 == 0) break;
    int64_t v3333;
    if ((gubid_error = gubid_lib_7_fn_3(local_1027643, local_1027672, &v3333))) goto function_error_1027621;
    int64_t local_1027701 = v3333;
    (void)local_1027701;
    int64_t v3334;
    if ((gubid_error = gubid_fn_1001596(p0, local_1027701, &v3334))) goto function_error_1027621;
    int64_t local_1027709 = v3334;
    (void)local_1027709;
    int64_t local_1027712 = local_1027709;
    (void)local_1027712;
    if (0) goto loop_continue_3335;
    if (0) goto loop_break_3335;
    for (;;) {
    loop_continue_3335: ;
    int64_t v3336;
    if ((gubid_error = gubid_fn_1001623(p0, local_1027701, &v3336))) goto function_error_1027621;
    int64_t v3337;
    if ((gubid_error = gubid_add(local_1027709, v3336, &v3337))) goto function_error_1027621;
    int64_t v3338 = (local_1027712 < v3337);
    if (v3338 == 0) break;
    if (local_1027669 != 0) {
    gubid_bytes v3339;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054", 1}), &v3339))) goto function_error_1027621;
    int64_t v3340;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3339, &v3340))) goto function_error_1027621;
    (void)(v3340);
    } else {
    }
    local_1027669 = INT64_C(1);
    (void)local_1027669;
    gubid_bytes v3341;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\173\042\151\144\042\072", 6}), &v3341))) goto function_error_1027621;
    int64_t v3342;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3341, &v3342))) goto function_error_1027621;
    (void)(v3342);
    int64_t v3343;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(256), &v3343))) goto function_error_1027621;
    int64_t v3344;
    if ((gubid_error = gubid_lib_7_fn_3(v3343, local_1027712, &v3344))) goto function_error_1027621;
    gubid_text v3345;
    if ((gubid_error = gubid_lib_84_fn_6(v3344, &v3345))) goto function_error_1027621;
    gubid_bytes v3346;
    if ((gubid_error = gubid_lib_3_fn_10(v3345, &v3346))) goto function_error_1027621;
    int64_t v3347;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3346, &v3347))) goto function_error_1027621;
    (void)(v3347);
    gubid_bytes v3348;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\153\151\156\144\042\072", 8}), &v3348))) goto function_error_1027621;
    int64_t v3349;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3348, &v3349))) goto function_error_1027621;
    (void)(v3349);
    int64_t v3350;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(32), &v3350))) goto function_error_1027621;
    int64_t v3351;
    if ((gubid_error = gubid_lib_7_fn_3(v3350, local_1027712, &v3351))) goto function_error_1027621;
    gubid_text v3352;
    if ((gubid_error = gubid_lib_84_fn_6(v3351, &v3352))) goto function_error_1027621;
    gubid_bytes v3353;
    if ((gubid_error = gubid_lib_3_fn_10(v3352, &v3353))) goto function_error_1027621;
    int64_t v3354;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3353, &v3354))) goto function_error_1027621;
    (void)(v3354);
    gubid_bytes v3355;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\160\157\163\151\164\151\157\156\042\072", 12}), &v3355))) goto function_error_1027621;
    int64_t v3356;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3355, &v3356))) goto function_error_1027621;
    (void)(v3356);
    int64_t v3357;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(40), &v3357))) goto function_error_1027621;
    int64_t v3358;
    if ((gubid_error = gubid_lib_7_fn_3(v3357, local_1027712, &v3358))) goto function_error_1027621;
    gubid_text v3359;
    if ((gubid_error = gubid_lib_84_fn_6(v3358, &v3359))) goto function_error_1027621;
    gubid_bytes v3360;
    if ((gubid_error = gubid_lib_3_fn_10(v3359, &v3360))) goto function_error_1027621;
    int64_t v3361;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3360, &v3361))) goto function_error_1027621;
    (void)(v3361);
    gubid_bytes v3362;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\163\157\165\162\143\145\137\151\144\042\072", 13}), &v3362))) goto function_error_1027621;
    int64_t v3363;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3362, &v3363))) goto function_error_1027621;
    (void)(v3363);
    gubid_text v3364;
    if ((gubid_error = gubid_lib_84_fn_6(local_1027701, &v3364))) goto function_error_1027621;
    gubid_bytes v3365;
    if ((gubid_error = gubid_lib_3_fn_10(v3364, &v3365))) goto function_error_1027621;
    int64_t v3366;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3365, &v3366))) goto function_error_1027621;
    (void)(v3366);
    gubid_bytes v3367;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\164\141\162\147\145\164\137\151\144\042\072", 13}), &v3367))) goto function_error_1027621;
    int64_t v3368;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3367, &v3368))) goto function_error_1027621;
    (void)(v3368);
    int64_t v3369;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(24), &v3369))) goto function_error_1027621;
    int64_t v3370;
    if ((gubid_error = gubid_lib_7_fn_3(v3369, local_1027712, &v3370))) goto function_error_1027621;
    gubid_text v3371;
    if ((gubid_error = gubid_lib_84_fn_6(v3370, &v3371))) goto function_error_1027621;
    gubid_bytes v3372;
    if ((gubid_error = gubid_lib_3_fn_10(v3371, &v3372))) goto function_error_1027621;
    int64_t v3373;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3372, &v3373))) goto function_error_1027621;
    (void)(v3373);
    gubid_bytes v3374;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\175", 1}), &v3374))) goto function_error_1027621;
    int64_t v3375;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3374, &v3375))) goto function_error_1027621;
    (void)(v3375);
    int64_t v3376;
    if ((gubid_error = gubid_add(local_1027712, INT64_C(1), &v3376))) goto function_error_1027621;
    local_1027712 = v3376;
    (void)local_1027712;
    }
    loop_break_3335: ;
    int64_t v3377;
    if ((gubid_error = gubid_add(local_1027672, INT64_C(1), &v3377))) goto function_error_1027621;
    local_1027672 = v3377;
    (void)local_1027672;
    }
    loop_break_3331: ;
    gubid_bytes v3378;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\135\054\042\145\170\160\157\162\164\163\042\072\133", 13}), &v3378))) goto function_error_1027621;
    int64_t v3379;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3378, &v3379))) goto function_error_1027621;
    (void)(v3379);
    local_1027672 = INT64_C(0);
    (void)local_1027672;
    if (0) goto loop_continue_3380;
    if (0) goto loop_break_3380;
    for (;;) {
    loop_continue_3380: ;
    int64_t v3381;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(288), &v3381))) goto function_error_1027621;
    int64_t v3382;
    if ((gubid_error = gubid_lib_7_fn_2(v3381, &v3382))) goto function_error_1027621;
    int64_t v3383 = (local_1027672 < v3382);
    if (v3383 == 0) break;
    if (local_1027672 != 0) {
    gubid_bytes v3384;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054", 1}), &v3384))) goto function_error_1027621;
    int64_t v3385;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3384, &v3385))) goto function_error_1027621;
    (void)(v3385);
    } else {
    }
    gubid_bytes v3386;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\173\042\145\170\164\145\162\156\141\154\137\151\144\042\072", 15}), &v3386))) goto function_error_1027621;
    int64_t v3387;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3386, &v3387))) goto function_error_1027621;
    (void)(v3387);
    int64_t v3388;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(288), &v3388))) goto function_error_1027621;
    int64_t v3389;
    if ((gubid_error = gubid_lib_7_fn_3(v3388, local_1027672, &v3389))) goto function_error_1027621;
    gubid_text v3390;
    if ((gubid_error = gubid_lib_84_fn_6(v3389, &v3390))) goto function_error_1027621;
    gubid_bytes v3391;
    if ((gubid_error = gubid_lib_3_fn_10(v3390, &v3391))) goto function_error_1027621;
    int64_t v3392;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3391, &v3392))) goto function_error_1027621;
    (void)(v3392);
    gubid_bytes v3393;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\154\157\143\141\154\137\156\157\144\145\137\151\144\042\072", 17}), &v3393))) goto function_error_1027621;
    int64_t v3394;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3393, &v3394))) goto function_error_1027621;
    (void)(v3394);
    int64_t v3395;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(296), &v3395))) goto function_error_1027621;
    int64_t v3396;
    if ((gubid_error = gubid_lib_7_fn_3(v3395, local_1027672, &v3396))) goto function_error_1027621;
    gubid_text v3397;
    if ((gubid_error = gubid_lib_84_fn_6(v3396, &v3397))) goto function_error_1027621;
    gubid_bytes v3398;
    if ((gubid_error = gubid_lib_3_fn_10(v3397, &v3398))) goto function_error_1027621;
    int64_t v3399;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3398, &v3399))) goto function_error_1027621;
    (void)(v3399);
    gubid_bytes v3400;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\175", 1}), &v3400))) goto function_error_1027621;
    int64_t v3401;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3400, &v3401))) goto function_error_1027621;
    (void)(v3401);
    int64_t v3402;
    if ((gubid_error = gubid_add(local_1027672, INT64_C(1), &v3402))) goto function_error_1027621;
    local_1027672 = v3402;
    (void)local_1027672;
    }
    loop_break_3380: ;
    gubid_bytes v3403;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\135\054\042\146\157\162\155\141\164\042\072\042\147\165\142\151\144\055\154\151\142\162\141\162\171\055\151\156\164\145\156\164\151\157\156\163\042\054\042\151\155\160\154\145\155\145\156\164\141\164\151\157\156\042\072\042\147\165\142\151\144\042\054\042\151\155\160\157\162\164\163\042\072\133", 74}), &v3403))) goto function_error_1027621;
    int64_t v3404;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3403, &v3404))) goto function_error_1027621;
    (void)(v3404);
    local_1027672 = INT64_C(0);
    (void)local_1027672;
    local_1027669 = INT64_C(0);
    (void)local_1027669;
    if (0) goto loop_continue_3405;
    if (0) goto loop_break_3405;
    for (;;) {
    loop_continue_3405: ;
    int64_t v3406 = (local_1027672 < local_1027649);
    if (v3406 == 0) break;
    int64_t v3407;
    if ((gubid_error = gubid_lib_7_fn_3(local_1027643, local_1027672, &v3407))) goto function_error_1027621;
    int64_t local_1028107 = v3407;
    (void)local_1028107;
    int64_t v3408;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v3408))) goto function_error_1027621;
    int64_t v3409;
    if ((gubid_error = gubid_fn_1000824(v3408, local_1027657, INT64_C(7), local_1028107, &v3409))) goto function_error_1027621;
    int64_t local_1028124 = v3409;
    (void)local_1028124;
    int64_t v3410 = (INT64_C(0) < local_1028124);
    if (v3410 != 0) {
    if (local_1027669 != 0) {
    gubid_bytes v3411;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054", 1}), &v3411))) goto function_error_1027621;
    int64_t v3412;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3411, &v3412))) goto function_error_1027621;
    (void)(v3412);
    } else {
    }
    local_1027669 = INT64_C(1);
    (void)local_1027669;
    gubid_bytes v3413;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\173\042\142\165\156\144\154\145\137\166\145\162\163\151\157\156\042\072", 18}), &v3413))) goto function_error_1027621;
    int64_t v3414;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3413, &v3414))) goto function_error_1027621;
    (void)(v3414);
    int64_t v3415;
    if ((gubid_error = gubid_lib_6_fn_12(local_1027657, INT64_C(8), &v3415))) goto function_error_1027621;
    if (v3415 != 0) {
    int64_t v3416;
    if ((gubid_error = gubid_lib_6_fn_28(local_1027657, INT64_C(32), &v3416))) goto function_error_1027621;
    gubid_text v3417;
    if ((gubid_error = gubid_lib_84_fn_6(v3416, &v3417))) goto function_error_1027621;
    gubid_bytes v3418;
    if ((gubid_error = gubid_lib_3_fn_10(v3417, &v3418))) goto function_error_1027621;
    int64_t v3419;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3418, &v3419))) goto function_error_1027621;
    (void)(v3419);
    } else {
    gubid_bytes v3420;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\156\165\154\154", 4}), &v3420))) goto function_error_1027621;
    int64_t v3421;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3420, &v3421))) goto function_error_1027621;
    (void)(v3421);
    }
    gubid_bytes v3422;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\145\170\164\145\162\156\141\154\137\151\144\042\072", 15}), &v3422))) goto function_error_1027621;
    int64_t v3423;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3422, &v3423))) goto function_error_1027621;
    (void)(v3423);
    int64_t v3424;
    if ((gubid_error = gubid_lib_6_fn_28(local_1027657, INT64_C(24), &v3424))) goto function_error_1027621;
    gubid_text v3425;
    if ((gubid_error = gubid_lib_84_fn_6(v3424, &v3425))) goto function_error_1027621;
    gubid_bytes v3426;
    if ((gubid_error = gubid_lib_3_fn_10(v3425, &v3426))) goto function_error_1027621;
    int64_t v3427;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3426, &v3427))) goto function_error_1027621;
    (void)(v3427);
    gubid_bytes v3428;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\154\151\142\162\141\162\171\137\151\144\042\072", 14}), &v3428))) goto function_error_1027621;
    int64_t v3429;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3428, &v3429))) goto function_error_1027621;
    (void)(v3429);
    int64_t v3430;
    if ((gubid_error = gubid_lib_6_fn_28(local_1027657, INT64_C(16), &v3430))) goto function_error_1027621;
    gubid_text v3431;
    if ((gubid_error = gubid_lib_84_fn_6(v3430, &v3431))) goto function_error_1027621;
    gubid_bytes v3432;
    if ((gubid_error = gubid_lib_3_fn_10(v3431, &v3432))) goto function_error_1027621;
    int64_t v3433;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3432, &v3433))) goto function_error_1027621;
    (void)(v3433);
    gubid_bytes v3434;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\154\157\143\141\154\137\156\157\144\145\137\151\144\042\072", 17}), &v3434))) goto function_error_1027621;
    int64_t v3435;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3434, &v3435))) goto function_error_1027621;
    (void)(v3435);
    gubid_text v3436;
    if ((gubid_error = gubid_lib_84_fn_6(local_1028107, &v3436))) goto function_error_1027621;
    gubid_bytes v3437;
    if ((gubid_error = gubid_lib_3_fn_10(v3436, &v3437))) goto function_error_1027621;
    int64_t v3438;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3437, &v3438))) goto function_error_1027621;
    (void)(v3438);
    gubid_bytes v3439;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\163\157\165\162\143\145\042\072", 10}), &v3439))) goto function_error_1027621;
    int64_t v3440;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3439, &v3440))) goto function_error_1027621;
    (void)(v3440);
    int64_t v3441;
    if ((gubid_error = gubid_lib_6_fn_12(local_1027657, INT64_C(8), &v3441))) goto function_error_1027621;
    if (v3441 != 0) {
    gubid_bytes v3442;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\042\163\164\141\156\144\141\162\144\042\175", 11}), &v3442))) goto function_error_1027621;
    int64_t v3443;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3442, &v3443))) goto function_error_1027621;
    (void)(v3443);
    } else {
    gubid_bytes v3444;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\042\145\170\164\145\162\156\141\154\042\175", 11}), &v3444))) goto function_error_1027621;
    int64_t v3445;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3444, &v3445))) goto function_error_1027621;
    (void)(v3445);
    }
    } else {
    }
    int64_t v3446;
    if ((gubid_error = gubid_add(local_1027672, INT64_C(1), &v3446))) goto function_error_1027621;
    local_1027672 = v3446;
    (void)local_1027672;
    }
    loop_break_3405: ;
    gubid_bytes v3447;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\135\054\042\154\141\156\147\165\141\147\145\137\166\145\162\163\151\157\156\042\072", 21}), &v3447))) goto function_error_1027621;
    int64_t v3448;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3447, &v3448))) goto function_error_1027621;
    (void)(v3448);
    gubid_text v3449;
    if ((gubid_error = gubid_lib_84_fn_6(p2, &v3449))) goto function_error_1027621;
    gubid_bytes v3450;
    if ((gubid_error = gubid_lib_3_fn_10(v3449, &v3450))) goto function_error_1027621;
    int64_t v3451;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3450, &v3451))) goto function_error_1027621;
    (void)(v3451);
    gubid_bytes v3452;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\154\151\142\162\141\162\171\137\151\144\042\072", 14}), &v3452))) goto function_error_1027621;
    int64_t v3453;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3452, &v3453))) goto function_error_1027621;
    (void)(v3453);
    gubid_text v3454;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v3454))) goto function_error_1027621;
    gubid_bytes v3455;
    if ((gubid_error = gubid_lib_3_fn_10(v3454, &v3455))) goto function_error_1027621;
    int64_t v3456;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3455, &v3456))) goto function_error_1027621;
    (void)(v3456);
    gubid_bytes v3457;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\156\157\144\145\163\042\072\133", 10}), &v3457))) goto function_error_1027621;
    int64_t v3458;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3457, &v3458))) goto function_error_1027621;
    (void)(v3458);
    local_1027672 = INT64_C(0);
    (void)local_1027672;
    if (0) goto loop_continue_3459;
    if (0) goto loop_break_3459;
    for (;;) {
    loop_continue_3459: ;
    int64_t v3460 = (local_1027672 < local_1027649);
    if (v3460 == 0) break;
    int64_t v3461;
    if ((gubid_error = gubid_lib_7_fn_3(local_1027643, local_1027672, &v3461))) goto function_error_1027621;
    int64_t local_1028406 = v3461;
    (void)local_1028406;
    int64_t v3462;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(0), &v3462))) goto function_error_1027621;
    int64_t v3463;
    if ((gubid_error = gubid_fn_1000824(v3462, local_1027657, INT64_C(2), local_1028406, &v3463))) goto function_error_1027621;
    int64_t local_1028423 = v3463;
    (void)local_1028423;
    int64_t v3464 = (INT64_C(0) < local_1028423);
    if (v3464 != 0) {
    } else {
    int64_t v3465;
    if ((gubid_error = gubid_fn_1001036(local_1028406, ((gubid_text){(const unsigned char *)"\164\150\145\040\156\157\144\145\040\144\157\145\163\040\156\157\164\040\145\170\151\163\164", 23}), &v3465))) goto function_error_1027621;
    (void)(v3465);
    }
    if (local_1027672 != 0) {
    gubid_bytes v3466;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054", 1}), &v3466))) goto function_error_1027621;
    int64_t v3467;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3466, &v3467))) goto function_error_1027621;
    (void)(v3467);
    } else {
    }
    gubid_bytes v3468;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\173\042\141\143\164\151\166\141\164\145\144\042\072", 13}), &v3468))) goto function_error_1027621;
    int64_t v3469;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3468, &v3469))) goto function_error_1027621;
    (void)(v3469);
    int64_t v3470;
    if ((gubid_error = gubid_lib_6_fn_12(local_1027657, INT64_C(9), &v3470))) goto function_error_1027621;
    gubid_text v3471;
    if ((gubid_error = gubid_lib_84_fn_6(v3470, &v3471))) goto function_error_1027621;
    gubid_bytes v3472;
    if ((gubid_error = gubid_lib_3_fn_10(v3471, &v3472))) goto function_error_1027621;
    int64_t v3473;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3472, &v3473))) goto function_error_1027621;
    (void)(v3473);
    gubid_bytes v3474;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\151\144\042\072", 6}), &v3474))) goto function_error_1027621;
    int64_t v3475;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3474, &v3475))) goto function_error_1027621;
    (void)(v3475);
    gubid_text v3476;
    if ((gubid_error = gubid_lib_84_fn_6(local_1028406, &v3476))) goto function_error_1027621;
    gubid_bytes v3477;
    if ((gubid_error = gubid_lib_3_fn_10(v3476, &v3477))) goto function_error_1027621;
    int64_t v3478;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3477, &v3478))) goto function_error_1027621;
    (void)(v3478);
    gubid_bytes v3479;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\151\156\164\145\156\164\151\157\156\042\072", 13}), &v3479))) goto function_error_1027621;
    int64_t v3480;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3479, &v3480))) goto function_error_1027621;
    (void)(v3480);
    int64_t v3525;
    if ((gubid_error = gubid_lib_6_fn_28(local_1027657, INT64_C(24), &v3525))) goto function_error_1027621;
    int64_t v3526;
    if ((gubid_error = gubid_fn_1027114(local_1027637, local_1027657, INT64_C(32), v3525, &v3526))) goto function_error_1027621;
    (void)(v3526);
    gubid_bytes v3527;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\042\153\151\156\144\042\072", 8}), &v3527))) goto function_error_1027621;
    int64_t v3528;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3527, &v3528))) goto function_error_1027621;
    (void)(v3528);
    int64_t v3529;
    if ((gubid_error = gubid_fn_1000888(local_1027657, INT64_C(8), INT64_C(16), &v3529))) goto function_error_1027621;
    gubid_text v3530;
    if ((gubid_error = gubid_lib_84_fn_6(v3529, &v3530))) goto function_error_1027621;
    gubid_bytes v3531;
    if ((gubid_error = gubid_lib_3_fn_10(v3530, &v3531))) goto function_error_1027621;
    int64_t v3532;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3531, &v3532))) goto function_error_1027621;
    (void)(v3532);
    gubid_bytes v3533;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\175", 1}), &v3533))) goto function_error_1027621;
    int64_t v3534;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3533, &v3534))) goto function_error_1027621;
    (void)(v3534);
    int64_t v3535;
    if ((gubid_error = gubid_add(local_1027672, INT64_C(1), &v3535))) goto function_error_1027621;
    local_1027672 = v3535;
    (void)local_1027672;
    }
    loop_break_3459: ;
    gubid_bytes v3536;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\135\054\042\166\145\162\163\151\157\156\042\072\061\175", 14}), &v3536))) goto function_error_1027621;
    int64_t v3537;
    if ((gubid_error = gubid_fn_1001154(local_1027637, v3536, &v3537))) goto function_error_1027621;
    (void)(v3537);
    int64_t v3538;
    if ((gubid_error = gubid_lib_7_fn_10(local_1027643, &v3538))) goto function_error_1027621;
    (void)(v3538);
    *result = local_1027637;
    return 0;
    function_error_1027621: return gubid_error;
}

static int64_t gubid_fn_1028593(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1028593;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    int64_t v3539;
    if ((gubid_error = gubid_fn_1027621(p0, p2, p3, &v3539))) goto function_error_1028593;
    int64_t local_1028616 = v3539;
    (void)local_1028616;
    int64_t v3540;
    if ((gubid_error = gubid_lib_6_fn_28(local_1028616, INT64_C(0), &v3540))) goto function_error_1028593;
    int64_t local_1028624 = v3540;
    (void)local_1028624;
    int64_t v3541 = (local_1028624 < INT64_C(16777217));
    if (v3541 != 0) {
    } else {
    int64_t v3542;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\154\151\142\162\141\162\171\040\151\156\164\145\156\164\151\157\156\040\155\145\164\141\144\141\164\141\040\141\142\157\166\145\040\061\066\040\115\151\102\040\151\163\040\156\157\164\040\163\165\160\160\157\162\164\145\144", 56}), &v3542))) goto function_error_1028593;
    (void)(v3542);
    }
    int64_t v3543;
    if ((gubid_error = gubid_fn_1001299(&v3543))) goto function_error_1028593;
    int64_t local_1028647 = v3543;
    (void)local_1028647;
    int64_t v3544;
    if ((gubid_error = gubid_fn_1026231(local_1028647, INT64_C(0), &v3544))) goto function_error_1028593;
    (void)(v3544);
    gubid_bytes v3545;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\107\125\102\111\104\056\111\116\124\105\116\124\111\117\116\123\056\126\061", 19}), &v3545))) goto function_error_1028593;
    int64_t v3546;
    if ((gubid_error = gubid_fn_1001154(local_1028647, v3545, &v3546))) goto function_error_1028593;
    (void)(v3546);
    int64_t v3547;
    if ((gubid_error = gubid_fn_1026231(local_1028647, INT64_C(0), &v3547))) goto function_error_1028593;
    (void)(v3547);
    int64_t local_1028671 = local_1028624;
    (void)local_1028671;
    int64_t local_1028674 = INT64_C(0);
    (void)local_1028674;
    if (0) goto loop_continue_3548;
    if (0) goto loop_break_3548;
    for (;;) {
    loop_continue_3548: ;
    int64_t v3549 = (local_1028674 < INT64_C(8));
    if (v3549 == 0) break;
    int64_t v3550;
    if ((gubid_error = gubid_remainder(local_1028671, INT64_C(256), &v3550))) goto function_error_1028593;
    int64_t v3551;
    if ((gubid_error = gubid_fn_1026231(local_1028647, v3550, &v3551))) goto function_error_1028593;
    (void)(v3551);
    int64_t v3552;
    if ((gubid_error = gubid_divide(local_1028671, INT64_C(256), &v3552))) goto function_error_1028593;
    local_1028671 = v3552;
    (void)local_1028671;
    int64_t v3553;
    if ((gubid_error = gubid_add(local_1028674, INT64_C(1), &v3553))) goto function_error_1028593;
    local_1028674 = v3553;
    (void)local_1028674;
    }
    loop_break_3548: ;
    int64_t v3554;
    if ((gubid_error = gubid_fn_1001245(local_1028647, local_1028616, &v3554))) goto function_error_1028593;
    (void)(v3554);
    gubid_bytes v3555;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\163\164\141\164\151\143\040\143\157\156\163\164\040\165\156\163\151\147\156\145\144\040\143\150\141\162\040\147\165\142\151\144\137\151\156\164\145\156\164\151\157\156\137\155\145\164\141\144\141\164\141\133\135\040\075\040\173\012", 59}), &v3555))) goto function_error_1028593;
    int64_t v3556;
    if ((gubid_error = gubid_fn_1001154(p1, v3555, &v3556))) goto function_error_1028593;
    (void)(v3556);
    int64_t v3557;
    if ((gubid_error = gubid_lib_6_fn_28(local_1028647, INT64_C(0), &v3557))) goto function_error_1028593;
    int64_t local_1028743 = v3557;
    (void)local_1028743;
    int64_t local_1028746 = INT64_C(0);
    (void)local_1028746;
    if (0) goto loop_continue_3558;
    if (0) goto loop_break_3558;
    for (;;) {
    loop_continue_3558: ;
    int64_t v3559 = (local_1028746 < local_1028743);
    if (v3559 == 0) break;
    if (local_1028746 != 0) {
    int64_t v3560;
    if ((gubid_error = gubid_remainder(local_1028746, INT64_C(32), &v3560))) goto function_error_1028593;
    int64_t v3561 = (v3560 == INT64_C(0));
    if (v3561 != 0) {
    gubid_bytes v3562;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\012", 2}), &v3562))) goto function_error_1028593;
    int64_t v3563;
    if ((gubid_error = gubid_fn_1001154(p1, v3562, &v3563))) goto function_error_1028593;
    (void)(v3563);
    } else {
    gubid_bytes v3564;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054", 1}), &v3564))) goto function_error_1028593;
    int64_t v3565;
    if ((gubid_error = gubid_fn_1001154(p1, v3564, &v3565))) goto function_error_1028593;
    (void)(v3565);
    }
    } else {
    }
    int64_t v3566;
    if ((gubid_error = gubid_add(INT64_C(8), local_1028746, &v3566))) goto function_error_1028593;
    int64_t v3567;
    if ((gubid_error = gubid_lib_6_fn_12(local_1028647, v3566, &v3567))) goto function_error_1028593;
    int64_t local_1028824 = v3567;
    (void)local_1028824;
    int64_t v3568 = (INT64_C(99) < local_1028824);
    if (v3568 != 0) {
    int64_t v3569;
    if ((gubid_error = gubid_divide(local_1028824, INT64_C(100), &v3569))) goto function_error_1028593;
    int64_t v3570;
    if ((gubid_error = gubid_add(INT64_C(48), v3569, &v3570))) goto function_error_1028593;
    int64_t v3571;
    if ((gubid_error = gubid_fn_1026231(p1, v3570, &v3571))) goto function_error_1028593;
    (void)(v3571);
    } else {
    }
    int64_t v3572 = (INT64_C(9) < local_1028824);
    if (v3572 != 0) {
    int64_t v3573;
    if ((gubid_error = gubid_divide(local_1028824, INT64_C(10), &v3573))) goto function_error_1028593;
    int64_t v3574;
    if ((gubid_error = gubid_remainder(v3573, INT64_C(10), &v3574))) goto function_error_1028593;
    int64_t v3575;
    if ((gubid_error = gubid_add(INT64_C(48), v3574, &v3575))) goto function_error_1028593;
    int64_t v3576;
    if ((gubid_error = gubid_fn_1026231(p1, v3575, &v3576))) goto function_error_1028593;
    (void)(v3576);
    } else {
    }
    int64_t v3577;
    if ((gubid_error = gubid_remainder(local_1028824, INT64_C(10), &v3577))) goto function_error_1028593;
    int64_t v3578;
    if ((gubid_error = gubid_add(INT64_C(48), v3577, &v3578))) goto function_error_1028593;
    int64_t v3579;
    if ((gubid_error = gubid_fn_1026231(p1, v3578, &v3579))) goto function_error_1028593;
    (void)(v3579);
    int64_t v3580;
    if ((gubid_error = gubid_add(local_1028746, INT64_C(1), &v3580))) goto function_error_1028593;
    local_1028746 = v3580;
    (void)local_1028746;
    }
    loop_break_3558: ;
    int64_t v3581;
    if ((gubid_error = gubid_lib_6_fn_17(local_1028647, &v3581))) goto function_error_1028593;
    (void)(v3581);
    gubid_bytes v3582;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\175\073\012\143\157\156\163\164\040\165\156\163\151\147\156\145\144\040\143\150\141\162\040\052\147\165\142\151\144\137\154\151\142\137", 35}), &v3582))) goto function_error_1028593;
    int64_t v3583;
    if ((gubid_error = gubid_fn_1001154(p1, v3582, &v3583))) goto function_error_1028593;
    (void)(v3583);
    gubid_text v3584;
    if ((gubid_error = gubid_lib_84_fn_6(p2, &v3584))) goto function_error_1028593;
    gubid_bytes v3585;
    if ((gubid_error = gubid_lib_3_fn_10(v3584, &v3585))) goto function_error_1028593;
    int64_t v3586;
    if ((gubid_error = gubid_fn_1001154(p1, v3585, &v3586))) goto function_error_1028593;
    (void)(v3586);
    gubid_bytes v3587;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\137\151\156\164\145\156\164\151\157\156\163\137\166\061\050\163\151\172\145\137\164\040\052\154\145\156\147\164\150\051\040\173\012\040\040\040\040\151\146\040\050\154\145\156\147\164\150\051\040\052\154\145\156\147\164\150\040\075\040\163\151\172\145\157\146\050\147\165\142\151\144\137\151\156\164\145\156\164\151\157\156\137\155\145\164\141\144\141\164\141\051\073\012\040\040\040\040\162\145\164\165\162\156\040\147\165\142\151\144\137\151\156\164\145\156\164\151\157\156\137\155\145\164\141\144\141\164\141\073\012\175\012", 132}), &v3587))) goto function_error_1028593;
    int64_t v3588;
    if ((gubid_error = gubid_fn_1001154(p1, v3587, &v3588))) goto function_error_1028593;
    (void)(v3588);
    *result = INT64_C(0);
    return 0;
    function_error_1028593: return gubid_error;
}

static int64_t gubid_fn_1028950(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1028950;
    (void)p0;
    (void)p1;
    int64_t v2921;
    if ((gubid_error = gubid_fn_1004526(p0, p1, &v2921))) goto function_error_1028950;
    int64_t local_1028969 = v2921;
    (void)local_1028969;
    int64_t local_1028972 = INT64_C(0);
    (void)local_1028972;
    if (0) goto loop_continue_2922;
    if (0) goto loop_break_2922;
    for (;;) {
    loop_continue_2922: ;
    int64_t v2923;
    if ((gubid_error = gubid_fn_1001623(p0, local_1028969, &v2923))) goto function_error_1028950;
    int64_t v2924 = (local_1028972 < v2923);
    if (v2924 == 0) break;
    int64_t v2925;
    if ((gubid_error = gubid_fn_1001665(p0, local_1028969, local_1028972, &v2925))) goto function_error_1028950;
    int64_t v2926;
    if ((gubid_error = gubid_fn_1003527(p0, v2925, &v2926))) goto function_error_1028950;
    int64_t v2927;
    if ((gubid_error = gubid_fn_1004317(p0, v2926, &v2927))) goto function_error_1028950;
    if (v2927 != 0) {
    int64_t v2928;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(22), &v2928))) goto function_error_1028950;
    (void)(v2928);
    } else {
    }
    int64_t v2929;
    if ((gubid_error = gubid_add(local_1028972, INT64_C(1), &v2929))) goto function_error_1028950;
    local_1028972 = v2929;
    (void)local_1028972;
    }
    loop_break_2922: ;
    int64_t v2930;
    if ((gubid_error = gubid_fn_1001665(p0, p1, INT64_C(0), &v2930))) goto function_error_1028950;
    int64_t v2931;
    if ((gubid_error = gubid_fn_1004557(p0, v2930, &v2931))) goto function_error_1028950;
    int64_t v2932;
    if ((gubid_error = gubid_fn_1004317(p0, v2931, &v2932))) goto function_error_1028950;
    if (v2932 != 0) {
    int64_t v2933;
    if ((gubid_error = gubid_fn_1001773(p0, p1, INT64_C(22), &v2933))) goto function_error_1028950;
    (void)(v2933);
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1028950: return gubid_error;
}

static int64_t gubid_fn_1029077(int64_t p0, int64_t p1, int64_t p2, int64_t p3, int64_t p4, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1029077;
    (void)p0;
    (void)p1;
    (void)p2;
    (void)p3;
    (void)p4;
    gubid_bytes v3075;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\151\156\164\066\064\137\164\040", 9}), &v3075))) goto function_error_1029077;
    int64_t v3076;
    if ((gubid_error = gubid_fn_1001154(p1, v3075, &v3076))) goto function_error_1029077;
    (void)(v3076);
    int64_t v3077;
    if ((gubid_error = gubid_fn_1009892(p1, p2, p3, &v3077))) goto function_error_1029077;
    (void)(v3077);
    int64_t v3078;
    if ((gubid_error = gubid_fn_1004526(p0, p4, &v3078))) goto function_error_1029077;
    int64_t local_1029116 = v3078;
    (void)local_1029116;
    int64_t v3079;
    if ((gubid_error = gubid_fn_1001623(p0, local_1029116, &v3079))) goto function_error_1029077;
    int64_t local_1029124 = v3079;
    (void)local_1029124;
    int64_t local_1029127 = INT64_C(0);
    (void)local_1029127;
    if (0) goto loop_continue_3080;
    if (0) goto loop_break_3080;
    for (;;) {
    loop_continue_3080: ;
    int64_t v3081 = (local_1029127 < local_1029124);
    if (v3081 == 0) break;
    int64_t v3082;
    if ((gubid_error = gubid_fn_1001665(p0, local_1029116, local_1029127, &v3082))) goto function_error_1029077;
    int64_t v3083;
    if ((gubid_error = gubid_fn_1003527(p0, v3082, &v3083))) goto function_error_1029077;
    int64_t v3084;
    if ((gubid_error = gubid_fn_1003715(p1, v3083, &v3084))) goto function_error_1029077;
    (void)(v3084);
    gubid_bytes v3085;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\160", 2}), &v3085))) goto function_error_1029077;
    int64_t v3086;
    if ((gubid_error = gubid_fn_1001154(p1, v3085, &v3086))) goto function_error_1029077;
    (void)(v3086);
    gubid_text v3087;
    if ((gubid_error = gubid_lib_84_fn_6(local_1029127, &v3087))) goto function_error_1029077;
    gubid_bytes v3088;
    if ((gubid_error = gubid_lib_3_fn_10(v3087, &v3088))) goto function_error_1029077;
    int64_t v3089;
    if ((gubid_error = gubid_fn_1001154(p1, v3088, &v3089))) goto function_error_1029077;
    (void)(v3089);
    gubid_bytes v3090;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v3090))) goto function_error_1029077;
    int64_t v3091;
    if ((gubid_error = gubid_fn_1001154(p1, v3090, &v3091))) goto function_error_1029077;
    (void)(v3091);
    int64_t v3092;
    if ((gubid_error = gubid_add(local_1029127, INT64_C(1), &v3092))) goto function_error_1029077;
    local_1029127 = v3092;
    (void)local_1029127;
    }
    loop_break_3080: ;
    int64_t v3093;
    if ((gubid_error = gubid_fn_1001665(p0, p4, INT64_C(0), &v3093))) goto function_error_1029077;
    int64_t v3094;
    if ((gubid_error = gubid_fn_1004557(p0, v3093, &v3094))) goto function_error_1029077;
    int64_t v3095;
    if ((gubid_error = gubid_fn_1003715(p1, v3094, &v3095))) goto function_error_1029077;
    (void)(v3095);
    gubid_bytes v3096;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\052\162\145\163\165\154\164\051\040\173\012\040\040\040\040\162\145\164\165\162\156\040\147\165\142\151\144\137\146\156\137", 32}), &v3096))) goto function_error_1029077;
    int64_t v3097;
    if ((gubid_error = gubid_fn_1001154(p1, v3096, &v3097))) goto function_error_1029077;
    (void)(v3097);
    gubid_text v3098;
    if ((gubid_error = gubid_lib_84_fn_6(p4, &v3098))) goto function_error_1029077;
    gubid_bytes v3099;
    if ((gubid_error = gubid_lib_3_fn_10(v3098, &v3099))) goto function_error_1029077;
    int64_t v3100;
    if ((gubid_error = gubid_fn_1001154(p1, v3099, &v3100))) goto function_error_1029077;
    (void)(v3100);
    gubid_bytes v3101;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\050", 1}), &v3101))) goto function_error_1029077;
    int64_t v3102;
    if ((gubid_error = gubid_fn_1001154(p1, v3101, &v3102))) goto function_error_1029077;
    (void)(v3102);
    local_1029127 = INT64_C(0);
    (void)local_1029127;
    if (0) goto loop_continue_3103;
    if (0) goto loop_break_3103;
    for (;;) {
    loop_continue_3103: ;
    int64_t v3104 = (local_1029127 < local_1029124);
    if (v3104 == 0) break;
    gubid_bytes v3105;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\160", 1}), &v3105))) goto function_error_1029077;
    int64_t v3106;
    if ((gubid_error = gubid_fn_1001154(p1, v3105, &v3106))) goto function_error_1029077;
    (void)(v3106);
    gubid_text v3107;
    if ((gubid_error = gubid_lib_84_fn_6(local_1029127, &v3107))) goto function_error_1029077;
    gubid_bytes v3108;
    if ((gubid_error = gubid_lib_3_fn_10(v3107, &v3108))) goto function_error_1029077;
    int64_t v3109;
    if ((gubid_error = gubid_fn_1001154(p1, v3108, &v3109))) goto function_error_1029077;
    (void)(v3109);
    gubid_bytes v3110;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040", 2}), &v3110))) goto function_error_1029077;
    int64_t v3111;
    if ((gubid_error = gubid_fn_1001154(p1, v3110, &v3111))) goto function_error_1029077;
    (void)(v3111);
    int64_t v3112;
    if ((gubid_error = gubid_add(local_1029127, INT64_C(1), &v3112))) goto function_error_1029077;
    local_1029127 = v3112;
    (void)local_1029127;
    }
    loop_break_3103: ;
    gubid_bytes v3113;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\162\145\163\165\154\164\051\073\012\175\012", 11}), &v3113))) goto function_error_1029077;
    int64_t v3114;
    if ((gubid_error = gubid_fn_1001154(p1, v3113, &v3114))) goto function_error_1029077;
    (void)(v3114);
    *result = INT64_C(0);
    return 0;
    function_error_1029077: return gubid_error;
}

static int64_t gubid_fn_1029326(int64_t p0, int64_t p1, int64_t p2, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1029326;
    (void)p0;
    (void)p1;
    (void)p2;
    int64_t v3235;
    if ((gubid_error = gubid_fn_1003694(p2, &v3235))) goto function_error_1029326;
    int64_t v3236 = (v3235 == 0);
    int64_t local_1029347 = v3236;
    (void)local_1029347;
    int64_t local_1029350 = INT64_C(0);
    (void)local_1029350;
    if (0) goto loop_continue_3237;
    if (0) goto loop_break_3237;
    for (;;) {
    loop_continue_3237: ;
    int64_t v3238;
    if ((gubid_error = gubid_lib_7_fn_2(p1, &v3238))) goto function_error_1029326;
    int64_t v3239 = (local_1029350 < v3238);
    if (v3239 == 0) break;
    int64_t v3240;
    if ((gubid_error = gubid_lib_7_fn_3(p1, local_1029350, &v3240))) goto function_error_1029326;
    int64_t v3241 = (v3240 == p2);
    if (v3241 != 0) {
    local_1029347 = INT64_C(1);
    (void)local_1029347;
    } else {
    }
    int64_t v3242;
    if ((gubid_error = gubid_add(local_1029350, INT64_C(1), &v3242))) goto function_error_1029326;
    local_1029350 = v3242;
    (void)local_1029350;
    }
    loop_break_3237: ;
    int64_t v3243 = (local_1029347 == 0);
    if (v3243 != 0) {
    int64_t v3244;
    if ((gubid_error = gubid_fn_1001623(p0, p2, &v3244))) goto function_error_1029326;
    int64_t local_1029420 = v3244;
    (void)local_1029420;
    int64_t local_1029423 = INT64_C(0);
    (void)local_1029423;
    if (0) goto loop_continue_3245;
    if (0) goto loop_break_3245;
    for (;;) {
    loop_continue_3245: ;
    int64_t v3246 = (local_1029423 < local_1029420);
    if (v3246 == 0) break;
    int64_t v3247;
    if ((gubid_error = gubid_fn_1001665(p0, p2, local_1029423, &v3247))) goto function_error_1029326;
    int64_t v3248;
    if ((gubid_error = gubid_fn_1029326(p0, p1, v3247, &v3248))) goto function_error_1029326;
    (void)(v3248);
    int64_t v3249;
    if ((gubid_error = gubid_add(local_1029423, INT64_C(1), &v3249))) goto function_error_1029326;
    local_1029423 = v3249;
    (void)local_1029423;
    }
    loop_break_3245: ;
    int64_t v3250;
    if ((gubid_error = gubid_lib_7_fn_5(p1, p2, &v3250))) goto function_error_1029326;
    (void)(v3250);
    } else {
    }
    *result = INT64_C(0);
    return 0;
    function_error_1029326: return gubid_error;
}

static int64_t gubid_fn_1029478(int64_t p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1029478;
    (void)p0;
    (void)p1;
    int64_t v3119;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v3119))) goto function_error_1029478;
    int64_t local_1029495 = v3119;
    (void)local_1029495;
    int64_t v3120;
    if ((gubid_error = gubid_fn_1001299(&v3120))) goto function_error_1029478;
    int64_t local_1029499 = v3120;
    (void)local_1029499;
    int64_t v3121;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(288), &v3121))) goto function_error_1029478;
    int64_t v3122;
    if ((gubid_error = gubid_lib_7_fn_2(v3121, &v3122))) goto function_error_1029478;
    int64_t local_1029510 = v3122;
    (void)local_1029510;
    int64_t local_1029513 = INT64_C(0);
    (void)local_1029513;
    if (0) goto loop_continue_3123;
    if (0) goto loop_break_3123;
    for (;;) {
    loop_continue_3123: ;
    int64_t v3124 = (local_1029513 < local_1029510);
    if (v3124 == 0) break;
    int64_t v3125;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(296), &v3125))) goto function_error_1029478;
    int64_t v3126;
    if ((gubid_error = gubid_lib_7_fn_3(v3125, local_1029513, &v3126))) goto function_error_1029478;
    int64_t local_1029547 = v3126;
    (void)local_1029547;
    int64_t v3127;
    if ((gubid_error = gubid_lib_6_fn_28(p0, INT64_C(288), &v3127))) goto function_error_1029478;
    int64_t v3128;
    if ((gubid_error = gubid_lib_7_fn_3(v3127, local_1029513, &v3128))) goto function_error_1029478;
    int64_t local_1029560 = v3128;
    (void)local_1029560;
    int64_t v3129;
    if ((gubid_error = gubid_fn_1004526(p0, local_1029547, &v3129))) goto function_error_1029478;
    int64_t local_1029568 = v3129;
    (void)local_1029568;
    int64_t v3130;
    if ((gubid_error = gubid_fn_1001623(p0, local_1029568, &v3130))) goto function_error_1029478;
    int64_t local_1029576 = v3130;
    (void)local_1029576;
    int64_t v3131;
    if ((gubid_error = gubid_fn_1001665(p0, local_1029547, INT64_C(0), &v3131))) goto function_error_1029478;
    int64_t v3132;
    if ((gubid_error = gubid_fn_1004557(p0, v3131, &v3132))) goto function_error_1029478;
    int64_t local_1029591 = v3132;
    (void)local_1029591;
    gubid_bytes v3133;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\057\052\040\105\170\160\157\162\164\040", 11}), &v3133))) goto function_error_1029478;
    int64_t v3134;
    if ((gubid_error = gubid_fn_1001154(local_1029499, v3133, &v3134))) goto function_error_1029478;
    (void)(v3134);
    gubid_text v3135;
    if ((gubid_error = gubid_lib_84_fn_6(local_1029560, &v3135))) goto function_error_1029478;
    gubid_bytes v3136;
    if ((gubid_error = gubid_lib_3_fn_10(v3135, &v3136))) goto function_error_1029478;
    int64_t v3137;
    if ((gubid_error = gubid_fn_1001154(local_1029499, v3136, &v3137))) goto function_error_1029478;
    (void)(v3137);
    gubid_bytes v3138;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\056\040\052\057", 4}), &v3138))) goto function_error_1029478;
    int64_t v3139;
    if ((gubid_error = gubid_fn_1001154(local_1029499, v3138, &v3139))) goto function_error_1029478;
    (void)(v3139);
    int64_t v3227;
    if ((gubid_error = gubid_fn_1026713(p0, local_1029499, local_1029547, &v3227))) goto function_error_1029478;
    (void)(v3227);
    gubid_bytes v3228;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\151\156\164\066\064\137\164\040", 9}), &v3228))) goto function_error_1029478;
    int64_t v3229;
    if ((gubid_error = gubid_fn_1001154(local_1029499, v3228, &v3229))) goto function_error_1029478;
    (void)(v3229);
    int64_t v3230;
    if ((gubid_error = gubid_fn_1009892(local_1029499, p1, local_1029560, &v3230))) goto function_error_1029478;
    (void)(v3230);
    int64_t local_1029649 = INT64_C(0);
    (void)local_1029649;
    if (0) goto loop_continue_3231;
    if (0) goto loop_break_3231;
    for (;;) {
    loop_continue_3231: ;
    int64_t v3232 = (local_1029649 < local_1029576);
    if (v3232 == 0) break;
    int64_t v3233;
    if ((gubid_error = gubid_fn_1001665(p0, local_1029568, local_1029649, &v3233))) goto function_error_1029478;
    int64_t local_1029680 = v3233;
    (void)local_1029680;
    int64_t v3234;
    if ((gubid_error = gubid_fn_1003527(p0, local_1029680, &v3234))) goto function_error_1029478;
    int64_t local_1029688 = v3234;
    (void)local_1029688;
    int64_t v3251;
    if ((gubid_error = gubid_fn_1029326(p0, local_1029495, local_1029688, &v3251))) goto function_error_1029478;
    (void)(v3251);
    gubid_bytes v3252;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\040\040\040\040", 5}), &v3252))) goto function_error_1029478;
    int64_t v3253;
    if ((gubid_error = gubid_fn_1001154(local_1029499, v3252, &v3253))) goto function_error_1029478;
    (void)(v3253);
    int64_t v3254;
    if ((gubid_error = gubid_fn_1003715(local_1029499, local_1029688, &v3254))) goto function_error_1029478;
    (void)(v3254);
    gubid_bytes v3255;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\160", 2}), &v3255))) goto function_error_1029478;
    int64_t v3256;
    if ((gubid_error = gubid_fn_1001154(local_1029499, v3255, &v3256))) goto function_error_1029478;
    (void)(v3256);
    gubid_text v3257;
    if ((gubid_error = gubid_lib_84_fn_6(local_1029649, &v3257))) goto function_error_1029478;
    gubid_bytes v3258;
    if ((gubid_error = gubid_lib_3_fn_10(v3257, &v3258))) goto function_error_1029478;
    int64_t v3259;
    if ((gubid_error = gubid_fn_1001154(local_1029499, v3258, &v3259))) goto function_error_1029478;
    (void)(v3259);
    gubid_bytes v3260;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054", 1}), &v3260))) goto function_error_1029478;
    int64_t v3261;
    if ((gubid_error = gubid_fn_1001154(local_1029499, v3260, &v3261))) goto function_error_1029478;
    (void)(v3261);
    int64_t v3262;
    if ((gubid_error = gubid_fn_1026713(p0, local_1029499, local_1029680, &v3262))) goto function_error_1029478;
    (void)(v3262);
    int64_t v3263;
    if ((gubid_error = gubid_add(local_1029649, INT64_C(1), &v3263))) goto function_error_1029478;
    local_1029649 = v3263;
    (void)local_1029649;
    }
    loop_break_3231: ;
    int64_t v3264;
    if ((gubid_error = gubid_fn_1029326(p0, local_1029495, local_1029591, &v3264))) goto function_error_1029478;
    (void)(v3264);
    gubid_bytes v3265;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\040\040\040\040", 5}), &v3265))) goto function_error_1029478;
    int64_t v3266;
    if ((gubid_error = gubid_fn_1001154(local_1029499, v3265, &v3266))) goto function_error_1029478;
    (void)(v3266);
    int64_t v3267;
    if ((gubid_error = gubid_fn_1003715(local_1029499, local_1029591, &v3267))) goto function_error_1029478;
    (void)(v3267);
    gubid_bytes v3268;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\040\052\162\145\163\165\154\164\051\073\012", 11}), &v3268))) goto function_error_1029478;
    int64_t v3269;
    if ((gubid_error = gubid_fn_1001154(local_1029499, v3268, &v3269))) goto function_error_1029478;
    (void)(v3269);
    int64_t v3270;
    if ((gubid_error = gubid_add(local_1029513, INT64_C(1), &v3270))) goto function_error_1029478;
    local_1029513 = v3270;
    (void)local_1029513;
    }
    loop_break_3123: ;
    int64_t v3271;
    if ((gubid_error = gubid_fn_1001299(&v3271))) goto function_error_1029478;
    int64_t local_1029799 = v3271;
    (void)local_1029799;
    gubid_bytes v3272;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\057\052\040\103\040\151\156\164\145\162\146\141\143\145\040\157\146\040\107\125\102\111\104\040\154\151\142\162\141\162\171\040", 32}), &v3272))) goto function_error_1029478;
    int64_t v3273;
    if ((gubid_error = gubid_fn_1001154(local_1029799, v3272, &v3273))) goto function_error_1029478;
    (void)(v3273);
    gubid_text v3274;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v3274))) goto function_error_1029478;
    gubid_bytes v3275;
    if ((gubid_error = gubid_lib_3_fn_10(v3274, &v3275))) goto function_error_1029478;
    int64_t v3276;
    if ((gubid_error = gubid_fn_1001154(local_1029799, v3275, &v3276))) goto function_error_1029478;
    (void)(v3276);
    gubid_bytes v3277;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\054\040\147\145\156\145\162\141\164\145\144\040\142\171\040\164\150\145\040\142\165\151\154\144\056\012\012\040\040\040\105\166\145\162\171\040\146\165\156\143\164\151\157\156\040\162\145\164\165\162\156\163\040\060\040\157\156\040\163\165\143\143\145\163\163\040\141\156\144\040\163\145\164\163\040\052\162\145\163\165\154\164\073\040\141\156\171\040\157\164\150\145\162\040\166\141\154\165\145\040\151\163\040\141\156\012\040\040\040\145\162\162\157\162\040\141\156\144\040\154\145\141\166\145\163\040\052\162\145\163\165\154\164\040\165\156\163\145\164\056\040\124\150\145\040\166\141\154\165\145\040\151\163\040\061\040\146\157\162\040\151\156\164\066\064\040\157\166\145\162\146\154\157\167\054\040\157\164\150\145\162\167\151\163\145\012\040\040\040\164\150\145\040\111\104\040\157\146\040\164\150\145\040\162\141\151\163\145\144\040\145\170\143\145\160\164\151\157\156\040\164\171\160\145\072\012\040\040\040\040\040\067\040\157\166\145\162\146\154\157\167\012\040\040\040\040\040\070\040\151\157\012\040\040\040\040\040\071\040\151\156\166\141\154\151\144\040\165\164\146\070\012\040\040\040\040\040\061\060\040\156\157\164\040\146\157\165\156\144\012\040\040\040\040\040\061\061\040\141\154\162\145\141\144\171\040\145\170\151\163\164\163\012\040\040\040\040\040\061\062\040\157\164\150\145\162\040\151\157\012\040\040\040\040\040\061\063\040\141\154\154\157\143\141\164\151\157\156\012\040\040\040\040\040\061\064\040\151\156\166\141\154\151\144\040\160\141\164\150\012\040\040\040\040\040\061\066\040\142\157\165\156\144\163\012\040\040\040\040\040\061\067\040\142\151\156\141\162\171\040\146\157\162\155\141\164\012\040\040\040\040\040\061\070\040\156\165\155\145\162\151\143\040\162\141\156\147\145\012\040\040\040\040\040\064\071\040\144\151\166\151\163\151\157\156\040\142\171\040\172\145\162\157\012\040\052\057\012", 458}), &v3277))) goto function_error_1029478;
    int64_t v3278;
    if ((gubid_error = gubid_fn_1001154(local_1029799, v3277, &v3278))) goto function_error_1029478;
    (void)(v3278);
    gubid_bytes v3279;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\043\151\146\156\144\145\146\040\107\125\102\111\104\137\114\111\102\122\101\122\131\137", 22}), &v3279))) goto function_error_1029478;
    int64_t v3280;
    if ((gubid_error = gubid_fn_1001154(local_1029799, v3279, &v3280))) goto function_error_1029478;
    (void)(v3280);
    gubid_text v3281;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v3281))) goto function_error_1029478;
    gubid_bytes v3282;
    if ((gubid_error = gubid_lib_3_fn_10(v3281, &v3282))) goto function_error_1029478;
    int64_t v3283;
    if ((gubid_error = gubid_fn_1001154(local_1029799, v3282, &v3283))) goto function_error_1029478;
    (void)(v3283);
    gubid_bytes v3284;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\137\110\012\043\144\145\146\151\156\145\040\107\125\102\111\104\137\114\111\102\122\101\122\131\137", 25}), &v3284))) goto function_error_1029478;
    int64_t v3285;
    if ((gubid_error = gubid_fn_1001154(local_1029799, v3284, &v3285))) goto function_error_1029478;
    (void)(v3285);
    gubid_text v3286;
    if ((gubid_error = gubid_lib_84_fn_6(p1, &v3286))) goto function_error_1029478;
    gubid_bytes v3287;
    if ((gubid_error = gubid_lib_3_fn_10(v3286, &v3287))) goto function_error_1029478;
    int64_t v3288;
    if ((gubid_error = gubid_fn_1001154(local_1029799, v3287, &v3288))) goto function_error_1029478;
    (void)(v3288);
    gubid_bytes v3289;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\137\110\012\012\043\151\156\143\154\165\144\145\040\074\163\164\144\144\145\146\056\150\076\012\043\151\156\143\154\165\144\145\040\074\163\164\144\151\156\164\056\150\076\012\012\043\151\146\144\145\146\040\137\137\143\160\154\165\163\160\154\165\163\012\145\170\164\145\162\156\040\042\103\042\040\173\012\043\145\156\144\151\146\012\012\043\151\146\156\144\145\146\040\107\125\102\111\104\137\126\101\114\125\105\137\124\131\120\105\123\012\043\144\145\146\151\156\145\040\107\125\102\111\104\137\126\101\114\125\105\137\124\131\120\105\123\012\057\052\040\125\124\106\055\070\040\164\145\170\164\040\141\156\144\040\162\141\167\040\142\171\164\145\163\054\040\160\141\163\163\145\144\040\142\171\040\166\141\154\165\145\073\040\156\157\164\040\116\125\114\055\164\145\162\155\151\156\141\164\145\144\056\040\052\057\012\164\171\160\145\144\145\146\040\163\164\162\165\143\164\040\173\040\143\157\156\163\164\040\165\156\163\151\147\156\145\144\040\143\150\141\162\040\052\144\141\164\141\073\040\163\151\172\145\137\164\040\154\145\156\147\164\150\073\040\175\040\147\165\142\151\144\137\164\145\170\164\073\012\164\171\160\145\144\145\146\040\163\164\162\165\143\164\040\173\040\143\157\156\163\164\040\165\156\163\151\147\156\145\144\040\143\150\141\162\040\052\144\141\164\141\073\040\163\151\172\145\137\164\040\154\145\156\147\164\150\073\040\175\040\147\165\142\151\144\137\142\171\164\145\163\073\012\043\145\156\144\151\146\012", 360}), &v3289))) goto function_error_1029478;
    int64_t v3290;
    if ((gubid_error = gubid_fn_1001154(local_1029799, v3289, &v3290))) goto function_error_1029478;
    (void)(v3290);
    local_1029513 = INT64_C(0);
    (void)local_1029513;
    if (0) goto loop_continue_3291;
    if (0) goto loop_break_3291;
    for (;;) {
    loop_continue_3291: ;
    int64_t v3292;
    if ((gubid_error = gubid_lib_7_fn_2(local_1029495, &v3292))) goto function_error_1029478;
    int64_t v3293 = (local_1029513 < v3292);
    if (v3293 == 0) break;
    int64_t v3294;
    if ((gubid_error = gubid_lib_7_fn_3(local_1029495, local_1029513, &v3294))) goto function_error_1029478;
    int64_t v3295;
    if ((gubid_error = gubid_fn_1025177(p0, local_1029799, v3294, &v3295))) goto function_error_1029478;
    (void)(v3295);
    int64_t v3296;
    if ((gubid_error = gubid_add(local_1029513, INT64_C(1), &v3296))) goto function_error_1029478;
    local_1029513 = v3296;
    (void)local_1029513;
    }
    loop_break_3291: ;
    int64_t v3297;
    if ((gubid_error = gubid_fn_1001245(local_1029799, local_1029499, &v3297))) goto function_error_1029478;
    (void)(v3297);
    gubid_bytes v3298;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\012\043\151\146\144\145\146\040\137\137\143\160\154\165\163\160\154\165\163\012\175\012\043\145\156\144\151\146\012\043\145\156\144\151\146\012", 36}), &v3298))) goto function_error_1029478;
    int64_t v3299;
    if ((gubid_error = gubid_fn_1001154(local_1029799, v3298, &v3299))) goto function_error_1029478;
    (void)(v3299);
    int64_t v3300;
    if ((gubid_error = gubid_lib_7_fn_10(local_1029495, &v3300))) goto function_error_1029478;
    (void)(v3300);
    *result = local_1029799;
    return 0;
    function_error_1029478: return gubid_error;
}

static int64_t gubid_fn_1029951(gubid_text p0, int64_t p1, int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1029951;
    (void)p0;
    (void)p1;
    int64_t v3590;
    if ((gubid_error = gubid_lib_6_fn_1(p0, INT64_C(2), &v3590))) goto function_error_1029951;
    int64_t local_1029970 = v3590;
    (void)local_1029970;
    int64_t v3591;
    if ((gubid_error = gubid_lib_6_fn_28(p1, INT64_C(0), &v3591))) goto function_error_1029951;
    int64_t v3592;
    if ((gubid_error = gubid_lib_6_fn_19(local_1029970, INT64_C(0), p1, INT64_C(8), v3591, &v3592))) goto function_error_1029951;
    (void)(v3592);
    int64_t v3593;
    if ((gubid_error = gubid_lib_6_fn_2(local_1029970, &v3593))) goto function_error_1029951;
    (void)(v3593);
    *result = INT64_C(0);
    return 0;
    function_error_1029951: return gubid_error;
}

static int64_t gubid_fn_1029997(int64_t *result) {
    int64_t gubid_error = 0; if (0) goto function_error_1029997;
    int64_t v0;
    if ((gubid_error = gubid_lib_84_fn_1(&v0))) goto function_error_1029997;
    int64_t v1 = (v0 == INT64_C(3));
    int64_t local_1030015 = v1;
    (void)local_1030015;
    int64_t v2 = (local_1030015 != 0);
    if (!v2) {
    int64_t v3;
    if ((gubid_error = gubid_lib_84_fn_1(&v3))) goto function_error_1029997;
    int64_t v4 = (v3 == INT64_C(2));
    v2 = (v4 != 0);
    }
    int64_t v5 = (v2 == 0);
    if (v5 != 0) {
    int64_t v6;
    if ((gubid_error = gubid_lib_84_fn_4(((gubid_text){(const unsigned char *)"\165\163\141\147\145\072\040\143\157\155\160\151\154\145\162\040\104\111\122\105\103\124\117\122\131\040\117\125\124\120\125\124\056\143\040\133\110\105\101\104\105\122\056\150\135\012", 46}), &v6))) goto function_error_1029997;
    (void)(v6);
    *result = INT64_C(2);
    return 0;
    } else {
    }
    gubid_text v7;
    if ((gubid_error = gubid_lib_84_fn_2(INT64_C(0), &v7))) goto function_error_1029997;
    gubid_text local_1030051 = v7;
    (void)local_1030051;
    gubid_bytes v8;
    if ((gubid_error = gubid_lib_3_fn_10(local_1030051, &v8))) goto function_error_1029997;
    gubid_bytes v9;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\057\147\165\142\151\144\055\163\164\157\162\145\056\152\163\157\156", 17}), &v9))) goto function_error_1029997;
    gubid_bytes v10;
    if ((gubid_error = gubid_lib_3_fn_6(v8, v9, &v10))) goto function_error_1029997;
    gubid_text v11;
    if ((gubid_error = gubid_lib_3_fn_11(v10, &v11))) goto function_error_1029997;
    gubid_bytes v12;
    if ((gubid_error = gubid_lib_4_fn_1(v11, &v12))) goto function_error_1029997;
    gubid_bytes local_1030071 = v12;
    (void)local_1030071;
    gubid_bytes v35;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\042\151\144\145\156\164\151\164\171\042\072\040", 12}), &v35))) goto function_error_1029997;
    int64_t v36;
    if ((gubid_error = gubid_fn_1000399(local_1030071, v35, &v36))) goto function_error_1029997;
    int64_t local_1030082 = v36;
    (void)local_1030082;
    gubid_bytes v46;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\042\152\157\165\162\156\141\154\042\072\040\042", 12}), &v46))) goto function_error_1029997;
    gubid_text v47;
    if ((gubid_error = gubid_fn_1000521(local_1030071, v46, &v47))) goto function_error_1029997;
    gubid_text local_1030093 = v47;
    (void)local_1030093;
    gubid_bytes v48;
    if ((gubid_error = gubid_lib_3_fn_10(local_1030051, &v48))) goto function_error_1029997;
    gubid_bytes v49;
    if ((gubid_error = gubid_lib_3_fn_10(((gubid_text){(const unsigned char *)"\057\143\157\144\145\056\147\165\142\151\144", 11}), &v49))) goto function_error_1029997;
    gubid_bytes v50;
    if ((gubid_error = gubid_lib_3_fn_6(v48, v49, &v50))) goto function_error_1029997;
    gubid_text v51;
    if ((gubid_error = gubid_lib_3_fn_11(v50, &v51))) goto function_error_1029997;
    int64_t v52;
    if ((gubid_error = gubid_lib_6_fn_1(v51, INT64_C(1), &v52))) goto function_error_1029997;
    int64_t local_1030115 = v52;
    (void)local_1030115;
    int64_t v53;
    if ((gubid_error = gubid_lib_6_fn_8(local_1030115, INT64_C(2), &v53))) goto function_error_1029997;
    (void)(v53);
    int64_t v54;
    if ((gubid_error = gubid_lib_6_fn_25(local_1030115, local_1030051, ((gubid_text){(const unsigned char *)"\143\157\144\145\056\147\165\142\151\144", 10}), local_1030093, &v54))) goto function_error_1029997;
    int64_t local_1030133 = v54;
    (void)local_1030133;
    if (local_1030133 != 0) {
    int64_t v55;
    if ((gubid_error = gubid_lib_84_fn_4(((gubid_text){(const unsigned char *)"\124\150\145\040\144\141\164\141\142\141\163\145\040\156\145\145\144\163\040\162\145\143\157\166\145\162\171\072\040\157\160\145\156\040\151\164\040\157\156\143\145\040\167\151\164\150\040\164\150\145\040\120\171\164\150\157\156\040\164\157\157\154\163\040\050\160\171\164\150\157\156\063\040\055\155\040\147\165\142\151\144\040\163\164\157\162\145\055\143\150\145\143\153\051\012", 95}), &v55))) goto function_error_1029997;
    (void)(v55);
    *result = INT64_C(1);
    return 0;
    } else {
    }
    int64_t v56;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v56))) goto function_error_1029997;
    int64_t local_1030155 = v56;
    (void)local_1030155;
    int64_t v57;
    if ((gubid_error = gubid_lib_11_fn_1(local_1030115, INT64_C(16), local_1030082, local_1030155, &v57))) goto function_error_1029997;
    int64_t local_1030167 = v57;
    (void)local_1030167;
    int64_t v58;
    if ((gubid_error = gubid_lib_18_fn_1(local_1030167, INT64_C(64), &v58))) goto function_error_1029997;
    int64_t local_1030175 = v58;
    (void)local_1030175;
    int64_t v94;
    if ((gubid_error = gubid_fn_1000600(local_1030175, INT64_C(0), &v94))) goto function_error_1029997;
    int64_t local_1030183 = v94;
    (void)local_1030183;
    int64_t v95;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(4096), &v95))) goto function_error_1029997;
    int64_t local_1030189 = v95;
    (void)local_1030189;
    int64_t v96;
    if ((gubid_error = gubid_lib_6_fn_10(INT64_C(384), &v96))) goto function_error_1029997;
    int64_t local_1030195 = v96;
    (void)local_1030195;
    int64_t v97;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(0), local_1030183, &v97))) goto function_error_1029997;
    (void)(v97);
    int64_t v98;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(8), local_1030189, &v98))) goto function_error_1029997;
    (void)(v98);
    int64_t v99;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v99))) goto function_error_1029997;
    int64_t v100;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(16), v99, &v100))) goto function_error_1029997;
    (void)(v100);
    int64_t v101;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v101))) goto function_error_1029997;
    int64_t v102;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(24), v101, &v102))) goto function_error_1029997;
    (void)(v102);
    int64_t v103;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v103))) goto function_error_1029997;
    int64_t v104;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(32), v103, &v104))) goto function_error_1029997;
    (void)(v104);
    int64_t v105;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v105))) goto function_error_1029997;
    int64_t v106;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(40), v105, &v106))) goto function_error_1029997;
    (void)(v106);
    int64_t v107;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v107))) goto function_error_1029997;
    int64_t v108;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(48), v107, &v108))) goto function_error_1029997;
    (void)(v108);
    int64_t v109;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v109))) goto function_error_1029997;
    int64_t v110;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(56), v109, &v110))) goto function_error_1029997;
    (void)(v110);
    int64_t v111;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v111))) goto function_error_1029997;
    int64_t v112;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(192), v111, &v112))) goto function_error_1029997;
    (void)(v112);
    int64_t v113;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v113))) goto function_error_1029997;
    int64_t v114;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(200), v113, &v114))) goto function_error_1029997;
    (void)(v114);
    int64_t v115;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v115))) goto function_error_1029997;
    int64_t v116;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(216), v115, &v116))) goto function_error_1029997;
    (void)(v116);
    int64_t v117;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v117))) goto function_error_1029997;
    int64_t v118;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(224), v117, &v118))) goto function_error_1029997;
    (void)(v118);
    int64_t v119;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v119))) goto function_error_1029997;
    int64_t v120;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(232), v119, &v120))) goto function_error_1029997;
    (void)(v120);
    int64_t v121;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v121))) goto function_error_1029997;
    int64_t v122;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(240), v121, &v122))) goto function_error_1029997;
    (void)(v122);
    int64_t v123;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v123))) goto function_error_1029997;
    int64_t v124;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(248), v123, &v124))) goto function_error_1029997;
    (void)(v124);
    int64_t v125;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v125))) goto function_error_1029997;
    int64_t v126;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(256), v125, &v126))) goto function_error_1029997;
    (void)(v126);
    int64_t v127;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v127))) goto function_error_1029997;
    int64_t v128;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(264), v127, &v128))) goto function_error_1029997;
    (void)(v128);
    int64_t v129;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v129))) goto function_error_1029997;
    int64_t v130;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(272), v129, &v130))) goto function_error_1029997;
    (void)(v130);
    int64_t v131;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v131))) goto function_error_1029997;
    int64_t v132;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(280), v131, &v132))) goto function_error_1029997;
    (void)(v132);
    int64_t v133;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v133))) goto function_error_1029997;
    int64_t v134;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(288), v133, &v134))) goto function_error_1029997;
    (void)(v134);
    int64_t v135;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v135))) goto function_error_1029997;
    int64_t v136;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(296), v135, &v136))) goto function_error_1029997;
    (void)(v136);
    int64_t v137;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v137))) goto function_error_1029997;
    int64_t v138;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(320), v137, &v138))) goto function_error_1029997;
    (void)(v138);
    int64_t v139;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(216), &v139))) goto function_error_1029997;
    int64_t v140;
    if ((gubid_error = gubid_lib_7_fn_5(v139, INT64_C(6), &v140))) goto function_error_1029997;
    (void)(v140);
    int64_t v141;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(224), &v141))) goto function_error_1029997;
    int64_t v142;
    if ((gubid_error = gubid_lib_7_fn_5(v141, INT64_C(0), &v142))) goto function_error_1029997;
    (void)(v142);
    int64_t v143;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(216), &v143))) goto function_error_1029997;
    int64_t v144;
    if ((gubid_error = gubid_lib_7_fn_5(v143, INT64_C(7), &v144))) goto function_error_1029997;
    (void)(v144);
    int64_t v145;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(224), &v145))) goto function_error_1029997;
    int64_t v146;
    if ((gubid_error = gubid_lib_7_fn_5(v145, INT64_C(6), &v146))) goto function_error_1029997;
    (void)(v146);
    int64_t v147;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(216), &v147))) goto function_error_1029997;
    int64_t v148;
    if ((gubid_error = gubid_lib_7_fn_5(v147, INT64_C(8), &v148))) goto function_error_1029997;
    (void)(v148);
    int64_t v149;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(224), &v149))) goto function_error_1029997;
    int64_t v150;
    if ((gubid_error = gubid_lib_7_fn_5(v149, INT64_C(6), &v150))) goto function_error_1029997;
    (void)(v150);
    int64_t v151;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(216), &v151))) goto function_error_1029997;
    int64_t v152;
    if ((gubid_error = gubid_lib_7_fn_5(v151, INT64_C(9), &v152))) goto function_error_1029997;
    (void)(v152);
    int64_t v153;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(224), &v153))) goto function_error_1029997;
    int64_t v154;
    if ((gubid_error = gubid_lib_7_fn_5(v153, INT64_C(8), &v154))) goto function_error_1029997;
    (void)(v154);
    int64_t v155;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(216), &v155))) goto function_error_1029997;
    int64_t v156;
    if ((gubid_error = gubid_lib_7_fn_5(v155, INT64_C(10), &v156))) goto function_error_1029997;
    (void)(v156);
    int64_t v157;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(224), &v157))) goto function_error_1029997;
    int64_t v158;
    if ((gubid_error = gubid_lib_7_fn_5(v157, INT64_C(8), &v158))) goto function_error_1029997;
    (void)(v158);
    int64_t v159;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(216), &v159))) goto function_error_1029997;
    int64_t v160;
    if ((gubid_error = gubid_lib_7_fn_5(v159, INT64_C(11), &v160))) goto function_error_1029997;
    (void)(v160);
    int64_t v161;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(224), &v161))) goto function_error_1029997;
    int64_t v162;
    if ((gubid_error = gubid_lib_7_fn_5(v161, INT64_C(8), &v162))) goto function_error_1029997;
    (void)(v162);
    int64_t v163;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(216), &v163))) goto function_error_1029997;
    int64_t v164;
    if ((gubid_error = gubid_lib_7_fn_5(v163, INT64_C(12), &v164))) goto function_error_1029997;
    (void)(v164);
    int64_t v165;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(224), &v165))) goto function_error_1029997;
    int64_t v166;
    if ((gubid_error = gubid_lib_7_fn_5(v165, INT64_C(8), &v166))) goto function_error_1029997;
    (void)(v166);
    int64_t v167;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(216), &v167))) goto function_error_1029997;
    int64_t v168;
    if ((gubid_error = gubid_lib_7_fn_5(v167, INT64_C(13), &v168))) goto function_error_1029997;
    (void)(v168);
    int64_t v169;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(224), &v169))) goto function_error_1029997;
    int64_t v170;
    if ((gubid_error = gubid_lib_7_fn_5(v169, INT64_C(6), &v170))) goto function_error_1029997;
    (void)(v170);
    int64_t v171;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(216), &v171))) goto function_error_1029997;
    int64_t v172;
    if ((gubid_error = gubid_lib_7_fn_5(v171, INT64_C(14), &v172))) goto function_error_1029997;
    (void)(v172);
    int64_t v173;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(224), &v173))) goto function_error_1029997;
    int64_t v174;
    if ((gubid_error = gubid_lib_7_fn_5(v173, INT64_C(8), &v174))) goto function_error_1029997;
    (void)(v174);
    int64_t v175;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(216), &v175))) goto function_error_1029997;
    int64_t v176;
    if ((gubid_error = gubid_lib_7_fn_5(v175, INT64_C(16), &v176))) goto function_error_1029997;
    (void)(v176);
    int64_t v177;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(224), &v177))) goto function_error_1029997;
    int64_t v178;
    if ((gubid_error = gubid_lib_7_fn_5(v177, INT64_C(6), &v178))) goto function_error_1029997;
    (void)(v178);
    int64_t v179;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(216), &v179))) goto function_error_1029997;
    int64_t v180;
    if ((gubid_error = gubid_lib_7_fn_5(v179, INT64_C(17), &v180))) goto function_error_1029997;
    (void)(v180);
    int64_t v181;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(224), &v181))) goto function_error_1029997;
    int64_t v182;
    if ((gubid_error = gubid_lib_7_fn_5(v181, INT64_C(6), &v182))) goto function_error_1029997;
    (void)(v182);
    int64_t v183;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(216), &v183))) goto function_error_1029997;
    int64_t v184;
    if ((gubid_error = gubid_lib_7_fn_5(v183, INT64_C(18), &v184))) goto function_error_1029997;
    (void)(v184);
    int64_t v185;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(224), &v185))) goto function_error_1029997;
    int64_t v186;
    if ((gubid_error = gubid_lib_7_fn_5(v185, INT64_C(6), &v186))) goto function_error_1029997;
    (void)(v186);
    int64_t v187;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(216), &v187))) goto function_error_1029997;
    int64_t v188;
    if ((gubid_error = gubid_lib_7_fn_5(v187, INT64_C(49), &v188))) goto function_error_1029997;
    (void)(v188);
    int64_t v189;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(224), &v189))) goto function_error_1029997;
    int64_t v190;
    if ((gubid_error = gubid_lib_7_fn_5(v189, INT64_C(6), &v190))) goto function_error_1029997;
    (void)(v190);
    int64_t v196;
    if ((gubid_error = gubid_fn_1000824(local_1030183, local_1030189, INT64_C(1), INT64_C(1), &v196))) goto function_error_1029997;
    int64_t local_1030729 = v196;
    (void)local_1030729;
    int64_t v197 = (INT64_C(0) < local_1030729);
    if (v197 != 0) {
    } else {
    int64_t v204;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\164\150\145\040\144\141\164\141\142\141\163\145\040\150\141\163\040\156\157\040\155\145\164\141\144\141\164\141", 28}), &v204))) goto function_error_1029997;
    (void)(v204);
    }
    int64_t v205;
    if ((gubid_error = gubid_lib_6_fn_12(local_1030189, INT64_C(9), &v205))) goto function_error_1029997;
    if (v205 != 0) {
    } else {
    int64_t v206;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\164\150\145\040\144\141\164\141\142\141\163\145\040\150\141\163\040\156\157\040\154\141\156\147\165\141\147\145\040\166\145\162\163\151\157\156", 36}), &v206))) goto function_error_1029997;
    (void)(v206);
    }
    int64_t v207;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030189, INT64_C(24), &v207))) goto function_error_1029997;
    int64_t local_1030775 = v207;
    (void)local_1030775;
    int64_t v208 = (INT64_C(0) < local_1030775);
    int64_t v209 = (v208 != 0);
    if (v209) {
    int64_t v210 = (local_1030775 < INT64_C(24));
    v209 = (v210 != 0);
    }
    if (v209 != 0) {
    } else {
    int64_t v211;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\165\156\163\165\160\160\157\162\164\145\144\040\154\141\156\147\165\141\147\145\040\162\145\147\151\163\164\162\171\040\166\145\162\163\151\157\156", 37}), &v211))) goto function_error_1029997;
    (void)(v211);
    }
    int64_t v212;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(304), local_1030775, &v212))) goto function_error_1029997;
    (void)(v212);
    int64_t v213;
    if ((gubid_error = gubid_lib_9_fn_15(local_1030195, INT64_C(312), local_1030015, &v213))) goto function_error_1029997;
    (void)(v213);
    int64_t v214;
    if ((gubid_error = gubid_lib_6_fn_12(local_1030189, INT64_C(8), &v214))) goto function_error_1029997;
    int64_t local_1030828 = v214;
    (void)local_1030828;
    int64_t v215;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030189, INT64_C(16), &v215))) goto function_error_1029997;
    int64_t local_1030836 = v215;
    (void)local_1030836;
    int64_t v216;
    if ((gubid_error = gubid_lib_6_fn_12(local_1030189, INT64_C(10), &v216))) goto function_error_1029997;
    int64_t local_1030844 = v216;
    (void)local_1030844;
    int64_t v217;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030189, INT64_C(32), &v217))) goto function_error_1029997;
    int64_t local_1030852 = v217;
    (void)local_1030852;
    int64_t v218;
    if ((gubid_error = gubid_lib_7_fn_1(INT64_C(0), &v218))) goto function_error_1029997;
    int64_t local_1030858 = v218;
    (void)local_1030858;
    int64_t v230;
    if ((gubid_error = gubid_fn_1000936(local_1030183, INT64_C(6), INT64_C(0), &v230))) goto function_error_1029997;
    int64_t local_1030868 = v230;
    (void)local_1030868;
    if (0) goto loop_continue_231;
    if (0) goto loop_break_231;
    for (;;) {
    loop_continue_231: ;
    if (local_1030868 == 0) break;
    int64_t v232;
    if ((gubid_error = gubid_fn_1000824(local_1030183, local_1030189, INT64_C(6), local_1030868, &v232))) goto function_error_1029997;
    (void)(v232);
    int64_t v233;
    if ((gubid_error = gubid_lib_6_fn_12(local_1030189, INT64_C(8), &v233))) goto function_error_1029997;
    if (v233 != 0) {
    } else {
    int64_t v234;
    if ((gubid_error = gubid_fn_1001036(local_1030868, ((gubid_text){(const unsigned char *)"\164\150\145\040\160\165\142\154\151\143\040\146\165\156\143\164\151\157\156\040\150\141\163\040\156\157\040\145\170\164\145\162\156\141\154\040\111\104", 38}), &v234))) goto function_error_1029997;
    (void)(v234);
    }
    int64_t v235;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030189, INT64_C(16), &v235))) goto function_error_1029997;
    int64_t local_1030921 = v235;
    (void)local_1030921;
    int64_t v236;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(280), &v236))) goto function_error_1029997;
    int64_t v237;
    if ((gubid_error = gubid_lib_7_fn_5(v236, local_1030868, &v237))) goto function_error_1029997;
    (void)(v237);
    int64_t v238;
    if ((gubid_error = gubid_lib_7_fn_5(local_1030858, local_1030921, &v238))) goto function_error_1029997;
    (void)(v238);
    int64_t v239;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(288), &v239))) goto function_error_1029997;
    int64_t v240;
    if ((gubid_error = gubid_lib_7_fn_21(v239, local_1030921, &v240))) goto function_error_1029997;
    int64_t local_1030951 = v240;
    (void)local_1030951;
    int64_t v241;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(288), &v241))) goto function_error_1029997;
    int64_t v242;
    if ((gubid_error = gubid_lib_7_fn_12(v241, local_1030951, local_1030921, &v242))) goto function_error_1029997;
    (void)(v242);
    int64_t v243;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(296), &v243))) goto function_error_1029997;
    int64_t v244;
    if ((gubid_error = gubid_lib_7_fn_12(v243, local_1030951, local_1030868, &v244))) goto function_error_1029997;
    (void)(v244);
    int64_t v245;
    if ((gubid_error = gubid_fn_1000936(local_1030183, INT64_C(6), local_1030868, &v245))) goto function_error_1029997;
    local_1030868 = v245;
    (void)local_1030868;
    }
    loop_break_231: ;
    int64_t v246;
    if ((gubid_error = gubid_fn_1000936(local_1030183, INT64_C(3), INT64_C(0), &v246))) goto function_error_1029997;
    int64_t local_1030996 = v246;
    (void)local_1030996;
    if (0) goto loop_continue_247;
    if (0) goto loop_break_247;
    for (;;) {
    loop_continue_247: ;
    if (local_1030996 == 0) break;
    int64_t v288;
    if ((gubid_error = gubid_fn_1001317(local_1030195, INT64_C(3), local_1030996, &v288))) goto function_error_1029997;
    (void)(v288);
    int64_t v289;
    if ((gubid_error = gubid_fn_1000936(local_1030183, INT64_C(3), local_1030996, &v289))) goto function_error_1029997;
    local_1030996 = v289;
    (void)local_1030996;
    }
    loop_break_247: ;
    int64_t v290;
    if ((gubid_error = gubid_fn_1000936(local_1030183, INT64_C(8), INT64_C(0), &v290))) goto function_error_1029997;
    int64_t local_1031039 = v290;
    (void)local_1031039;
    if (0) goto loop_continue_291;
    if (0) goto loop_break_291;
    for (;;) {
    loop_continue_291: ;
    if (local_1031039 == 0) break;
    int64_t v292;
    if ((gubid_error = gubid_fn_1001317(local_1030195, INT64_C(8), local_1031039, &v292))) goto function_error_1029997;
    (void)(v292);
    int64_t v293;
    if ((gubid_error = gubid_fn_1000936(local_1030183, INT64_C(8), local_1031039, &v293))) goto function_error_1029997;
    local_1031039 = v293;
    (void)local_1031039;
    }
    loop_break_291: ;
    int64_t v294;
    if ((gubid_error = gubid_fn_1000936(local_1030183, INT64_C(9), INT64_C(0), &v294))) goto function_error_1029997;
    int64_t local_1031082 = v294;
    (void)local_1031082;
    if (0) goto loop_continue_295;
    if (0) goto loop_break_295;
    for (;;) {
    loop_continue_295: ;
    if (local_1031082 == 0) break;
    int64_t v296;
    if ((gubid_error = gubid_fn_1001317(local_1030195, INT64_C(9), local_1031082, &v296))) goto function_error_1029997;
    (void)(v296);
    int64_t v297;
    if ((gubid_error = gubid_fn_1000936(local_1030183, INT64_C(9), local_1031082, &v297))) goto function_error_1029997;
    local_1031082 = v297;
    (void)local_1031082;
    }
    loop_break_295: ;
    int64_t v401;
    if ((gubid_error = gubid_fn_1003179(local_1030195, local_1030828, local_1030836, &v401))) goto function_error_1029997;
    (void)(v401);
    int64_t v402;
    if ((gubid_error = gubid_lib_6_fn_28(local_1030195, INT64_C(280), &v402))) goto function_error_1029997;
    int64_t local_1031131 = v402;
    (void)local_1031131;
    int64_t v403;
    if ((gubid_error = gubid_lib_7_fn_2(local_1031131, &v403))) goto function_error_1029997;
    int64_t local_1031137 = v403;
    (void)local_1031137;
    if (local_1030015 != 0) {
    if (local_1030844 != 0) {
    } else {
    int64_t v404;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\164\150\145\040\154\151\142\162\141\162\171\040\150\141\163\040\156\157\040\154\151\142\162\141\162\171\040\111\104", 29}), &v404))) goto function_error_1029997;
    (void)(v404);
    }
    if (local_1031137 != 0) {
    } else {
    int64_t v405;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\164\150\145\040\154\151\142\162\141\162\171\040\150\141\163\040\156\157\040\160\165\142\154\151\143\040\146\165\156\143\164\151\157\156", 34}), &v405))) goto function_error_1029997;
    (void)(v405);
    }
    int64_t local_1031296 = INT64_C(0);
    (void)local_1031296;
    if (0) goto loop_continue_406;
    if (0) goto loop_break_406;
    for (;;) {
    loop_continue_406: ;
    int64_t v407 = (local_1031296 < local_1031137);
    if (v407 == 0) break;
    int64_t v2919;
    if ((gubid_error = gubid_lib_7_fn_3(local_1031131, local_1031296, &v2919))) goto function_error_1029997;
    int64_t v2920;
    if ((gubid_error = gubid_fn_1024079(local_1030195, v2919, &v2920))) goto function_error_1029997;
    (void)(v2920);
    int64_t v2934;
    if ((gubid_error = gubid_lib_7_fn_3(local_1031131, local_1031296, &v2934))) goto function_error_1029997;
    int64_t v2935;
    if ((gubid_error = gubid_fn_1028950(local_1030195, v2934, &v2935))) goto function_error_1029997;
    (void)(v2935);
    int64_t v2936;
    if ((gubid_error = gubid_add(local_1031296, INT64_C(1), &v2936))) goto function_error_1029997;
    local_1031296 = v2936;
    (void)local_1031296;
    }
    loop_break_406: ;
    int64_t v3072;
    if ((gubid_error = gubid_fn_1025355(local_1030195, &v3072))) goto function_error_1029997;
    int64_t local_1031352 = v3072;
    (void)local_1031352;
    local_1031296 = INT64_C(0);
    (void)local_1031296;
    if (0) goto loop_continue_3073;
    if (0) goto loop_break_3073;
    for (;;) {
    loop_continue_3073: ;
    int64_t v3074 = (local_1031296 < local_1031137);
    if (v3074 == 0) break;
    int64_t v3115;
    if ((gubid_error = gubid_lib_7_fn_3(local_1030858, local_1031296, &v3115))) goto function_error_1029997;
    int64_t v3116;
    if ((gubid_error = gubid_lib_7_fn_3(local_1031131, local_1031296, &v3116))) goto function_error_1029997;
    int64_t v3117;
    if ((gubid_error = gubid_fn_1029077(local_1030195, local_1031352, local_1030852, v3115, v3116, &v3117))) goto function_error_1029997;
    (void)(v3117);
    int64_t v3118;
    if ((gubid_error = gubid_add(local_1031296, INT64_C(1), &v3118))) goto function_error_1029997;
    local_1031296 = v3118;
    (void)local_1031296;
    }
    loop_break_3073: ;
    int64_t v3301;
    if ((gubid_error = gubid_fn_1029478(local_1030195, local_1030852, &v3301))) goto function_error_1029997;
    int64_t local_1031412 = v3301;
    (void)local_1031412;
    int64_t v3589;
    if ((gubid_error = gubid_fn_1028593(local_1030195, local_1031352, local_1030852, local_1030775, &v3589))) goto function_error_1029997;
    (void)(v3589);
    gubid_text v3594;
    if ((gubid_error = gubid_lib_84_fn_2(INT64_C(1), &v3594))) goto function_error_1029997;
    int64_t v3595;
    if ((gubid_error = gubid_fn_1029951(v3594, local_1031352, &v3595))) goto function_error_1029997;
    (void)(v3595);
    gubid_text v3596;
    if ((gubid_error = gubid_lib_84_fn_2(INT64_C(2), &v3596))) goto function_error_1029997;
    int64_t v3597;
    if ((gubid_error = gubid_fn_1029951(v3596, local_1031412, &v3597))) goto function_error_1029997;
    (void)(v3597);
    } else {
    int64_t v3598 = (local_1031137 == 0);
    if (v3598 != 0) {
    } else {
    int64_t v3599;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\154\151\142\162\141\162\151\145\163\040\141\162\145\040\143\157\155\160\151\154\145\144\040\167\151\164\150\040\141\040\150\145\141\144\145\162\040\157\165\164\160\165\164", 43}), &v3599))) goto function_error_1029997;
    (void)(v3599);
    }
    if (local_1030828 != 0) {
    } else {
    int64_t v3600;
    if ((gubid_error = gubid_fn_1001036(INT64_C(0), ((gubid_text){(const unsigned char *)"\164\150\145\040\160\162\157\147\162\141\155\040\150\141\163\040\156\157\040\145\156\164\162\171\040\146\165\156\143\164\151\157\156", 33}), &v3600))) goto function_error_1029997;
    (void)(v3600);
    }
    int64_t v3601;
    if ((gubid_error = gubid_fn_1024079(local_1030195, local_1030836, &v3601))) goto function_error_1029997;
    (void)(v3601);
    int64_t v3602;
    if ((gubid_error = gubid_fn_1004526(local_1030195, local_1030836, &v3602))) goto function_error_1029997;
    int64_t v3603;
    if ((gubid_error = gubid_fn_1001623(local_1030195, v3602, &v3603))) goto function_error_1029997;
    int64_t v3604 = (v3603 == INT64_C(0));
    if (v3604 != 0) {
    } else {
    int64_t v3605;
    if ((gubid_error = gubid_fn_1001036(local_1030836, ((gubid_text){(const unsigned char *)"\164\150\145\040\145\156\164\162\171\040\146\165\156\143\164\151\157\156\040\155\165\163\164\040\164\141\153\145\040\156\157\040\141\162\147\165\155\145\156\164\163", 41}), &v3605))) goto function_error_1029997;
    (void)(v3605);
    }
    int64_t v3606;
    if ((gubid_error = gubid_fn_1001665(local_1030195, local_1030836, INT64_C(0), &v3606))) goto function_error_1029997;
    int64_t v3607;
    if ((gubid_error = gubid_fn_1004557(local_1030195, v3606, &v3607))) goto function_error_1029997;
    int64_t v3608 = (v3607 == INT64_C(1));
    if (v3608 != 0) {
    } else {
    int64_t v3609;
    if ((gubid_error = gubid_fn_1001036(local_1030836, ((gubid_text){(const unsigned char *)"\164\150\145\040\145\156\164\162\171\040\146\165\156\143\164\151\157\156\040\155\165\163\164\040\162\145\164\165\162\156\040\151\156\164\066\064", 36}), &v3609))) goto function_error_1029997;
    (void)(v3609);
    }
    int64_t v3610;
    if ((gubid_error = gubid_fn_1025355(local_1030195, &v3610))) goto function_error_1029997;
    int64_t local_1031248 = v3610;
    (void)local_1031248;
    int64_t v3669;
    if ((gubid_error = gubid_fn_1026066(local_1030195, local_1031248, local_1030836, &v3669))) goto function_error_1029997;
    (void)(v3669);
    gubid_text v3670;
    if ((gubid_error = gubid_lib_84_fn_2(INT64_C(1), &v3670))) goto function_error_1029997;
    int64_t v3671;
    if ((gubid_error = gubid_fn_1029951(v3670, local_1031248, &v3671))) goto function_error_1029997;
    (void)(v3671);
    }
    *result = INT64_C(0);
    return 0;
    function_error_1029997: return gubid_error;
}

int main(void) {
    int64_t result;
    int64_t error = gubid_fn_1029997(&result);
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
