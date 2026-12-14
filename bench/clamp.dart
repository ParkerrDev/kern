void main(List<String> args) {
  print(int.parse(args.single).clamp(0, 100));
}
