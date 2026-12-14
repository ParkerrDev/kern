x = as.numeric(commandArgs(TRUE))
cat(min(100, max(0, x)), "\n", sep="")
