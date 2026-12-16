import assert from 'node:assert/strict'
import redirect from './redirect.mjs'

for (const host of ['slop-lang.org', 'www.slop-lang.org']) {
  for (const scheme of ['http', 'https']) {
    for (const path of ['/', '/web/', '/bank/film.mp4?v=1', '/?compare=grep', '//example.org/a%20b?q=a%2Fb&b=c']) {
      const request = new Request(`${scheme}://${host}${path}`)
      const response = redirect.fetch(request)
      assert.equal(response.status, 308)
      assert.equal(response.headers.get('location'), 'https://metal-lang.org' + path)
    }
  }
}
