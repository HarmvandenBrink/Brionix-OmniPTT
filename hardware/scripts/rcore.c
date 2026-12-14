// Grid maze router core: 2 layers, 8 directions, direction-aware state with turn penalty.
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef struct { float c; int32_t i; } HN;
static HN *heap; static int hn, hcap;
static void push(float c, int32_t i) {
    if (hn >= hcap) { hcap = hcap ? hcap * 2 : 1 << 16; heap = (HN *)realloc(heap, hcap * sizeof(HN)); }
    int k = hn++;
    while (k > 0) { int p = (k - 1) / 2; if (heap[p].c <= c) break; heap[k] = heap[p]; k = p; }
    heap[k].c = c; heap[k].i = i;
}
static HN pop(void) {
    HN top = heap[0], last = heap[--hn]; int k = 0;
    for (;;) { int l = 2 * k + 1; if (l >= hn) break; int r = l + 1; int m = (r < hn && heap[r].c < heap[l].c) ? r : l;
        if (heap[m].c >= last.c) break; heap[k] = heap[m]; k = m; }
    heap[k] = last; return top;
}
static const int DX[8] = {1, 1, 0, -1, -1, -1, 0, 1}, DY[8] = {0, 1, 1, 1, 0, -1, -1, -1};
// blk: [2][H][W] blocked for track centre; vb: [H][W] blocked for via; src/tgt: [2][H][W]
// returns number of path cells written to out (cell index = (layer*H + y)*W + x), from target back to source; 0 = no route
int route(int W, int H, const uint8_t *blk, const uint8_t *vb, const uint8_t *src, const uint8_t *tgt,
          float via_cost, float bcost, float turn45, float turn90, int32_t *out, int maxout) {
    int64_t ncell = (int64_t)2 * W * H, nst = ncell * 9;
    float *dist = (float *)malloc(nst * sizeof(float)); int32_t *prev = (int32_t *)malloc(nst * sizeof(int32_t));
    if (!dist || !prev) { free(dist); free(prev); return -1; }
    for (int64_t i = 0; i < nst; i++) { dist[i] = 1e30f; prev[i] = -1; }
    hn = 0;
    for (int64_t c = 0; c < ncell; c++) if (src[c] && !blk[c]) { dist[c * 9 + 8] = 0; push(0, (int32_t)(c * 9 + 8)); }
    int32_t end = -1; const float lc[2] = {1.0f, bcost};
    while (hn) {
        HN n = pop(); int32_t s = n.i; if (n.c > dist[s]) continue;
        int32_t c = s / 9; int d = s % 9;
        if (tgt[c]) { end = s; break; }
        int l = c / (W * H); int r = c - l * W * H; int y = r / W, x = r % W;
        for (int nd = 0; nd < 8; nd++) {
            float pen = 0;
            if (d != 8) { int df = abs(nd - d); if (df > 4) df = 8 - df; if (df > 2) continue; pen = df == 1 ? turn45 : (df == 2 ? turn90 : 0); }
            int nx = x + DX[nd], ny = y + DY[nd];
            if (nx < 0 || ny < 0 || nx >= W || ny >= H) continue;
            int32_t nc = (l * H + ny) * W + nx; if (blk[nc]) continue;
            if (DX[nd] && DY[nd] && (blk[(l * H + y) * W + nx] || blk[(l * H + ny) * W + x])) continue;
            float cost = n.c + ((nd & 1) ? 1.41421356f : 1.0f) * lc[l] + pen; int32_t ns = nc * 9 + nd;
            if (cost < dist[ns]) { dist[ns] = cost; prev[ns] = s; push(cost, ns); }
        }
        int ol = 1 - l; int32_t oc = (ol * H + y) * W + x;
        if (!vb[y * W + x] && !blk[oc]) { float cost = n.c + via_cost; int32_t ns = oc * 9 + 8;
            if (cost < dist[ns]) { dist[ns] = cost; prev[ns] = s; push(cost, ns); } }
    }
    int np = 0;
    if (end >= 0) { int32_t s = end; while (s >= 0 && np < maxout) { out[np++] = s / 9; s = prev[s]; } }
    free(dist); free(prev); return np;
}
