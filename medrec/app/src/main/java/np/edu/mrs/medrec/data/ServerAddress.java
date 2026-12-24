package np.edu.mrs.medrec.data;

import android.content.Context;
import android.content.SharedPreferences;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import np.edu.mrs.medrec.BuildConfig;

/** The backend's address as typed in the app, or the built-in one. Kept after the app is closed. */
public final class ServerAddress {
    private static final String KEY = "address";
    private static final Pattern ADDRESS = Pattern.compile(
            "(?:(https?)://)?([a-z0-9.-]+)(?::([0-9]{1,5}))?/*", Pattern.CASE_INSENSITIVE);
    private static final Pattern DIGITS_AND_DOTS = Pattern.compile("[0-9.]+");
    private static final String BYTE = "(25[0-5]|2[0-4][0-9]|[01]?[0-9]?[0-9])";
    private static final Pattern IPV4 = Pattern.compile("(" + BYTE + "\\.){3}" + BYTE);

    private final SharedPreferences preferences;

    public ServerAddress(Context context) {
        this(context.getSharedPreferences("server", Context.MODE_PRIVATE));
    }

    public ServerAddress(SharedPreferences preferences) {
        this.preferences = preferences;
    }

    /** What was typed last time, or empty. */
    public String typed() {
        return preferences.getString(KEY, "");
    }

    /**
     * Keeps an address for the next scan. An empty one returns to the built-in address.
     *
     * @return false, with nothing changed, if it is not an address.
     */
    public boolean save(String typed) {
        String address = typed.trim();
        if (!address.isEmpty() && parse(address) == null) return false;
        preferences.edit().putString(KEY, address).apply();
        return true;
    }

    /** Root of the backend, without a trailing slash. */
    public String baseUrl() {
        String baseUrl = parse(typed());
        return baseUrl == null ? BuildConfig.MRS_BASE_URL : baseUrl;
    }

    /** The base URL for a typed address, or null if it is not one. */
    static String parse(String typed) {
        Matcher address = ADDRESS.matcher(typed.trim());
        if (!address.matches()) return null;
        String host = address.group(2);
        if (!isHost(host)) return null;

        boolean isHttps = "https".equalsIgnoreCase(address.group(1));
        String baseUrl = (isHttps ? "https://" : "http://") + host;
        if (address.group(3) == null) return isHttps ? baseUrl : baseUrl + ":8000";
        int port = Integer.parseInt(address.group(3));
        return port >= 1 && port <= 65535 ? baseUrl + ":" + port : null;
    }

    private static boolean isHost(String host) {
        if (DIGITS_AND_DOTS.matcher(host).matches()) return IPV4.matcher(host).matches();
        return host.contains(".") || host.equalsIgnoreCase("localhost");
    }
}
