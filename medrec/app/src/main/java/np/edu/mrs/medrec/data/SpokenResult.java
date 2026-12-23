package np.edu.mrs.medrec.data;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * A scan result as someone would say it, one sentence per item:
 *
 * <blockquote>The medicine you scanned is Ibuprofen. It is commonly used as a pain
 * reliever or fever reducer. However, do not use it if you have ever had an
 * allergic reaction to any other pain reliever or fever reducer, or right before or
 * after heart surgery.</blockquote>
 *
 * Only the joining words are ours. What the label says is never left out.
 */
public final class SpokenResult {
    /** A purpose that reads on from "used", such as "for the relief of pain". */
    private static final Pattern READS_ON_FROM_USED = Pattern.compile("^(for|to|as)\\b.*");
    /** A purpose that names an effect, so "used as a ..." would not be English. */
    private static final Pattern NAMES_AN_EFFECT = Pattern.compile(
            "^(temporar|reliev|help|treat|provid|prevent|reduc|aids |use).*|.*\\brelief$");
    private static final int LONGEST_NAME_OF_A_KIND = 60;

    /** What can follow "do not use it"; anything else follows "do not use". */
    private static final Pattern FOLLOWS_IT = Pattern.compile(
            "^(if|with|for|on|in|when|while|unless|until|during|after|before|more|longer|right"
                    + "|at|as|to|together|near|over|by)\\b.*", Pattern.DOTALL);

    /**
     * Labels list these as separate points, but openFDA runs the points together,
     * which would tie one to the end of the point before it.
     */
    private static final Pattern RUN_ON_POINT = Pattern.compile(
            "(?<=[a-z0-9)])(?<!\\bor)(?<!\\band)(?<!\\btogether)(?<!\\balong)\\s+"
                    + "(?=with any other drug containing\\b"
                    + "|right before or after heart surgery\\b"
                    + "|if you are now taking a prescription monoamine\\b)");
    private static final Pattern SLASH = Pattern.compile("(?<=[a-z]{3})\\s*/\\s*(?=[a-z]{3})");
    private static final Pattern SENTENCE_END = Pattern.compile("(?<=[a-z)][.!?])\\s+");

    private SpokenResult() {}

    public static List<String> sentences(ScanResult result) {
        List<Medicine> medicines = result.medicines();
        List<String> sentences = new ArrayList<>();
        if (medicines.size() == 1) {
            sentences.add("The medicine you scanned is " + medicines.get(0).genericName() + ".");
            describe(medicines.get(0), "It", sentences);
        } else {
            sentences.add("You scanned " + medicines.size() + " medicines: " + names(medicines) + ".");
            for (Medicine medicine : medicines) {
                describe(medicine, medicine.genericName(), sentences);
            }
        }
        return sentences;
    }

    private static String names(List<Medicine> medicines) {
        StringBuilder names = new StringBuilder();
        for (int i = 0; i < medicines.size(); i++) {
            if (i > 0) names.append(i == medicines.size() - 1 ? " and " : ", ");
            names.append(medicines.get(i).genericName());
        }
        return names.toString();
    }

    private static void describe(Medicine medicine, String subject, List<String> sentences) {
        if (medicine.hasPurpose()) {
            sentences.add(purpose(subject, plain(medicine.purposeText())));
        }
        if (medicine.hasWarning()) {
            // "It" needs a medicine to refer to.
            String object = medicine.hasPurpose() || subject.equals("It") ? "it" : subject;
            sentences.addAll(split(warning(medicine, object)));
        }
        if (!medicine.hasPurpose() && !medicine.hasWarning()) {
            sentences.add("There are no label details for " + (subject.equals("It") ? "it" : subject)
                    + ".");
        }
    }

    private static String purpose(String subject, String purpose) {
        if (READS_ON_FROM_USED.matcher(purpose).matches()) {
            return finished(subject + " is commonly used " + purpose);
        }
        if (purpose.length() > LONGEST_NAME_OF_A_KIND
                || NAMES_AN_EFFECT.matcher(purpose).matches()) {
            String owner = subject.equals("It") ? "Its" : subject + "'s";
            return finished(owner + " purpose, according to the label, is: " + purpose);
        }
        String article = "aeiou".indexOf(purpose.charAt(0)) >= 0 ? "an " : "a ";
        return finished(subject + " is commonly used as " + article + purpose);
    }

    private static String warning(Medicine medicine, String object) {
        if (medicine.doNotUse().isEmpty()) {
            return finished("However, the label has this warning. " + medicine.warning().trim());
        }
        String rest = RUN_ON_POINT.matcher(plain(medicine.doNotUse())).replaceAll(", or ");
        String use = FOLLOWS_IT.matcher(rest).matches() ? "use " + object + " " : "use ";
        return finished("However, do not " + use + rest);
    }

    /** Ready to continue a sentence: no bullet, small first letter, "or" for a slash. */
    private static String plain(String text) {
        String words = text.replaceFirst("^[^\\p{L}\\p{N}]+", "").replace("and/or", "or");
        words = SLASH.matcher(words).replaceAll(" or ");
        boolean isAcronym = words.length() > 1 && Character.isUpperCase(words.charAt(1));
        return words.isEmpty() || isAcronym
                ? words
                : words.substring(0, 1).toLowerCase(Locale.ROOT) + words.substring(1);
    }

    private static String finished(String sentence) {
        String trimmed = sentence.trim();
        return trimmed.matches("(?s).*[.!?]$") ? trimmed : trimmed + ".";
    }

    private static List<String> split(String text) {
        List<String> sentences = new ArrayList<>();
        Matcher end = SENTENCE_END.matcher(text);
        int start = 0;
        while (end.find()) {
            sentences.add(capitalised(text.substring(start, end.start())));
            start = end.end();
        }
        sentences.add(capitalised(text.substring(start)));
        return sentences;
    }

    private static String capitalised(String text) {
        return text.substring(0, 1).toUpperCase(Locale.ROOT) + text.substring(1);
    }
}
