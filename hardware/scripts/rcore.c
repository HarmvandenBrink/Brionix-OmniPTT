/* Brionix OmniPTT: the router's core.  Three layers with tracks (top, second inner, bottom), one solid ground plane (first inner) that only sees vias.
   Negotiated congestion (PathFinder): every net is first routed as if it were alone, though crowded places cost more; then only the nets that still conflict are
   taken up and laid again, while the price of the disputed places keeps rising, until nothing overlaps.  Afterwards each net is laid again on its own a few
   times, which takes out the detours, and the paths are pulled straight.  Everything is deterministic: the same input gives the same board.
   usage: rcore <job.txt> <result.txt>        job and result are written and read by router.py */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define L 3
#define MAXW 8
#define MAXNET 256
#define MAXT 200
typedef short S16;
typedef unsigned short U16;

/* the grid: nx by ny cells, N in all, g apart, the first one at (ox, oy); everything in millimetres */
static int nx, ny, N;
static double g, ox, oy;
static double CLR, VR, VD, HH;   /* clearance, radius of a via, radius of its hole, distance between two holes */

/* the widths of track in use, narrowest first */
static int NW;
static double wid[MAXW];

/* one map of the grid per width and layer for the middle of a track, and one for the middle of a via:
   h.: pads and other things that never move: 0 free, n only for net n, -1 for nobody
   o.: how many laid tracks and vias of other nets are in the way */
static S16 *ht[MAXW][L], *hv;
static U16 *ot[MAXW][L], *ov;

/* what a cell costs extra because nets have been fighting for it, for tracks and for vias; and how many vias stand near it */
static float *hi[L], *hiv;
static unsigned char *nearv;

/* price of a track per layer (the inner one is dearer), of a via between tracks, of a via to a ground or supply area */
static double LF[L] = {1.0, 1.35, 1.0}, VIACOST = 1.3, PLANEVIA = 0.6;

typedef struct {
    int t;
    double a[5];
    int n;
    double *p;
    int lay;
} Shape; /* t: 0 rectangle cx cy hx hy, 1 capsule x0 y0 x1 y1 r, 2 polygon */

typedef struct {
    int ns;
    Shape *s;
    int w;
    int tree;
} Term; /* a pad, or a group of pads and copper that is connected already */

typedef struct {
    int l, c;
} Node; /* l = -1: via at cell c */

typedef struct {
    int w, n;
    Node *p;
    int term;
} Path;

typedef struct {
    char name[40];
    int nt;
    Term *t;
    int np;
    Path p[MAXT * 2];
    int plane;
    unsigned char *mask;
    double lf[L];
    double prio;
    int bad;
} Net;

static Net net[MAXNET];
static int nnet;

/* distance from a point to the line a[0], a[1] - a[2], a[3] */
static inline double dseg(double x, double y, const double *a) {
    double dx = a[2] - a[0], dy = a[3] - a[1], q = dx * dx + dy * dy, t = q > 0 ? ((x - a[0]) * dx + (y - a[1]) * dy) / q : 0;
    if (t < 0) t = 0;
    if (t > 1) t = 1;
    return hypot(x - a[0] - t * dx, y - a[1] - t * dy);
}

static double sdist(const Shape *s, double x, double y) {   /* distance to the shape, 0 or negative inside */
    if (s->t == 0) {
        double dx = fabs(x - s->a[0]) - s->a[2], dy = fabs(y - s->a[1]) - s->a[3];
        if (dx <= 0 && dy <= 0) return dx > dy ? dx : dy;
        if (dx < 0) dx = 0;
        if (dy < 0) dy = 0;
        return hypot(dx, dy);
    }
    if (s->t == 1) return dseg(x, y, s->a) - s->a[4];
    int in = 0;
    double d = 1e9;
    for (int i = 0, j = s->n - 1; i < s->n; j = i++) {
        double *a = s->p + 2 * j, *b = s->p + 2 * i, e[4] = {a[0], a[1], b[0], b[1]};
        double q = dseg(x, y, e);
        if (q < d) d = q;
        if ((b[1] > y) != (a[1] > y) && x < (a[0] - b[0]) * (y - b[1]) / (a[1] - b[1]) + b[0]) in = !in;
    }
    return in ? -d : d;
}

