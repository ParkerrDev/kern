# One stripe handles 64 pattern bytes. Pay once per stripe and text byte.
fn stripes(m)
  ens if m<0 || m>1024 { out==-1 }
      else { out>=0 && out<=16 && 64*out>=m && 64*out<m+64 } =
  if m<0 || m>1024 { -1 } else { (m+63)/64 }

# Give each unordered pair to the cheaper orientation. Ties stay in input order.
fn owns(i,j,a,b):bool = i!=j && (a<b || a==b && i<j)
law unique(i,j,a,b) req i!=j = owns(i,j,a,b)!=owns(j,i,b,a)
never self_pair(i,a,b) = owns(i,i,a,b)
never expensive(i,j,a,b) = owns(i,j,a,b) && a>b
law ties(i,j,a) = owns(i,j,a,a)==(i<j)

# Column j stores j entries, one for each earlier argument.
fn pair_slot(i,j)
  ens out>=-1 && out<8128 =
  if i<0 || i>=128 || j<0 || j>=128 || i==j { -1 }
  else { if i<j { j*(j-1)/2+i } else { i*(i-1)/2+j } }
law symmetric(i,j) = pair_slot(i,j)==pair_slot(j,i)
law valid_slot(i,j) req i>=0 && i<128 && j>=0 && j<128 && i!=j =
  pair_slot(i,j)>=0 && pair_slot(i,j)<8128
never collision(i,j,k,l) req i>=0 && i<j && j<128 && k>=0 && k<l && l<128 =
  pair_slot(i,j)==pair_slot(k,l) && (i!=k || j!=l)

layout Distance { value:u16 }

# Each block encodes 64 columns. The two row arrays carry the sign of
# the distance change at the right edge of the preceding block.
task {
  buf pattern[1024];
  buf text[1024];
  buf results[8192];
  words lengths[128];
  words blocks[128];
  buf scores:Distance[8128];
  words masks:u64[4096];
  words rise:u64[1024];
  words fall:u64[1024];

  proc prepare(m) {
    var k=0;
    while k<len(masks) {
      masks[k]=0u;
      k=k+1;
    }
    var i=0;
    while i<m {
      let slot=(i/64)*256+pattern[i];
      masks[slot]=bor(masks[slot],shl(1u,i%64));
      i=i+1;
    }
    return 0;
  }

  proc stripe(base,top,n) {
    var pv=bnot(0u);
    var mv=0u;
    var j=0;
    while j<n {
      let down=fall[j];
      let equal=masks[base+text[j]];
      let vertical=bor(equal,mv);
      let seed=bor(equal,down);
      let horizontal=bor(bxor(wrap_add(bit(seed,pv),pv),pv),seed);
      let plus=bor(mv,bnot(bor(horizontal,pv)));
      let minus=bit(pv,horizontal);
      let p=bor(wrap_add(plus,plus),rise[j]);
      let q=bor(wrap_add(minus,minus),down);
      pv=bor(q,bnot(bor(vertical,p)));
      mv=bit(p,vertical);
      rise[j]=bit(shr(plus,top),1u);
      fall[j]=bit(shr(minus,top),1u);
      j=j+1;
    }
    return 0;
  }

  proc distance(m,n) {
    var j=0;
    while j<n {
      rise[j]=1u;
      fall[j]=0u;
      j=j+1;
    }
    var i=0;
    while i<m {
      var top=63;
      if m-i<64 { top=m-i-1; }
      stripe((i/64)*256,top,n);
      i=i+64;
    }
    var score=m;
    j=0;
    while j<n {
      score=score+i64(rise[j])-i64(fall[j]);
      j=j+1;
    }
    return score;
  }

  # Process every selected comparison against one precomputed mask.
  proc compare(count) {
    var i=0;
    while i<count {
      let m=arg(i+1,pattern);
      prepare(m);
      var j=0;
      while j<count {
        let n=lengths[j];
        if owns(i,j,blocks[i]*n,blocks[j]*m) {
          let width=arg(j+1,text);
          scores[pair_slot(i,j)].value=distance(m,width);
        }
        j=j+1;
      }
      i=i+1;
    }
    return 0;
  }

  proc main() {
    if argc()>129 { return 2; }
    let count=argc()-1;
    var i=0;
    while i<count {
      let m=arg(i+1,pattern);
      lengths[i]=m;
      blocks[i]=stripes(m);
      i=i+1;
    }
    compare(count);
    var pos=0;
    i=0;
    while i<count {
      var j=i+1;
      while j<count {
        if len(results)-pos<21 {
          write(1,results,0,pos);
          pos=0;
        }
        pos=putnum(results,pos,scores[pair_slot(i,j)].value);
        results[pos]=10;
        pos=pos+1;
        j=j+1;
      }
      i=i+1;
    }
    if pos>0 { write(1,results,0,pos); }
    return 0;
  }
}
