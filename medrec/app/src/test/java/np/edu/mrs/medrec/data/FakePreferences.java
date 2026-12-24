package np.edu.mrs.medrec.data;

import android.content.SharedPreferences;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

/** Preferences in memory, with only what {@link ServerAddress} uses. */
public final class FakePreferences implements SharedPreferences, SharedPreferences.Editor {
    private final Map<String, String> values = new HashMap<>();

    @Override public String getString(String key, String missing) {
        return values.getOrDefault(key, missing);
    }

    @Override public Editor edit() { return this; }

    @Override public Editor putString(String key, String value) {
        values.put(key, value);
        return this;
    }

    @Override public void apply() { }

    @Override public Map<String, ?> getAll() { throw unused(); }
    @Override public Set<String> getStringSet(String key, Set<String> value) { throw unused(); }
    @Override public int getInt(String key, int value) { throw unused(); }
    @Override public long getLong(String key, long value) { throw unused(); }
    @Override public float getFloat(String key, float value) { throw unused(); }
    @Override public boolean getBoolean(String key, boolean value) { throw unused(); }
    @Override public boolean contains(String key) { throw unused(); }
    @Override public void registerOnSharedPreferenceChangeListener(
            OnSharedPreferenceChangeListener listener) { throw unused(); }
    @Override public void unregisterOnSharedPreferenceChangeListener(
            OnSharedPreferenceChangeListener listener) { throw unused(); }
    @Override public Editor putStringSet(String key, Set<String> value) { throw unused(); }
    @Override public Editor putInt(String key, int value) { throw unused(); }
    @Override public Editor putLong(String key, long value) { throw unused(); }
    @Override public Editor putFloat(String key, float value) { throw unused(); }
    @Override public Editor putBoolean(String key, boolean value) { throw unused(); }
    @Override public Editor remove(String key) { throw unused(); }
    @Override public Editor clear() { throw unused(); }
    @Override public boolean commit() { throw unused(); }

    private static UnsupportedOperationException unused() {
        return new UnsupportedOperationException();
    }
}