/* the cells around a shape, with a margin of m: first and last column and row */
static void sbox(const Shape *s, double m, int *b) {
    double x0, y0, x1, y1;
    if (s->t == 0) {
        x0 = s->a[0] - s->a[2];
        x1 = s->a[0] + s->a[2];
        y0 = s->a[1] - s->a[3];
        y1 = s->a[1] + s->a[3];
    } else if (s->t == 1) {
        x0 = fmin(s->a[0], s->a[2]) - s->a[4];
        x1 = fmax(s->a[0], s->a[2]) + s->a[4];
        y0 = fmin(s->a[1], s->a[3]) - s->a[4];
        y1 = fmax(s->a[1], s->a[3]) + s->a[4];
    } else {
        x0 = y0 = 1e9;
        x1 = y1 = -1e9;
        for (int i = 0; i < s->n; i++) {
            x0 = fmin(x0, s->p[2 * i]);
            x1 = fmax(x1, s->p[2 * i]);
            y0 = fmin(y0, s->p[2 * i + 1]);
            y1 = fmax(y1, s->p[2 * i + 1]);
        }
    }
    b[0] = (int)floor((x0 - m - ox) / g);
    b[1] = (int)floor((y0 - m - oy) / g);
    b[2] = (int)ceil((x1 + m - ox) / g);
    b[3] = (int)ceil((y1 + m - oy) / g);
    if (b[0] < 0) b[0] = 0;
    if (b[1] < 0) b[1] = 0;
    if (b[2] >= nx) b[2] = nx - 1;
    if (b[3] >= ny) b[3] = ny - 1;
}

/* mark every cell closer than d to the shape as belonging to net n; a cell that two nets claim is for nobody */
static void mark(S16 *m, const Shape *s, double d, int n) {
    int b[4];
    sbox(s, d, b);
    for (int y = b[1]; y <= b[3]; y++)
        for (int x = b[0]; x <= b[2]; x++)
            if (sdist(s, ox + x * g, oy + y * g) < d - 1e-6) {
                S16 *q = &m[y * nx + x];
                if (*q == 0)
                    *q = n;
                else if (*q != n)
                    *q = -1;
            }
}

/* read a shape from the job file */
static int rdshape(FILE *f, Shape *s) {
    memset(s, 0, sizeof *s);
    if (fscanf(f, "%d %d", &s->lay, &s->t) != 2) return 0;
    int k = s->t == 0 ? 4 : s->t == 1 ? 5 : 0;
    for (int i = 0; i < k; i++)
        if (fscanf(f, "%lf", &s->a[i]) != 1) return 0;
    if (s->t == 2) {
        if (fscanf(f, "%d", &s->n) != 1) return 0;
        s->p = malloc(16 * s->n);
        for (int i = 0; i < 2 * s->n; i++)
            if (fscanf(f, "%lf", &s->p[i]) != 1) return 0;
    }
    return 1;
}

/* ---- the laid paths: which cells they take from the other nets.  A disc is a list of offsets to all cells within a radius;
   dt[a][b] between a track of width a and one of width b, dtv track and via, dvt via and track, dvv via and via, dnear the surroundings of a via */
typedef struct {
    int n, *o;
} Disc;

static Disc dt[MAXW][MAXW], dtv[MAXW], dvt[MAXW], dvv, dnear;

static Disc disc(double r) {
    Disc d;
    int k = (int)ceil(r / g);
    d.o = malloc(sizeof(int) * (2 * k + 1) * (2 * k + 1));
    d.n = 0;
    for (int y = -k; y <= k; y++)
        for (int x = -k; x <= k; x++)
            if (hypot(x, y) * g < r - 1e-6) d.o[d.n++] = y * nx + x;
    return d;
}

/* marks, so that a path counts once per cell, however often it passes it */
static int *mk[MAXW + 1][L], mkid = 0;

/* add the net's paths to the maps (s = 1) or take them out (s = -1) */
static void stamp(Net *n, int s) {
    mkid++;
    int id = mkid;
    for (int i = 0; i < n->np; i++) {
        Path *p = &n->p[i];
        for (int k = 0; k < p->n; k++) {
            int c = p->p[k].c;
            if (p->p[k].l >= 0) {
                int l = p->p[k].l;
                for (int w = 0; w < NW; w++) {
                    Disc *d = &dt[p->w][w];
                    for (int j = 0; j < d->n; j++) {
                        int q = c + d->o[j];
                        if (q < 0 || q >= N) continue;
                        if (mk[w][l][q] != id) {
                            mk[w][l][q] = id;
                            ot[w][l][q] += s;
                        }
                    }
                }
                Disc *d = &dtv[p->w];
                for (int j = 0; j < d->n; j++) {
                    int q = c + d->o[j];
                    if (q < 0 || q >= N) continue;
                    if (mk[MAXW][l][q] != id) {
                        mk[MAXW][l][q] = id;
                        ov[q] += s;
                    }
                }
            } else {
                for (int l = 0; l < L; l++)
                    for (int w = 0; w < NW; w++) {
                        Disc *d = &dvt[w];
                        for (int j = 0; j < d->n; j++) {
                            int q = c + d->o[j];
                            if (q < 0 || q >= N) continue;
                            if (mk[w][l][q] != id) {
                                mk[w][l][q] = id;
                                ot[w][l][q] += s;
                            }
                        }
                    }
                for (int j = 0; j < dvv.n; j++) {
                    int q = c + dvv.o[j];
                    if (q < 0 || q >= N) continue;
                    if (mk[MAXW][0][q] != id) {
                        mk[MAXW][0][q] = id;
                        ov[q] += s;
                    }
                }
                for (int j = 0; j < dnear.n; j++) {
                    int q = c + dnear.o[j];
                    if (q >= 0 && q < N) nearv[q] += s;
                }
            }
        }
    }
}

