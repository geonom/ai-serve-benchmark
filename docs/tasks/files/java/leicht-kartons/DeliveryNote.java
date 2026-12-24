// File: DeliveryNote.java
/** The delivery note the driver takes along. */
public class DeliveryNote {
    /** An amount in pence as it appears on the delivery note: the pound sign, pounds, a point, two digits of pence. */
    public static String amount(long pence) {
        return "£" + (pence / 100) + "." + String.format("%02d", pence % 100);
    }

    public static String line(String flavour, int quantity, long unitPricePence) {
        return quantity + " x " + flavour + " at " + amount(unitPricePence) + " = " + amount(quantity * unitPricePence)
                + " (" + Warehouse.boxes(quantity) + " box" + (Warehouse.boxes(quantity) == 1 ? "" : "es") + ")";
    }
}
