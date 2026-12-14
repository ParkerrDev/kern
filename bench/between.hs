import System.Environment
main = do
  [a,b,c] <- map read <$> getArgs
  print (fromEnum ((a :: Int) <= b && b <= c))
