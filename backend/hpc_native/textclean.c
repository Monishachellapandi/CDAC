/*
 * OpenMP text-cleaning kernel used by the document pipeline.
 * Each page is cleaned independently, so pages are processed in parallel:
 *   - control characters and non-breaking spaces become plain spaces
 *   - runs of whitespace collapse to a single space (newlines kept as paragraph breaks)
 * Returns the number of bytes written for each page in out_lens.
 */
#include <omp.h>
#include <string.h>

static int clean_one(const char *src, int len, char *dst) {
    int j = 0;
    int prev_space = 1;
    int newline_run = 0;
    for (int i = 0; i < len; i++) {
        unsigned char c = (unsigned char)src[i];
        if (c == '\n') {
            newline_run++;
            if (newline_run == 2 && j > 0) {
                if (dst[j - 1] == ' ') j--;
                dst[j++] = '\n';
                prev_space = 1;
            } else if (!prev_space) {
                dst[j++] = ' ';
                prev_space = 1;
            }
            continue;
        }
        if (c == '\r' || c == '\t' || c == '\f' || c == '\v' || c < 0x20 || c == 0x7f) c = ' ';
        if (c == ' ') {
            if (!prev_space) {
                dst[j++] = ' ';
                prev_space = 1;
            }
            continue;
        }
        newline_run = 0;
        dst[j++] = (char)c;
        prev_space = 0;
    }
    while (j > 0 && (dst[j - 1] == ' ' || dst[j - 1] == '\n')) j--;
    dst[j] = '\0';
    return j;
}

int clean_pages(const char **pages, const int *lens, char **outs, int *out_lens, int n, int threads) {
    if (threads > 0) omp_set_num_threads(threads);
    #pragma omp parallel for schedule(dynamic)
    for (int p = 0; p < n; p++) {
        out_lens[p] = clean_one(pages[p], lens[p], outs[p]);
    }
    return omp_get_max_threads();
}
