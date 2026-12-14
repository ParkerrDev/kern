import std;
void main(string[] args) {
    writeln(args[1..$].map!(to!int).array.sort[1]);
}
