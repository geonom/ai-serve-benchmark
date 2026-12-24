// File: Flavour.java
import java.util.Locale;

/** Flavour names as people write them, turned into a key: no spaces at either end, all in lower case. */
public class Flavour {
    public static String key(String name) {
        return name.trim().toLowerCase(Locale.ROOT);
    }
}
