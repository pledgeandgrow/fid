/* XT70: calls the JNI entry points of the library `fid build --shared`
 * wrote from tests/nattools/xt70_jni.fd the way a Java VM does: found by
 * their Java_<class>_<method> names with dlsym, called with a JNIEnv* (a
 * pointer to a pointer to the function table) and an object. The table
 * here has the five functions the library calls, each at the slot the JNI
 * specification gives it (GetVersion 4, NewStringUTF 167,
 * GetStringUTFChars 169, ReleaseStringUTFChars 170, GetArrayLength 171);
 * every other slot traps. A "jstring" of this fake VM is a C string, a
 * "jarray" a pointer to its length. No JDK is needed. The three natives
 * of the overloaded Demo.sum are found by their long names
 * (Java_org_fides_Demo_sum__<mangled argument signature>).
 * Usage: xt70_jni_harness ./libxt70.so */
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef void *JNIEnvTable[235];
static JNIEnvTable table;
static void **env_value = table;
#define ENV ((void *)&env_value)

static int released;
static int bad;

static void check_env(void *env) {
    if (env != ENV) {
        printf("FAIL a JNI function got env %p, not %p\n", env, ENV);
        bad = 1;
    }
}

static int fake_GetVersion(void *env) {
    check_env(env);
    return 0x00010008;
}

static void *fake_NewStringUTF(void *env, const char *utf) {
    check_env(env);
    return strdup(utf);
}

static const char *fake_GetStringUTFChars(void *env, void *jstr, unsigned char *is_copy) {
    check_env(env);
    if (is_copy) {
        *is_copy = 0;
    }
    return (const char *)jstr;
}

static void fake_ReleaseStringUTFChars(void *env, void *jstr, const char *chars) {
    check_env(env);
    if ((const char *)jstr == chars) {
        released++;
    }
}

static int fake_GetArrayLength(void *env, void *arr) {
    check_env(env);
    return *(int *)arr;
}

static void fake_unset(void) {
    printf("FAIL the library called a JNI slot this harness does not have\n");
    exit(1);
}

static void *lib;

static void *sym(const char *name) {
    void *p = dlsym(lib, name);
    if (!p) {
        printf("FAIL dlsym %s: %s\n", name, dlerror());
        bad = 1;
    }
    return p;
}

static void want(const char *what, long long got, long long expect) {
    if (got == expect) {
        printf("ok   %s = %lld\n", what, got);
    } else {
        printf("FAIL %s = %lld, expected %lld\n", what, got, expect);
        bad = 1;
    }
}

int main(int argc, char **argv) {
    int i;
    if (argc < 2) {
        printf("usage: xt70_jni_harness <library>\n");
        return 2;
    }
    for (i = 0; i < 235; i++) {
        table[i] = (void *)fake_unset;
    }
    table[4] = (void *)fake_GetVersion;
    table[167] = (void *)fake_NewStringUTF;
    table[169] = (void *)fake_GetStringUTFChars;
    table[170] = (void *)fake_ReleaseStringUTFChars;
    table[171] = (void *)fake_GetArrayLength;
    lib = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!lib) {
        printf("FAIL dlopen %s: %s\n", argv[1], dlerror());
        return 1;
    }
    int (*add)(void *, void *, int, int) = sym("Java_org_fides_Demo_add");
    int (*version)(void *, void *) = sym("Java_org_fides_Demo_jniVersion");
    void *(*greet)(void *, void *, void *) = sym("Java_org_fides_Demo_greet");
    int (*length)(void *, void *, void *) = sym("Java_org_fides_Demo_length");
    long long (*under)(void *, void *, long long) = sym("Java_org_fides_Demo_under_1score");
    double (*groesse)(void *, void *, double) = sym("Java_org_fides_Demo_gr_000f6_000dfe");
    /* an overloaded method: the long names, one per argument signature */
    int (*sum_none)(void *, void *) = sym("Java_org_fides_Demo_sum__");
    int (*sum_ints)(void *, void *, int, int) = sym("Java_org_fides_Demo_sum__II");
    int (*sum_array)(void *, void *, void *, void *) = sym("Java_org_fides_Demo_sum___3ILjava_lang_String_2");
    if (dlsym(lib, "Java_org_fides_Demo_sum") != NULL) {
        printf("FAIL the overloaded Demo.sum has a short name too\n");
        bad = 1;
    }
    if (bad) {
        return 1;
    }
    int arr[4] = {3, 10, 20, 30};
    char who[] = "Java";
    want("Demo.add(40, 2)", add(ENV, NULL, 40, 2), 42);
    want("Demo.add(-2147483647, -1)", add(ENV, NULL, -2147483647, -1), -2147483647 - 1);
    want("Demo.jniVersion()", version(ENV, NULL), 0x00010008);
    char *s = greet(ENV, NULL, who);
    want("strcmp(Demo.greet(\"Java\"), \"hello, Java\")", s ? strcmp(s, "hello, Java") : -99, 0);
    want("ReleaseStringUTFChars calls", released, 1);
    free(s);
    want("Demo.length(int[3])", length(ENV, NULL, arr), 3);
    want("Demo.under_score(14)", under(ENV, NULL, 14), 42);
    want("Demo.groesse(5.0) * 10", (long long)(groesse(ENV, NULL, 5.0) * 10.0), 25);
    want("Demo.sum()", sum_none(ENV, NULL), -1);
    want("Demo.sum(40, 2)", sum_ints(ENV, NULL, 40, 2), 42);
    want("Demo.sum(int[3], \"Java\")", sum_array(ENV, NULL, arr, who), 304);
    want("ReleaseStringUTFChars calls", released, 2);
    if (bad) {
        printf("xt70 jni: FAILED\n");
        return 1;
    }
    printf("xt70 jni: ok\n");
    return 0;
}
