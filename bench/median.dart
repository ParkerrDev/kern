void main(List<String> args) {
  print((args.map(int.parse).toList()..sort())[1]);
}
