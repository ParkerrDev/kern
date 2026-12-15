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
  var maxDepth;
  var eachName;
  var useAncestor;
  # Breadth-first numbering keeps each parent's children contiguous.
  # Paths and linked filenames live in separate, bounded byte arenas.
  words parent[262144];
  words level[262144];
  words amount[262144];
  words offsets[262145];
  words children[262145];
  buf paths[33554432];
  var dirs;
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
    fail("usage: ldu [-s|-d DEPTH] [-a|-b|-k|-m|--allocated-bytes] [-l|--lca] [-x] [-j N] [--] path");
  }

  proc option(n) {
    if is(path,n,"-l") || is(path,n,"--count-links") { eachName=1; return 0; }
    if is(path,n,"--lca") { useAncestor=1; return 0; }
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
        if isJobs || is(path,n,"-d") || is(path,n,"--max-depth") {
          i=i+1;
          if i==argc()-1 { usage(); }
          let width=arg(i,path);
          try let value=parse64(path,0,width) else { usage(); return 0; }
          if isJobs {
            if value<1 || value>16 { usage(); }
            jobs=value;
          } else {
            if value<0 || value>4095 { usage(); }
            maxDepth=value;
            report=1;
          }
        } else {
          if is(path,n,"-s") { summary=1; } else { option(n); }
        }
      }
      i=i+1;
    }
    if i>=argc() || arg(i,path)==0 || (literal==0 && path[0]==45) { usage(); }
    if report!=0 {
      if jobs>1 { fail("ldu: directory reports require one worker"); }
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

  proc sizeOfEntry() {
    if apparent==0 {
      if info[3]<0 { fail("ldu: invalid allocation"); }
      return info[3]*512;
    }
    let kind=bit(info[0],61440);
    if kind!=32768 && kind!=40960 { return 0; }
    if info[2]<0 { fail("ldu: invalid file length"); }
    return info[2];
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

  proc remember(n,start,width) {
    let fs=dev();
    let node=info[4];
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
      charges[id]=sizeOfEntry();
      owners[id]=here;
    }
    if useAncestor!=0 {
      owners[id]=common(owners[id],here);
      return 0;
    }
    copybytes(path,n,block,start,width);
    return nameOwner(id,n+width);
  }

  proc enqueue(n,charge) {
    if dirs==len(parent) || n>len(paths)-offsets[dirs] { return 1; }
    copybytes(paths,offsets[dirs],path,0,n);
    offsets[dirs+1]=offsets[dirs]+n;
    if dirs!=0 {
      parent[dirs]=here;
      level[dirs]=level[here]+1;
    }
    amount[dirs]=charge;
    dirs=dirs+1;
    return 0;
  }

  # The parent counts directories and ordinary files until a split.
  # On the first directory with hard links it delegates those links to
  # worker zero. This costs one extra pass over at most one directory.
  proc account(n,start,width) {
    if info[1]<=1 || eachName!=0 || bit(info[0],61440)==16384 {
      if linksOnly==0 { total=total+sizeOfEntry(); }
      return 0;
    }
    if report!=0 { return remember(n,start,width); }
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
        if directory && (linksOnly!=0 || (apparent!=0 && stay==0)) {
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

  # Defer linked charges until every alias is known. Reduce in reverse
  # directory order, before rounding or suppressing deep output rows.
  proc rollup() {
    var i=0;
    while i<distinct {
      let owner=owners[i];
      amount[owner]=amount[owner]+charges[i];
      i=i+1;
    }
    i=dirs;
    while i>1 {
      i=i-1;
      let up=parent[i];
      amount[up]=amount[up]+amount[i];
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

  # Print each visible subtree before its parent without recursion.
  proc render() {
    var id=0;
    while true {
      while level[id]<maxDepth && children[id]<children[id+1] {
        id=children[id];
      }
      emit(id);
      while id!=0 && id+1==children[parent[id]+1] {
        id=parent[id];
        emit(id);
      }
      if id==0 { return flush(); }
      id=id+1;
    }
    return 0;
  }

  proc directories(root) {
    try diskmeta(path,root,0,info) else { fail("ldu: traversal failed"); }
    device=dev();
    capacity=128;
    shift=57;
    if enqueue(root,sizeOfEntry())!=0 { fail("ldu: traversal failed"); }
    children[0]=1;
    if bit(info[0],61440)!=16384 {
      children[1]=1;
      return render();
    }
    while here<dirs {
      let n=offsets[here+1]-offsets[here];
      copybytes(path,0,paths,offsets[here],n);
      total=amount[here];
      if visit(n)!=0 { fail("ldu: traversal failed"); }
      amount[here]=total;
      children[here+1]=dirs;
      here=here+1;
    }
    rollup();
    return render();
  }

  proc main() {
    let operand=parse();
    var root=arg(operand,path);
    if root<1 || root>4095 { usage(); }
    copybytes(label,0,path,0,root);
    let length=root;
    while root>1 && path[root-1]==47 { root=root-1; }
    if report!=0 { return directories(root); }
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
