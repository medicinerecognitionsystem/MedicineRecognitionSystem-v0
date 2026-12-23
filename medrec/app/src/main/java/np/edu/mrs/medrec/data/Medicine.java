package np.edu.mrs.medrec.data;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** One medicine recognised on a package. Blank fields mean the label had none. */
public record Medicine(String genericName, String purpose, String warning) {
    private static final Pattern LEADING_PURPOSE =
            Pattern.compile("^\\s*purposes?\\b[\\s:]*", Pattern.CASE_INSENSITIVE);
    private static final Pattern LEADING_DO_NOT_USE =
            Pattern.compile("^\\s*do not use\\b[\\s:]*", Pattern.CASE_INSENSITIVE);

    public boolean hasPurpose() {
        return !purpose.isBlank();
    }

    public boolean hasWarning() {
        return !warning.isBlank();
    }

    /** The purpose without the word "Purpose" that labels open it with. */
    public String purposeText() {
        return capitalised(LEADING_PURPOSE.matcher(purpose).replaceFirst(""));
    }

    /** "Do not use" when the label opens with it, so the text need not repeat it. */
    public String warningTitle() {
        return doNotUse().isEmpty() ? "Warning" : "Do not use";
    }

    public String warningText() {
        String rest = doNotUse();
        return rest.isEmpty() ? warning : rest;
    }

    /** What follows an opening "Do not use", or nothing. */
    String doNotUse() {
        Matcher opening = LEADING_DO_NOT_USE.matcher(warning);
        return opening.find() ? capitalised(warning.substring(opening.end())) : "";
    }

    private static String capitalised(String text) {
        String trimmed = text.trim();
        return trimmed.isEmpty()
                ? trimmed
                : Character.toUpperCase(trimmed.charAt(0)) + trimmed.substring(1);
    }
}
