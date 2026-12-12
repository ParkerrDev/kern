a, b, c = ARGV.map(&:to_i)
puts b.between?(a, c) ? 1 : 0
