import System.Environment
import Data.List
main = do
  xs <- getArgs
  print (sort (map read xs :: [Int]) !! 1)
