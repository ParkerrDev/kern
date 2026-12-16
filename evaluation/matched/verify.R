# Reconstruct elapsed-time claims with base R and the standard statistics library.
args <- commandArgs(trailingOnly = TRUE)
raw <- read.csv(args[1])
claims <- read.csv(args[2], row.names = 1)
trials <- subset(raw, block >= 0)
stopifnot(nrow(trials) == 14592, nrow(claims) == 18)
sessions <- aggregate(elapsed ~ language + family + task + session, trials, median)
tasks <- aggregate(elapsed ~ language + family + task, sessions, mean)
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
stopifnot(identical(dimnames(result), dimnames(as.matrix(claims))))
stopifnot(all(abs(result - as.matrix(claims)) <= 1e-8 * pmax(abs(result), 1e-12)))
cat("Reproduced", nrow(result), "paired comparisons and", length(result), "estimates with", R.version.string, "\n")
