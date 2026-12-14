local mode, seed = tonumber(arg[1]), tonumber(arg[2])
local sum = 0
if mode == 0 then
    sum = seed
elseif mode == 1 then
    sum = seed
    for i=1,3000000 do sum = sum * 48271 % 2147483647 end
elseif mode == 2 then
    for i=1,150000 do
        local a, b = i+seed, 360360
        while b ~= 0 do a, b = b, a % b end
        sum = sum + a
    end
elseif mode == 3 then
    local n, data = 1000000+seed, {}
    for i=2,n do
        if not data[i] then
            sum = sum + 1
            for j=i*i,n,i do data[j] = true end
        end
    end
elseif mode == 4 then
    local data = io.read(1048576)
    if #data ~= 1048576 then os.exit(1) end
    local prev = seed
    for i=1,#data do
        local value = string.byte(data, i)
        sum = sum + math.abs(value - prev)
        prev = value
    end
end
print(sum)