/* number of places where the net's paths stand too close to another net's; the net itself must have been taken out of the maps */
static int conflicts(Net *n) {
    int t = 0;
    for (int i = 0; i < n->np; i++) {
        Path *p = &n->p[i];
        for (int k = 0; k < p->n; k++) {
            int c = p->p[k].c, l = p->p[k].l;
            if (l >= 0 ? ot[p->w][l][c] : ov[c]) t++;
        }
    }
    return t;
}

/* ---- search: A* from a terminal to the nearest cell of the net's tree.
   A place is a number: layer * N + cell.  D: price so far, par: the place it was reached from; seen, goal, ownv: valid when equal to the current search's
   number (ownv: too close to a hole of the same net for another one) */
static float *D;
static int *par, *seen, *goal, sid = 0;
static int *ownv, ownid = 0;

typedef struct {
    float f;
    int n;
} HE;

static HE *H;
static int hn, hcap;

static void push(float f, int n) {
    if (hn == hcap) {
        hcap *= 2;
        H = realloc(H, hcap * sizeof(HE));
    }
    int i = hn++;
    while (i) {
        int p = (i - 1) >> 1;
        if (H[p].f <= f) break;
        H[i] = H[p];
        i = p;
    }
    H[i].f = f;
    H[i].n = n;
}

static HE pop(void) {
    HE r = H[0], v = H[--hn];
    int i = 0;
    for (;;) {
        int c = 2 * i + 1;
        if (c >= hn) break;
        if (c + 1 < hn && H[c + 1].f < H[c].f) c++;
        if (H[c].f >= v.f) break;
        H[i] = H[c];
        i = c;
    }
    H[i] = v;
    return r;
}

/* the box around all goals, and with it the least that is left to pay from a cell */
static int GX0, GY0, GX1, GY1;

static inline float heu(int c) {
    int x = c % nx, y = c / nx;
    int dx = x < GX0 ? GX0 - x : x > GX1 ? x - GX1 : 0, dy = y < GY0 ? GY0 - y : y > GY1 ? y - GY1 : 0;
    int m = dx < dy ? dx : dy, M = dx < dy ? dy : dx;
    return (M + 0.4142f * m) * 0.999f;
}

static void goalcell(int l, int c) {
    goal[l * N + c] = sid;
    int x = c % nx, y = c / nx;
    if (x < GX0) GX0 = x;
    if (x > GX1) GX1 = x;
    if (y < GY0) GY0 = y;
    if (y > GY1) GY1 = y;
}

/* the cells of a terminal: inside its copper, half a track from the edge where the copper is wide enough */
static void cells(Term *t, double hw, void (*f)(int, int)) {
    for (int i = 0; i < t->ns; i++) {
        Shape *s = &t->s[i];
        int b[4];
        double in = hw;
        if (s->t == 0) in = fmin(hw, fmin(s->a[2], s->a[3]));
        if (s->t == 1) in = fmin(hw, s->a[4]);
        if (s->t == 2) in = hw + 0.25; /* well inside a copper area: its rim may be missing where a via stands close */
        sbox(s, 0, b);
        for (int y = b[1]; y <= b[3]; y++)
            for (int x = b[0]; x <= b[2]; x++)
                if (sdist(s, ox + x * g, oy + y * g) <= -in + g * 0.52)
                    for (int l = 0; l < L; l++)
                        if (s->lay >> l & 1) f(l, y * nx + x);
    }
}

static int curw;
static Net *cur;

static void srccell(int l, int c) {
    S16 h = ht[curw][l][c];
    int id = (int)(cur - net) + 1;
    if (h != 0 && h != id) return;
    int n = l * N + c;
    if (seen[n] == sid) return;
    seen[n] = sid;
    D[n] = 0;
    par[n] = -1;
    push(heu(c), n);
}

static double PRES;   /* price of a cell that another net uses; it rises from round to round */
static int HARD;      /* 1: such cells are forbidden (the last rounds) */

