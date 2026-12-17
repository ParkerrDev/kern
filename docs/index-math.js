"use strict";

// All seven inputs are costs. Keep the comparison population fixed on search.
const indexMath = (() => {
  const keys = ["recurrence", "euclid", "sieve", "stream", "startup", "memory", "tokens"];
  const byTask = ["startup", ...keys.slice(0, 4)];
  const geo = a => Math.exp(a.reduce((sum,x) => sum + Math.log(x), 0) / a.length);
  const sorted = a => [...a].sort((x,y) => x-y);
  function quantile(a, p) {
    const values = sorted(a), i = (a.length-1)*p, lo = Math.floor(i);
    return values[lo] + (i-lo)*(values[Math.ceil(i)]-values[lo]);
  }
  const median = a => quantile(a, .5);

  function collect(data) {
    const rows = Object.entries(data.entries).map(([name, info]) => {
      const samples = byTask.map((_,i) => data.runs.filter(r => r[0]>=0 && r[1]===i && r[2]===name)
        .sort((a,b) => a[0]-b[0]));
      if (samples.some(a => a.length!==data.rounds || a.some((r,i) => r[0]!==i ||
        r.slice(3).some(n=>!Number.isFinite(n) || n<=0)))) throw new Error("Incomplete trial data");
      const stats = samples.map(a => {
        const times = a.map(r => r[3]);
        return {times, rssSamples:a.map(r=>r[5]), wall:median(times), q1:quantile(times,.25), q3:quantile(times,.75),
          cpu:median(a.map(r=>r[4])), rss:median(a.map(r=>r[5]))};
      });
      return {name, info, stats, ...Object.fromEntries(byTask.map((k,i)=>[k,stats[i].wall])),
        time:geo(stats.slice(1).map(s=>s.wall)), cpu:geo(stats.slice(1).map(s=>s.cpu)),
        memory:Math.max(...stats.map(t=>t.rss)), tokens:info.tokens};
    });
    for (const k of keys) {
      const best = Math.min(...rows.map(r=>r[k]));
      for (const r of rows) (r.ratios ??= []).push(best/r[k]);
    }
    return rows;
  }
  function rank(rows, weights) {
    const total = weights.reduce((s,w)=>s+w,0);
    if (weights.length!==keys.length || weights.some(x=>!Number.isFinite(x)||x<0) || total<=0)
      throw new Error("Select at least one measure");
    return rows.map(r => ({...r, score:100*Math.exp(r.ratios.reduce((sum,ratio,i)=>
      sum+weights[i]*Math.log(ratio),0)/total)})).sort((a,b)=>b.score-a.score || a.name.localeCompare(b.name));
  }
  function frontier(rows,x,y) {
    return rows.map(r=>({...r,better:rows.filter(s=>s[x]<=r[x] && s[y]<=r[y] &&
      (s[x]<r[x] || s[y]<r[y])).map(s=>s.name)}));
  }
  // Draw complete rounds so covariation across programs and tasks survives.
  // The benchmark minima cancel out of pairwise order, so cache log costs.
  function rankRanges(rows) {
    const n=rows[0].stats[0].times.length;
    let state=58103;
    const order=a=>a.map((_,i)=>i).sort((i,j)=>a[i]-a[j]);
    const series=rows.map(r=>r.stats.map(({times,rssSamples})=>
      [[times,order(times)],[rssSamples,order(rssSamples)]]));
    const counts = new Uint16Array(n);
    function middle([values,indices]) {
      let seen=0;
      for (const i of indices) {
        seen+=counts[i];
        if (seen>n/2) return values[i];
      }
    }
    const draws=Array.from({length:1000},()=>{
      counts.fill(0);
      for (let j=0; j<n; j++) {
        state=state*48271%2147483647;
        counts[Math.floor(state/2147483647*n)]++;
      }
      return series.map((inputs,i)=>{
        const times=inputs.map(s=>middle(s[0]));
        const peak=Math.max(...inputs.map(s=>middle(s[1])));
        return [...times.slice(1),times[0],peak,rows[i].tokens].map(Math.log);
      });
    });
    return weights=>{
      const ranks=rows.map(()=>[]);
      for(const draw of draws) {
        const cost=draw.map(xs=>xs.reduce((s,v,i)=>s+v*weights[i],0));
        cost.forEach((v,i)=>ranks[i].push(1+cost.filter(x=>x<v).length));
      }
      return Object.fromEntries(rows.map((r,i)=>{
        const a=sorted(ranks[i]);
        return [r.name,[a[24],a[974]]];
      }));
    };
  }

  // Keep both programs on the same sampled block. The interval is descriptive,
  // per task, and conditional on this one set of binaries and this one host.
  function paired(a,b) {
    if (a.length!==b.length || !a.length) throw new Error("Missing pairs");
    let state = 13579;
    const ratios = [];
    for (let i=0; i<3000; i++) {
      const x=[], y=[];
      for (let j=0; j<a.length; j++) {
        state = state*48271 % 2147483647;
        const k = Math.floor(state/2147483647*a.length);
        x.push(a[k]);
        y.push(b[k]);
      }
      ratios.push(median(x)/median(y));
    }
    return [quantile(ratios,.025),quantile(ratios,.975)];
  }
  // Keep the displayed interval on the same side of equality as the test.
  function formatRatio(value) {
    if (value>0 && value<0.001) return value.toPrecision(3)+"×";
    for (let digits=3; digits<=12; digits++) {
      const text=value.toFixed(digits);
      if (value===1 || Number(text)!==1) return text+"×";
    }
    return value+"×";
  }

  const formats=new Map();
  function formatCost(v,base,digits=base) {
    const key=base+"/"+digits;
    if (!formats.has(key)) formats.set(key,new Intl.NumberFormat("en-US",{
      minimumFractionDigits:base===3?3:0, maximumFractionDigits:digits
    }));
    return formats.get(key).format(v);
  }

  // Show extra digits only where rounding would hide a difference in rank.
  function costPrecision(values,base) {
    const groups=new Map(), precision=new Map();
    for (const v of new Set(values)) {
      if (v==null) continue;
      const text=formatCost(v,base);
      if (!groups.has(text)) groups.set(text,[]);
      groups.get(text).push(v);
    }
    for (const group of groups.values()) {
      if (group.length<2) continue;
      let digits=base+1;
      while (digits<12 && new Set(group.map(v=>formatCost(v,base,digits))).size<group.length) digits++;
      for (const v of group) precision.set(v,digits);
    }
    return precision;
  }

  return {keys,byTask,collect,rank,frontier,paired,median,geo,rankRanges,formatCost,costPrecision,formatRatio};
})();
if (typeof module !== "undefined") module.exports = indexMath;
