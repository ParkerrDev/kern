I32 Main(I32 argc, U8 **argv)
{
  I64 x = Atoi(argv[1]);
  if (x < 0) x = 0;
  if (x > 100) x = 100;
  "%d\n", x;
  return 0;
}
