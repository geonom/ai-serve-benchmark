// File: Prices.java
/** Prices for patisseries. Price list: 12 cakes or more in one order, 4 % volume discount; 24 cakes or more, 8 %. */
public class Prices {
    public static int discountPercent(int quantity) {
        if (quantity >= 24) {
            return 8;
        }
        if (quantity >= 12) {
            return 4;
        }
        return 0;
    }

    /** The net amount of an order in pence after volume discount; the discount rounded to whole pence, from half a penny upwards. */
    public static long netPence(int quantity, long unitPricePence) {
        long gross = quantity * unitPricePence;
        long discount = (gross * discountPercent(quantity) + 50) / 100;
        return gross - discount;
    }
}