/* from terminal t to the net's tree (cells marked as goals); for a plane net a new via is a goal too */
static int search(Net *n, Term *t, Path *out) {
    int id = (int)(n - net) + 1, w = t->w;
    int DX[8] = {1, -1, 0, 0, 1, 1, -1, -1}, DY[8] = {0, 0, 1, -1, 1, -1, 1, -1};
    curw = w;
    cur = n;
    hn = 0;
    if (n->plane) {
        GX0 = GY0 = 0;
        GX1 = nx;
        GY1 = ny;
    }
    cells(t, wid[w] / 2, srccell);
    if (!hn) return -1;
    float best = 1e18f;
    int bestn = -1, bestvia = 0;
    float vc = (float)(VIACOST / g), pv = (float)(PLANEVIA / g);
    while (hn) {
        HE e = pop();
        int u = e.n, l = u / N, c = u % N;
        if (e.f >= best) break;
        if (e.f > D[u] + heu(c) + 0.01f) continue;
        if (goal[u] == sid) {
            if (D[u] < best) {
                best = D[u];
                bestn = u;
                bestvia = 0;
            }
            break;
        }
        S16 h = hv[c];
        int vok = (h == 0 || h == id) && ownv[c] != ownid && (!HARD || ov[c] == 0);
        if (n->plane && vok && (!n->mask || n->mask[c])) {
            float q = D[u] + pv + (float)(ov[c] ? PRES * 20 * ov[c] : 0) * (1.f + hiv[c]) + hiv[c] + (nearv[c] ? 4 : 0);
            if (q < best) {
                best = q;
                bestn = u;
                bestvia = 1;
            }
        }
        int x = c % nx, y = c / nx;
        for (int k = 0; k < 8; k++) {
            int X = x + DX[k], Y = y + DY[k];
            if (X < 0 || Y < 0 || X >= nx || Y >= ny) continue;
            int q = Y * nx + X, v = l * N + q;
            h = ht[w][l][q];
            if (h != 0 && h != id) continue;
            int o = ot[w][l][q];
            if (HARD && o) continue;
            float len = k < 4 ? 1.f : 1.4142f;
            float d = D[u] + len * (float)(LF[l] * n->lf[l]) * (1.f + (float)PRES * o) * (1.f + hi[l][q]);
            if (seen[v] != sid || d < D[v] - 1e-4f) {
                seen[v] = sid;
                D[v] = d;
                par[v] = u;
                push(d + heu(q), v);
            } else if (d <= D[v] + 1e-4f && par[u] >= 0 && u - par[u] == v - u)
                par[v] = u;
        }
        if (vok) {
            float d = D[u] + vc + (float)(ov[c] ? PRES * 20 * ov[c] : 0) * (1.f + hiv[c]) + hiv[c] + (nearv[c] ? 5 : 0);
            for (int m = 0; m < L; m++)
                if (m != l) {
                    int v = m * N + c;
                    h = ht[w][m][c];
                    if (h != 0 && h != id) continue;
                    if (HARD && ot[w][m][c]) continue;
                    if (seen[v] != sid || d < D[v] - 1e-4f) {
                        seen[v] = sid;
                        D[v] = d;
                        par[v] = u;
                        push(d + heu(c), v);
                    }
                }
        }
    }
    if (bestn < 0) return -1;
    int cnt = 0;
    for (int u = bestn; u >= 0; u = par[u]) cnt += 2;
    out->p = malloc(sizeof(Node) * (cnt + 2));
    out->n = 0;
    out->w = w;
    if (bestvia) { out->p[out->n++] = (Node){-1, bestn % N}; }
    for (int u = bestn; u >= 0; u = par[u]) {
        out->p[out->n++] = (Node){u / N, u % N};
        if (par[u] >= 0 && par[u] / N != u / N) out->p[out->n++] = (Node){-1, u % N};
    }
    return 0;
}

/* a laid path becomes part of the goals */
static void addtree(Path *p) {
    for (int k = 0; k < p->n; k++) {
        int c = p->p[k].c;
        if (p->p[k].l >= 0)
            goalcell(p->p[k].l, c);
        else {
            for (int l = 0; l < L; l++) goalcell(l, c);
            int r = (int)ceil((2 * VD + HH) / g);
            for (int y = -r; y <= r; y++)
                for (int x = -r; x <= r; x++)
                    if (hypot(x, y) * g < 2 * VD + HH - 1e-6) {
                        int q = c + y * nx + x;
                        if (q >= 0 && q < N) ownv[q] = ownid;
                    }
        }
    }
}

/* rough distance between two terminals, in cells */
static double tdist(Term *a, Term *b) {
    double m = 1e9;
    for (int i = 0; i < a->ns; i++)
        for (int j = 0; j < b->ns; j++) {
            int p[4], q[4];
            sbox(&a->s[i], 0, p);
            sbox(&b->s[j], 0, q);
            int dx = p[0] > q[2] ? p[0] - q[2] : q[0] > p[2] ? q[0] - p[2] : 0, dy = p[1] > q[3] ? p[1] - q[3] : q[1] > p[3] ? q[1] - p[3] : 0;
            double d = hypot(dx, dy);
            if (d < m) m = d;
        }
    return m;
}

static void clearnet(Net *n) {
    for (int i = 0; i < n->np; i++) free(n->p[i].p);
    n->np = 0;
}

