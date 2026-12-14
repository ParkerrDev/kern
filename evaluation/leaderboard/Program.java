class Program {
    public static void main(String[] args) throws Exception {
        int mode = Integer.parseInt(args[0]);
        int seed = Integer.parseInt(args[1]);
        long sum = 0;
        if (mode == 0) sum = seed;
        if (mode == 1) {
            sum = seed;
            for (int i = 0; i < 3000000; i++) sum = sum * 48271 % 2147483647;
        }
        if (mode == 2) {
            for (int i = 1; i <= 150000; i++) {
                int a = i + seed, b = 360360;
                while (b != 0) {
                    int r = a % b;
                    a = b;
                    b = r;
                }
                sum += a;
            }
        }
        if (mode == 3) {
            int n = 1000000 + seed;
            byte[] data = new byte[n+1];
            for (long i = 2; i <= n; i++) {
                if (data[(int)i] != 0) continue;
                sum++;
                for (long j = i*i; j <= n; j += i) data[(int)j] = 1;
            }
        }
        if (mode == 4) {
            byte[] data = System.in.readNBytes(1048576);
            if (data.length != 1048576) System.exit(1);
            int prev = seed;
            for (byte v : data) {
                int current = v & 255;
                sum += Math.abs(current - prev);
                prev = current;
            }
        }
        System.out.println(sum);
    }
}
