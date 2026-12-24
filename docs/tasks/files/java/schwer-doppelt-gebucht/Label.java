// File: Label.java
import java.time.LocalDate;

/** A cake's label. */
public class Label {
    /** The last day of shelf life: a cake keeps for `days` days, the production day counts as the first day. */
    public static LocalDate bestBefore(LocalDate produced, int days) {
        return produced.plusDays(days - 1);
    }
}
