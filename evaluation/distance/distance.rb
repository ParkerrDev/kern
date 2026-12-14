def distance(x, y)
  return x.size + y.size if x.empty? || y.empty?
  x, y = y, x if x.size > y.size
  row = (0..x.size).to_a
  y.each_with_index do |ch, i|
    diag = i
    left = i + 1
    j = 0
    x.each do |letter|
      j += 1
      above = row[j]
      value = diag + (ch == letter ? 0 : 1)
      value = left + 1 if left < value
      value = above + 1 if above < value
      row[j] = left = value
      diag = above
    end
  end
  row.last
end

ARGV.map(&:bytes).combination(2) { |a, b| puts distance(a, b) }
