// Authored compiler/runtime control. It contains no game or Android app code.
public final class HallowAotFixture {
    private static int mix(int value) {
        return Integer.rotateLeft(value * 0x45d9f3b, 7) ^ (value >>> 3);
    }

    public static void main(String[] args) throws Exception {
        if (mix(0) != 0 || mix(1) != 0x2ecf9d82 || mix(-1) != 0xcecf9d02) {
            throw new AssertionError("compiled integer semantics");
        }
        int[] values = {1, -3, 7, Integer.MAX_VALUE, Integer.MIN_VALUE};
        long total = 0;
        for (int value : values) {
            total += (long) value * value;
        }
        if (total != 9223372032559808572L) {
            throw new AssertionError("compiled long/array semantics");
        }
        if (args.length == 1 && args[0].equals("require-oat-mapping")) {
            boolean executable = false;
            try (java.io.BufferedReader reader = new java.io.BufferedReader(
                    new java.io.FileReader("/proc/self/maps"))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    if (line.contains("/hallow/oat/arm64/fixture.odex") && line.contains("r-xp")) {
                        executable = true;
                    }
                }
            }
            if (!executable) {
                throw new AssertionError("generated OAT has no executable mapping");
            }
            System.out.println("HALLOW_ANDROID_AOT_MAPPING_PRESENT");
        }
        System.out.println("HALLOW_ANDROID_AOT_FIXTURE_PASS checks=4");
    }
}
