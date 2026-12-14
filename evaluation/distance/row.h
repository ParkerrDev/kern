static int distance(const char *x, int m, const char *y, int n) {
    int row[1025];
    for (int j = 0; j <= m; ++j) row[j] = j;
    for (int i = 0; i < n; ++i) {
        int diag = i, left = i + 1;
        for (int j = 1; j <= m; ++j) {
            int above = row[j];
            int v = diag + (x[j-1] != y[i]);
            if (left < v) v = left + 1;
            if (above < v) v = above + 1;
            row[j] = left = v;
            diag = above;
        }
    }
    return m ? row[m] : n;
}
