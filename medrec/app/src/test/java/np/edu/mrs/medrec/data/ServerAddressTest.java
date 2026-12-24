package np.edu.mrs.medrec.data;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import java.util.List;
import np.edu.mrs.medrec.BuildConfig;
import org.junit.Test;

public class ServerAddressTest {
    private final FakePreferences preferences = new FakePreferences();
    private final ServerAddress address = new ServerAddress(preferences);

    @Test
    public void addressesBecomeBaseUrls() {
        assertEquals("http://192.168.1.5:8000", ServerAddress.parse("192.168.1.5"));
        assertEquals("http://192.168.1.5:8001", ServerAddress.parse(" 192.168.1.5:8001/ "));
        assertEquals("http://192.168.1.5:8000", ServerAddress.parse("HTTP://192.168.1.5"));
        assertEquals("http://localhost:8000", ServerAddress.parse("localhost"));
        assertEquals("http://laptop.local:8002", ServerAddress.parse("laptop.local:8002"));
        assertEquals("https://example.com", ServerAddress.parse("https://example.com"));
    }

    @Test
    public void anythingElseIsRefused() {
        for (String typed : List.of(
                "192.168.1", "192.168.1.300", "192.168.1.5:0", "192.168.1.5:70000", "laptop",
                "192.168.1.5/api", "192.168 .1.5", "ftp://192.168.1.5",
                "", "http://", "192.168.1.5:", "192.168.1.5?a=b", "me@192.168.1.5",
                "192.168.1.5.6", "lap_top.local")) {
            assertNull(typed, ServerAddress.parse(typed));
        }
    }

    @Test
    public void theTypedTextIsKeptForTheNextStart() {
        assertEquals("", address.typed());

        assertTrue(address.save("laptop.local"));

        ServerAddress afterRestart = new ServerAddress(preferences);
        assertEquals("laptop.local", afterRestart.typed());
        assertEquals("http://laptop.local:8000", afterRestart.baseUrl());
    }

    @Test
    public void aRefusedAddressChangesNothing() {
        address.save("192.168.1.5");

        assertFalse(address.save("laptop"));

        assertEquals("192.168.1.5", address.typed());
    }

    @Test
    public void anEmptyAddressReturnsToTheBuiltInOne() {
        assertEquals(BuildConfig.MRS_BASE_URL, address.baseUrl());
        address.save("192.168.1.5");

        assertTrue(address.save("  "));

        assertEquals("", address.typed());
        assertEquals(BuildConfig.MRS_BASE_URL, address.baseUrl());
    }
}
