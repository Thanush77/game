import java.io.BufferedReader;
import java.io.FileReader;

/** Loads an unchanged APK through ART's normal class loader without starting Android UI. */
public final class HallowAppAotLoadFixture {
    public static void main(String[] args) throws Exception {
        if (args.length != 3) throw new IllegalArgumentException("APK, class and OAT name required");
        ClassLoader boot = ClassLoader.getSystemClassLoader().getParent();
        Class<?> pathLoader = Class.forName("dalvik.system.PathClassLoader");
        ClassLoader loader = (ClassLoader) pathLoader
            .getConstructor(String.class, ClassLoader.class).newInstance(args[0], boot);
        Class<?> target = Class.forName(args[1], false, loader);
        if (target.getClassLoader() != loader || target.getDeclaredMethods().length == 0) {
            throw new AssertionError("Original APK class was not resolved by its own loader");
        }
        boolean executableMapping = false;
        try (BufferedReader maps = new BufferedReader(new FileReader("/proc/self/maps"))) {
            String line;
            while ((line = maps.readLine()) != null) {
                String[] fields = line.trim().split("\\s+", 6);
                if (fields.length == 6 && fields[1].equals("r-xp") && fields[5].endsWith(args[2])) {
                    executableMapping = true;
                    System.out.println("HALLOW_APP_OAT_MAPPING " + line);
                }
            }
        }
        if (!executableMapping) throw new AssertionError("ART did not map the prepared app OAT executable");
        System.out.println("HALLOW_APP_OAT_LOAD_PASS class=" + target.getName());
    }
}
