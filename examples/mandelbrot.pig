# Escape-time plot with the GoAWK grid, palette and update order.
task {
  buf palette[9];
  buf row[16385];
  buf text[32];

  proc dimension(index) {
    let n=arg(index,text);
    try let size=parse64(text,0,n) else { fail("expected a dimension"); }
    if size<1 || size>=len(row) { fail("dimension out of range"); }
    return size;
  }

  proc shade(x:f64,y:f64) {
    var a=f64(0);
    var b=f64(0);
    var i=0;
    while i<32 {
      let prev=a;
      a=a*a-b*b+x;
      b=f64(2)*prev*b+y;
      if a*a+b*b>f64(4) { return i/4; }
      i=i+1;
    }
    return 8;
  }

  proc main() {
    var width=600;
    var height=300;
    if argc()==3 {
      width=dimension(1);
      height=dimension(2);
    } else { if argc()!=1 { fail("expected width and height"); } }
    if put(palette,0,".-+*%#$@ ")!=len(palette) { return 2; }
    row[width]=10;
    let left=f64(-21)/f64(10);
    let bottom=f64(-12)/f64(10);
    let dx=(f64(6)/f64(10)-left)/f64(width);
    let dy=(-bottom-bottom)/f64(height);
    var y=bottom;
    var r=0;
    while r<height {
      var x=left;
      var c=0;
      while c<width {
        row[c]=palette[shade(x,y)];
        x=x+dx;
        c=c+1;
      }
      write(1,row,0,width+1);
      y=y+dy;
      r=r+1;
    }
    return 0;
  }
}