/* connect all terminals of a net: the tree grows from those that are connected already, the nearest one comes next */
static int routenet(Net *n) {
    char in[MAXT] = {0};
    int left = 0, ok = 1;
    ownid++;
    for (int i = 0; i < n->nt; i++)
        if (n->t[i].tree)
            in[i] = 1;
        else
            left++;
    int any = 0;
    for (int i = 0; i < n->nt; i++) any |= in[i];
    if (!any && !n->plane && left) {
        in[0] = 1;
        left--;
    }
    while (left) {
        int b = -1;
        double bd = 1e18;
        for (int i = 0; i < n->nt; i++)
            if (!in[i]) {
                double d = 1e9;
                for (int j = 0; j < n->nt; j++)
                    if (in[j]) d = fmin(d, tdist(&n->t[i], &n->t[j]));
                if (d < bd) {
                    bd = d;
                    b = i;
                }
            }
        if (b < 0)
            for (int i = 0; i < n->nt; i++)
                if (!in[i]) {
                    b = i;
                    break;
                }
        int w0 = n->t[b].w, got = 0; /* a track that is too wide for the pads at one of its ends becomes a narrower one */
        for (int w = w0; w >= (w0 ? 1 : 0) && !got; w--) {
            n->t[b].w = w;
            sid++;
            GX0 = GY0 = 1 << 20;
            GX1 = GY1 = -1;
            for (int i = 0; i < n->nt; i++)
                if (in[i]) cells(&n->t[i], wid[w] / 2, goalcell);
            for (int i = 0; i < n->np; i++) addtree(&n->p[i]);
            if (search(n, &n->t[b], &n->p[n->np]) == 0) {
                n->p[n->np].term = b;
                n->np++;
                got = 1;
            }
        }
        n->t[b].w = w0;
        if (!got) {
            ok = 0;
            if (!HARD) printf("NO PATH for %s, terminal %d\n", n->name, b);
        }
        in[b] = 1;
        left--;
    }
    return ok;
}

/* length of a net's paths in cells, with the price of layers and vias */
static double cost(Net *n) {
    double t = 0;
    for (int i = 0; i < n->np; i++) {
        Path *p = &n->p[i];
        for (int k = 0; k < p->n; k++) {
            if (p->p[k].l < 0) {
                t += (n->plane ? PLANEVIA : VIACOST) / g;
                continue;
            }
            if (k + 1 < p->n && p->p[k + 1].l == p->p[k].l) {
                int a = p->p[k].c, b = p->p[k + 1].c;
                int dx = abs(a % nx - b % nx), dy = abs(a / nx - b / nx);
                t += (dx && dy ? 1.4142 : 1.0) * LF[p->p[k].l] * n->lf[p->p[k].l];
            }
        }
    }
    return t;
}

/* look for conflicts in all nets; returns how many nets have any */
static int nconf(void) {
    int t = 0;
    for (int i = 0; i < nnet; i++) {
        if (!net[i].np) {
            net[i].bad = 0;
            continue;
        }
        stamp(&net[i], -1);
        net[i].bad = conflicts(&net[i]);
        stamp(&net[i], 1);
        if (net[i].bad) t++;
    }
    return t;
}

/* ---- pulling straight: every stretch on one layer is replaced by the shortest allowed chain of straight and diagonal lines between its corners */
/* may a straight or diagonal line run here? */
static int legal(Net *n, int w, int l, int x0, int y0, int x1, int y1) {
    int id = (int)(n - net) + 1, dx = x1 > x0 ? 1 : x1 < x0 ? -1 : 0, dy = y1 > y0 ? 1 : y1 < y0 ? -1 : 0;
    int x = x0, y = y0;
    for (;;) {
        int c = y * nx + x;
        S16 h = ht[w][l][c];
        if ((h != 0 && h != id) || ot[w][l][c]) return 0;
        if (x == x1 && y == y1) break;
        x += dx;
        y += dy;
    }
    return 1;
}

typedef struct {
    int l, x, y, keep;
} Pt;

static Pt *cp;
static int ncp, ccap;

static void addpt(int l, int x, int y, int keep) {
    if (ncp == ccap) {
        ccap = ccap ? 2 * ccap : 1024;
        cp = realloc(cp, ccap * sizeof(Pt));
    }
    cp[ncp++] = (Pt){l, x, y, keep};
}

/* does another path of the net begin or end here?  Such a point has to stay where it is */
static int joint(Net *n, Path *p, int l, int c) {
    for (int i = 0; i < n->np; i++) {
        Path *q = &n->p[i];
        if (q == p || !q->n) continue;
        Node a = q->p[0], b = q->p[q->n - 1];
        if ((a.c == c && (a.l == l || a.l < 0)) || (b.c == c && (b.l == l || b.l < 0))) return 1;
    }
    return 0;
}

