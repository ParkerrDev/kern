# Independent replay of batch-size estimates from the timed launch rows.
paths <- commandArgs(trailingOnly = TRUE)
d <- read.csv(paths[1])
field <- read.csv(paths[2], row.names = 1)
stopifnot(nrow(d) == 2 * 24 * 3 * 83 * 2, nrow(field) == 83,
          setequal(d$language, rownames(field)), all(d$elapsed > 0),
          setequal(d$size, c(160, 1280)), length(unique(d$program)) == 24,
          all(table(d$session, d$program, d$block, d$language, d$size) == 1))
timed <- subset(d, block >= 0)
stopifnot(nrow(timed) == 15936)
times <- aggregate(elapsed ~ session + program + size + language, timed, median)
costs <- aggregate(elapsed ~ program + size + language, times, mean)
rates <- tapply(costs$elapsed / 1000 / costs$size, list(costs$language, costs$size), median)
stopifnot(all(abs(rates[rownames(field),c("160","1280")] / as.matrix(field) - 1) < 1e-10))
cat("Verified 166 batch-size estimates across 83 implementations from 15,936 timed launches\n")
