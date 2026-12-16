// Keep this route separate so Metal's static assets still go straight to the edge.
export default {
  fetch(request) {
    const url = new URL(request.url)
    url.host = 'metal-lang.org'
    url.port = ''
    url.protocol = 'https:'
    return Response.redirect(url.href, 308)
  },
}
