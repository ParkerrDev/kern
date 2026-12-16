"use strict";

(() => {
  const $ = id => document.getElementById(id);
  const url = new URL(location.href);
  const query = url.searchParams;
  window.addEventListener("matchedchange", () => { url.search = location.search; });
  const {editions, revision} = languageData;
  const run = Object.hasOwn(editions, query.get("run")) ? query.get("run") : "latest";
  const edition = editions[run];
  const {sample, repeat} = languages.present(edition || languageData);
  const studies = languageData.catalog.concat(matchedStudies);
  const catalog = languages.present(edition ?
    [...edition.core, ...studies.filter(s => s.area !== "Core suite")] : studies);
  const {rank, collect, frontier, paired, keys, byTask} = indexMath;
  const rows = collect(sample);
  const repeatRows = collect(repeat);
  let repeatResults;
  const resampleRanks = indexMath.rankRanges(rows);
  let ranges;
  const names = rows.map(r=>r.name);
  const blob = "https://github.com/ParkerrDev/metal-lang/blob/master/";
  const raw = blob + "evaluation/leaderboard/" + (edition ? edition.folder + "/" : "");
  const compiler = edition?.revision || revision;
  $("sample-link").href = raw + "results.json";
  $("repeat-link").href = raw + "repeat.json";
  $("edition").value = run;
  $("edition").onchange = () => {
    setParam("run", $("edition").value, "latest");
    url.hash = "ranking";
    location.assign(url);
  };
  const conditions = {
    cpu_pressure_over_5pct:"CPU pressure", io_pressure_over_5pct:"I/O pressure",
    cpu_throttle_counter_increased:"an increase in the CPU throttle count",
    gpu_throttle_observed:"GPU throttling"
  };
  const flags = report => new Intl.ListFormat("en").format(
    report.host_observation.risks.map(key=>conditions[key] || key.replaceAll("_"," "))
  ) || "no flagged changes";
  if (sample.host_observation && repeat.host_observation) {
    const first = flags(sample), second = flags(repeat);
    $("conditions").textContent = "View recorded host conditions";
    $("host-detail").textContent = (first===second ?
      `Both runs recorded ${first}.` : `The first run recorded ${first}. The repeat recorded ${second}.`) +
      " These conditions can affect timing. We did not measure wall power or run an acceptance test.";
  } else {
    $("conditions").textContent = "Host load unknown";
    $("host-detail").textContent = "The December 13 runs predate host monitoring. We cannot tell how load, throttling or power changes affected them.";
  }
  const optimized = sample.entries.Metal.source.endsWith("/candidate.kn");
  const program = (optimized ?
    "Metal skips multiples of two and three in the sieve and processes the byte stream in 32 KiB blocks." :
    "Metal uses its original program.") + (sample.entries.Kova ?
    " Kova and Pomarlang use the same sieve and block size as optimized Metal." : "") + (sample.entries.Zed ?
    " Zed uses the same sieve and requests up to 32 KiB per read." : "");
  $("source-detail").innerHTML = '<b>Source.</b> ' + program +
    ' <a href="https://github.com/ParkerrDev/metal-lang/tree/' + compiler + '">Compiler ' + compiler.slice(0,7) + '</a>';
  const icon = name => `<svg aria-hidden="true"><use href="#${name}"/></svg>`;
  const safe = s => String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
  const runtime = {C:"GCC", "C++":"G++", Java:"OpenJDK", JavaScript:"Node.js", "Metal":"Native", Rust:"rustc",
    Zed:"zedc", Kova:"Kova", Pomarlang:"Pomar + Clang", Go:"Go", Python:"CPython", Swift:"Swift", Lua:"Lua", Ruby:"CRuby"};
  function logo(name) {
    const img = languages.icon(name);
    if (img) return img.outerHTML;
    return `<span class="mono-logo" aria-hidden="true">${safe(name.slice(0,2))}</span>`;
  }
  const label = n => `<span class="language">${logo(n)}${safe(n==="Zero"?"ZeroLang":n)}</span>`;
  const datestr = new Date(sample.date+"T12:00:00Z").toLocaleDateString("en-US",
    {month:"short",day:"numeric",year:"numeric",timeZone:"UTC"});
  const measured = sample.runs.filter(r=>r[0]>=0).length;
  $("trial-count").textContent = measured;
  const fmt = (v, decimals) => v.toLocaleString("en-US",{maximumFractionDigits:decimals??(v<1?3:v<10?2:1)});
  const mem = n => n<1024 ? fmt(n,0)+" KiB" : fmt(n/1024,2)+" MiB";
  const title = {score:"Index", time:"Run time", cpu:"CPU time", startup:"Startup", memory:"Peak RSS", tokens:"Source tokens",
    ...Object.fromEntries(byTask.map((k,i)=>[k,sample.tasks[i]]))};
  const value = (k,v) => k==="score" ? v.toFixed(1) : k==="memory" ? mem(v) :
    k==="tokens" ? fmt(v) : fmt(v)+" ms";
  const options = [["Balanced",[1,1,1,1,1,1,1]],["Run time",[1,1,1,1,0,0,0]],["Startup",[0,0,0,0,1,0,0]],
    ["Memory",[0,0,0,0,0,1,0]],["Tokens",[0,0,0,0,0,0,1]]];
  const saved = (query.get("weights")||"").split(",").map(Number);
  let weights = saved.length===7 && saved.every(x=>Number.isInteger(x)&&x>=0&&x<=5) && saved.some(Boolean)
    ? saved : [...options[0][1]];
  const columns = ["score","time","startup","memory","tokens"];
  let sortKey = columns.includes(query.get("sort")) ? query.get("sort") : "score";
  let ascending = query.get("direction") ? query.get("direction")==="asc" : sortKey!=="score";
  let ranked, expanded = "", selected = null;
  $("subtitle").innerHTML = [names.length+" implementations",sample.tasks.length+" tasks",measured+" timed runs",
    "Linux x86-64",datestr,'<a href="#benchmarks">All '+catalog.length+' comparisons ↓</a>']
    .map(t=>"<span>"+t+"</span>").join("");
  const setParam = (k,v,def="") => String(v)===String(def) ? query.delete(k) : query.set(k,String(v));
  function sync() {
    setParam("weights",weights,options[0][1]);
    setParam("sort",sortKey,"score");
    setParam("direction",ascending?"asc":"desc",sortKey==="score"?"desc":"asc");
    url.hash=location.hash;
    if (location.protocol!=="about:") history.replaceState(null,"",url);
  }
  const headings = ["Language",...columns.map(k=>title[k])];
  function bars(k, caption, color) {
    const leaders = [...ranked].sort((a,b)=>(a[k]-b[k])*(k==="score"?-1:1)).slice(0,6);
    const max = Math.max(...leaders.map(r=>r[k]));
    const place = leaders.map(r => {
      const v = k==="memory" ? fmt(r[k]/1024,2) : k==="score" ? r.score.toFixed(1) : fmt(r[k]);
      const name = r.name==="JavaScript"?"JS":r.name;
      return `<div class="bar"><div style="height:${r[k]/max*100}%"><b>${v}</b></div>
        <span>${logo(r.name)}${name}</span></div>`;
    }).join("");
    return `<button class="chart" data-key="${k}" style="--tone:${color}" title="Sort the table by ${title[k]}">
      <strong>${k==="score"?"Language Index":k==="memory"?"Peak memory":title[k]} ${icon("external")}</strong>
      <small>${caption}</small><div class="bars">${place}</div></button>`;
  }
  function changeSort(k, toggle=false) {
    ascending = toggle && k===sortKey ? !ascending : k!=="score";
    sortKey=k;
    renderTable();
    sync();
  }
  function chartPanel() {
    const profile = options.find(([_,w])=>w.join()===weights.join());
    $("charts").innerHTML = bars("score",(profile?profile[0]:"Custom")+" · Higher is better","#456ecf")+
      bars("time","Milliseconds · Lower is better","#118079")+bars("memory","MiB · Lower is better","#795bbf");
    for (const btn of $("charts").children) btn.onclick = () => {
      changeSort(btn.dataset.key);
      $("leaders").scrollIntoView({block:"nearest"});
    };
  }
  function span(name) {
    const [low,high]=ranges[name];
    return low===high?String(low):low+" to "+high;
  }
  function details(r) {
    const {version,source,command,build,sha256} = r.info;
    return `<tr class="more"><td colspan="9"><div class="detail">
      <div><b>${safe(version)}</b><a href="${blob+source}">View source ${icon("external")}</a></div>
      <code>${safe((build?build+"\n":"")+command)}</code>
      <div class="breakdown">${r.stats.map((s,i)=>`<div>${sample.tasks[i]}<strong>${fmt(s.wall)} ms</strong>
        <small>${fmt(s.q1)} to ${fmt(s.q3)} ms</small><small>${fmt(s.cpu)} ms CPU</small><small>${mem(s.rss)} RSS</small></div>`).join("")}</div>
      <p class="small">Index rank range · ${span(r.name)} across resampled rounds. Median and middle 50% of 15 elapsed times. Median CPU and peak RSS shown separately.</p>
      <p class="small">On a second run with the same weights, ${r.name} ranked #${repeatResults[r.name].place} with an index of ${repeatResults[r.name].score.toFixed(2)}. <a href="${raw}repeat.json">Repeat data</a></p>
      <div><code>Source SHA-256 ${sha256}</code><button class="btn" data-compare="${r.name}">Compare ${r.name} ${icon("down")}</button></div>
    </div></td></tr>`;
  }
  function renderTable() {
    const input = $("filter").value.trim().toLowerCase();
    const visibleMetric = sortKey==="score" ?
      (weights.filter(Boolean).length===1 && weights.findIndex(Boolean)>=4 ? keys[weights.findIndex(Boolean)]:"time") : sortKey;
    $("leaders").dataset.show=visibleMetric;
    const th = (k,i) => `<th scope="col" ${sortKey===k?'aria-sort="'+(ascending?"ascending":"descending")+'"':""}>
      <button data-sort="${k}">${headings[i+1]}${icon(sortKey===k?"up":"sort")}</button></th>`;
    $("leaders").tHead.innerHTML = `<tr><th scope="col">#</th><th scope="col">Language</th>${columns.map(th).join("")}<th class="range" title="Middle 95% of 1,000 resampled index rankings">Index rank range</th><th aria-label="Details"></th></tr>`;
    const field = [...ranked].sort((a,b)=>(a[sortKey]-b[sortKey])*(ascending?1:-1));
    const places = sortedRanks(ranked,sortKey, sortKey==="score");
    const matching = field.filter(r=>(r.name+" "+runtime[r.name]+" "+r.info.version).toLowerCase().includes(input));
    const hits = new Map();
    if (input) catalog.forEach((study,id)=>{
      const match=study.rows.find(([n])=>(n==="Zero"?"ZeroLang":n).toLowerCase().includes(input));
      if (match && !hits.has(study.area)) hits.set(study.area,[match[0],id]);
    });
    const more=$("more-hits");
    hits.delete("Core suite");
    more.hidden=!hits.size;
    more.innerHTML=hits.size ? "<b>In other studies</b>"+[...hits].map(([a,[n,id]])=>
      `<button data-study="${id}">${logo(n)}${safe(a)} ${icon("external")}</button>`).join("") : "";
    more.onclick=e=>{
      const result=e.target.closest("[data-study]");
      if(!result)return;
      ({area,task,metric}=catalog[Number(result.dataset.study)]);
      explorer();
      const details=$("study").querySelector("details");
      if(details)details.open=true;
      const hit=$("study").querySelector("li.hit");
      location.hash="benchmarks";
      if(hit)hit.scrollIntoView({block:"center"});
    };
    const best = Object.fromEntries(columns.map(k=>[k,sortedRanks(ranked,k,k==="score")]));
    $("leaders").tBodies[0].innerHTML=matching.map(r=>{
      const version = r.info.version.match(/\d+\.\d+(\.\d+)?/)?.[0] || "";
      return `<tr data-name="${r.name}"><td>${places.get(r.name)}</td>
      <td><button class="name" aria-expanded="${expanded===r.name}">${logo(r.name)}<span>${r.name}
      <small>${runtime[r.name]} ${r.name==="Metal"?compiler.slice(0,7):version}</small></span></button></td>
      ${columns.map(k=>`<td class="${best[k].get(r.name)===1?"best":""} ${k===sortKey?"active":""}">${
        k==="score"?`<div class="score"><div><i style="width:${r.score}%"></i></div>${value(k,r.score)}</div>`:value(k,r[k])}</td>`).join("")}
      <td class="range">${span(r.name)}</td><td>${icon("down")}</td></tr>`+(r.name===expanded?details(r):"");
    }).join("")||'<tr><td colspan="9" class="empty">No matching entry. <button id="clear">Clear search</button></td></tr>';
    if ($("clear")) $("clear").onclick = ()=>{$("filter").value="";renderTable();$("filter").focus();};
    $("explain").innerHTML = `${matching.length} of ${names.length} entries. Ranked by ${title[sortKey].toLowerCase()}. Rank ranges use 1,000 resamples. Select a row for versions and trial spread. <a href="#method">How scoring works</a>`;
  }
  function sortedRanks(field,k,high) {
    return new Map(field.map(r=>[r.name,1+field.filter(s=>high?s[k]>r[k]:s[k]<r[k]).length]));
  }
  $("filter").oninput=renderTable;
  $("leaders").onclick = e=>{
    const sort = e.target.closest("[data-sort]"), tr=e.target.closest("[data-name]"), compare=e.target.closest("[data-compare]");
    if (sort) {
      changeSort(sort.dataset.sort,true);
      $("leaders").querySelector('[data-sort="'+sortKey+'"]').focus({preventScroll:true});
    }
    if (tr) {
      const name=tr.dataset.name;
      expanded=expanded===name?"":name;
      renderTable();
      $("leaders").querySelector('[data-name="'+name+'"] button').focus({preventScroll:true});
    }
    if (compare) {
      choose(0,compare.dataset.compare);
      location.hash="compare";
    }
  };
  function update() {
    ranked = rank(rows,weights);
    ranges=resampleRanks(weights);
    const repeat=rank(repeatRows,weights);
    const places=sortedRanks(repeat,"score",true);
    repeatResults=Object.fromEntries(repeat.map(r=>[r.name,{place:places.get(r.name),score:r.score}]));
    [...$("profiles").children].forEach((btn,i)=>btn.setAttribute("aria-pressed",String(options[i][1])===String(weights)));
    chartPanel();
    renderTable();
    const total = weights.reduce((s,v)=>s+v,0);
    [...$("weights").querySelectorAll("input")].forEach((input,i)=>{
      input.value=weights[i];
      input.previousElementSibling.textContent=weights[i];
    });
    $("weight-note").textContent = `${total} total weight. At zero a result drops out of the index. Keep at least one measure active.`;
    const leader=ranked[0], active=keys.filter((_,i)=>weights[i]>0);
    const flips = active.length===1 ? [] : active.filter(k=>rank(rows,weights.map((v,i)=>keys[i]===k?0:v))[0].name!==leader.name);
    let note = "Only one measure is active.";
    if (active.length>1) note=`It stays first when any one of the ${active.length} active measures is removed.`;
    if (flips.length) note=flips.map(k=>{
      const next=rank(rows,weights.map((v,i)=>keys[i]===k?0:v))[0];
      return `Removing ${title[k].toLowerCase()} puts ${next.name} first.`;
    }).join(" ");
    const again=repeat[0].name===leader.name ? "It also led a second run on this machine." :
      "On a second run, "+repeat[0].name+" led instead.";
    $("sensitivity").innerHTML = `<b>${leader.name} leads with these weights.</b> ${again} ${note} <a href="#compare">Compare results ↓</a>`;
    sync();
  }
  $("profiles").innerHTML = options.map(([name])=>`<button>${name}</button>`).join("");
  [...$("profiles").children].forEach((btn,i)=>btn.onclick=()=>{
    weights=[...options[i][1]];
    sortKey="score";ascending=false;
    update();
  });
  $("weights").innerHTML = keys.map(k=>`<label>${title[k]} <output></output><input type="range" min="0" max="5" step="1" aria-label="${title[k]} weight"></label>`).join("");
  [...$("weights").querySelectorAll("input")].forEach((input,i)=>input.oninput=()=>{
    weights[i]=Number(input.value);if (!weights.some(Boolean)) weights[i]=1;
    sortKey="score";ascending=false;
    update();
  });
  $("adjust").onclick=()=>{
    $("settings").hidden=!$("settings").hidden;
    $("adjust").setAttribute("aria-expanded",!$("settings").hidden);
  };
  $("reset").onclick=()=>$("profiles").firstElementChild.click();

  // One searchable picker for programs, studies and chart axes.
  function picker(id, caption, choices, current, select, display=safe, description=k=>k) {
    const root=$(id);
    root.className="picker";
    root.innerHTML=`<span>${caption}</span><button aria-label="${safe(caption+" "+description(current))}" aria-expanded="false" aria-haspopup="listbox">
      ${display(current)}${icon("down")}</button>`;
    const button=root.querySelector("button");
    button.onclick=()=>{
      const already=selected?.root===root;
      closeMenu();
      if (already) return;
      button.setAttribute("aria-expanded","true");
      const menu=document.createElement("div");
      menu.className="menu";
      menu.innerHTML=`<input placeholder="Search" aria-label="Search ${caption}" role="combobox" aria-expanded="true" aria-autocomplete="list" aria-controls="choices" autocomplete="off"><div id="choices" role="listbox" aria-label="${caption}"></div>`;
      root.append(menu);
      if (menu.getBoundingClientRect().bottom>innerHeight && root.getBoundingClientRect().top>345) menu.classList.add("above");
      selected={root,menu,button};
      const input=menu.firstChild, list=menu.lastChild;
      let items=[], focus=0;
      function move(i) {
        focus=Math.max(0,Math.min(i,items.length-1));
        [...list.querySelectorAll("[role=option]")].forEach((opt,n)=>opt.classList.toggle("focus",focus===n));
        const opt=list.children[focus];
        if (opt && items.length) {
          input.setAttribute("aria-activedescendant",opt.id);
          opt.scrollIntoView({block:"nearest"});
        } else input.removeAttribute("aria-activedescendant");
      }
      function commit(choice) {
        if (!choice) return;
        closeMenu();
        select(choice);
        root.querySelector("button").focus({preventScroll:true});
      }
      function refresh() {
        items=choices.filter(c=>(c+" "+description(c)).toLowerCase().includes(input.value.trim().toLowerCase()));
        list.innerHTML=items.map((c,i)=>`<div role="option" id="choice${i}" aria-selected="${c===current}">${display(c)}</div>`).join("")||'<small>No matches</small>';
        [...list.children].forEach((opt,i)=>opt.onclick=()=>commit(items[i]));
        move(input.value?0:items.indexOf(current));
      }
      input.oninput=refresh;
      input.onkeydown=e=>{
        if (["ArrowDown","ArrowUp","Enter","Escape"].includes(e.key)) e.preventDefault();
        if (e.key==="ArrowDown") move(focus+1);
        if (e.key==="ArrowUp") move(focus-1);
        if (e.key==="Enter") commit(items[focus]);
        if (e.key==="Escape") {closeMenu();button.focus();}
        if (e.key==="Tab") closeMenu();
      };
      input.focus({preventScroll:true});
      refresh();
    };
  }
  function closeMenu() {
    if (!selected) return;
    selected.menu.remove();
    selected.button.setAttribute("aria-expanded","false");
    selected=null;
  }
  document.addEventListener("pointerdown",e=>{if(selected&&!selected.root.contains(e.target)) closeMenu();});
  const initial=(values,key,def)=>values.includes(query.get(key)) ? query.get(key) : def;
  const field = languageData.field;
  const sizes = ["256","4096"];
  let size = initial(sizes,"batch",sizes[0]);
  const metrics = {
    Single: ["Run time", "µs", "One input, including launch, argument parsing, printing the result and exit."],
    Batch: ["Batch", "µs/input", "Time per input in a 256-input process, including launch, argument handling and one reply."],
    Startup: ["Startup", "µs", "A fresh process with no input prints zero and exits. Includes launch and output."],
    Build: ["Build", "ms", "A fresh source path and output directory for each build. Dependencies and compiler caches stay warm."],
    Tokens: ["Tokens", "tokens", "Complete formatted programs, including the command-line code. Excludes retries and tool use."]
  };
  const families = ["All tasks", ...new Set(field.costs.map(r=>r.family))];
  const peers = [...new Set(field.costs.map(r=>r.language))].filter(k=>k!=="Metal");
  const encodings = ["o200k_base","cl100k_base","p50k_base"];
  let measure = initial(Object.keys(metrics),"cost","Single");
  let family = initial(families,"family",families[0]);
  let peer = initial(peers,"peer","C");
  let tokenizer = initial(encodings,"tokenizer",encodings[0]);

  function renderPrograms() {
    const tokens = measure==="Tokens";
    const large = measure==="Batch" && size==="4096";
    const metric = tokens ? tokenizer : large ? "Large" : measure;
    const [,unit,what] = metrics[measure];
    const group = family===families[0] ? "All" : family;
    const matches = r => group==="All" || r.family===group;
    const costs = field.costs.filter(matches);
    const means = field.means.filter(r=>r.metric===metric && r.family===group).sort((a,b)=>a.mean-b.mean);
    const tasks = costs.filter(r=>r.language==="Metal");
    const lookup = (t,lang,key=metric) => costs.find(r=>r.task===t && r.language===lang)[key];
    const max = means.at(-1).mean;
    const fixed = x => fmt(x, x<10?3:1);
    for (const button of $("program-tabs").children)
      button.setAttribute("aria-pressed",button.dataset.key===measure);
    picker("program-family","Task family",families,family,n=>{family=n;renderPrograms();});
    picker("program-peer","Compare with",peers,peer,n=>{peer=n;renderPrograms();},label);
    $("program-size").hidden=measure!=="Batch";
    if (measure==="Batch") picker("program-size","Inputs per batch",sizes,size,n=>{size=n;renderPrograms();},n=>n==="4096"?"4,096 (follow-up)":"256");
    $("program-encoding").hidden=!tokens;
    if (tokens) picker("program-encoding","Tokenizer",encodings,tokenizer,n=>{tokenizer=n;renderPrograms();});
    const amount = tasks.length+" programs per language";
    $("program-description").textContent=amount+" · "+unit+" · Lower is better. "+
      (large?"Follow-up using the same binaries, with 4,096 inputs, one launch and one reply per batch.":what);
    $("mobile-counts").textContent="Counts show lower / tied / higher costs vs "+peer+".";
    $("program-baseline").textContent="Lower / tied / higher vs "+peer;
    $("program-rows").innerHTML=means.map(r=>{
      const deltas=tasks.map(t=>lookup(t.task,r.language)-lookup(t.task,peer));
      const counts=[-1,0,1].map(x=>deltas.filter(d=>Math.sign(d)===x).length);
      const w=(100*r.mean/max).toFixed(3);
      return `<tr><th scope="row">${label(r.language)}</th>
        <td><div class="program-mean"><span><i style="width:${w}%"></i></span><b>${fixed(r.mean)}</b></div></td>
        <td>${fixed(r.median)}</td><td>${fixed(r.p90)}</td>
        <td>${r.language===peer?"Baseline":counts.join(" / ")}</td></tr>`;
    }).join("");
    $("program-counts").textContent=(tokens?"Each source file counts once.":"Each program contributes the average of its two session medians.")+
      " P90 is the 90th percentile across programs.";
    const ratios = tasks.map(r=>Math.log(r[metric]/lookup(r.task,peer)));
    const effect = Math.exp(ratios.reduce((a,b)=>a+b,0)/ratios.length);
    const contrast = field.pairs.find(p=>p.peer===peer && p.metric===metric);
    const direction = effect===1?"the same as":fmt(Math.abs(effect-1)*100,2)+"% "+(effect<1?"lower than":"higher than");
    const result = "Metal’s paired geometric mean cost is "+direction+" "+peer+"’s.";
    const ci = group==="All" && contrast ?
      " The Metal/"+peer+" ratio is "+fmt(effect,4)+"×, with a 95% task bootstrap interval of "+
      fmt(contrast.low,4)+"× to "+fmt(contrast.high,4)+"×. This interval covers one comparison at a time." :
      " This comparison is descriptive. Intervals cover the five original measures across all 48 programs.";
    const lowerCount = key => tasks.filter(r=>r[key]<lookup(r.task,peer,key)).length;
    const volume = measure==="Single" || measure==="Batch" ?
      " Metal took less time per input than "+peer+" on "+lowerCount("Batch")+" of "+tasks.length+
      " tasks at 256 inputs per launch and "+lowerCount("Large")+" at 4,096." : "";
    $("program-result").textContent=result+ci+volume;
    $("program-tasks").innerHTML=tasks.map(r=>{
      const other=costs.find(v=>v.task===r.task && v.language===peer);
      const item = v => `<a href="${blob+v.source}" aria-label="${safe(v.language+" "+r.task+" source")}">${fixed(v[metric])}</a>`;
      return `<div><span>${safe(r.task.replaceAll("_"," "))}</span>${item(r)}${item(other)}</div>`;
    }).join("");
    $("program-tasks").insertAdjacentHTML("afterbegin",`<div><b>Task · ${unit}</b><b>Metal</b><b>${safe(peer)}</b></div>`);
    $("program-limit").textContent="We chose the tasks and wrote all six versions. Programs in each language share command-line code. "+
      (tokens?"These counts cover source only.":"Process times include launch. "+field.conditions)+
      " No primary comparison passed the 5% threshold after correcting for 25 tests with eight task families as the independent units.";
    setParam("batch",size,"256");
    setParam("cost",measure,"Single");
    setParam("family",family,families[0]);
    setParam("peer",peer,"C");
    setParam("tokenizer",tokenizer,encodings[0]);
    sync();
  }
  for (const [key,[caption]] of Object.entries(metrics)) {
    const button=document.createElement("button");
    button.textContent=caption;
    button.dataset.key=key;
    button.onclick=()=>{measure=key;renderPrograms();};
    $("program-tabs").append(button);
  }
  renderPrograms();

  const pair=[initial(names,"a","C"),initial(names,"b","Rust")];
  if (pair[0]===pair[1]) pair[1]=names.find(n=>n!==pair[0]);
  function choose(i,n) {
    if (pair[1-i]===n) pair[1-i]=pair[i];
    pair[i]=n;
    comparePair();
  }
  function comparePair() {
    pair.forEach((name,i)=>picker(i?"second":"first",i?"Second language":"First language",names,name,n=>choose(i,n),label));
    const [a,b]=pair.map(name=>rows.find(r=>r.name===name));
    const metrics=["time",...keys,"cpu"];
    const comparisons=metrics.map(k=>{
      const id=byTask.indexOf(k), ratio=a[k]/b[k];
      const range=id<0?null:paired(a.stats[id].times,b.stats[id].times);
      const leading=ratio<1?a.name:b.name, factor=Math.max(ratio,1/ratio);
      const unclear=range && Number(range[0].toPrecision(3))<=1 && Number(range[1].toPrecision(3))>=1;
      const verdict = unclear?"Uncertain":ratio===1?"Tie":leading+" lower";
      return `<tr><th scope="row">${title[k]}</th><td>${value(k,a[k])}</td><td>${value(k,b[k])}</td>
        <td><span class="delta" title="Longer means lower cost"><i style="width:${100/(1+ratio)}%"></i></span>
        <span>${safe(verdict)}${unclear||factor===1?"":" · "+fmt(factor,2)+"×"}</span></td>
        <td>${range?range.map(n=>n.toPrecision(3)+"×").join(" to "):"N/A"}</td></tr>`;
    });
    $("pairs").innerHTML=`<table><thead><tr><th>Measure</th><th>${label(a.name)}</th><th>${label(b.name)}</th>
      <th>Relative cost</th><th>95% range · ${a.name} / ${b.name}</th></tr></thead><tbody>${comparisons.join("")}</tbody></table>`;
    setParam("a",a.name,"C");setParam("b",b.name,"Rust");sync();
  }
  $("swap-pair").onclick=()=>choose(0,pair[1]);

  const axes = ["time","memory","startup","tokens","cpu",...keys.slice(0,4)];
  let x=initial(axes,"x","time"),y=initial(axes,"y","memory");
  if (x===y) y=x==="time"?"memory":"time";
  function drawPlot() {
    const box=$("plot"), w=box.clientWidth, h=338;
    if (w<140) return;
    const dots=frontier(rows,x,y);
    const edge=dots.filter(d=>!d.better.length).sort((a,b)=>a[x]-b[x]);
    const axis=(key,lo,hi)=>{
      const nums=rows.map(r=>Math.log(r[key])), min=Math.min(...nums), max=Math.max(...nums);
      const pos=v=>lo+(Math.log(v)-min)/(max-min)*(hi-lo);
      const ticks=Array.from({length:w<420?3:5},(_,i)=>Math.exp(min+(max-min)*i/(w<420?2:4)));
      return {pos,ticks};
    };
    const u=axis(x,87,w-38),v=axis(y,h-59,28);
    const grid=u.ticks.map(n=>`<path d="M${u.pos(n)} 16 V${h-40}"/><text x="${u.pos(n)}" y="${h-17}">${value(x,n)}</text>`)
      .concat(v.ticks.map(n=>`<path d="M76 ${v.pos(n)} H${w-20}"/><text text-anchor="end" x="67" y="${v.pos(n)+4}">${value(y,n)}</text>`));
    const line=edge.map((r,i)=>`${i?"H":"M"}${u.pos(r[x])} ${i?"V":""}${v.pos(r[y])}`).join(" ");
    const occupied=dots.map(r=>[u.pos(r[x]),v.pos(r[y]),8,8]);
    function place(name,dx,dy) {
      const a=name.length*3.6+3;
      for (const [tx,ty] of [[0,-17],[0,17],[a+10,0],[-a-10,0],[a+5,-17],[-a-5,17],[a+5,17],[-a-5,-17]]) {
        const h=dx+tx,k=dy+ty;
        if (h-a<75 || h+a>w-3 || k<10 || k>312) continue;
        if (occupied.some(([ox,oy,ax,ay])=>Math.abs(ox-h)<ax+a && Math.abs(oy-k)<ay+8)) continue;
        occupied.push([h,k,a,8]);
        return `<span style="left:${9.5+tx}px;top:${9.5+ty}px">${name}</span>`;
      }
      return "";
    }
    const points=dots.map((r,i)=>{
      const dx=u.pos(r[x]),dy=v.pos(r[y]);

      const tooltip=`${r.name} · ${title[x]} ${value(x,r[x])} · ${title[y]} ${value(y,r[y])}`;
      return `<button class="dot ${r.better.length?"":"edge"}" title="${tooltip}" aria-label="${tooltip}" style="left:${dx}px;top:${dy}px">
        <i></i>${place(r.name,dx,dy)}</button>`;
    });
    box.innerHTML=`<svg aria-hidden="true" width="${w}" height="${h}">${grid.join("")}<path class="step" d="${line}"/></svg>`+points.join("");

    function inspect(i) {
      const r=dots[i];
      $("point-note").innerHTML=`${label(r.name)}<p>${title[x]} · ${value(x,r[x])}<br>${title[y]} · ${value(y,r[y])}</p><p>${r.better.length?
        "Matched or beaten on both by "+r.better.join(", ")+".":"On the frontier for these costs."}</p>`;
      box.querySelectorAll("button").forEach((b,j)=>b.classList.toggle("picked",i===j));
      $("dot-keys").querySelectorAll("button").forEach((b,j)=>b.setAttribute("aria-pressed",i===j));
    }
    $("frontier").innerHTML=`<strong>On the frontier</strong><div>${edge.map(r=>label(r.name)).join("")}</div>
      <div id="point-note"></div><div id="dot-keys">${dots.map(r=>`<button aria-label="Inspect ${r.name}" title="${r.name}">${logo(r.name)}</button>`).join("")}</div>
      <small>Log scales. Select a point or logo.</small>`;
    box.querySelectorAll("button").forEach((btn,i)=>btn.onfocus=btn.onclick=btn.onmouseenter=()=>inspect(i));
    $("dot-keys").querySelectorAll("button").forEach((btn,i)=>btn.onfocus=btn.onclick=()=>inspect(i));
    inspect(names.indexOf(edge[0].name));
  }
  function plot() {
    picker("horizontal","Horizontal axis",axes,x,k=>{if(k===y)y=x;x=k;plot();},k=>title[k],k=>title[k]);
    picker("vertical","Vertical axis",axes,y,k=>{if(k===x)x=y;y=k;plot();},k=>title[k],k=>title[k]);
    setParam("x",x,"time");setParam("y",y,"memory");sync();
    drawPlot();
  }
  new ResizeObserver(drawPlot).observe($("plot"));

  const distinct=values=>[...new Set(values)];
  const areas=distinct(catalog.map(c=>c.area));
  let area=initial(areas,"suite","Core suite"), task=query.get("task"), metric=query.get("metric");
  function explorer() {
    const studies=catalog.filter(c=>c.area===area);
    const tasks=distinct(studies.map(c=>c.task));
    if (!tasks.includes(task)) task=tasks[0];
    const metrics=studies.filter(c=>c.task===task).map(c=>c.metric);
    if (!metrics.includes(metric)) metric=metrics[0];
    picker("area","Study",areas,area,n=>{area=n;task=null;metric=null;explorer();});
    picker("task","Workload",tasks,task,n=>{task=n;explorer();});
    picker("metric","Measure",metrics,metric,n=>{metric=n;explorer();});
    const study=studies.find(c=>c.task===task&&c.metric===metric);
    const field=[...study.rows].sort((a,b)=>a[1]-b[1]);
    const min=field[0][1];
    const bar=([name,n],i)=>{
      const [lang,version]=name.split(" · ");
      const place=field.findIndex(r=>r[1]===n)+1;
      const needle=$("filter").value.trim().toLowerCase();
      const target = query.get("entry");
      const hit = target ? languages.language(name) === languages.language(target) :
        needle && (name==="Zero"?"ZeroLang":name).toLowerCase().includes(needle);
      return `<li class="${hit?"hit":""}"><span>${place}</span><span>${label(lang)}${version?`<small>${safe(version)}</small>`:""}</span>
        <div class="track"><i style="width:${min/n*100}%"></i></div>
        <b>${fmt(n, n<10?3:2)} ${study.unit}</b><span>${n===min?"1×":fmt(n/min,2)+"×"}</span></li>`;
    };
    $("study").innerHTML=`<div class="split"><div><h3>${safe(task)}</h3><p class="small">${safe(metric)} · Lower is better · ${field.length} entries</p></div>
      <a class="btn" href="${study.file}">Source ${icon("external")}</a></div>
      <ol>${field.slice(0,8).map(bar).join("")}</ol>`+
      (field.length>8 ? `<details><summary>Show ${field.length-8} more results</summary><ol>${field.slice(8).map(bar).join("")}</ol></details>`:"");
    if ($("study").querySelector("details li.hit")) $("study").querySelector("details").open=true;
    $("study-note").textContent=study.note+" Bar length is the lowest cost divided by the row’s cost. The last column shows the cost multiple.";
    setParam("suite",area,"Core suite");setParam("task",task,tasks[0]);setParam("metric",metric,metrics[0]);sync();
  }
  $("catalog-size").textContent=`${fmt(catalog.reduce((s,c)=>s+c.rows.length,0))} values in ${fmt(catalog.length)} comparisons across ${areas.length} study groups. Each ranking stands on its own.`;

  const pitfalls = [
    ["Choose only favorable tasks","All core entries face the same tasks. The five tasks themselves reflect the publisher’s choices. Compare a different suite before generalizing.","https://www.spec.org/cpu2017/Docs/runrules.html","SPEC run rules"],
    ["Time different amounts of work","Check output and inspect the algorithms. The edit-distance field uses several strategies, so it compares programs as shipped.","https://github.com/smarr/are-we-fast-yet","Are We Fast Yet?"],
    ["Remove work through optimization","Inputs arrive at runtime and every output is checked. Inspect generated code before making claims about a particular instruction.","https://google.github.io/benchmark/user_guide.html","Google Benchmark"],
    ["Hide the slow runs","Every measured block is retained. Look at the middle 50% and paired ranges. Repeated invocations do not cover compiler, device or host variation.","https://kar.kent.ac.uk/33611/","Kalibera and Jones"],
    ["Treat warmup as steady state","A new VM pays for initialization on every launch here. Long-running services require separate measurements.","https://arxiv.org/abs/1602.00602","VM warmup research"],
    ["Confuse toolchain and language","The compiler, flags, libraries and data layout all matter. A single build per program leaves layout effects unresolved.","https://web.eecs.umich.edu/~weimerw/2022-481F/readings/producing-wrong-data.pdf","Mytkowicz et al."],
    ["Hide concurrency or resource use","Compare CPU and elapsed times and disclose worker counts. A single logical CPU limits parallelism, but other jobs can still disrupt it.","https://benchmarksgame-team.pages.debian.net/benchmarksgame/how-programs-are-measured.html","Benchmarks Game"],
    ["Skip stalled requests","A closed-loop client can stop sending requests when a system slows down. Nothing in this suite predicts p99 service latency.","https://github.com/giltene/wrk2","wrk2 methodology"],
    ["Count easy or familiar tests","Public examples can influence development. Short files reveal little about performance on private tasks or the cost of failed attempts.","https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/","Coding evaluation audit"]
  ];
  $("pitfalls").innerHTML=pitfalls.map(([name,note,href,source])=>
    `<p><b>${name}</b> ${note} <a href="${href}">${source}</a></p>`).join("");
  $("method-facts").textContent=`${sample.model} · ${sample.system} ${sample.release} · Logical CPU ${sample.cpu} · Nice ${sample.nice} · ${datestr}`;
  function csv(file,records) {
    const body=records.map(row=>row.map(v=>'"'+String(v).replaceAll('"','""')+'"').join(",")).join("\r\n");
    const link=document.createElement("a");
    link.href=URL.createObjectURL(new Blob([body],{type:"text/csv;charset=utf-8"}));
    link.download=file;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),2000);
  }
  $("export").onclick=()=>csv("language-index.csv",[
    ["rank","implementation","version","score","time_ms","cpu_ms",...keys.map(k=>k==="tokens"?"tokens":k==="memory"?"peak_kib":k+"_ms"),...keys.map(k=>k+"_weight"),"rank_low","rank_high","date","repeat_rank","repeat_score","source","source_sha256","run","host_risks"],
    ...ranked.map(r=>[sortedRanks(ranked,"score",true).get(r.name),r.name,r.info.version,r.score,r.time,r.cpu,...keys.map(k=>r[k]),...weights,...ranges[r.name],sample.date,repeatResults[r.name].place,repeatResults[r.name].score,r.info.source,r.info.sha256,run,sample.host_observation?.risks.join("|") || "unmonitored"])
  ]);
  $("all-data").onclick=()=>csv("benchmark-explorer.csv",[
    ["study","workload","metric","implementation","value","unit","source","scope"],
    ...catalog.flatMap(s=>s.rows.map(([name,n])=>[s.area,s.task,s.metric,name,n,s.unit,
      new URL(s.file,"https://metal-lang.org/").href,s.note]))
  ]);
  let notice;
  $("share").onclick=async()=>{
    sync();
    try {await navigator.clipboard.writeText(location.href);$("toast").textContent="Link copied with your settings";}
    catch { $("toast").textContent="Copy the address bar to share this view"; }
    $("toast").hidden=false;clearTimeout(notice);
    notice=setTimeout(()=>$("toast").hidden=true,2600);
  };
  const links=[...document.querySelectorAll("nav a")];
  function highlight() {
    const current=links.filter(a=>$(a.hash.slice(1)).getBoundingClientRect().top<145).at(-1)||links[0];
    links.forEach(a=>a===current?a.setAttribute("aria-current","location"):a.removeAttribute("aria-current"));
  }
  window.addEventListener("scroll",highlight,{passive:true});
  update();
  comparePair();
  plot();
  explorer();
  highlight();
})();
