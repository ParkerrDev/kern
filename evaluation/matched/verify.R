# Reconstruct elapsed-time claims with base R and the standard statistics library.
args <- commandArgs(trailingOnly = TRUE)
raw <- read.csv(args[1])
field <- read.csv(args[2], row.names = "implementation", check.names = FALSE)
claims <- field[rownames(field) != "C", ]
trials <- subset(raw, block >= 0)
stopifnot(nrow(trials) == 36096, nrow(field) == 47, nrow(claims) == 46)
stopifnot(setequal(rownames(field), unique(trials$language)))
stopifnot(all(table(trials$session, trials$task, trials$language) == 4))
sessions <- aggregate(cbind(elapsed, cpu, rss) ~ language + family + task + session, trials, median)
tasks <- aggregate(cbind(elapsed, cpu, rss) ~ language + family + task, sessions, mean)
# Recompute the ordering directly from elapsed nanoseconds.
by_family <- aggregate(log(elapsed / 1e6) ~ language + family, tasks, mean)
typical <- tapply(exp(by_family[[3]]), by_family$language, median)[rownames(field)]
stopifnot(all(abs(typical - field$elapsed_ms) <= 1e-8 * typical))
places <- rank(signif(typical, 10), ties.method = "min")
stopifnot(all(field$elapsed_rank == places), !is.unsorted(field$rank))
stopifnot(field["C", "direction"] == "baseline", field["C", "median_ratio_to_C"] == 1)
paired <- function(frame) {
    reference <- subset(frame, language == "C", c(task, elapsed))
    values <- merge(frame, reference, by = "task", suffixes = c("", "_c"))
    tapply(log(values$elapsed / values$elapsed_c), list(values$family, values$language), mean)
}
ratios <- exp(paired(tasks)[, rownames(claims)])
stopifnot(nrow(ratios) == 24)
k <- qbinom(0.05 / (2 * nrow(claims)), nrow(ratios), 0.5)
p <- apply(ratios, 2, function(x) {
    if (all(x == 1)) return(1)
    binom.test(sum(x < 1), sum(x != 1))$p.value
})
drop <- sapply(seq_len(nrow(ratios)), function(i) apply(ratios[-i, ], 2, median))
pass <- function(id) {
    values <- paired(sessions[sessions$session == id, ])
    apply(exp(values[, rownames(claims)]), 2, median)
}
result <- cbind(
    ratio = apply(ratios, 2, median),
    low = apply(ratios, 2, function(x) sort(x)[k]),
    high = apply(ratios, 2, function(x) sort(x, decreasing = TRUE)[k]),
    p = p, adjusted = p.adjust(p, "holm"),
    first = pass(1), second = pass(2),
    omit_min = apply(drop, 1, min), omit_max = apply(drop, 1, max)
)
reported <- as.matrix(claims[, c(
    "median_ratio_to_C", "interval_low", "interval_high", "p", "holm_p",
    "session_1", "session_2", "leave_one_out_min", "leave_one_out_max"
)])
stopifnot(identical(rownames(result), rownames(reported)))
stopifnot(all(abs(result - reported) <= 1e-8 * pmax(abs(result), 1e-12)))
stopifnot(all(claims$wins == colSums(ratios < 1)), all(claims$ties == colSums(ratios == 1)))
decisions <- apply(result, 1, function(row) {
    bounds <- row[c("low", "high", "first", "second")]
    if (row["adjusted"] <= 0.05 && all(bounds < 1)) return("lower")
    if (row["adjusted"] <= 0.05 && all(bounds > 1)) return("higher")
    "uncertain"
})
stopifnot(all(claims$direction == decisions))
cat("Verified", nrow(field), "elapsed ranks and", length(decisions), "decisions\n")
cat("Reproduced", nrow(result), "paired comparisons and", length(result), "estimates with", R.version.string, "\n")

# This is a separate exploratory family, including both orientations of the UI.
duels <- read.csv(args[3], stringsAsFactors = FALSE)
stopifnot(nrow(duels) == choose(nrow(field), 2), all(duels$a != duels$b))
stopifnot(!anyDuplicated(t(apply(duels[c("a","b")], 1, sort))))
family_costs <- function(frame) {
    means <- tapply(log(frame$elapsed), list(frame$family, frame$language), mean)
    exp(means[, duels$a] - means[, duels$b])
}
effects <- family_costs(tasks)
k <- qbinom(0.05 / (2 * nrow(duels)), nrow(effects), 0.5)
p <- apply(effects, 2, function(x) {
    if (all(x == 1)) return(1)
    binom.test(sum(x < 1), sum(x != 1))$p.value
})
log_median <- function(x) exp(median(log(x)))
exploratory <- cbind(
    ratio = apply(effects, 2, log_median),
    reverse = apply(1/effects, 2, log_median),
    low = apply(effects, 2, function(x) sort(x)[k]),
    high = apply(effects, 2, function(x) sort(x, decreasing = TRUE)[k]),
    first = apply(family_costs(subset(sessions, session == 1)), 2, log_median),
    second = apply(family_costs(subset(sessions, session == 2)), 2, log_median),
    p = p, adjusted = p.adjust(p, "holm"),
    wins = colSums(effects < 1), ties = colSums(effects == 1)
)
delta <- exploratory - as.matrix(duels[colnames(exploratory)])
stopifnot(all(abs(delta) <= 1e-8 * pmax(abs(exploratory), 1e-12)))
decisions <- apply(exploratory, 1, function(row) {
    bounds <- row[c("low", "high", "first", "second")]
    if (row["adjusted"] <= 0.05 && all(bounds < 1)) return("lower")
    if (row["adjusted"] <= 0.05 && all(bounds > 1)) return("higher")
    "uncertain"
})
stopifnot(all(duels$direction == decisions))
cat("Verified", nrow(duels), "exploratory pairs in both orientations\n")

