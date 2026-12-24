// File: Connection.java
import java.util.concurrent.TimeoutException;

/** The connection from the shop to the server. If no reply comes in time, there is a TimeoutException. */
public interface Connection {
    Reply send(Request request) throws TimeoutException;
}
