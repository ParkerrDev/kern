import System.Environment
main = do
  [x] <- getArgs
  print (max 0 (min 100 (read x :: Int)))
