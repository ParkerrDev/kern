mode, seed = ARGV.map(&:to_i)
sum = 0
case mode
when 0
  sum = seed
when 1
  sum = seed
  3_000_000.times { sum = sum * 48271 % 2147483647 }
when 2
  1.upto(150_000) do |i|
    a, b = i + seed, 360360
    a, b = b, a % b until b.zero?
    sum += a
  end
when 3
  n = 1_000_000 + seed
  data = "\0" * (n+1)
  2.upto(n) do |i|
    next unless data.getbyte(i).zero?
    sum += 1
    j = i*i
    while j <= n
      data.setbyte(j, 1)
      j += i
    end
  end
when 4
  data = STDIN.read(1_048_576)
  exit 1 unless data.bytesize == 1_048_576
  prev = seed
  data.each_byte do |v|
    sum += (v - prev).abs
    prev = v
  end
end
puts sum