# Reconstruct Language Index v1 from timed launches and the audited function counts.
tokens <- read.csv(args[4], check.names = FALSE)
key <- c("language", "family", "task")
counts <- c("o200k_base", "cl100k_base", "p50k_base")
costs <- merge(tasks, tokens[c(key, counts)], by = key)
stopifnot(nrow(costs) == nrow(tasks), !anyDuplicated(costs[key]))
metrics <- c("elapsed", "cpu", "rss", counts)
baseline <- costs[costs$language == "C", ]
ref <- as.matrix(baseline[match(costs$task, baseline$task), metrics])
values <- as.matrix(costs[metrics])
stopifnot(all(values > 0), all(ref > 0))
points <- 100 / (1 + values / ref)
parts <- data.frame(time = rowMeans(points[, 1:2]), memory = points[, 3],
                    source = rowMeans(points[, 4:6]))
families <- aggregate(cbind(index = rowMeans(parts), parts), costs[c("language", "family")], mean)
by_lang <- function(rows) {
    scores <- aggregate(rows[3:6], rows["language"], mean)
    scores[match(rownames(field), scores$language), 2:5]
}
scores <- by_lang(families)
columns <- c("index_score", "time_score", "memory_score", "source_score")
stopifnot(all(round(as.matrix(scores), 2) == as.matrix(field[columns])))
places <- function(x) rank(-round(x$index, 2), ties.method = "min")
stopifnot(all(places(scores) == field$rank))
ranges <- sapply(unique(families$family), function(g) {
    places(by_lang(families[families$family != g, ]))
})
stopifnot(all(apply(ranges, 1, min) == field$omit_rank_min),
          all(apply(ranges, 1, max) == field$omit_rank_max))
cat("Verified", nrow(field), "index scores, component scores, ranks and omission ranges\n")

# Startup has its own trials and never enters the composite.
if (length(args) == 6) {
    probes <- read.csv(args[6])
    stopifnot(nrow(probes) == 47 * 2 * 21, all(probes$ns > 0))
    kept <- subset(probes, block >= 0)
    stopifnot(all(table(kept$language, kept$session) == 20))
    medians <- aggregate(ns ~ language + session, kept, median)
    ms <- tapply(medians$ns, medians$language, mean)[rownames(field)] / 1e6
    stopifnot(all(abs(ms - field$startup_ms) < 1e-9))
    cat("Verified", nrow(field), "startup medians from", nrow(kept), "timed launches\n")
} else stopifnot(all(is.na(field$startup_ms)))

# Recompute design choices from unrounded program costs and fresh C baselines.
sensitivity <- read.csv(args[5], row.names = 1)
stopifnot(identical(rownames(sensitivity), rownames(field)), all(sensitivity$index_rank == field$rank))
for (i in 1:2) {
    costs_i <- merge(subset(sessions, session == i), tokens[c(key, counts)], by = key)
    ref_i <- subset(costs_i, language == "C")
    w <- 100 / (1 + as.matrix(costs_i[metrics]) / as.matrix(ref_i[match(costs_i$task, ref_i$task),metrics]))
    score_i <- (rowMeans(w[,1:2]) + w[,3] + rowMeans(w[,4:6])) / 3
    by_f <- tapply(score_i, list(costs_i$language, costs_i$family), mean)
    r <- rank(-round(rowMeans(by_f[rownames(field),]), 2), ties.method = "min")
    stopifnot(all(sensitivity[[paste0("session_", i)]] == r))
}
for (category in names(parts)) {
    other <- setdiff(names(parts), category)
    r <- rank(-round(rowMeans(scores[other]), 2), ties.method = "min")
    stopifnot(all(sensitivity[[paste0("omit_",category)]] == r))
}
flat <- tapply(rowMeans(parts), costs$language, mean)
stopifnot(all(rank(-round(flat[rownames(field)], 2), ties.method="min") == sensitivity$equal_programs))
cat("Verified session ranks and four alternative weightings for every entry\n")