static void straighten(Net *n, Path *p, FILE *f) {
    int k = 0;
    while (k < p->n) {
        int l = p->p[k].l;
        if (l < 0) {
            fprintf(f, "V %s %.3f %.3f\n", n->name, ox + (p->p[k].c % nx) * g, oy + (p->p[k].c / nx) * g);
            k++;
            continue;
        }
        int e = k;
        while (e + 1 < p->n && p->p[e + 1].l == l) e++;
        ncp = 0;
        for (int i = k; i <= e; i++) {
            int x = p->p[i].c % nx, y = p->p[i].c / nx, kp = joint(n, p, l, p->p[i].c);
            if (ncp >= 2 && !cp[ncp - 1].keep &&
                (cp[ncp - 1].x - cp[ncp - 2].x > 0) - (cp[ncp - 1].x - cp[ncp - 2].x < 0) == (x > cp[ncp - 1].x) - (x < cp[ncp - 1].x) &&
                (cp[ncp - 1].y - cp[ncp - 2].y > 0) - (cp[ncp - 1].y - cp[ncp - 2].y < 0) == (y > cp[ncp - 1].y) - (y < cp[ncp - 1].y)) {
                cp[ncp - 1].x = x;
                cp[ncp - 1].y = y;
                cp[ncp - 1].keep = kp;
            } else
                addpt(l, x, y, kp);
        }
        for (int round = 0; round < 6; round++) {
            int ch = 0;
            for (int i = 0; i + 2 < ncp; i++)
                for (int j = ncp - 1; j >= i + 2; j--) {
                    int fixed = 0;
                    for (int q = i + 1; q < j; q++) fixed |= cp[q].keep;
                    if (fixed) continue;
                    int dx = cp[j].x - cp[i].x, dy = cp[j].y - cp[i].y, ax = abs(dx), ay = abs(dy), m = ax < ay ? ax : ay,
                        sx = dx > 0   ? 1
                             : dx < 0 ? -1
                                      : 0,
                        sy = dy > 0   ? 1
                             : dy < 0 ? -1
                                      : 0;
                    double old = 0;
                    for (int q = i; q < j; q++) {
                        int a = abs(cp[q + 1].x - cp[q].x), b = abs(cp[q + 1].y - cp[q].y);
                        old += (a > b ? a : b) + 0.4142 * (a < b ? a : b);
                    }
                    double nw = (ax > ay ? ax : ay) + 0.4142 * m;
                    int mid = (m && ax != ay);
                    if (nw > old + 1e-6 || (nw > old - 1e-6 && j == i + 2 && mid)) continue;
                    int done = 0;
                    for (int v = 0; v < 2 && !done; v++) {
                        int mx = v ? cp[j].x - sx * m : cp[i].x + sx * m, my = v ? cp[j].y - sy * m : cp[i].y + sy * m;
                        if (!mid) {
                            mx = cp[j].x;
                            my = cp[j].y;
                        }
                        if (legal(n, p->w, l, cp[i].x, cp[i].y, mx, my) && legal(n, p->w, l, mx, my, cp[j].x, cp[j].y)) {
                            if (mid) {
                                cp[i + 1].x = mx;
                                cp[i + 1].y = my;
                                cp[i + 1].keep = 0;
                                memmove(cp + i + 2, cp + j, (ncp - j) * sizeof(Pt));
                                ncp -= j - i - 2;
                            } else {
                                memmove(cp + i + 1, cp + j, (ncp - j) * sizeof(Pt));
                                ncp -= j - i - 1;
                            }
                            done = 1;
                        }
                    }
                    if (done) {
                        ch = 1;
                        break;
                    }
                }
            if (!ch) break;
        }
        for (int i = 0; i + 1 < ncp; i++)
            if (cp[i].x != cp[i + 1].x || cp[i].y != cp[i + 1].y)
                fprintf(f, "T %s %d %.3f %.3f %.3f %.3f %.3f\n", n->name, l, ox + cp[i].x * g, oy + cp[i].y * g, ox + cp[i + 1].x * g,
                        oy + cp[i + 1].y * g, wid[p->w]);
        k = e + 1;
    }
}

/* the straightened path has to be the one that later nets see: write it back as cells */
static void rewrite(Net *n) {
    for (int i = 0; i < n->np; i++) {
        Path *p = &n->p[i];
        char *buf = NULL;
        size_t sz = 0;
        FILE *f = open_memstream(&buf, &sz);
        straighten(n, p, f);
        fclose(f);
        int cap = p->n + 16, m = 0;
        Node *q = malloc(sizeof(Node) * cap);
        char *s = buf, nm[64];
        int have = 0;
        double lx = 0, ly = 0;
        (void)lx;
        (void)ly;
        while (*s) {
            char *e = strchr(s, '\n');
            if (*s == 'V') {
                double x, y;
                sscanf(s, "V %63s %lf %lf", nm, &x, &y);
                if (m + 2 > cap) {
                    cap *= 2;
                    q = realloc(q, sizeof(Node) * cap);
                }
                q[m++] = (Node){-1, (int)lround((y - oy) / g) * nx + (int)lround((x - ox) / g)};
            } else {
                int l;
                double x0, y0, x1, y1, w;
                sscanf(s, "T %63s %d %lf %lf %lf %lf %lf", nm, &l, &x0, &y0, &x1, &y1, &w);
                int a = (int)lround((x0 - ox) / g), b = (int)lround((y0 - oy) / g), c = (int)lround((x1 - ox) / g), d = (int)lround((y1 - oy) / g),
                    sx = (c > a) - (c < a), sy = (d > b) - (d < b);
                for (;;) {
                    if (m + 2 > cap) {
                        cap *= 2;
                        q = realloc(q, sizeof(Node) * cap);
                    }
                    int cc = b * nx + a;
                    if (!(m && q[m - 1].l == l && q[m - 1].c == cc)) q[m++] = (Node){l, cc};
                    if (a == c && b == d) break;
                    a += sx;
                    b += sy;
                }
            }
            have = 1;
            s = e + 1;
        }
        if (have) {
            free(p->p);
            p->p = q;
            p->n = m;
        } else
            free(q);
        free(buf);
    }
}

