table cart {
  item dollars
  1    12
  2    20
  3    15
}
query bill { cart sum(dollars) }
law budget() =
  bill_sum_dollars[0] <= 50
