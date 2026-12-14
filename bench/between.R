x = as.integer(commandArgs(TRUE))
cat(as.integer(!is.unsorted(x)), "\n", sep="")
