# Disk usage of a stable Linux tree, without following final symlinks.
task(1) {
  buf path[8192];
  buf stack[4194304];
  buf block[65536];
  words info[7];
  buf label[8192];
  buf prefix[4096];
  var shallow;
  var planning;
  var linksOnly;
  var jobs;
  var device;
  var stay;
  var apparent;
  var unit;
  var top;
  var pending;
  var floor;
  var sharing;
  var total;
  var report;
  var ranked;
  var started;
  var limit;
  var files;
  var syms;
  var eligible;
  var singleton;
  words extra[262144];
  words descendants[262144];
  words linkExtra[262144];
  words linkKind[262144];
  # Two 4,096-row heaps share one arena. A slot is large enough for
  # a full directory path and a final filename from a directory record.
  words kept[2];
  words heap[8192];
  words cost[8192];
  words second[8192];
  words below[8192];
  words depths[8192];
  words kinds[8192];
  words lens[8192];
  # Most names fit the packed prefix. Longer names use private slots
  # after it. Only the pages of retained paths need physical memory.
  words starts[8192];
  buf names[69206016];
  buf escapes[32];

  var maxDepth;
  var eachName;
  var useAncestor;
  # Breadth-first numbering keeps each parent's children contiguous.
  # Paths and linked filenames live in separate, bounded byte arenas.
  words parent[262144];
  words level[262144];
  words amount[262144];
  words offsets[262145];
  words children[262144];
  buf results[100663296];
  words estimates[262144];
  var begin;
  var base;
  var cursor;
  var received;
  buf paths[33554432];
  var dirs;
  var folded;
  var here;
  words slots[524288];
  words devices[262144];
  words inodes[262144];
  words owners[262144];
  words charges[262144];
  words labels[262144];
  words lengths[262144];
  buf spellings[33554432];
  var recorded;
  var distinct;
  var shift;
  var capacity;
  buf out[131072];
  var pos;

  proc usage() {
    fail("usage: ldu [-s|-d DEPTH] [--json [--top N]] [-a|-b|-k|-m|--allocated-bytes] [-l|--lca] [-x] [-j N] [--] path");
  }

  proc option(n) {
    if is(path,n,"-l") || is(path,n,"--count-links") { eachName=1; return 0; }
    if is(path,n,"--lca") { useAncestor=1; return 0; }
    if is(path,n,"--json") { ranked=1; return 0; }
    if is(path,n,"-k") { unit=1024; return 0; }
    if is(path,n,"-m") { unit=1048576; return 0; }
    if is(path,n,"-x") { stay=1; return 0; }
    if is(path,n,"-b") { apparent=1; unit=1; return 0; }
    if is(path,n,"-a") { apparent=1; unit=1024; return 0; }
    if is(path,n,"--allocated-bytes") { apparent=0; unit=1; return 0; }
    usage();
    return 2;
  }

  proc parse() {
    var summary=0;
    maxDepth=4095;
    unit=1024;
    var i=1;
    var literal=0;
    while i<argc()-1 {
      let n=arg(i,path);
      if is(path,n,"--") {
        if i!=argc()-2 { usage(); }
        literal=1;
      } else {
        let isJobs=is(path,n,"-j");
        let isTop=is(path,n,"--top");
        if isTop || isJobs || is(path,n,"-d") || is(path,n,"--max-depth") {
          i=i+1;
          if i==argc()-1 { usage(); }
          let width=arg(i,path);
          try let value=parse64(path,0,width) else { usage(); return 0; }
          if isJobs {
            if value<1 || value>16 { usage(); }
            jobs=value;
          } else {
            if isTop {
              if value<1 || value>4096 { usage(); }
              limit=value;
            } else {
              if value<0 || value>4095 { usage(); }
              maxDepth=value;
              report=1;
            }
          }
        } else {
          if is(path,n,"-s") { summary=1; } else { option(n); }
        }
      }
      i=i+1;
    }
    if i>=argc() || arg(i,path)==0 || (literal==0 && path[0]==45) { usage(); }
    if ranked!=0 {
      if useAncestor!=0 { usage(); }
      if limit==0 { limit=20; }
      if jobs==0 { jobs=2; }
      report=1;
    } else { if limit!=0 { usage(); } }
    if report!=0 {
      if jobs==0 { jobs=1; }
      if summary!=0 { usage(); }
    } else {
      if useAncestor!=0 { usage(); }
      if jobs==0 { jobs=2; }
    }
    if useAncestor!=0 && eachName!=0 { usage(); }
    return i;
  }

  proc dev() {
    return bitcast_i64(bor(shl(u64(info[5]),32),u64(info[6])));
  }

  proc storage() {
    if info[3]<0 { fail("ldu: invalid allocation"); }
    return info[3]*512;
  }

  proc logical() {
    let kind=bit(info[0],61440);
    if kind!=32768 && kind!=40960 { return 0; }
    if info[2]<0 { fail("ldu: invalid file length"); }
    return info[2];
  }

  proc sizeOfEntry() {
    if apparent==0 { return storage(); }
    return logical();
  }

  proc alternate() {
    if apparent==0 { return logical(); }
    return storage();
  }

  proc classify() {
    let kind=bit(info[0],61440);
    if kind==32768 { files=files+1; return 1; }
    if kind==40960 { syms=syms+1; return 2; }
    return 3;
  }

  # Each heap holds the worst retained row at its root. Equal charges
  # prefer the earlier complete path, independent of directory order.
  proc precedes(a,b) {
    if cost[a]>cost[b] { return 1; }
    if cost[a]<cost[b] { return 0; }
    var n=lens[a];
    if n>lens[b] { n=lens[b]; }
    let order=cmpbytes(names,starts[a],names,starts[b],n);
    if order<0 || (order==0 && lens[a]<lens[b]) { return 1; }
    return 0;
  }

  proc sink(start,count,id) {
    var at=0;
    while at*2+1<count {
      var k=at*2+1;
      if k+1<count {
        if precedes(heap[start+k],heap[start+k+1])!=0 { k=k+1; }
      }
      let child=heap[start+k];
      if precedes(id,child)==0 { heap[start+at]=id; return 0; }
      heap[start+at]=child;
      at=k;
    }
    heap[start+at]=id;
    return 0;
  }

  proc retain(n,kind,charge,other,items,depth) {
    var slot=0;
    if kind==0 { slot=1; }
    let start=slot*4096;
    let count=kept[slot];
    var id=start+count;
    if count==limit {
      id=heap[start];
      if charge<cost[id] { return 0; }
      if charge==cost[id] {
        var commonLen=n;
        if commonLen>lens[id] { commonLen=lens[id]; }
        let cmp=cmpbytes(path,0,names,starts[id],commonLen);
        if cmp>0 || (cmp==0 && n>=lens[id]) { return 0; }
      }
    }
    var offset=id*256;
    if n>256 { offset=2097152+id*8192; }
    starts[id]=offset;
    copybytes(names,offset,path,0,n);
    lens[id]=n;
    cost[id]=charge;
    second[id]=other;
    kinds[id]=kind;
    below[id]=items;
    depths[id]=depth;
    if count==limit { return sink(start,count,id); }
    kept[slot]=count+1;
    var k=count;
    while k>0 {
      let up=(k-1)/2;
      let p=heap[start+up];
      if precedes(p,id)==0 { heap[start+k]=id; return 0; }
      heap[start+k]=p;
      k=up;
    }
    heap[start+k]=id;
    return 0;
  }

  proc rank(n,kind,charge,other,items,depth) {
    if depth>maxDepth { return 0; }
    eligible=eligible+1;
    return retain(n,kind,charge,other,items,depth);
  }

  proc orderHeap(slot) {
    let start=slot*4096;
    var n=kept[slot];
    while n>1 {
      n=n-1;
      let last=heap[start+n];
      heap[start+n]=heap[start];
      sink(start,n,last);
    }
    return 0;
  }

  # All parents precede their children. Move the deeper node up first.
  proc common(a,b) {
    var x=a;
    var y=b;
    while level[x]>level[y] { x=parent[x]; }
    while level[y]>level[x] { y=parent[y]; }
    while x!=y { x=parent[x]; y=parent[y]; }
    return x;
  }

  # Empty slots hold zero. A collision needs both identity words.
  proc locate(fs,node) {
    let code=bxor(bitcast_u64(node),wrap_mul(bitcast_u64(fs),11400714819323198485u));
    var i=i64(shr(wrap_mul(code,11400714819323198485u),shift));
    while slots[i]!=0 {
      let id=slots[i]-1;
      if inodes[id]==node && devices[id]==fs { return i; }
      i=bit(i+1,capacity-1);
    }
    return i;
  }

  proc grow() {
    capacity=capacity*2;
    shift=shift-1;
    var i=0;
    while i<capacity { slots[i]=0; i=i+1; }
    i=0;
    while i<distinct {
      let at=locate(devices[i],inodes[i]);
      slots[at]=i+1;
      i=i+1;
    }
    return 0;
  }

  # Compare full path bytes, including slashes. A directory's name
  # alone cannot order a file against a sibling with a shared prefix.
  proc nameOwner(id,n) {
    let old=lengths[id];
    if old!=0 {
      var width=n;
      if width>old { width=old; }
      let cmp=cmpbytes(path,0,spellings,labels[id],width);
      if cmp>0 || (cmp==0 && n>=old) { return 0; }
    }
    if n>old {
      if n>len(spellings)-recorded { fail("ldu: linked paths exceed 32 MiB"); }
      labels[id]=recorded;
      recorded=recorded+n;
    }
    copybytes(spellings,labels[id],path,0,n);
    lengths[id]=n;
    owners[id]=here;
    return 0;
  }

  proc record(fs,node,charge,other,kind,n) {
    var slot=locate(fs,node);
    var id=slots[slot]-1;
    if id<0 {
      if distinct==len(owners) { fail("ldu: too many linked files"); }
      if distinct*2==capacity {
        grow();
        slot=locate(fs,node);
      }
      id=distinct;
      distinct=distinct+1;
      slots[slot]=distinct;
      devices[id]=fs;
      inodes[id]=node;
      charges[id]=charge;
      if ranked!=0 {
        linkExtra[id]=other;
        linkKind[id]=kind;
      }
      lengths[id]=0;
      owners[id]=here;
    }
    if useAncestor!=0 {
      owners[id]=common(owners[id],here);
      return 0;
    }
    return nameOwner(id,n);
  }

  proc enqueue(n,charge) {
    if dirs==len(parent) || n>len(paths)-offsets[dirs] { return 1; }
    copybytes(paths,offsets[dirs],path,0,n);
    offsets[dirs+1]=offsets[dirs]+n;
    if dirs!=0 {
      if children[here]==0 { children[here]=dirs; }
      parent[dirs]=here;
      level[dirs]=level[here]+1;
    }
    amount[dirs]=charge;
    dirs=dirs+1;
    return 0;
  }

  # Linked names count as entries. Their winning path and bytes are
  # unknown until the parent has combined every worker's identities.
  proc rankedFile(n,start,width) {
    let kind=classify();
    let charge=sizeOfEntry();
    let other=alternate();
    descendants[here]=descendants[here]+1;
    if info[1]>1 && eachName==0 {
      copybytes(path,n,block,start,width);
      return record(dev(),info[4],charge,other,kind,n+width);
    }
    total=total+charge;
    extra[here]=extra[here]+other;
    let depth=level[here]+1;
    if depth<=maxDepth {
      eligible=eligible+1;
      if kept[0]==limit && charge<cost[heap[0]] { return 0; }
      copybytes(path,n,block,start,width);
      return retain(n+width,kind,charge,other,1,depth);
    }
    return 0;
  }

  # The parent counts directories and ordinary files until a split.
  # On the first directory with hard links it delegates those links to
  # worker zero. This costs one extra pass over at most one directory.
  proc account(n,start,width) {
    if ranked!=0 { return rankedFile(n,start,width); }
    if info[1]<=1 || eachName!=0 || bit(info[0],61440)==16384 {
      if linksOnly==0 { total=total+sizeOfEntry(); }
      return 0;
    }
    if report!=0 {
      if useAncestor==0 { copybytes(path,n,block,start,width); }
      return record(dev(),info[4],sizeOfEntry(),0,0,n+width);
    }
    if planning==1 { shallow=1; return 0; }
    if claimpair(dev(),info[4])!=0 { total=total+sizeOfEntry(); }
    return 0;
  }

  proc push(n) {
    if sharing!=0 && top>floor && offer(path,n)!=0 { return 0; }
    if n+2>len(stack)-top { return 1; }
    copybytes(stack,top,path,0,n);
    stack[top+n]=n%256;
    stack[top+n+1]=n/256;
    top=top+n+2;
    pending=pending+1;
    return 0;
  }

  proc scan(fd,n,size) {
    var i=0;
    while i<size {
      if size-i<20 { return 1; }
      let end=i+block[i+16]+block[i+17]*256;
      if end>size || end<i+20 { return 1; }
      let at=i+19;
      let last=findbyte(block,at,end-at,0);
      if last==end || last==at { return 1; }
      let width=last-at;
      if !(block[at]==46 && (width==1 || width==2 && block[at+1]==46)) {
        var directory=block[i+18]==4;
        let estimate=report!=0 && jobs>1 && base==0;
        if directory && (linksOnly!=0 || (apparent!=0 && stay==0 && !estimate && ranked==0)) {
          if findbyte(block,at,width,47)!=last { return 1; }
        } else {
          try childdisk(fd,block,at,width,info) else { return 1; }
          directory=bit(info[0],61440)==16384;
          if stay!=0 && dev()!=device { directory=false; }
          else { if !directory || report==0 { account(n,at,width); } }
        }
        if directory && linksOnly==0 {
          if n+width>4095 { return 1; }
          copybytes(path,n,block,at,width);
          if report!=0 {
            var charge=0;
            if apparent==0 { charge=sizeOfEntry(); }
            if enqueue(n+width,charge)!=0 { return 1; }
            if ranked!=0 { extra[dirs-1]=alternate(); }
            if estimate {
              var weight=info[2];
              if weight<1 { weight=1; }
              if weight>1073741824 { weight=1073741824; }
              estimates[dirs-1]=weight;
            }
          } else {
            if push(n+width)!=0 { return 1; }
          }
        }
      }
      i=end;
    }
    return 0;
  }

  proc visit(n) {
    if n<1 || n>4095 { return 1; }
    try let fd=dir(path,n,0) else { return 1; }
    var child=n;
    if path[n-1]!=47 { path[n]=47; child=n+1; }
    var done=0;
    var error=0;
    while done==0 && error==0 {
      try let size=entries(fd,block) else {
        try close(fd) else { return 1; }
        return 1;
      }
      if size==0 { done=1; } else { error=scan(fd,child,size); }
    }
    try close(fd) else { return 1; }
    if planning==1 && shallow!=0 {
      shallow=n;
      copybytes(prefix,0,path,0,n);
    }
    return error;
  }

  proc previous(end) {
    return end-2-stack[end-2]-256*stack[end-1];
  }

  proc nextdir() {
    let end=top;
    top=previous(end);
    pending=pending-1;
    let n=end-top-2;
    copybytes(path,0,stack,top,n);
    return visit(n);
  }

  # Each job owns a slice of complete directory names. Unused stack
  # space above the slice is private after the process split.
  proc subtotal(index,width) {
    planning=0;
    let lo=pending*index/width;
    let hi=pending*(index+1)/width;
    while pending>hi { top=previous(top); pending=pending-1; }
    floor=top;
    var i=hi;
    while i>lo { floor=previous(floor); i=i-1; }
    if width>1 { sharing=1; }
    if index==0 && shallow!=0 {
      copybytes(path,0,prefix,0,shallow);
      linksOnly=1;
      if visit(shallow)!=0 { return -1; }
      linksOnly=0;
    }
    var more=1;
    while more==1 {
      while top>floor {
        if nextdir()!=0 { return -1; }
      }
      let n=poll(path);
      if n==0 { more=0; }
      else {
        if visit(n)!=0 { return -1; }
      }
    }
    return total;
  }

  proc measure(root) {
    try diskmeta(path,root,0,info) else { return -1; }
    device=dev();
    total=sizeOfEntry();
    if bit(info[0],61440)!=16384 { return total; }
    if jobs==1 {
      if push(root)!=0 { return -1; }
      return total;
    }
    planning=1;
    if visit(root)!=0 { return -1; }
    while pending==1 && shallow==0 {
      if nextdir()!=0 { return -1; }
    }
    return total;
  }

  proc complete(i) {
    let up=parent[i];
    if ranked!=0 {
      extra[up]=extra[up]+extra[i];
      descendants[up]=descendants[up]+descendants[i]+1;
      if level[i]<=maxDepth {
        eligible=eligible+1;
        if kept[1]<limit || amount[i]>=cost[heap[4096]] {
          let n=offsets[i+1]-offsets[i];
          copybytes(path,0,paths,offsets[i],n);
          retain(n,0,amount[i],extra[i],descendants[i],level[i]);
        }
      }
    }
    amount[up]=amount[up]+amount[i];
    return 0;
  }

  # A charge for a shared file can only reach its local winner's
  # directory and ancestors. Mark those paths before finishing the rest.
  # Only the prefix used estimates during the split. Later slots start
  # at zero and become compact directory IDs during transmission.
  proc settle() {
    var i=0;
    while i<distinct {
      estimates[owners[i]]=1;
      i=i+1;
    }
    var unresolved=0;
    i=dirs;
    while i>base {
      i=i-1;
      if estimates[i]!=0 {
        estimates[parent[i]]=1;
        unresolved=unresolved+1;
      } else { complete(i); }
    }
    return unresolved;
  }

  # Defer linked charges until every alias is known. Reduce in reverse
  # directory order, before rounding or suppressing deep output rows.
  proc rollup() {
    var i=0;
    while i<distinct {
      let owner=owners[i];
      if ranked!=0 {
        extra[owner]=extra[owner]+linkExtra[i];
        let n=lengths[i];
        copybytes(path,0,spellings,labels[i],n);
        rank(n,linkKind[i],charges[i],linkExtra[i],1,level[owner]+1);
      }
      amount[owner]=amount[owner]+charges[i];
      i=i+1;
    }
    i=dirs;
    while i>1 {
      i=i-1;
      complete(i);
    }
    return 0;
  }

  proc flush() {
    if pos>0 { write(1,out,0,pos); pos=0; }
    return 0;
  }

  proc emit(id) {
    let n=offsets[id+1]-offsets[id];
    if n+22>len(out)-pos { flush(); }
    var count=amount[id]/unit;
    if amount[id]%unit!=0 { count=count+1; }
    pos=putnum(out,pos,count);
    out[pos]=9;
    copybytes(out,pos+1,paths,offsets[id],n);
    pos=pos+1+n;
    out[pos]=10;
    pos=pos+1;
    return 0;
  }

  proc lastSibling(id) {
    if id+1==dirs { return 1; }
    if parent[id+1]!=parent[id] { return 1; }
    return 0;
  }

  # Print each visible subtree before its parent without recursion.
  proc render() {
    var id=0;
    while true {
      while level[id]<maxDepth && children[id]!=0 {
        id=children[id];
      }
      emit(id);
      while id!=0 && lastSibling(id)!=0 {
        id=parent[id];
        emit(id);
      }
      if id==0 { return flush(); }
      id=id+1;
    }
    return 0;
  }

  proc scanOne(id) {
    here=id;
    let n=offsets[id+1]-offsets[id];
    copybytes(path,0,paths,offsets[id],n);
    total=amount[id];
    if visit(n)!=0 { fail("ldu: traversal failed"); }
    amount[id]=total;
    return 0;
  }

  proc send(value) {
    if len(out)-pos<8 { flush(); }
    store64(out,pos,bitcast_u64(value));
    pos=pos+8;
    return 0;
  }

  # Directory byte counts estimate immediate fanout. Keep at least one
  # root for each remaining job even if a single estimate dominates.
  proc boundary(index,width) {
    if index==width { return base; }
    var j=0;
    var at=begin;
    while j<index {
      j=j+1;
      let threshold=estimates[base-1]*j/width;
      at=at+1;
      while at<base-(width-j) && estimates[at-1]<threshold { at=at+1; }
    }
    return at;
  }

  # Small groups cost less to send directly than to rank twice.
  proc compact(count) {
    if ranked!=0 && count>2*limit { return 1; }
    return 0;
  }

  proc sendOwner(id) {
    if ranked!=0 && id>=base { return send(estimates[id]); }
    return send(id);
  }

  proc sendHeap(slot) {
    send(kept[slot]);
    var i=slot*4096;
    let end=i+kept[slot];
    while i<end {
      send(kinds[i]);
      send(cost[i]);
      send(second[i]);
      send(depths[i]);
      if slot!=0 { send(below[i]); }
      let n=lens[i];
      send(n);
      if n>len(out)-pos { flush(); }
      copybytes(out,pos,names,starts[i],n);
      pos=pos+n;
      i=i+1;
    }
    return 0;
  }

  # Each job gets adjacent roots, then visits only its own descendants.
  # The parent keeps all identities seen above the split.
  proc part(index,width) {
    let lo=boundary(index,width);
    let hi=boundary(index+1,width);
    if distinct!=0 {
      distinct=0;
      recorded=0;
      capacity=128;
      shift=57;
      var slot=0;
      while slot<capacity { slots[slot]=0; slot=slot+1; }
    }
    if ranked!=0 {
      files=0;
      syms=0;
      eligible=0;
      kept[0]=0;
      kept[1]=0;
    }
    var i=lo;
    while i<hi { scanOne(i); i=i+1; }
    i=base;
    while i<dirs { scanOne(i); i=i+1; }

    # Lengths frame raw names, including tabs, newlines and non-UTF-8.
    var count=dirs-base;
    let reduced=compact(count);
    send(lo);
    send(hi);
    send(count);
    send(distinct);
    if reduced!=0 {
      count=settle();
      send(count);
      send(offsets[dirs]-offsets[base]);
    }
    i=lo;
    while i<hi {
      send(amount[i]);
      if ranked!=0 { send(extra[i]); send(descendants[i]); }
      i=i+1;
    }
    i=base;
    var next=base;
    while next<base+count {
      if count==dirs-base || estimates[i]!=0 {
        if ranked!=0 { estimates[i]=next; }
        sendOwner(parent[i]);
        if ranked!=0 { send(extra[i]); send(descendants[i]); }
        send(amount[i]);
        let n=offsets[i+1]-offsets[i];
        send(n);
        if n>len(out)-pos { flush(); }
        copybytes(out,pos,paths,offsets[i],n);
        pos=pos+n;
        next=next+1;
      }
      i=i+1;
    }
    i=0;
    while i<distinct {
      send(devices[i]);
      send(inodes[i]);
      send(charges[i]);
      if ranked!=0 { send(linkExtra[i]); send(linkKind[i]); }
      sendOwner(owners[i]);
      if useAncestor==0 {
        let n=lengths[i];
        send(n);
        if n>len(out)-pos { flush(); }
        copybytes(out,pos,spellings,labels[i],n);
        pos=pos+n;
      }
      i=i+1;
    }
    if ranked!=0 {
      send(files);
      send(syms);
      send(eligible);
      sendHeap(0);
      if reduced!=0 { sendHeap(1); }
    }
    return flush();
  }

  proc receive() {
    if received-cursor<8 { fail("ldu: short result"); }
    let value=bitcast_i64(load64(results,cursor));
    cursor=cursor+8;
    return value;
  }

  proc receivePath() {
    let n=receive();
    if n<1 || n>len(path) || n>received-cursor { fail("ldu: invalid result path"); }
    copybytes(path,0,results,cursor,n);
    cursor=cursor+n;
    return n;
  }

  proc receiveHeap(slot) {
    let count=receive();
    if count<0 || count>limit { fail("ldu: invalid ranking"); }
    var i=0;
    while i<count {
      let kind=receive();
      let charge=receive();
      let other=receive();
      let depth=receive();
      var items=1;
      if slot!=0 { items=receive(); }
      let n=receivePath();
      retain(n,kind,charge,other,items,depth);
      i=i+1;
    }
    return 0;
  }

  # The prefix has the same IDs in every process. All new descendants
  # move together by the number already appended by earlier jobs.
  proc owner(delta) {
    let id=receive();
    if id<0 || id>=dirs-delta { fail("ldu: invalid result owner"); }
    if id<base { return id; }
    return id+delta;
  }

  proc combine() {
    var nextRoot=begin;
    var totalPaths=offsets[base];
    while nextRoot<base {
      let lo=receive();
      let hi=receive();
      let full=receive();
      let links=receive();
      if lo!=nextRoot || hi<=lo || hi>base || full<0 || links<0 {
        fail("ldu: invalid result range");
      }
      # Omitted directories still count toward both global limits.
      if full>len(parent)-dirs-folded { fail("ldu: too many directories"); }
      let reduced=compact(full);
      var count=full;
      let start=offsets[dirs];
      if reduced!=0 {
        count=receive();
        let pathSize=receive();
        if count<0 || count>full { fail("ldu: invalid result range"); }
        if pathSize<0 || pathSize>len(paths)-totalPaths { fail("ldu: traversal failed"); }
        folded=folded+(full-count);
        totalPaths=totalPaths+pathSize;
      }
      while nextRoot<hi {
        amount[nextRoot]=receive();
        if ranked!=0 { extra[nextRoot]=receive(); descendants[nextRoot]=receive(); }
        nextRoot=nextRoot+1;
      }
      let delta=dirs-base;
      var i=0;
      while i<count {
        if dirs==len(parent) { fail("ldu: too many directories"); }
        here=owner(delta);
        if ranked!=0 { extra[dirs]=receive(); descendants[dirs]=receive(); }
        let charge=receive();
        let n=receivePath();
        if enqueue(n,charge)!=0 { fail("ldu: traversal failed"); }
        i=i+1;
      }
      if reduced==0 {
        totalPaths=totalPaths+(offsets[dirs]-start);
        if totalPaths>len(paths) { fail("ldu: traversal failed"); }
      }
      i=0;
      while i<links {
        let fs=receive();
        let node=receive();
        let charge=receive();
        var other=0;
        var kind=0;
        if ranked!=0 { other=receive(); kind=receive(); }
        here=owner(delta);
        var n=0;
        if useAncestor==0 { n=receivePath(); }
        record(fs,node,charge,other,kind,n);
        i=i+1;
      }
      if ranked!=0 {
        files=files+receive();
        syms=syms+receive();
        eligible=eligible+receive();
        receiveHeap(0);
        if reduced!=0 { receiveHeap(1); }
      }
    }
    if cursor!=received { fail("ldu: trailing result data"); }
    return 0;
  }

  proc directories(root) {
    try diskmeta(path,root,0,info) else { fail("ldu: traversal failed"); }
    device=dev();
    capacity=128;
    shift=57;
    if enqueue(root,sizeOfEntry())!=0 { fail("ldu: traversal failed"); }
    if ranked!=0 { extra[0]=alternate(); }
    if bit(info[0],61440)!=16384 {
      begin=dirs;
      jobs=0;
      if ranked!=0 {
        singleton=1;
        rank(root,classify(),amount[0],extra[0],1,0);
      }
      return 0;
    }
    while dirs-begin==1 {
      scanOne(begin);
      begin=begin+1;
    }
    base=dirs;
    if jobs>base-begin { jobs=base-begin; }
    if jobs>1 {
      var i=begin+1;
      while i<base { estimates[i]=estimates[i]+estimates[i-1]; i=i+1; }
    }
    return 0;
  }

  proc mark(c) {
    out[pos]=c;
    pos=pos+1;
    return 0;
  }

  proc hexDigit(x) {
    if x<10 { return mark(48+x); }
    return mark(87+x);
  }

  proc quoted(at,n) {
    mark(34);
    var i=at;
    let end=at+n;
    while i<end {
      let stop=findrun(path,i,end-i,escapes,1);
      copybytes(out,pos,path,i,stop-i);
      pos=pos+stop-i;
      if stop==end { return mark(34); }
      let c=path[stop];
      mark(92);
      if c<32 {
        pos=put(out,pos,"u00");
        hexDigit(c/16);
        hexDigit(c%16);
      } else { mark(c); }
      i=stop+1;
    }
    return mark(34);
  }

  proc nextKey() {
    mark(44);
    return mark(34);
  }

  proc colon() {
    mark(34);
    return mark(58);
  }

  proc numeric(value) {
    colon();
    pos=putnum(out,pos,value);
    return 0;
  }

  proc sizes(charge,other) {
    var diskSize=charge;
    var length=other;
    if apparent!=0 { diskSize=other; length=charge; }
    nextKey();
    pos=put(out,pos,"disk_bytes");
    numeric(diskSize);
    nextKey();
    pos=put(out,pos,"apparent_bytes");
    return numeric(length);
  }

  # Rounded hundredths of a percent without overflow on large sparse files.
  # The slow path computes four decimal digits by modular addition.
  proc percent(charge) {
    let whole=amount[0];
    if whole==0 { return 0; }
    var scaled=0;
    var residue=0;
    if charge<=922337203685477 {
      let product=charge*10000;
      scaled=product/whole;
      residue=product%whole;
    } else {
      scaled=charge/whole;
      residue=charge%whole;
      var digit=0;
      while digit<4 {
        let step=residue;
        residue=0;
        scaled=scaled*10;
        var i=0;
        while i<10 {
          if residue>=whole-step {
            residue=residue-(whole-step);
            scaled=scaled+1;
          } else { residue=residue+step; }
          i=i+1;
        }
        digit=digit+1;
      }
    }
    if residue>=whole-residue { scaled=scaled+1; }
    return scaled;
  }

  proc jsonRow(id) {
    let n=lens[id];
    if n*12+256>len(out)-pos { flush(); }
    copybytes(path,0,names,starts[id],n);
    var at=0;
    let slash=rfindbyte(path,0,n,47);
    if slash<n { at=slash+1; }
    mark(123);
    mark(34);
    pos=put(out,pos,"path");
    colon();
    quoted(0,n);
    nextKey();
    pos=put(out,pos,"name");
    colon();
    quoted(at,n-at);
    nextKey();
    pos=put(out,pos,"kind");
    colon();
    mark(34);
    let kind=kinds[id];
    if kind==0 { pos=put(out,pos,"dir"); }
    if kind==1 { pos=put(out,pos,"file"); }
    if kind==2 { pos=put(out,pos,"symlink"); }
    if kind==3 { pos=put(out,pos,"other"); }
    mark(34);
    nextKey();
    pos=put(out,pos,"bytes");
    numeric(cost[id]);
    sizes(cost[id],second[id]);
    nextKey();
    pos=put(out,pos,"share_pct");
    colon();
    let share=percent(cost[id]);
    pos=putnum(out,pos,share/100);
    mark(46);
    mark(48+share/10%10);
    mark(48+share%10);
    nextKey();
    pos=put(out,pos,"items");
    numeric(below[id]);
    nextKey();
    pos=put(out,pos,"depth");
    numeric(depths[id]);
    return mark(125);
  }

  # Both heaps are ordered now. A merge also gives the combined ranking.
  proc listing(showFiles,showDirs) {
    colon();
    mark(91);
    let fileEnd=kept[0]*showFiles;
    let dirEnd=4096+kept[1]*showDirs;
    var i=0;
    var j=4096;
    var count=0;
    while count<limit && (i<fileEnd || j<dirEnd) {
      if count>0 { mark(44); }
      var takeFile=j==dirEnd;
      if i<fileEnd && j<dirEnd { takeFile=precedes(heap[i],heap[j])!=0; }
      if takeFile { jsonRow(heap[i]); i=i+1; }
      else { jsonRow(heap[j]); j=j+1; }
      count=count+1;
    }
    return mark(93);
  }

  proc prepareHeap(slot) {
    var i=slot*4096;
    let end=i+kept[slot];
    while i<end {
      let at=starts[i];
      if utf8(names,at,lens[i])!=at+lens[i] { fail("ldu: ranked paths require UTF-8"); }
      i=i+1;
    }
    return orderHeap(slot);
  }

  proc printRanking(root) {
    try let finished=monotonic() else { fail("ldu: clock unavailable"); }
    let elapsed=(finished-started)/1000000;
    # Escape bytes 0 to 31, the double quote and the backslash.
    escapes[0]=255;
    escapes[1]=255;
    escapes[2]=255;
    escapes[3]=255;
    escapes[4]=4;
    escapes[11]=16;
    prepareHeap(0);
    prepareHeap(1);
    if utf8(label,0,root)!=root { fail("ldu: root requires UTF-8"); }
    copybytes(path,0,label,0,root);
    mark(123);
    mark(34);
    pos=put(out,pos,"root");
    colon();
    quoted(0,root);
    nextKey();
    pos=put(out,pos,"total_bytes");
    numeric(amount[0]);
    sizes(amount[0],extra[0]);
    nextKey();
    pos=put(out,pos,"file_count");
    numeric(files);
    nextKey();
    pos=put(out,pos,"symlink_count");
    numeric(syms);
    nextKey();
    pos=put(out,pos,"dir_count");
    numeric(dirs+folded-singleton);
    nextKey();
    pos=put(out,pos,"error_count");
    numeric(0);
    nextKey();
    pos=put(out,pos,"scan_ms");
    numeric(elapsed);
    nextKey();
    pos=put(out,pos,"top_dirs");
    listing(0,1);
    nextKey();
    pos=put(out,pos,"top_files");
    listing(1,0);
    nextKey();
    pos=put(out,pos,"entries");
    listing(1,1);
    nextKey();
    pos=put(out,pos,"total_entries");
    numeric(eligible);
    if eligible>limit {
      nextKey();
      pos=put(out,pos,"truncated");
      colon();
      pos=put(out,pos,"true");
    }
    mark(125);
    mark(10);
    return flush();
  }

  proc main() {
    let operand=parse();
    var root=arg(operand,path);
    if root<1 || root>4095 { usage(); }
    copybytes(label,0,path,0,root);
    let length=root;
    while root>1 && path[root-1]==47 { root=root-1; }
    if report!=0 {
      if ranked!=0 {
        try let tick=monotonic() else { fail("ldu: clock unavailable"); }
        started=tick;
      }
      directories(root);
      if jobs>1 {
        received=ordered(jobs,part,results);
        if received>=0 { combine(); begin=dirs; }
      }
      while begin<dirs { scanOne(begin); begin=begin+1; }
      rollup();
      if ranked!=0 { return printRanking(root); }
      return render();
    }
    let initial=measure(root);
    if initial<0 { fail("ldu: traversal failed"); }
    total=0;
    var rest=0;
    if pending>0 || shallow!=0 {
      var slices=pending;
      if shallow!=0 { slices=slices+1; }
      if jobs>slices { jobs=slices; }
      rest=sumjobs(jobs,subtotal);
      if rest<0 { fail("ldu: cannot launch workers"); }
    }
    let finalSize=initial+rest;
    var count=finalSize/unit;
    if finalSize%unit!=0 { count=count+1; }
    number(1,count);
    byte(1,9);
    write(1,label,0,length);
    byte(1,10);
    return 0;
  }
}
