task {
  proc progression(n) {
    var i=0;
    var sum=0;
    while i<n {
      sum=sum+i*2;
      i=i+1;
    }
    return sum;
  }
  proc main() {
    number(1,progression(10000000));
    byte(1,10);
    return 0;
  }
}
