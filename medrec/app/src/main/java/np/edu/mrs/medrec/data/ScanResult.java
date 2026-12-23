package np.edu.mrs.medrec.data;

import java.util.ArrayList;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;

/** Everything recognised in a single photo. */
public record ScanResult(List<Medicine> medicines) {

    /**
     * Zips the backend's three parallel fields into one medicine each:
     *
     * <pre>{@code
     * {
     *   "genericName": "Ibuprofen, Aspirin",
     *   "purpose":     ["Pain reliever", "Fever reducer"],
     *   "do_not_use":  ["If allergic to NSAIDs", "Stomach ulcers"]
     * }
     * }</pre>
     *
     * A short, missing or wrongly-typed field gives blank text rather than an
     * exception: an empty section is better than a crash mid-scan.
     */
    static ScanResult fromJson(JSONObject json) {
        List<String> names = new ArrayList<>();
        if (json.opt("genericName") instanceof String joined) {
            for (String name : joined.split(",")) {
                if (!name.isBlank()) names.add(name.trim());
            }
        }
        List<String> purposes = strings(json.opt("purpose"));
        List<String> warnings = strings(json.opt("do_not_use"));

        // Trust whichever field describes the most medicines, so a name list
        // that failed to split still surfaces every purpose sent.
        int count = Math.max(names.size(), Math.max(purposes.size(), warnings.size()));

        List<Medicine> medicines = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            String name = at(names, i);
            String purpose = at(purposes, i);
            String warning = at(warnings, i);
            if (name.isEmpty() && purpose.isEmpty() && warning.isEmpty()) continue;
            medicines.add(
                    new Medicine(name.isEmpty() ? "Unnamed medicine" : name, purpose, warning));
        }
        return new ScanResult(List.copyOf(medicines));
    }

    private static String at(List<String> items, int index) {
        return index < items.size() ? items.get(index) : "";
    }

    private static List<String> strings(Object value) {
        List<String> items = new ArrayList<>();
        if (value instanceof JSONArray array) {
            for (int i = 0; i < array.length(); i++) {
                items.add(array.isNull(i) ? "" : array.opt(i).toString().trim());
            }
        }
        return items;
    }
}
