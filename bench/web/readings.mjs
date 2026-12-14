// The same ordered readings as rows.js, including signed extremes.
function generator(seed) {
  return () => {
    seed ^= seed << 13
    seed ^= seed >>> 17
    seed ^= seed << 5
    return seed >>> 0
  }
}

export function schedule(labels, rounds, reverse) {
  const random = generator(0x431bb1)
  return Array.from({length:rounds+3}, () => {
    const group = labels.slice()
    for (let i=group.length-1;i>0;i--) {
      const j = random()%(i+1)
      ;[group[i],group[j]] = [group[j],group[i]]
    }
    return reverse ? group.reverse() : group
  })
}

export function fixture(count) {
  const edges = [-1n,65536n,-(1n<<63n),(1n<<63n)-1n,0n,65535n]
  const random = generator(0x154a7)
  const original = new BigInt64Array(count), expected = new BigInt64Array(count)
  const history = []
  for (let i=0;i<count;i++) {
    const value = edges[i%97] ?? BigInt(random()&65535)
    original[i] = value
    if (value < 0 || value > 65535) {
      expected[i] = -1n
      continue
    }
    history.push(Number(value))
    if (history.length > 64) history.shift()
    expected[i] = BigInt(history.reduce((a,b)=>a+b,0))
  }
  const before = new Int32Array(original.buffer), after = new Int32Array(expected.buffer)
  const input = original.slice()
  function verify(output) {
    if (!(output instanceof BigInt64Array) || output.length !== count ||
        output.buffer === input.buffer || input.length !== count) throw Error('Invalid result')
    const src = new Int32Array(input.buffer)
    const got = new Int32Array(output.buffer,output.byteOffset,after.length)
    for (let i=0;i<after.length;i++) {
      if (src[i] !== before[i] || got[i] !== after[i]) throw Error('Mismatch at word '+i)
    }
  }
  return {input,verify,history:history.reverse().map(BigInt)}
}
