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
  if (data.startup) {
    keys.push("startup");
    metrics.push("Startup");
  }
  const metric = n => Math.max(0, keys.indexOf(n));
  const units = ["ms","ms","KiB","tokens","tokens","tokens","ms"];
  const overallCost=(name,i)=>keys[i]==="startup"?data.startup.ms[name]:data.overall[name][i];
  const baseDigits = i => units[i]==="ms"?3:1;
  const number = (v,i,digits=baseDigits(i)) => indexMath.formatCost(v,baseDigits(i),digits);
  const cost = (v,i,digits) => v === null ? "Missing" : number(v,i,digits) + " " + units[i];
  const distinguish = (values,i) => indexMath.costPrecision(values,baseDigits(i));
  const ratio = indexMath.formatRatio;
  const interval = values => values.map(ratio).join(" to ");
  const version = n => n === "Metal" ? "Metal " + run.revision.slice(0,8) : data.versions[n];
  const runtimes = {C:"GCC", "C++":"G++", JavaScript:"Node", TypeScript:"Node", "F#":".NET", "C#":".NET",
    "Visual Basic (.NET)":".NET", Rust:"rustc", "Objective-C":"Clang", "Common Lisp":"SBCL", Scheme:"Guile", Java:"JDK"};
  function shortVersion(n) {
    if (n === "Metal") return run.revision.slice(0,8);
    if (n === "Alien" || n === "Gig" || n === "Omega") return version(n).split(" ")[1];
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
      ($("a-pick") || $("a")).focus({preventScroll:true});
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
    const mode=$("run-mode").value;
    const flag={index:"",volume:" --volume",check:" --check"}[mode];
    const purpose={
      index:"Both sessions run every program.",
      volume:"Compare 160 and 1,280 inputs on 24 programs outside the index.",
      check:"Check additional inputs for every program without timing."
    }[mode];
    $("command").textContent = command + (full ? " --all" : "") + flag;
    $("requirements").textContent = (full ?
      "All " + names.length + " entries on Linux x86-64 with the additional toolchains installed. " :
      "Linux x86-64 runs C, Metal, Go, ZeroLang, Alien, Omega, Fire, Gig (AVX) and Blood’s bawk (AVX2). Other Linux CPUs and macOS run C and Python with a C compiler. ") +
      "Python 3.10+ required. " + purpose + " Results stay in a new folder here. No upload.";
  };
  $("run-mode").onchange = $("full").onchange;
  $("full").onchange();
  $("copy").onclick = () => copy($("command").textContent,$("copy").querySelector("span"));
  if (location.hash === "#run") $("run-open").click();
  $("raw").href = "matched-runs/" + raw;
  $("match-method").open = location.hash === "#match-method";
  $("run-history").parentElement.hidden = Object.keys(data.history).length < 2;
  for (const name of names) $("versions").append(node("dt",label(name)),node("dd",version(name)));
  const families = Object.keys(data.families).sort();
  const count = Object.keys(data.tasks).length;
  const width = Object.keys(data.tests).length;
  const conditions = host => host.risks.map(n=>({cpu_pressure_over_5pct:"CPU pressure",io_pressure_over_5pct:"I/O pressure",memory_pressure_over_5pct:"memory pressure",observer_over_10pct_of_one_core:"monitoring overhead above 10% of one core",
    cpu_throttle_counter_increased:"CPU throttling",gpu_throttle_observed:"GPU throttling"})[n] || n.replaceAll("_"," "));
  const changed = Object.entries(data.index.rankRange).filter(([n,[lo,hi]])=>lo!==data.ranks[n] || hi!==data.ranks[n]);
  const flags=conditions(data.host);
  if (flags.length) $("study-link").textContent = "Scoring and host warnings";
  const methods = [
    "Language Index v" + data.index.version + " measures resource efficiency on this suite. For each program, each cost earns 100 × C cost / (C cost + entry cost) points. Half the cost earns 66.67, equal cost earns 50 and twice the cost earns 33.33.",
    "Time averages elapsed and CPU points. Memory uses peak RSS for the entire process, including runtime and shared library pages. Source averages function token points across " + data.encodings.join(", ") + ". Each category gets one third. We average programs within families, then weight all " + families.length + " families equally. Missing costs leave an entry unranked. Scores tied to two decimals share a rank.",
    "We left out one family at a time and reranked the full field. " +
      (changed.length ? "Only these ranks changed. " + changed.map(([n,[lo,hi]])=>label(n)+" "+(lo===hi?lo:lo+" to "+hi)).join(", ")+". " : "All ranks held. ") +
      "These ranges describe sensitivity to workload selection. The statistical tests and intervals below apply only to elapsed time.",
    run.finished.slice(0,16).replace("T"," ") + " UTC · " + data.model + " · Linux CPU " + data.cpu + ". " +
      (flags.length ? "Recorded " + flags.join(", ") + "." : ""),
    data.measured.toLocaleString("en-US") + " timed launches in two sessions. Each program uses the same algorithm and shuffled batch of " +
      data.batch + " inputs across implementations. Each answer is checked. One warmup and four measured blocks per program per session, reversing the order in pairs. No outliers removed.",
    "Times include process launch, parsing and output. For each program we average the two session medians. Raw cost views use the geometric mean within each family, then the median across families. We divide elapsed times within each family. Planned comparisons with C average the two middle ratios. Head to head uses their geometric mean so swapping the sides inverts the ratio.",
    "The " + width + " comparisons with C use two-sided exact sign tests excluding ties, Holm adjustment and simultaneous 95% median intervals from Bonferroni-adjusted binomial order statistics. Head to head uses a separate exploratory correction for " +
      matchedPairs.length + " pairs. A direction requires adjusted p ≤ 0.05, an interval excluding 1 and agreement in both sessions.",
    "With no ties, the strictest cutoff against C needs " + data.sensitivity.needed + " families in one direction. At an 80% chance of a family win, sign-test power is " +
      (data.sensitivity.power[0]*100).toFixed(1) + "%. Related tasks and common drivers may violate independence. The project selected these workloads on one shared host. Results do not establish a general winner.",
    "Blood’s bawk and GNU Awk interpret identical AWK source. This is not a native Blood compiler result. ZeroLang uses the archived 0.3.4 compiler. Token measures count generated functions, excluding shared drivers. Memory, CPU, token counts, filtered views and frontier membership are descriptive."
  ];
  if (data.startup) {
    const info=data.startup, risks=conditions(info.host);
    methods.splice(4,0,info.finished.slice(0,16).replace("T"," ")+" UTC. The same builds ran the zeros program with one input (123) and printed 28. Time includes launch, calculation, output and exit. We averaged the medians of two sessions of "+info.blocks+" timed launches per entry, after one warmup each. Each shuffled order was followed by its reverse. This separate probe has no index weight."+(risks.length?" Recorded "+risks.join(", ")+".":""));
    const link=node("a","Startup trials");
    link.href="matched-startup/"+raw;
    link.download="";
    $("raw").after(link);
  }
  $("study-link").onclick = () => { $("match-method").open = true; };
  for (const [file, study] of Object.entries(data.history).slice(1)) {
    const when = study.finished.slice(0,16).replace("T"," ") + " UTC";
    const link = node("a",when + " · " + study.implementations + " entries · " + study.revision.slice(0,8));
    link.href = "matched-runs/" + file;
    link.download = file;
    $("run-history").append(link);
  }
  const topics = ["Index score", "Weighting", "Rank sensitivity", "Machine"];
  if (data.startup) topics.push("Startup probe");
  topics.push("Sampling", "Timing", "Intervals", "Limits", "Implementations");
  methods.forEach((text,i) => {
    const paragraph = node("p","");
    paragraph.append(node("strong",topics[i]),document.createTextNode(text));
    $("method-body").append(paragraph);
  });

  const checks=data.robustness, scenario=$("scenario");
  const swapped=names.filter(n=>checks[n].session_1!==checks[n].session_2).length;
  $("sensitivity-note").textContent=swapped+" of "+names.length+
    " ranks changed between sessions. Changing weights tests a different choice of priorities. These checks describe this run.";
  if (data.correctness) {
    const check=node("a","Additional inputs and hashes");
    check.href="matched-checks/"+raw;
    check.download=raw;
    $("volume-trials").after(check);
  }
  if (data.volume) {
    scenario.add(new Option("Batch size · time per input","volume"));
    $("volume-table").href="matched-volume/"+raw.replace(".json.gz",".csv");
    $("volume-trials").href="matched-volume/"+raw;
    $("volume-table").hidden=$("volume-trials").hidden=false;
  }
  function stability() {
    const k=scenario.value, size=k==="volume", repeat=k==="sessions";
    const entries=names.filter(n=>!size || data.volume.costs[n]).map(n=>{
      const values=size?data.volume.costs[n]:repeat?
        [checks[n].session_1,checks[n].session_2]:[data.ranks[n],checks[n][k]];
      return [n,...values];
    });
    const labels=size?data.volume.sizes.map(n=>n.toLocaleString("en-US")+" inputs"):
      repeat?["Session 1","Session 2"]:["Index rank","New rank"];
    const summary=$("scenario-note");
    if (size) {
      const study=data.volume;
      summary.textContent="Median µs per input across "+study.panel.length+" fixed programs, one per family. "+
        "Lower is better. Includes launch, parsing and output. Separate from the score. "+
        study.finished.slice(0,16).replace("T"," ")+" UTC · "+study.timed.toLocaleString("en-US")+" timed launches."+
        (study.host.risks.length?" Recorded "+conditions(study.host).join(", ")+".":"");
    } else {
      const changes=entries.filter(([,a,b])=>a!==b).length;
      summary.textContent=repeat?"Each session uses its own C baseline. Lower ranks are better.":
        changes+" ranks change. "+(k==="equal_programs"?
          "All programs have equal weight, so larger families count more.":
          "Each of the two remaining categories gets half the score.");
    }
    if (k==="omit_memory") summary.textContent+=" Peak memory includes startup and loaded libraries. Alien, Gig and Omega are statically linked. C, Fire and Koru use shared libraries.";
    const table=$("scenario-table");
    table.replaceChildren();
    const heading=table.createTHead().insertRow();
    for (const title of ["Implementation",...labels]) {
      const th=node("th",title);
      th.scope="col";
      heading.append(th);
    }
    const body=table.createTBody();
    for (const [n,a,b] of entries.sort((a,b)=>(a[2]??Infinity)-(b[2]??Infinity)||a[0].localeCompare(b[0]))) {
      const row=body.insertRow(), th=node("th",label(n));
      th.scope="row";
      row.append(th);
      for (const v of [a,b]) row.insertCell().textContent=v==null?"n/a":size?v.toFixed(3):v;
    }
    table.parentElement.scrollTop=0;
  }
  scenario.onchange=()=>{
    stability();
    update({scenario:scenario.value==="sessions"?"":scenario.value},"stability");
  };
  function openStudy() {
    if (location.hash==="#stability" || location.hash==="#volume") {
      $("stability").open=true;
      const requested=new URLSearchParams(location.search).get("scenario");
      scenario.value=location.hash==="#volume" && data.volume?"volume":
        [...scenario.options].some(o=>o.value===requested)?requested:"sessions";
      stability();
      $("stability").scrollIntoView();
    }
  }
  stability();
  window.addEventListener("hashchange",openStudy);
  window.addEventListener("load",openStudy);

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
  const choices=[["index","Index score"],["elapsed","Speed (elapsed)"],
    ...(data.startup?[["startup","Startup"]]:[]),...metricOptions.filter(([k])=>!["elapsed","startup"].includes(k))];
  const legacy={score:"index",time:"elapsed",speed:"elapsed",tokens:data.encodings[0]};
  const request=query.get("costType") || query.get("sort");
  const requested=Object.hasOwn(legacy,request) ? legacy[request] : request;
  pick(measure,choices,keys.includes(requested)?requested:"index");
  const focus=resolve("focus","");
  find.value=focus || query.get("q") || "";
  let expanded=false, openEntry="";
  const limit=10;
  const defaultDirection=key=>key==="index"?"desc":"asc";
  let direction=["asc","desc"].includes(query.get("direction")) ? query.get("direction") : defaultDirection(measure.value);
  let encoding=[measure.value,query.get("tokenizer")].find(v=>data.encodings.includes(v)) || data.encodings[0];
  const labels={index:"Index score",elapsed:"Speed",startup:"Startup",cpu:"CPU time",memory:"Memory"};
  const explanations={
    index:"Higher is better. Time, memory and tokens each count for one third. C scores 50.",
    elapsed:"Speed is elapsed time per batch of "+data.batch+" inputs, including launch. Lower is better.",
    cpu:"CPU time includes user and system time per batch. Lower is better.",
    memory:"Peak resident memory per process, in KiB. Lower is better.",
    startup:"Startup measures launch through exit for one fixed input. Lower is better. It stays the same across program filters."
  };
  const description=k=>explanations[k] || "Function tokens with "+k+", excluding the shared driver. Lower is better.";
  const columns=()=>["index","elapsed",...(data.startup?["startup"]:[]),"cpu","memory",encoding];
  function heading(key) {
    const th=node("th"), button=node("button",labels[key]||"Tokens");
    const active=measure.value===key;
    th.scope="col";
    if (active) th.setAttribute("aria-sort",direction==="asc"?"ascending":"descending");
    button.type="button";
    button.dataset.sort=key;
    const text=labels[key] || "Tokens · "+key;
    button.title=(active?"Reverse order. ":"Sort by "+text+". ")+description(key);
    button.setAttribute("aria-label","Sort by "+text);
    const icon=node("span");
    icon.innerHTML='<svg aria-hidden="true"><use href="#'+(active?(direction==="asc"?"up":"down"):"sort")+'"/></svg>';
    button.append(icon);
    button.onclick=()=>{
      sortBy(key,active);
      $("standings").querySelector('[data-sort="'+key+'"]').focus({preventScroll:true});
    };
    th.append(button);
    return th;
  }
  function headings() {
    const head=$("standings").tHead;
    head.replaceChildren();
    const row=head.insertRow();
    row.append(node("th","#"),node("th","Implementation"),...columns().map(heading),node("th","Compare"));
    for (const th of row.cells) th.scope="col";
    const reverse=$("reverse");
    const next=direction==="asc"?"descending":"ascending";
    reverse.title="Sort "+next;
    reverse.setAttribute("aria-label",reverse.title);
    reverse.querySelector("use").setAttribute("href",direction==="asc"?"#up":"#down");
  }
  function details(rows,n,points) {
    const row=rows.insertRow();
    row.className="row-detail";
    const cell=row.insertCell();
    cell.colSpan=columns().length+3;
    cell.append(node("strong",label(n)+" · "+version(n)));
    if (points) {
      const parts=node("dl",undefined,"components");
      for (const [i,category] of ["Time","Memory","Source tokens"].entries()) {
        const part=node("div");
        const track=node("span",undefined,"track");
        const fill=node("i");
        fill.style.width=points[i+1]+"%";
        track.append(fill);
        part.append(node("dt",category),node("dd",points[i+1].toFixed(2)),track);
        parts.append(part);
      }
      cell.append(parts,node("small","Each score is out of 100. Higher is better. Startup is listed separately."));
    }
    if (!workload.value) {
      const c=checks[n];
      cell.append(node("p","Index ranks by session · "+c.session_1+" and "+c.session_2+
        ". Without time · "+c.omit_time+". Without memory · "+c.omit_memory+". Without tokens · "+c.omit_source+"."));
      if (data.volume && data.volume.costs[n]) {
        const [a,b]=data.volume.costs[n];
        cell.append(node("p","Separate 24-program check · "+a.toFixed(3)+" µs per input at 160 inputs and "+
          b.toFixed(3)+" µs at 1,280. Includes startup."));
      }
    }
    if (!workload.value && data.tests[n]) {
      const test=data.tests[n];
      cell.append(node("p","Elapsed time vs C · "+ratio(test.ratio)+" median family ratio · 95% interval "+
        interval(test.interval)+" · Holm p = "+test.adjusted.toPrecision(3)+" · "+
        ({lower:"Lower",higher:"Higher",uncertain:"Inconclusive"})[test.direction]));
    }
    cell.append(compareLink(n,"Compare with "+(n==="C"?"Metal":"C")+" →"));
  }
  function renderStandings() {
    const scope=workload.value, key=measure.value;
    const field=data.families[scope] || data.tasks[scope] || data.overall;
    const scores=data.index.families[scope] || data.index.tasks[scope] || data.index.overall;
    const value=(n,k)=>k==="index" ? scores[n]?.[0] : k==="startup" ? data.startup.ms[n] : field[n][metric(k)];
    const eligible=names.filter(n=>value(n,key)!=null);
    const precision=key==="index"?new Map():distinguish(eligible.map(n=>value(n,key)),metric(key));
    const ranks=new Map(eligible.map(n=>[n,1+eligible.filter(m=>key==="index"?
      value(m,key)>value(n,key):value(m,key)<value(n,key)).length]));
    const order=eligible.sort((a,b)=>(direction==="asc"?1:-1)*(value(a,key)-value(b,key)) || (a<b?-1:a>b?1:0));
    const term=find.value.toLowerCase().trim();
    const matches=order.filter(n=>selection?n===selection:matchesLanguage(n,term));
    const visible=expanded ? matches : matches.slice(0,limit);
    if (!visible.includes(openEntry)) openEntry="";
    const rows=$("standings").tBodies[0];
    rows.replaceChildren();
    headings();
    for (const n of visible) {
      const row=rows.insertRow();
      row.className="entry-row";
      row.insertCell().textContent=ranks.get(n);
      const title=node("th"), button=node("button",undefined,"entry");
      title.scope="row";
      button.type="button";
      languages.label(button,n,label(n));
      button.append(node("small",shortVersion(n)));
      button.title=version(n)+" · Show scores and timing details";
      button.setAttribute("aria-expanded",String(openEntry===n));
      button.onclick=()=>{
        openEntry=openEntry===n?"":n;
        button.setAttribute("aria-expanded",String(openEntry===n));
        const prev=rows.querySelector(".row-detail");
        if (prev) {
          prev.previousElementSibling.querySelector(".entry").setAttribute("aria-expanded","false");
          prev.remove();
        }
        if (openEntry) {
          details(rows,n,scores[n]);
          row.after(rows.lastElementChild);
        }
      };
      title.append(button);
      row.append(title);
      for (const k of columns()) {
        const cell=row.insertCell(), v=value(n,k);
        cell.dataset.label=labels[k]||"Tokens";
        cell.classList.toggle("active",k===key);
        cell.title=description(k);
        if (k==="index" && v!=null) {
          const track=node("span",undefined,"track"), bar=node("i");
          bar.style.width=v+"%";
          track.append(bar);
          const total=node("div",undefined,"cost");
          total.append(track,v.toFixed(2));
          cell.append(total);
        } else {
          const digits=k===key?precision.get(v):undefined;
          cell.textContent=v==null?"n/a":data.encodings.includes(k)?
            number(v,metric(k),digits):cost(v,metric(k),digits);
        }
      }
      const vs=compareLink(n);
      vs.className="vs";
      vs.setAttribute("aria-label",vs.title);
      vs.innerHTML='<svg aria-hidden="true"><use href="#swap-icon"/></svg>';
      row.insertCell().append(vs);
      if (openEntry===n) details(rows,n,scores[n]);
    }
    const more=$("more");
    more.hidden=matches.length<=limit;
    more.textContent=expanded ? "Show top " + limit : "Show all " + matches.length + " implementations";
    more.setAttribute("aria-expanded",String(expanded));
    $("no-match").hidden=matches.length>0;
    $("reset-view").hidden=!find.value && !scope && key==="index" && direction==="desc" && encoding===data.encodings[0];
    const missing=names.length-order.length;
    $("rank-note").textContent=(missing ? missing+" unavailable. " : "")+description(key)+
      (term?" "+matches.length+(matches.length===1?" match.":" matches.")+" Search preserves ranks.":"");
    if (precision.size) $("rank-note").textContent+=" Extra digits explain close ranks. Small differences may reverse on another run.";
    $("table-help").textContent="Select a name for the score breakdown"+(scope?".":" and the timing interval against C.")+
      " Tokens use "+encoding+".";
  }
  function sortBy(key,reverse=false) {
    direction=reverse ? (direction==="asc"?"desc":"asc") : defaultDirection(key);
    measure.value=key;
    if (data.encodings.includes(key)) encoding=key;
    update({costType:key==="index"?"":key,sort:"",direction:direction===defaultDirection(key)?"":direction,
      tokenizer:encoding===data.encodings[0]||key===encoding?"":encoding});
    renderStandings();
  }
  $("reverse").onclick=()=>sortBy(measure.value,true);
  $("more").onclick=()=>{
    expanded=!expanded;
    renderStandings();
    if (!expanded) $("standings").scrollIntoView({block:"nearest"});
  };
  let selection=focus;
  const searchResults=$("search-results"), searchBox=find.parentElement;
  let candidates=[], cursor=-1;
  function matchesLanguage(n,term) {
    const alias=n==="C++"?"cpp c plus plus":n==="C#"?"csharp c sharp":n==="F#"?"fsharp f sharp":"";
    return [n,label(n),version(n),shortVersion(n),alias].join(" ").toLowerCase().includes(term);
  }
  function searchMark() {
    const exact=selection || names.find(n=>[n,label(n),languages.mark(n)].some(s=>s.toLowerCase()===find.value.trim().toLowerCase()));
    searchBox.querySelector(":scope > .lang-logo")?.remove();
    searchBox.querySelector("svg").toggleAttribute("hidden",!!exact);
    if (exact) searchBox.insertBefore(languages.icon(exact),find);
  }
  function hideSearch() {
    cursor=-1;
    searchResults.hidden=true;
    find.setAttribute("aria-expanded","false");
    find.removeAttribute("aria-activedescendant");
  }
  function chooseLanguage(n) {
    selection=n;
    find.value=label(n);
    expanded=false;
    hideSearch();
    searchMark();
    update({q:"",focus:n});
    renderStandings();
    find.select();
  }
  function moveCursor(index) {
    const items=searchResults.children;
    items[cursor]?.classList.remove("active");
    cursor=index;
    const item=items[index];
    item.classList.add("active");
    find.setAttribute("aria-activedescendant",item.id);
    searchResults.scrollTop=Math.max(0,item.offsetTop-(searchResults.clientHeight-item.offsetHeight)/2);
  }
  function suggest() {
    const term=find.value.trim().toLowerCase();
    hideSearch();
    searchResults.replaceChildren();
    const priority=n=>[n,label(n)].some(s=>s.toLowerCase()===term)?0:label(n).toLowerCase().startsWith(term)?1:2;
    candidates=names.filter(n=>matchesLanguage(n,term)).sort((a,b)=>priority(a)-priority(b));
    if (!candidates.length) return;
    for (const [i,n] of candidates.entries()) {
      const item=node("div",undefined,"pick-option");
      languages.label(item,n,label(n));
      item.append(node("small",shortVersion(n)));
      item.setAttribute("role","option");
      item.setAttribute("aria-selected",String(n===selection));
      item.id="suggestion-"+i;
      item.onclick=()=>chooseLanguage(n);
      searchResults.append(item);
    }
    searchResults.hidden=false;
    searchResults.scrollTop=0;
    find.setAttribute("aria-expanded","true");
  }
  searchResults.onmousedown=e=>e.preventDefault();
  find.onfocus=suggest;
  find.onclick=()=>{if (searchResults.hidden) suggest();};
  find.onblur=hideSearch;
  find.onkeydown=e=>{
    if (e.isComposing) return;
    if (e.key==="Escape" && !searchResults.hidden) hideSearch();
    else if (e.key==="Enter" && !searchResults.hidden) chooseLanguage(candidates[Math.max(0,cursor)]);
    else if (["ArrowDown","ArrowUp"].includes(e.key)) {
      if (searchResults.hidden) suggest();
      const len=candidates.length;
      if (len) moveCursor(e.key==="ArrowDown"?(cursor+1)%len:cursor<1?len-1:cursor-1);
    } else return;
    e.preventDefault();
  };
  find.oninput=()=>{
    selection="";
    expanded=false;
    update({focus:"",q:find.value});
    searchMark();
    renderStandings();
    suggest();
  };
  searchMark();

  $("reset-view").onclick=()=>{
    workload.value=find.value=selection=openEntry="";
    encoding=data.encodings[0];
    expanded=false;
    hideSearch();
    searchMark();
    update({group:"",kernel:"",q:"",focus:""});
    sortBy("index");
    measure.focus({preventScroll:true});
  };
  measure.onchange=()=>sortBy(measure.value);
  workload.onchange=()=>{
    const key=workload.value;
    update({group:families.includes(key)?key:"",kernel:tasks.includes(key)?key:""});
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
    inspect.dispatchEvent(new Event("picker-sync"));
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
    const values=names.map(name=>({name,x:overallCost(name,x.selectedIndex),y:overallCost(name,y.selectedIndex)}));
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
    $("plot-note").textContent=points.length+" implementations. "+([x.value,y.value].includes("startup") ? "Startup uses one fixed input. " : "All "+count+" programs. ")+"Both axes are logarithmic. Select a point to inspect it. Frontier membership is descriptive.";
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
      const precision=distinguish([av,bv],i);
      const winner=precision.size?null:languages.winner([av,bv]);
      for (const v of [av,bv]) {
        const cell=row.insertCell();
        cell.textContent=cost(v,i,precision.get(v));
        if (v===winner) cell.className="best";
      }
      row.insertCell().textContent=av&&bv?ratio(av/bv):"n/a";
    }
  }
  function renderPair() {
    const a=first.value,b=second.value;
    for (const [id,name] of [["a",a],["b",b]]) {
      $(id).dataset.previous=name;
      $(id).dispatchEvent(new Event("picker-sync"));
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
    const verdict=test.direction==="uncertain" ? "No clear difference in elapsed time" :
      label((test.direction==="lower")!==reverse?a:b)+" took less time";
    const detail=node("p");
    detail.append(node("strong",verdict+". "),label(a)+" / "+label(b)+" · "+ratio(estimate)+
      " paired time ratio · 95% interval "+interval(bounds)+(test.ties?" · "+test.ties+" tied":""));
    $("verdict").replaceChildren(summary,balance,detail);
    const headings=["Measure",label(a),label(b),"Ratio"];
    table("pair-table",headings,metrics.map((metricName,i)=>[metricName,overallCost(a,i),overallCost(b,i),i]));
    table("family-table",["Family",...headings.slice(1)],families.map(f=>[f,data.families[f][a][0],data.families[f][b][0],0]));
    $("pair-note").textContent="All "+count+" programs. Lower costs are better. A ratio below 1 favors "+label(a)+"."+
      ([a,b].includes("Blood (bawk)")?" Blood’s bawk runs AWK source. This measures the interpreter.":"")+
      ([a,b].includes("Alien")?" Alien runs native x86-64 code. Its bootstrap VM only runs during compilation.":"")+
      ([a,b].includes("Gig")?" Gig uses a native ReleaseFast build.":"")+
      ([a,b].includes("Fire")?" Fire uses its system dialect, which skips contract proofs.":"")+
      ([a,b].includes("Omega")?" Omega uses its strict OM-2 profile, which stops on overflow, division by zero and bad indexes.":"")+
      ([a,b].includes("Koru")?" Koru compiles through Zig 0.15.2 in ReleaseFast. Two one-line Zig procs read the arguments.":"")+
      ([a,b].includes("ZeroLang")?" ZeroLang uses its archived 0.3.4 source compiler.":"")+
      [a,b].filter(n=>(data.notes||{})[n]).map(n=>" "+label(n)+": "+data.notes[n]).join("");
    $("pair-method-note").textContent="The chart counts the "+families.length+" families. The paired ratio uses the median on a log scale. Swapping sides gives the reciprocal. "+
      "The table divides typical costs across families, so its ratio can differ. "+
      (data.startup?"Startup uses one fixed input. ":"")+
      "The simultaneous interval and Holm adjustment cover "+matchedPairs.length+" exploratory pairs. "+
      "Adjusted p = "+test.adjusted.toPrecision(3)+". The index score has no significance test.";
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
    if (location.hash==="#run" && $("run-panel").hidden) $("run-open").click();
  });
  current();
})();
