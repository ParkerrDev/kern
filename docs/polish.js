// The image is the finished static logo. Add moving studio lights when possible.
(() => {
  const stage = document.querySelector(".stage");
  const press = stage.querySelector(".press");
  const logo = press.querySelector(".ingot");
  const face = logo.querySelector("img");
  const stars = [...logo.querySelectorAll(".flare")];
  const motion = matchMedia("(prefers-reduced-motion: no-preference)");
  const canvas = document.createElement("canvas");
  canvas.setAttribute("aria-hidden", "true");
  let draw, loading, pointer, frame, last, visible = false;
  let x = -.12, y = .38;

  function lights(gl, map) {
    const program = gl.createProgram();
    function shader(type, source) {
      const part = gl.createShader(type);
      gl.shaderSource(part, "#version 300 es\n" + source);
      gl.compileShader(part);
      gl.attachShader(program, part);
      gl.deleteShader(part);
    }
    shader(gl.VERTEX_SHADER, `
      out vec2 uv;
      void main() {
        vec2 p = vec2(gl_VertexID == 1 ? 2. : 0., gl_VertexID == 2 ? 2. : 0.);
        uv = vec2(p.x, 1. - p.y);
        gl_Position = vec4(2. * p - 1., 0., 1.);
      }`);
    shader(gl.FRAGMENT_SHADER, `
      precision highp float;
      in vec2 uv;
      uniform vec2 light;
      uniform sampler2D metal, relief;
      out vec4 color;
      float strip(float t, float width) {
        return exp(-t * t / (width * width));
      }
      void main() {
        vec4 base = texture(metal, uv);
        vec3 surface = texture(relief, uv).rgb;
        // Decode the offsets baked by tools/metal-logo.mjs. The bevels
        // reflect a different part of the studio than the brushed faces.
        vec2 p = uv * vec2(1., 218. / (.96 * 156.))
               + (surface.rg * 255. - 128.) / vec2(220., 80.);
        float u = p.x - light.x + (.09 - .055 * light.y) * (p.y - .4);
        float v = p.y - light.y - .19 * (p.x - .5);
        float shadow = .33 * strip(u + .078, .048) + .26 * strip(v + .12, .091);
        float shine = .67 * strip(u, .022) + .26 * strip(u - .034, .115)
                    + .44 * strip(v, .043) + .21 * strip(u + .28, .017);
        vec3 rgb = base.rgb * (1. - shadow * surface.b);
        rgb += (1. - rgb) * min(1., shine * surface.b) * vec3(.90, .96, 1.);
        color = vec4(rgb * base.a, base.a);
      }`);
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return;
    gl.useProgram(program);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    for (const [unit, image, name] of [[0, face, "metal"], [1, map, "relief"]]) {
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.uniform1i(gl.getUniformLocation(program, name), unit);
    }
    const location = gl.getUniformLocation(program, "light");
    return (bounds, u, v) => {
      const scale = Math.min(2, Math.max(1.5, devicePixelRatio));
      const width = Math.round(bounds.width * scale);
      if (width !== canvas.width) {
        canvas.width = width;
        canvas.height = Math.round(bounds.height * scale);
        gl.viewport(0, 0, width, canvas.height);
      }
      gl.uniform2f(location, u, v);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    };
  }

  async function prepare() {
    loading = true;
    const gl = canvas.getContext("webgl2", {antialias: false, depth: false, failIfMajorPerformanceCaveat: true});
    if (!gl) return;
    const map = new Image();
    map.src = "reflection.webp?v=fd7afbbdd8f4";
    await Promise.all([face.decode(), map.decode()]);
    draw = lights(gl, map);
    if (!draw) return;
    canvas.addEventListener("webglcontextlost", () => {
      draw = null;
      canvas.remove();
    });
    face.after(canvas);
    schedule();
  }

  const clamp = n => Math.max(0, Math.min(1, n));
  function schedule() {
    if (frame || !visible || document.hidden || !motion.matches) return;
    // The masked CSS reflection also works without a graphics context.
    if (!loading) prepare().catch(() => canvas.remove());
    frame = requestAnimationFrame(paint);
  }
  function paint(now) {
    frame = 0;
    if (!visible || document.hidden || !motion.matches) return;
    const bounds = logo.getBoundingClientRect();
    const scroll = clamp(scrollY / Math.max(1, bounds.bottom + scrollY));
    const px = pointer ? clamp((pointer.clientX - bounds.left) / bounds.width) : .68;
    const py = pointer ? clamp((pointer.clientY - bounds.top) / bounds.height) : .44;
    const destX = px * (1 - .85 * scroll) + .025 * scroll;
    const destY = .09 + py * .85 + scroll * .38;
    const ease = 1 - Math.exp(-Math.min(48, now - last || 16) / 107);
    x += (destX - x) * ease;
    y += (destY - y) * ease;
    last = now;
    press.style.setProperty("--glint", x * 100 + "%");
    press.style.setProperty("--lift", y * 100 + "%");
    stars.forEach((star, i) => {
      const dx = x - [.238, .765, .67][i];
      star.style.opacity = .34 + .66 * Math.exp(-65 * dx * dx);
    });
    if (draw) draw(bounds, x, y);
    if (Math.abs(x - destX) + Math.abs(y - destY) > .0005) schedule();
  }
  stage.addEventListener("pointermove", event => {
    if (event.pointerType !== "touch") {
      pointer = event;
      schedule();
    }
  });
  stage.addEventListener("pointerleave", () => { pointer = null; schedule(); });
  window.addEventListener("scroll", schedule, {passive: true});
  window.addEventListener("resize", schedule);
  document.addEventListener("visibilitychange", schedule);
  motion.addEventListener("change", schedule);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    schedule();
  }).observe(press);
})();
