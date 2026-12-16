// Regenerate the artwork with node tools/metal-logo.mjs and ImageMagick.
// Each contour is drawn on the same italic grid. The M also fits a square.
import {writeFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';

const M = [[0,0],[60,0],[99,69],[141,0],[193,0],[193,153],[146,160],[146,73],[97,146],[48,72],[48,189],[0,216]];
const E = [[203,0],[357,0],[336,36],[250,36],[250,57],[321,57],[303,90],[250,90],[250,112],[333,108],[313,143],[203,152]];
const T = [[366,0],[557,0],[537,36],[472,36],[472,141],[422,141],[422,36],[346,36]];
const A = [[566,0],[628,0],[698,153],[646,148],[633,118],[554,115],[541,142],[486,141]];
const eye = [[571,83],[618,84],[597,34]];
const L = [[648,0],[700,0],[758,123],[846,142],[875,216],[717,155]];
const contours = [M,E,T,A,eye,L];

const path = points => 'M' + points.map(p => p.join(' ')).join('L') + 'Z';
const svg = (w,h,art) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}">${art}</svg>\n`;
const slant = 'matrix(1 0 -.2 1 44 0)';
writeFileSync('docs/wordmark.svg',svg(880,218,`<path transform="${slant}" fill-rule="evenodd" fill="#fff" d="${contours.map(path).join('')}"/>`));
writeFileSync('docs/mark.svg',svg(256,256,`
  <defs>
    <linearGradient id="chrome" x2=".17" y2=".95">
      <stop stop-color="#858d99"/>
      <stop offset=".14" stop-color="#fff"/>
      <stop offset=".33" stop-color="#aab7c7"/>
      <stop offset=".42" stop-color="#fff"/>
      <stop offset=".44" stop-color="#596374"/>
      <stop offset=".64" stop-color="#f0f6ff"/>
      <stop offset=".8" stop-color="#9098a4"/>
      <stop offset="1" stop-color="white"/>
    </linearGradient>
  </defs>
  <rect width="256" height="256" rx="36" fill="#060709"/>
  <path fill="url(#chrome)" stroke="#edf5ff" stroke-width="4" transform="matrix(.96 0 -.17 .96 53 25)" d="${path(M)}"/>
`));

const edges = contours.flatMap(points => points.map(([x,y],i) => {
  const [u,v] = points[(i+1)%points.length];
  const dy = v-y, dx = u-x-dy*.2;
  return {x:x+44-.2*y, y, dx, dy, length:dx*dx+dy*dy};
}));
const clamp = x => Math.min(1,Math.max(0,x));
const byte = value => Math.round(255*clamp(value/255));
const sq = x => x*x;
const band = (v,r) => Math.exp(-sq(v/r));
const lerp = (a,b,t) => a+(b-a)*clamp(t);
let seed = 247;
function noise() {
  seed = Math.imul(1664525,seed)+1013904223|0;
  return seed/2147483648;
}

// Find the closest point on the cut. Its direction is the face normal
// before applying the slope of the bevel.
function surface(x,y) {
  let inside = false, nearest = Infinity, nx = 0, ny = 0;
  for (const e of edges) {
    const u = x-e.x, v = y-e.y;
    if ((v<0)!=(v<e.dy) && u<v*e.dx/e.dy) inside = !inside;
    const f = clamp((u*e.dx+v*e.dy)/e.length);
    const a = u-e.dx*f, b = v-e.dy*f, d = a*a+b*b;
    if (d<nearest) { nearest=d; nx=a; ny=b }
  }
  if (!inside) return;
  const d = Math.sqrt(nearest) || 1e-6;
  return [d,nx/d,ny/d];
}

// Studio strip lights reflected in silver, including the dark horizon.
const lights = [
  [-2,20],[-1.68,135],[-1.47,246],[-1.35,22],[-1.13,6],[-.98,105],[-.92,247],
  [-.83,31],[-.6,8],[-.47,94],[-.38,235],[-.3,44],[-.18,28],[-.1,136],
  [.025,246],[.086,252],[.251,85],[.31,137],[.45,245],[.488,255],[.505,8],
  [.558,3],[.604,33],[.736,132],[.835,215],[.851,251],[.889,166],[.95,14],
  [1.19,7],[1.25,254],[1.36,95],[1.41,38],[1.68,188],[1.74,242],[1.95,18],[3,32]
];
function studio(z) {
  for (let i=1; i<lights.length; i++) {
    const [t,a] = lights[i-1], [u,b] = lights[i];
    if (z<=u) return lerp(a,b,(z-t)/(u-t));
  }
  return 25;
}

