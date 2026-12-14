void main(List<String> args) {
  final [a, b, c] = args.map(int.parse).toList();
  print(a <= b && b <= c ? 1 : 0);
}
