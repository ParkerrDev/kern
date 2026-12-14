import std;
void main(string[] args) {
    writeln(args[1].to!long.clamp(0, 100));
}