const width = 880, height = 218, depth = 8, faceScale = .96;
function render(scale) {
  const w = width*scale, h = height*scale;
  const pixels = Buffer.alloc(w*h*4);
  const map = Buffer.alloc(w*h*3);
  // Reuse the face coverage for the vertical walls behind the front face.
  const walls = new Uint8Array(w);
  const wallLight = new Float32Array(w);
  for (let j=0; j<h; j++) {
    const y = (j+.5)/scale/faceScale;
    let brush = 0;
    for (let i=0; i<w; i++) {
      const x = (i+.5)/scale;
      const hit = surface(x,y);
      const k = j*w+i;
      let l, u, v, gloss;
      if (!hit) {
        if (!walls[i]) continue;
        const z = 1 - walls[i]/(depth*scale);
        walls[i]--;
        u = x/width+wallLight[i]*.13;
        v = z;
        gloss = .35;
        l = 11+wallLight[i]*(52+112*band(z-.14,.1)+106*band(z-.82,.13))-z*15+noise()*9;
      } else {
        const [d,nx,ny] = hit;
        walls[i] = depth*scale;
        wallLight[i] = .6+.38*Math.sin(x*.069+nx*3+ny);
        // A polished outer lip, a wide chamfer and a narrow cut at its foot.
        const slope = .08*sq(clamp(1-d/25)) + .55*clamp((7-d)/1.15)
          + .25*clamp((5-d)/4.3) + .85*clamp((1.55-d)/1.35);
        const bend = .047*Math.sin(x*.015+y*.006) + .028*Math.sin(x*.032-y*.012)
          + .036*Math.cos(y*.04+x*.008);
        u = x/width + slope*nx*.36;
        v = y/156 + bend + slope*(nx*.48-ny*1.38);
        const strip = u*7.4+v*.52;
        const key = Math.cos(2*Math.PI*strip);
        const shade = band(key+.89,.18)*.18+.15*band(u-.66,.03);
        brush = brush*.968+noise()*3.8;
        l = studio(v)*(1-shade) + 54*band(key-.96,.18)*(.5+.5*Math.sin(u*19));
        // Hard-edged softboxes with narrower strip lights at their ends.
        const window = (u+.055*v)*3.42;
        const edge = Math.abs(window-Math.round(window));
        l += 74*band(edge-.091,.012)+42*band(edge,.09)-42*band(edge-.128,.022);
        l += brush + noise()*9;
        l = lerp(l,16,band(d-1.45,.23));
        l = lerp(l,16,band(d-6.95,.42));
        l = lerp(l,251,band(d-7.7,.38));
        l = lerp(l,253,clamp(1.27-d));
        gloss = 1-.76*band(d-6.95,.65);
      }
      const steel = Math.sin(clamp(l/255)*Math.PI);
      pixels[k*4] = byte(l-13*steel);
      pixels[k*4+1] = byte(l-3*steel);
      pixels[k*4+2] = byte(l+13*steel);
      pixels[k*4+3] = 255;
      // Store the projected reflection offsets separately from the grain.
      map[k*3] = byte(128+(u-x/width)*220);
      map[k*3+1] = byte(128+(v-y/156)*80);
      map[k*3+2] = byte(255*gloss);
    }
  }
  return {w,h,pixels,map};
}

const {w,h,pixels,map} = render(4);
const raster = ['-size', w+'x'+h, '-depth', '8'];
execFileSync('magick',[...raster,'rgba:-','-resize','2640x','-quality','92','docs/metal.webp'],{input:pixels});
execFileSync('magick',[...raster,'rgb:-','-sample','1760x','-define','webp:lossless=true','docs/reflection.webp'],{input:map});
// Match the canvas's two-pixel density without making phones transfer the master.
for (const width of [440, 768, 1100, 1760]) {
  execFileSync('magick', [...raster, 'rgba:-', '-resize', width+'x', '-quality', '85',
    'docs/metal-'+width+'.webp'], {input:pixels});
}
