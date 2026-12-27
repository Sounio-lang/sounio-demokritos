// Synthetic one-cell sampler. The original path is also a negative control.
#include <cmath>
#include <cstdio>
#include <random>

using RNG = std::mt19937_64;

double tn_int(RNG& rng, double mean, double sd, double lo, double hi) {
    std::normal_distribution<double> normal(mean, sd);
    double x;
    do { x = normal(rng); } while (x < lo || x > hi);
    return x;
}

double tnp(RNG& rng, double mean, double sd) {
    return tn_int(rng, mean, sd, 0, INFINITY);
}

double draw(RNG& st, int kind, double mean) {
    int c = 0, j = 0, code[] = {kind};
    double xt[] = {42}, mu[] = {mean}, dl[] = {1.5};
    double sj[] = {2}, s0[] = {0.75}, bt = 0.5, tau[] = {8};
    if (code[c] == 1 || code[c] == 2) xt[c] = tn_int(st, mu[c], sj[j] * s0[c] / sqrt(bt * tau[c]), 0.0, dl[c]);
    return xt[c];
}

int main() {
    for (double mean : {0.25, 1.5, 2.25}) {
        for (int kind : {0, 1, 2, 3}) {
            RNG rng(369);
            double sum = 0;
            int neg = 0;
            for (int i = 0; i < 50000; ++i) {
                double x = draw(rng, kind, mean);
                if (!std::isfinite(x)) return 1;
                if (kind == 1 || kind == 2) {
                    if (x > 1.5 || (kind == 2 && x < 0)) return 2;
                } else if (x != 42) return 3;
                sum += x;
                neg += x < 0;
            }
            std::printf("%g %d %.17g %d %llu\n", mean, kind, sum / 50000, neg,
                        static_cast<unsigned long long>(rng()));
        }
    }
}
