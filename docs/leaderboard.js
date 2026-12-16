"use strict";

// Every view uses the same complete edition. Never pool costs from the archive.
(() => {
  const $ = id => document.getElementById(id);
  const data = matchedData;
  const names = Object.keys(data.overall).sort((a,b) => a.localeCompare(b));
  const [raw, run] = Object.entries(data.history)[0];
  const query = new URLSearchParams(location.search);
  const oldAnchors = ["#directory","#programs","#ranking","#method","#benchmarks"];
  if (oldAnchors.includes(location.hash)) {
    location.replace("index-archive.html" + location.search + location.hash);
    return;
  }
  const label = n => n === "AWK" ? "GNU Awk" : n;
  const peer = n => n === "Blood" ? "Blood (bawk)" : n === "Zero" ? "ZeroLang" : n === "C  " ? "C++" : n;
  const resolve = (key, fallback) => names.includes(peer(query.get(key))) ? peer(query.get(key)) : fallback;
  const metrics = ["Elapsed time", "CPU time", "Peak memory", ...data.encodings.map(n => "Tokens · " + n)];
  const keys = ["elapsed","cpu","memory",...data.encodings];
  const metric = n => Math.max(0, keys.indexOf(n));
  const units = ["ms","ms","KiB","tokens","tokens","tokens"];
  const number = (v,i) => v.toLocaleString("en-US",{minimumFractionDigits:i<2?3:0, maximumFractionDigits:i<2?3:1});
  const cost = (v,i) => v === null ? "Missing" : number(v,i) + " " + units[i];
  const ratio = v => v.toFixed(3) + "×";
  const interval = values => values.map(ratio).join(" to ");
  const version = n => n === "Metal" ? "Metal " + run.revision.slice(0,8) : data.versions[n];
  const runtimes = {C:"GCC", "C++":"G++", JavaScript:"Node", TypeScript:"Node", "F#":".NET", "C#":".NET",
    "Visual Basic (.NET)":".NET", Rust:"rustc", "Objective-C":"Clang", "Common Lisp":"SBCL", Scheme:"Guile", Java:"JDK"};
  function shortVersion(n) {
    if (n === "Metal") return run.revision.slice(0,8);
    const value = version(n).match(/\d+\.\d+(?:\.\d+){0,2}/)?.[0] || version(n);
    return [runtimes[n],value].filter(Boolean).join(" ");
  }
  function node(tag, text, cls) {
    const el = document.createElement(tag);
    if (text !== undefined) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  }
  function pick(el, choices, value) {
    el.replaceChildren(...choices.map(([id,title]) => new Option(title,id)));
    el.value = value;
  }
  function update(params, hash) {
    const url = new URL(location.href);
    for (const [key,value] of Object.entries(params)) {
      if (value) url.searchParams.set(key,value);
      else url.searchParams.delete(key);
    }
    if (hash) url.hash = hash;
    history.replaceState(null,"",url);
  }
  function compareLink(name,text) {
    const a = node("a",text);
    const other = name === "C" ? "Metal" : "C";
    a.href = "?" + new URLSearchParams({a:name,b:other}) + "#compare";
    a.title = "Compare " + label(name) + " with " + other;
    a.onclick = event => {
      if (event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
      event.preventDefault();
      $("a").value = name;
      $("b").value = other;
      renderPair();
      history.pushState(null, "", a.href);
      $("compare").scrollIntoView();
      $("a").focus({preventScroll:true});
    };
    return a;
  }
  async function copy(text, status) {
    try {
      await navigator.clipboard.writeText(text);
      const original = status.dataset.original ||= status.textContent;
      status.textContent = "Copied";
      setTimeout(()=>{status.textContent=original;},1800);
    } catch {
      window.prompt("Copy this text", text);
    }
  }
  const command = $("command").textContent;
  $("run-open").onclick = () => {
    const panel=$("run-panel");
    panel.hidden=!panel.hidden;
    $("run-open").setAttribute("aria-expanded",String(!panel.hidden));
  };
  $("full").onchange = () => {
    const full=$("full").checked;
    $("command").textContent = command + (full ? " --all" : "");
    $("requirements").textContent = (full ?
      "All " + names.length + " entries on Linux x86-64 with the additional toolchains installed. " :
      "Linux x86-64 runs C, Metal, Go, ZeroLang and Blood’s bawk (AVX2). Other Linux CPUs and macOS run C and Python with a C compiler. ") +
      "Python 3.10+ required. Both sessions run every program. Results stay in a new folder here. No upload.";
  };
  $("full").onchange();
  $("copy").onclick = () => copy($("command").textContent,$("copy").querySelector("span"));
  if (location.hash === "#run") $("run-open").click();
  $("raw").href = "matched-runs/" + raw;
  $("match-method").open = location.hash === "#match-method";
  for (const name of names) $("versions").append(node("dt",label(name)),node("dd",version(name)));
  const families = Object.keys(data.families).sort();
  const count = Object.keys(data.tasks).length;
  const width = Object.keys(data.tests).length;
  const flags = data.host.risks.map(n=>({cpu_pressure_over_5pct:"CPU pressure",io_pressure_over_5pct:"I/O pressure",
    cpu_throttle_counter_increased:"CPU throttling",gpu_throttle_observed:"GPU throttling"})[n] || n.replaceAll("_"," "));
  const changed = Object.entries(data.index.rankRange).filter(([n,[lo,hi]])=>lo!==data.ranks[n] || hi!==data.ranks[n]);
  const methods = [
    "Language Index v" + data.index.version + " measures resource efficiency on this suite. For each program, each cost earns 100 × C cost / (C cost + entry cost) points. Half the cost earns 66.67, equal cost earns 50 and twice the cost earns 33.33.",
    "Time averages elapsed and CPU points. Memory uses peak RSS. Source averages function token points across " + data.encodings.join(", ") + ". Each category gets one third. We average programs within families, then weight all " + families.length + " families equally. Missing costs leave an entry unranked. Scores tied to two decimals share a rank.",
    "Rank sensitivity. We left out one family at a time and reranked the full field. " +
      (changed.length ? "Only these ranks changed. " + changed.map(([n,[lo,hi]])=>label(n)+" "+(lo===hi?lo:lo+" to "+hi)).join(", ")+". " : "All ranks held. ") +
      "These ranges describe sensitivity to workload selection. The statistical tests and intervals below apply only to elapsed time.",
    run.finished.slice(0,10) + " UTC · " + data.model + " · Linux CPU " + data.cpu + ". " +
      (flags.length ? "Recorded " + flags.join(", ") + "." : ""),
    data.measured.toLocaleString("en-US") + " timed launches in two sessions. Each program uses the same algorithm and shuffled batch of " +
      data.batch + " inputs across implementations. Each answer is checked. One warmup and four measured blocks per program per session, reversing the order in pairs. No outliers removed.",
    "Times include process launch, parsing and output. For each program we average the two session medians. Raw cost views use the geometric mean within each family, then the median across families. For paired elapsed ratios we divide within each family before taking the median.",
    "The original " + width + " comparisons with C use two-sided exact sign tests excluding ties, Holm adjustment and simultaneous 95% median intervals from Bonferroni-adjusted binomial order statistics. Head to head uses a separate exploratory correction for " +
      matchedPairs.length + " pairs. A direction requires adjusted p ≤ 0.05, an interval excluding 1 and agreement in both sessions.",
    "With no ties, the strictest cutoff against C needs " + data.sensitivity.needed + " families in one direction. At an 80% chance of a family win, sign-test power is " +
      (data.sensitivity.power[0]*100).toFixed(1) + "%. Related tasks and common drivers may violate independence. The project selected these workloads on one shared host. Results do not establish a general winner.",
    "Blood’s bawk and GNU Awk interpret identical AWK source. This is not a native Blood compiler result. ZeroLang uses the archived 0.3.4 compiler. Token measures count generated functions, excluding shared drivers. Memory, CPU, token counts, filtered views and frontier membership are descriptive."
  ];
  for (const text of methods) $("method-body").append(node("p",text));

  const workload = $("workload"), measure=$("measure"), find=$("find");
  workload.add(new Option("All " + count + " programs",""));
  for (const [group,items] of [["Families",families],...Object.entries(data.programs)]) {
    const opt=node("optgroup");
    opt.label=group;
    for (const name of items) opt.append(new Option(name.replaceAll("_"," "),name));
    workload.append(opt);
  }
  const tasks=Object.keys(data.tasks);
  workload.value=tasks.includes(query.get("kernel")) ? query.get("kernel") :
    families.includes(query.get("group")) ? query.get("group") : "";
  const metricOptions=metrics.map((s,i)=>[keys[i],s]);
  const requested=query.get("costType");
  pick(measure,[["index","Index score"],...metricOptions],keys.includes(requested)?requested:"index");
  const focus=resolve("focus","");
  find.value=focus || query.get("q") || "";
  let expanded=false;
  const limit=10;
  const categories=["Time","Memory","Source"];
  function headings(composite,primary,i) {
    const table=$("standings");
    table.classList.toggle("index-view",composite);
    const cols=composite ? ["Index score",...categories] : [metrics[i],"vs C"];
    if (primary) cols.push("95% interval");
    table.tHead.replaceChildren();
    const row=table.tHead.insertRow();
    for (const name of ["#","Implementation",...cols,"Compare"]) {
      const th=node("th",name);
      th.scope="col";
      row.append(th);
    }
    row.cells[2].setAttribute("aria-sort",composite ? "descending" : "ascending");
  }
  function addCost(row,v,width) {
    const value=node("div",undefined,"cost"), track=node("span",undefined,"track");
    const bar=node("i");
    bar.style.width=width+"%";
    track.append(bar);
    value.append(track,v);
    row.insertCell().append(value);
  }
  function renderStandings() {
    const key=workload.value, composite=measure.value==="index";
    const source=composite ? data.index : data;
    const field=source.families[key] || source.tasks[key] || source.overall;
    const i=metric(measure.value);
    const primary=!composite && field===data.overall && i===0;
    const order=names.filter(n=>field[n]?.[i]!=null).sort((a,b)=>
      (composite ? -1 : 1)*(field[a][i]-field[b][i]) || (a<b?-1:a>b?1:0));
    const term=find.value.toLowerCase().trim();
    const matches=order.filter(n=>focus && find.value===focus ? n===focus :
      [n,label(n),version(n),shortVersion(n)].join(" ").toLowerCase().includes(term));
    const rows=$("standings").tBodies[0];
    rows.replaceChildren();
    headings(composite,primary,i);
    for (const n of expanded ? matches : matches.slice(0,limit)) {
      const row=rows.insertRow();
      const v=field[n][i];
      row.insertCell().textContent=order.findIndex(k=>field[k][i]===v)+1;
      const title=node("th");
      title.scope="row";
      const link=compareLink(n);
      link.className="entry";
      languages.label(link,n,label(n));
      link.append(node("small",shortVersion(n)));
      link.title=version(n) + " · " + link.title;
      title.append(link);
      row.append(title);
      if (composite) {
        addCost(row,v.toFixed(2),v);
        categories.forEach((category,j)=>{
          const cell=row.insertCell();
          cell.dataset.category=category;
          cell.textContent=field[n][j+1].toFixed(2);
        });
      } else {
        addCost(row,cost(v,i),100*field[order[0]][i]/v);
        const test=primary && data.tests[n];
        row.insertCell().textContent=test ? ratio(test.ratio) : field.C[i] ? ratio(v/field.C[i]) : "Missing";
        if (primary) {
          const cell=row.insertCell();
          cell.textContent=test ? interval(test.interval) : "Reference";
          if (test) cell.title=(test.direction==="uncertain"?"Uncertain":test.direction==="lower"?"Faster":"Slower") +
            " vs C · Holm p = " + test.adjusted.toPrecision(3);
        }
      }
      const vs=compareLink(n);
      vs.className="vs";
      vs.setAttribute("aria-label",vs.title);
      vs.innerHTML='<svg aria-hidden="true"><use href="#swap-icon"/></svg>';
      row.insertCell().append(vs);
    }
    const more=$("more");
    more.hidden=matches.length<=limit;
    more.textContent=expanded ? "Show top " + limit : "Show all " + matches.length + " implementations";
    more.setAttribute("aria-expanded",String(expanded));
    $("no-match").hidden=matches.length>0;
    const missing=names.length-order.length;
    $("rank-note").textContent=(missing ? missing+" unavailable. " : "")+(composite ?
      "Language Index v"+data.index.version+" · Higher is better. C scores 50 out of 100. Time, peak memory and source tokens count equally." : primary ?
      "Lower is better. Times include launch. Paired ratios use " + families.length + " families. An interval spanning 1× is inconclusive." :
      "Descriptive only. Lower is better. " + (i>=3?"Source tokens exclude shared drivers.":"Costs include launch.")) +
      (term?" Search preserves ranks.":"");
  }
  $("more").onclick=()=>{expanded=!expanded;renderStandings();};
  find.oninput=()=>{expanded=false;update({focus:"",q:find.value});renderStandings();};
  workload.onchange=measure.onchange=()=>{
    const key=workload.value;
    update({costType:measure.selectedIndex ? measure.value : "",group:families.includes(key)?key:"",kernel:tasks.includes(key)?key:""});
    renderStandings();
  };
  renderStandings();

  // A strict improvement on one cost with no increase in the other.
  const x=$("axis-x"), y=$("axis-y"), inspect=$("inspect"), plot=$("plot");
  const options=names.map(n=>[n,label(n)]);
  const axisOptions=metricOptions.map(([key,name])=>[key,name.replace("Tokens · ","")]);
  pick(x,axisOptions,keys[metric(query.get("x"))]);
  pick(y,axisOptions,keys.includes(query.get("y"))?query.get("y"):keys[3]);
  if (x.value===y.value) y.selectedIndex=x.selectedIndex===3?0:3;
  pick(inspect,options,resolve("point",focus||"Metal"));
  let points=[];
  function highlight(n) {
    const p=points.find(p=>p.name===n);
    if (!p) return;
    inspect.value=n;
    for (const item of document.querySelectorAll(".dot,.inspect-point")) {
      const on=item.value===n;
      item.classList.toggle("selected",on);
      item.setAttribute("aria-pressed",String(on));
    }
    const heading=node("strong",undefined,"inspect-point");
    languages.label(heading,n,label(n));
    const text=[x,y].map((axis,i)=>metrics[axis.selectedIndex]+" · "+cost(i?p.y:p.x,axis.selectedIndex));
    $("readout").replaceChildren(heading,node("p",text[0]),node("p",text[1]),node("p",p.better.length ?
      p.better.length + " entries improve at least one cost without raising the other." : "On the frontier."),
      compareLink(n,"Compare with "+(n==="C"?"Metal":"C")+" →"));
  }
  function selectPoint(n) {
    highlight(n);
    update({point:n});
  }
  function drawChart() {
    const w=plot.clientWidth,h=plot.clientHeight;
    if (!w || !points.length) return;
    const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 "+w+" "+h);
    svg.setAttribute("aria-hidden","true");
    function shape(tag,attrs,text) {
      const el=document.createElementNS(svg.namespaceURI,tag);
      for (const [key,value] of Object.entries(attrs)) el.setAttribute(key,value);
      if (text) el.textContent=text;
      svg.append(el);
      return el;
    }
    const left=68, bottom=h-48, right=w-24, top=20;
    function axis(key,lo,hi,ticks,draw) {
      const values=points.map(p=>Math.log(p[key]));
      const min=Math.min(...values),max=Math.max(...values);
      const span=(max-min)||1;
      const start=min-span*.07, end=max+span*.07;
      const coord=n=>lo+(hi-lo)*(Math.log(n)-start)/(end-start);
      for (let i=0;i<ticks;i++) {
        const v=Math.exp(start+(end-start)*i/(ticks-1));
        draw(coord(v),Number(v.toPrecision(3)).toLocaleString("en-US",{maximumSignificantDigits:3}));
      }
      return coord;
    }
    const px=axis("x",left,right,w<420?4:6,(v,t)=>{
      shape("line",{x1:v,x2:v,y1:top,y2:bottom});
      shape("text",{x:v,y:bottom+17,"text-anchor":"middle"},t);
    });
    const py=axis("y",bottom,top,5,(v,t)=>{
      shape("line",{x1:left,x2:right,y1:v,y2:v});
      shape("text",{x:left-8,y:v+4,"text-anchor":"end"},t);
    });
    const title=i=>axisOptions[i][1]+" ("+units[i]+")";
    shape("text",{x:(left+right)/2,y:h-6,"text-anchor":"middle"},title(x.selectedIndex));
    shape("text",{transform:"translate(12 "+((top+bottom)/2)+") rotate(-90)","text-anchor":"middle"},title(y.selectedIndex));
    const edge=points.filter(p=>!p.better.length).sort((a,b)=>a.x-b.x);
    shape("path",{d:"M "+px(edge[0].x)+" "+top+" "+edge.map(p=>"H "+px(p.x)+" V "+py(p.y)).join(" ")+" H "+right});
    plot.replaceChildren(svg);
    for (const p of points) {
      const dot=node("button",undefined,p.better.length?"dot":"dot front");
      dot.style.left=px(p.x)+"px";
      dot.style.top=py(p.y)+"px";
      dot.value=p.name;
      dot.title=label(p.name)+" · "+cost(p.x,x.selectedIndex)+" · "+cost(p.y,y.selectedIndex);
      dot.setAttribute("aria-label",dot.title);
      dot.onclick=()=>selectPoint(p.name);
      dot.onfocus=()=>highlight(p.name);
      dot.onpointerenter=e=>{if(e.pointerType==="mouse") highlight(p.name);};
      plot.append(dot);
    }
    highlight(inspect.value);
  }
  function frontier() {
    const values=names.map(name=>({name,x:data.overall[name][x.selectedIndex],y:data.overall[name][y.selectedIndex]}));
    points=indexMath.frontier(values.filter(p=>p.x>0&&p.y>0),"x","y");
    const choose=points.some(p=>p.name===inspect.value)?inspect.value:points[0].name;
    pick(inspect,points.map(p=>[p.name,label(p.name)]),choose);
    $("frontier").replaceChildren();
    for (const p of points.filter(p=>!p.better.length)) {
      const b=node("button",undefined,"inspect-point");
      languages.label(b,p.name,label(p.name));
      b.value=p.name;
      b.onclick=()=>selectPoint(p.name);
      $("frontier").append(b);
    }
    $("plot-note").textContent=points.length+" implementations across all "+count+" programs. Both axes are logarithmic. Select a point to inspect it. Frontier membership is descriptive.";
    drawChart();
  }
  inspect.onchange=()=>selectPoint(inspect.value);
  for (const axis of [x,y]) axis.onchange=()=>{
    const other=axis===x?y:x;
    if (other.value===axis.value) other.selectedIndex=axis.selectedIndex===0?3:0;
    frontier();
    update({x:x.value,y:y.value,point:inspect.value});
  };
  frontier();
  new ResizeObserver(drawChart).observe(plot);

  const first=$("a"),second=$("b");
  function startPair() {
    const a=resolve("a",focus||"Metal");
    const b=resolve("b","C");
    pick(first,options,a);
    pick(second,options,b!==a?b:a==="C"?"Metal":"C");
  }
  function table(id,headings,rows) {
    const target=$(id);
    target.replaceChildren();
    const head=target.createTHead().insertRow();
    for (const text of headings) {
      const th=node("th",text);
      th.scope="col";
      head.append(th);
    }
    const body=target.createTBody();
    for (const [metricName,av,bv,i] of rows) {
      const row=body.insertRow();
      const th=node("th",metricName);
      th.scope="row";
      row.append(th);
      const winner=languages.winner([av,bv]);
      for (const v of [av,bv]) {
        const cell=row.insertCell();
        cell.textContent=cost(v,i);
        if (v===winner) cell.className="best";
      }
      row.insertCell().textContent=av&&bv?ratio(av/bv):"n/a";
    }
  }
  function renderPair() {
    const a=first.value,b=second.value;
    for (const [id,name] of [["a",a],["b",b]]) {
      const el=$("label-"+id);
      $(id).dataset.previous=name;
      el.querySelector("img")?.remove();
      el.prepend(languages.icon(name));
      $("version-"+id).textContent=label(name)+" · "+shortVersion(name);
      $("version-"+id).title=version(name);
      const points=data.index.overall[name], range=data.index.rankRange[name];
      const score=$("score-"+id);
      score.replaceChildren(node("strong",points ? points[0].toFixed(2) : "n/a")," Index score");
      if (range) {
        const stable=range.every(rank=>rank===data.ranks[name]);
        score.append(node("small","Rank "+data.ranks[name]+" of "+names.length+
          (stable ? "" : " · "+range.join(" to ")+" when one family is omitted")));
      }
    }
    const [left,,test]=matchedPairs.find(([l,r])=>(l===a&&r===b)||(r===a&&l===b));
    const reverse=left!==a;
    const estimate=reverse?test.reverse:test.ratio;
    const bounds=reverse?test.interval.map(v=>1/v).reverse():test.interval;
    const aw=reverse?families.length-test.wins-test.ties:test.wins;
    const bw=families.length-aw-test.ties;
    const summary=node("div",undefined,"split");
    summary.append(node("span",label(a)+" faster in "+aw+" families"),node("span",label(b)+" faster in "+bw));
    const balance=node("div",undefined,"balance");
    for (const n of [aw,bw]) {
      const bar=node("i");
      bar.style.width=n/families.length*100+"%";
      balance.append(bar);
    }
    const verdict=test.direction==="uncertain" ? "Elapsed time was inconclusive" :
      label((test.direction==="lower")!==reverse?a:b)+" had lower elapsed time";
    const detail=node("p");
    detail.append(node("strong",verdict+". "),label(a)+" / "+label(b)+" · "+ratio(estimate)+
      " median family ratio · 95% interval "+interval(bounds)+" · Holm p = "+test.adjusted.toPrecision(3)+
      (test.ties?" · "+test.ties+" tied":""));
    $("verdict").replaceChildren(summary,balance,detail);
    const headings=["Measure",label(a),label(b),"Ratio"];
    table("pair-table",headings,metrics.map((metricName,i)=>[metricName,data.overall[a][i],data.overall[b][i],i]));
    table("family-table",["Family",...headings.slice(1)],families.map(f=>[f,data.families[f][a][0],data.families[f][b][0],0]));
    $("pair-note").textContent="All "+count+" programs. The table divides typical costs. The interval above uses paired family ratios and accounts for all "+
      matchedPairs.length+" exploratory pairs."+
      ([a,b].includes("Blood (bawk)")?" Blood’s bawk runs AWK source. This measures the interpreter.":"")+
      ([a,b].includes("ZeroLang")?" ZeroLang uses its archived 0.3.4 source compiler.":"");
  }
  function changePair() {
    renderPair();
    update({a:first.value,b:second.value},"compare");
  }
  for (const el of [first,second]) el.onchange=()=>{
    const other=el===first?second:first;
    if (el.value===other.value) other.value=el.dataset.previous;
    changePair();
  };
  $("swap").onclick=()=>{
    [first.value,second.value]=[second.value,first.value];
    changePair();
  };
  $("share").onclick=()=>copy(location.href.split(/[?#]/)[0]+"?"+new URLSearchParams({a:first.value,b:second.value})+"#compare",$("share"));
  startPair();
  renderPair();
  const nav=[...document.querySelectorAll("nav a")];
  function current() {
    const active=nav.filter(a=>$(a.hash.slice(1)).getBoundingClientRect().top<=125).at(-1)||nav[0];
    for (const a of nav) {
      if (active===a) a.setAttribute("aria-current","location");
      else a.removeAttribute("aria-current");
    }
  }
  window.addEventListener("scroll",current,{passive:true});
  window.addEventListener("hashchange",()=>{
    if (location.hash==="#match-method") $("match-method").open=true;
  });
  current();
})();
