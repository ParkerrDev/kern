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

function polygon(points) {
  return 'M' + points.map(p => p.join(' ')).join('L') + 'Z';
}
const svg = (w,h,art) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}">${art}</svg>\n`;
const slant='matrix(1 0 -.2 1 44 0)';
writeFileSync('docs/wordmark.svg',svg(880,218,`<path transform="${slant}" fill-rule="evenodd" fill="#fff" d="${contours.map(polygon).join('')}"/>`));
writeFileSync('docs/mark.svg',svg(256,256,`<rect width="256" height="256" rx="36" fill="#060709"/><path fill="#fff" transform="matrix(.96 0 -.17 .96 53 25)" d="${polygon(M)}"/>`));

const edges = contours.flatMap(points => points.map(([x,y],i)=>{
  const [u,v] = points[(i+1)%points.length];
  const dy=v-y, dx=u-x-dy*.2;
  return {x:x+44-.2*y, y, dx, dy, length:dx*dx+dy*dy};
}));
const clamp = x=>Math.min(1,Math.max(0,x));
const square=x=>x*x;
function surface(x,y) {
  let inside=false, nearest=1e4, nx=0, ny=0;
  for(const e of edges) {
    const u=x-e.x, v=y-e.y;
    if ((v<0)!=(v<e.dy) && u<v*e.dx/e.dy) inside=!inside;
    const f=clamp((u*e.dx+v*e.dy)/e.length);
    const a=u-e.dx*f, b=v-e.dy*f, d=a*a+b*b;
    if (d<nearest) { nearest=d; nx=a; ny=b }
  }
  if(!inside) return;
  const d=Math.sqrt(nearest);
  // Rounded, two-stage ground bevel with a slightly convex face.
  let slope=.006+Math.max(0,26-d)*.0035;
  if (d<6) slope+=.53*clamp((6-d)/1.2)+.17*clamp((5-d)/4);
  if (d<1.1) slope+=1.5*(1.1-d);
  return [d,nx*slope/d,ny*slope/d];
}
const lights=[
  [-2,30],[-1.45,238],[-1.11,85],[-.97,248],[-.84,55],[-.5,16],[-.27,159],
  [-.13,48],[0,120],[.16,240],[.23,255],[.39,159],[.49,245],[.514,255],
  [.525,23],[.56,6],[.64,52],[.78,172],[.855,253],[.91,131],[1.01,26],[1.23,8],
  [1.28,188],[1.32,32],[1.49,118],[1.81,236],[2.2,24],[3,202]
];
function studio(z) {
  for(let i=1;i<lights.length;i++) {
    const [t,a]=lights[i-1], [u,b]=lights[i];
    if(z<=u) return a+(b-a)*clamp((z-t)/(u-t));
  }
  return 25;
}
let seed=247;
function noise() {
  seed= Math.imul(1664525,seed)+1013904223|0;
  return seed/2147483648;
}
function render(output, scale, size) {
  const w=880*scale,h=218*scale;
  const pixels=Buffer.alloc(w*h*4);
  for(let j=0;j<h;j++) {
    const y=(j+.5)/scale;
    let brush=0;
    for(let i=0;i<w;i++) {
      const x=(i+.5)/scale;
      brush=brush*.947+noise()*2.8;
      const hit=surface(x,y);
      if(!hit)continue;
      const [d,nx,ny]=hit;
      const bend=.09*Math.sin(x*.016+y*.007)+.03*Math.cos(x*.034)+.05*Math.sin(y*.04+x*.01);
      const t=y/150+bend-ny*1.42+nx*.49;
      const s=studio(t)+brush+noise()*4+Math.sin(x*.041+y*.007)*13;
      const edge=d<.7||Math.abs(d-5.75)<.32;
      const l=edge?242:s;
      const white=clamp(l/255);
      const spec=Math.sin(x*.038+y*.012+nx*2.5);
      const steel=Math.sin(white*Math.PI)*(.9+.45*spec);
      const r=l-13*steel, g=l-3*steel, b=l+12*steel;
      const k=4*(j*w+i);
      pixels[k]=255*clamp(r/255);
      pixels[k+1]=255*clamp(g/255);
      pixels[k+2]=255*clamp(b/255);
      pixels[k+3]=255;
    }
  }
  execFileSync('magick',['-size',w+'x'+h,'-depth','8','rgba:-','-resize',size+'x','-quality','95',output],{input:pixels});
}
render('docs/metal.webp',4,2640);
