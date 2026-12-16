# Reconstruct elapsed-time claims with base R and the standard statistics library.
args <- commandArgs(trailingOnly = TRUE)
raw <- read.csv(args[1])
field <- read.csv(args[2], row.names = "implementation", check.names = FALSE)
claims <- field[rownames(field) != "C", ]
trials <- subset(raw, block >= 0)
stopifnot(nrow(trials) == 32256, nrow(field) == 42, nrow(claims) == 41)
stopifnot(setequal(rownames(field), unique(trials$language)))
stopifnot(all(table(trials$session, trials$task, trials$language) == 4))
sessions <- aggregate(elapsed ~ language + family + task + session, trials, median)
tasks <- aggregate(elapsed ~ language + family + task, sessions, mean)
# Recompute the ordering directly from elapsed nanoseconds.
by_family <- aggregate(log(elapsed / 1e6) ~ language + family, tasks, mean)
typical <- tapply(exp(by_family[[3]]), by_family$language, median)[rownames(field)]
stopifnot(all(abs(typical - field$elapsed_ms) <= 1e-8 * typical))
places <- rank(signif(typical, 10), ties.method = "min")
stopifnot(all(field$rank == places), !is.unsorted(field$rank))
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
exploratory <- cbind(
    ratio = apply(effects, 2, median),
    reverse = apply(1/effects, 2, median),
    low = apply(effects, 2, function(x) sort(x)[k]),
    high = apply(effects, 2, function(x) sort(x, decreasing = TRUE)[k]),
    first = apply(family_costs(subset(sessions, session == 1)), 2, median),
    second = apply(family_costs(subset(sessions, session == 2)), 2, median),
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
