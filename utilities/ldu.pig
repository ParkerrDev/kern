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

  proc usage() {
    fail("usage: ldu [-s] [-a|-b|--allocated-bytes] [-x] [-j N] [--] path");
  }

  proc option(n) {
    if is(path,n,"-s") { return 0; }
    if is(path,n,"-x") { stay=1; return 0; }
    if is(path,n,"-b") { apparent=1; unit=1; return 0; }
    if is(path,n,"-a") { apparent=1; unit=1024; return 0; }
    if is(path,n,"--allocated-bytes") { apparent=0; unit=1; return 0; }
    usage();
    return 2;
  }

  proc parse() {
    jobs=2;
    unit=1024;
    var i=1;
    while i<argc()-1 {
      let n=arg(i,path);
      if is(path,n,"--") {
        if i!=argc()-2 { usage(); }
        return i+1;
      }
      if is(path,n,"-j") {
        i=i+1;
        if i==argc()-1 { usage(); }
        let width=arg(i,path);
        try let k=parse64(path,0,width) else { usage(); return 0; }
        if k<1 || k>16 { usage(); }
        jobs=k;
      } else { option(n); }
      i=i+1;
    }
    if i>=argc() || arg(i,path)==0 || path[0]==45 { usage(); }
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

  # The parent counts directories and ordinary files until a split.
  # On the first directory with hard links it delegates those links to
  # worker zero. This costs one extra pass over at most one directory.
  proc account() {
    if info[1]<=1 || bit(info[0],61440)==16384 {
      if linksOnly==0 { total=total+sizeOfEntry(); }
      return 0;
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
        if directory && (linksOnly!=0 || (apparent!=0 && stay==0)) {
          if findbyte(block,at,width,47)!=last { return 1; }
        } else {
          try childdisk(fd,block,at,width,info) else { return 1; }
          directory=bit(info[0],61440)==16384;
          if stay!=0 && dev()!=device { directory=false; }
          else { account(); }
        }
        if directory && linksOnly==0 {
          if n+width>4095 { return 1; }
          copybytes(path,n,block,at,width);
          if push(n+width)!=0 { return 1; }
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

  proc main() {
    let operand=parse();
    var root=arg(operand,path);
    if root<1 || root>4095 { usage(); }
    copybytes(label,0,path,0,root);
    let length=root;
    while root>1 && path[root-1]==47 { root=root-1; }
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
    let amount=initial+rest;
    var count=amount/unit;
    if amount%unit!=0 { count=count+1; }
    number(1,count);
    byte(1,9);
    write(1,label,0,length);
    byte(1,10);
    return 0;
  }
}
