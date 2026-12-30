/* Mathematical functions on float64 values (library 85). Link with -lm. */
#include <math.h>
#include <stdint.h>
#include <string.h>

enum { NUMERIC_RANGE = 18 };

/* macOS math.h declares its own finite(). */
#define finite gubid_finite

/* Infinity and not-a-number are never values of the language. */
static int64_t finite(double value, double *result) {
    if (!isfinite(value)) return NUMERIC_RANGE;
    *result = value;
    return 0;
}

int64_t gubid_lib_85_fn_1(double x, double *result) { return finite(sqrt(x), result); }
int64_t gubid_lib_85_fn_2(double x, double *result) { return finite(floor(x), result); }
int64_t gubid_lib_85_fn_3(double x, double *result) { return finite(ceil(x), result); }
int64_t gubid_lib_85_fn_4(double x, double *result) { return finite(round(x), result); }
int64_t gubid_lib_85_fn_5(double x, double *result) { return finite(trunc(x), result); }
int64_t gubid_lib_85_fn_6(double x, double *result) { return finite(sin(x), result); }
int64_t gubid_lib_85_fn_7(double x, double *result) { return finite(cos(x), result); }
int64_t gubid_lib_85_fn_8(double x, double *result) { return finite(tan(x), result); }
int64_t gubid_lib_85_fn_9(double x, double *result) { return finite(asin(x), result); }
int64_t gubid_lib_85_fn_10(double x, double *result) { return finite(acos(x), result); }
int64_t gubid_lib_85_fn_11(double x, double *result) { return finite(atan(x), result); }
int64_t gubid_lib_85_fn_12(double y, double x, double *result) { return finite(atan2(y, x), result); }
int64_t gubid_lib_85_fn_13(double x, double *result) { return finite(exp(x), result); }
int64_t gubid_lib_85_fn_14(double x, double *result) { return finite(log(x), result); }
int64_t gubid_lib_85_fn_15(double x, double *result) { return finite(log10(x), result); }
int64_t gubid_lib_85_fn_16(double x, double y, double *result) { return finite(pow(x, y), result); }
int64_t gubid_lib_85_fn_17(double x, double y, double *result) { return finite(fmod(x, y), result); }

int64_t gubid_lib_85_fn_18(double value, int64_t *result) {
    memcpy(result, &value, sizeof(*result));
    return 0;
}

int64_t gubid_lib_85_fn_19(int64_t bits, double *result) {
    double value;
    memcpy(&value, &bits, sizeof(value));
    return finite(value, result);
}