int main(int c, char **v) {
    FILE *f = fopen(v[1], "r");
    char w[64];
    if (!f) return 1;
    double ew, eh;
    int variant;
    if (fscanf(f, "%d", &variant) != 1) return 2;
    if (fscanf(f, "%lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf %lf", &ox, &oy, &ew, &eh, &g, &CLR, &VR, &VD, &HH, &LF[0], &LF[1], &LF[2],
               &VIACOST, &PLANEVIA, &PRES) != 15)
        return 2;
    nx = (int)lround(ew / g) + 1;
    ny = (int)lround(eh / g) + 1;
    N = nx * ny;
    if (fscanf(f, "%d", &NW) != 1) return 3;
    for (int i = 0; i < NW; i++)
        if (fscanf(f, "%lf", &wid[i]) != 1) return 3;
    for (int i = 0; i < NW; i++)
        for (int l = 0; l < L; l++) {
            ht[i][l] = calloc(N, 2);
            ot[i][l] = calloc(N, 2);
        }
    hv = calloc(N, 2);
    ov = calloc(N, 2);
    nearv = calloc(N, 1);
    for (int l = 0; l < L; l++) {
        hi[l] = calloc(N, 4);
        for (int i = 0; i <= MAXW; i++) mk[i][l] = calloc(N, 4);
    }
    hiv = calloc(N, 4);
    D = malloc(4l * N * L);
    par = malloc(4l * N * L);
    seen = calloc(N * L, 4);
    goal = calloc(N * L, 4);
    ownv = calloc(N, 4);
    hcap = 1 << 20;
    H = malloc(hcap * sizeof(HE));
    for (int i = 0; i < NW; i++) {
        for (int j = 0; j < NW; j++) dt[i][j] = disc(wid[i] / 2 + CLR + wid[j] / 2);
        dtv[i] = disc(wid[i] / 2 + CLR + VR);
        dvt[i] = disc(VR + CLR + wid[i] / 2);
    }
    dvv = disc(2 * VR + CLR);
    dnear = disc(1.0);
    while (fscanf(f, "%63s", w) == 1) {
        if (!strcmp(w, "END")) break;
        if (!strcmp(w, "NET")) {
            Net *n = &net[nnet++];
            if (fscanf(f, "%39s %d %lf %lf %lf %lf", n->name, &n->plane, &n->lf[0], &n->lf[1], &n->lf[2], &n->prio) != 6) return 4;
            if (n->plane == 2) {
                Shape s;
                if (!rdshape(f, &s)) return 4;
                n->mask = calloc(N, 1);
                int b[4];
                sbox(&s, 0, b);
                for (int y = b[1]; y <= b[3]; y++)
                    for (int x = b[0]; x <= b[2]; x++)
                        if (sdist(&s, ox + x * g, oy + y * g) < -VR - 0.05) n->mask[y * nx + x] = 1;
            }
            if (fscanf(f, "%d", &n->nt) != 1) return 4;
            n->t = calloc(n->nt + 1, sizeof(Term));
            for (int i = 0; i < n->nt; i++) {
                Term *t = &n->t[i];
                if (fscanf(f, "%d %d %d", &t->w, &t->tree, &t->ns) != 3) return 5;
                t->s = calloc(t->ns + 1, sizeof(Shape));
                for (int k = 0; k < t->ns; k++)
                    if (!rdshape(f, &t->s[k])) return 6;
            }
        } else if (!strcmp(
                       w,
                       "OBS")) { /* obstacle: net (0: for everyone), clearance for tracks, for vias, then the shape with its layers (0: vias only) */
            int id;
            double ct, cv;
            Shape s;
            if (fscanf(f, "%d %lf %lf", &id, &ct, &cv) != 3 || !rdshape(f, &s)) return 7;
            int m = id ? id : -1;
            for (int l = 0; l < L; l++)
                if (s.lay >> l & 1)
                    for (int i = 0; i < NW; i++)
                        if (ct > -9) mark(ht[i][l], &s, ct + wid[i] / 2, m);
            if (cv > -9) mark(hv, &s, cv, m);
        } else
            return 8;
    }
    fclose(f);
    printf("grid %d x %d, %d nets\n", nx, ny, nnet);
    /* order: priority, then the short ones */
    int ord[MAXNET];
    for (int i = 0; i < nnet; i++) ord[i] = i;
    double key[MAXNET];
    for (int i = 0; i < nnet; i++) {
        double t = 0;
        for (int a = 0; a < net[i].nt; a++) {
            double m = 1e9;
            for (int b = 0; b < net[i].nt; b++)
                if (b != a) m = fmin(m, tdist(&net[i].t[a], &net[i].t[b]));
            if (m < 1e8) t += m;
        }
        if (variant) {
            unsigned h = (unsigned)variant * 2654435761u ^ (unsigned)(i + 1) * 40503u;
            h ^= h >> 13;
            h *= 1274126177u;
            h ^= h >> 16;
            t *= 0.4 + 1.2 * (h % 1000) / 1000.0;
        } /* another order gives another board, just as valid */
        key[i] = -net[i].prio * 1e6 + (net[i].plane ? 5e5 : 0) + t;
    }
    for (int i = 1; i < nnet; i++)
        for (int j = i; j && key[ord[j]] < key[ord[j - 1]]; j--) {
            int t = ord[j];
            ord[j] = ord[j - 1];
            ord[j - 1] = t;
        }
    int fail = 0;
    for (int i = 0; i < nnet; i++) {
        Net *n = &net[ord[i]];
        if (!routenet(n)) fail++;
        stamp(n, 1);
    }
    int it, bad = 0;
    double lim = getenv("RLIM") ? atof(getenv("RLIM")) : 1e9;
    for (it = 1; it <= 500 && clock() < lim * CLOCKS_PER_SEC; it++) {
        bad = nconf();
        if (it % 10 == 1 || !bad) {
            printf("round %d: %d nets in conflict", it, bad);
            if (bad && bad < 9)
                for (int i = 0; i < nnet; i++)
                    if (net[i].bad) printf(" %s", net[i].name);
            printf("\n");
            fflush(stdout);
        }
        if (!bad) break;
        PRES = fmin(PRES * 1.1, 12);
        for (int k = 0; k < nnet; k++) {
            Net *n = &net[ord[k]];
            if (!n->bad) continue;
            stamp(n, -1);
            for (int i = 0; i < n->np; i++) {
                Path *p = &n->p[i];
                for (int j = 0; j < p->n; j++) {
                    int q = p->p[j].c, l = p->p[j].l;
                    if (l >= 0) {
                        if (ot[p->w][l][q]) hi[l][q] += 0.4f;
                    } else if (ov[q])
                        hiv[q] += 1.5f;
                }
            }
            if (conflicts(n) || it % 7 == 0) {
                clearnet(n);
                routenet(n);
            }
            stamp(n, 1);
        }
    }
    if (bad)
        for (int i = 0; i < nnet; i++) {
            Net *n = &net[i];
            if (!n->bad) continue;
            stamp(n, -1);
            int lx = -99, ly = -99;
            for (int a = 0; a < n->np; a++)
                for (int k = 0; k < n->p[a].n; k++) {
                    int c = n->p[a].p[k].c, l = n->p[a].p[k].l, x = c % nx, y = c / nx;
                    if ((l >= 0 ? ot[n->p[a].w][l][c] : ov[c]) && abs(x - lx) + abs(y - ly) > 12) {
                        printf("  %s disputed at %.2f %.2f, %s\n", n->name, ox + x * g, oy + y * g,
                               l < 0    ? "via"
                               : l == 0 ? "top"
                               : l == 1 ? "inner"
                                        : "bottom");
                        lx = x;
                        ly = y;
                    }
                }
            stamp(n, 1);
        }
    /* every net once more on its own, all others fixed */
    if (!bad) {
        HARD = 1;
        for (int l = 0; l < L; l++) memset(hi[l], 0, 4l * N);
        memset(hiv, 0, 4l * N);
        double t0 = 0, t1 = 0;
        for (int i = 0; i < nnet; i++) t0 += cost(&net[i]);
        for (int r = 0; r < 4; r++)
            for (int k = 0; k < nnet; k++) {
                Net *n = &net[ord[r & 1 ? nnet - 1 - k : k]];
                if (!n->nt) continue;
                stamp(n, -1);
                Net old = *n;
                n->np = 0;
                double c0 = cost(&old);
                if (routenet(n) && cost(n) <= c0 + 1e-6) {
                    for (int i = 0; i < old.np; i++) free(old.p[i].p);
                } else {
                    clearnet(n);
                    memcpy(n->p, old.p, sizeof old.p);
                    n->np = old.np;
                }
                stamp(n, 1);
            }
        for (int i = 0; i < nnet; i++) t1 += cost(&net[i]);
        printf("length with vias: %.1f -> %.1f mm\n", t0 * g, t1 * g);
        for (int r = 0; r < 2; r++)
            for (int k = 0; k < nnet; k++) {
                Net *n = &net[ord[k]];
                if (!n->np) continue;
                stamp(n, -1);
                rewrite(n);
                stamp(n, 1);
            }
        bad = nconf();
    }
    f = fopen(v[2], "w");
    fprintf(f, "R %d %d\n", bad, fail);
    for (int i = 0; i < nnet; i++) {
        Net *n = &net[i];
        stamp(n, -1);
        for (int k = 0; k < n->np; k++) straighten(n, &n->p[k], f);
        stamp(n, 1);
    }
    fclose(f);
    printf("%s after %d rounds, %d nets without a path\n", bad ? "STILL IN CONFLICT" : "routed", it, fail);
    return bad || fail;
}
