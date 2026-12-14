I32 Main(I32 argc, U8 **argv)
{
  I64 a = Atoi(argv[1]), b = Atoi(argv[2]), c = Atoi(argv[3]);
  if (a > b) { I64 t = a; a = b; b = t; }
  if (b > c) b = c;
  if (a > b) b = a;
  "%d\n", b;
  return 0;
}
