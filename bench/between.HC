I32 Main(I32 argc, U8 **argv)
{
  I64 a = Atoi(argv[1]), b = Atoi(argv[2]), c = Atoi(argv[3]);
  "%d\n", a <= b && b <= c;
  return 0;
}
