package np.edu.mrs.medrec.data;

import static org.junit.Assert.assertEquals;

import java.util.Arrays;
import java.util.List;
import org.junit.Test;

/** The label texts are what openFDA answered on 2026-12-22, unless noted. */
public class SpokenResultTest {
    private static final Medicine CAFFEINE = new Medicine(
            "Caffeine",
            "Purpose alertness aid",
            "Do not use for children under 12 years of age as a substitute for sleep");

    private static String spoken(Medicine... medicines) {
        return String.join(" ", SpokenResult.sentences(new ScanResult(Arrays.asList(medicines))));
    }

    private static String purpose(String purpose) {
        return SpokenResult.sentences(new ScanResult(List.of(new Medicine("X", purpose, "")))).get(1);
    }

    private static String warning(String warning) {
        return SpokenResult.sentences(new ScanResult(List.of(new Medicine("X", "", warning)))).get(1);
    }

    @Test
    public void readsAsAParagraph() {
        assertEquals(
                "The medicine you scanned is Ibuprofen. "
                        + "It is commonly used as a pain reliever or fever reducer. "
                        + "However, do not use it if you have ever had an allergic reaction to any "
                        + "other pain reliever or fever reducer, or right before or after heart "
                        + "surgery.",
                spoken(new Medicine(
                        "Ibuprofen",
                        "Purpose pain reliever/fever reducer",
                        "Do not use if you have ever had an allergic reaction to any other pain "
                                + "reliever/fever reducer right before or after heart surgery")));
    }

    @Test
    public void separatesPointsThatRanTogetherAndLaterSentences() {
        assertEquals(
                List.of(
                        "The medicine you scanned is Paracetamol.",
                        "However, do not use it if you are allergic to paracetamol or any of the "
                                + "inactive ingredients in this product, or with any other drug "
                                + "containing paracetamol (prescription or nonprescription).",
                        "If you are not sure whether a drug contains paracetamol, ask a doctor or "
                                + "pharmacist."),
                SpokenResult.sentences(new ScanResult(List.of(new Medicine(
                        "Paracetamol",
                        "",
                        "Do not use if you are allergic to paracetamol or any of the inactive "
                                + "ingredients in this product with any other drug containing "
                                + "paracetamol (prescription or nonprescription). if you are not "
                                + "sure whether a drug contains paracetamol, ask a doctor or "
                                + "pharmacist.")))));
    }

    @Test
    public void severalMedicinesAreNamedFirstAndThenDescribedByName() {
        assertEquals(
                "You scanned 2 medicines: Aspirin and Caffeine. "
                        + "There are no label details for Aspirin. "
                        + "Caffeine is commonly used as an alertness aid. "
                        + "However, do not use it for children under 12 years of age as a "
                        + "substitute for sleep.",
                spoken(new Medicine("Aspirin", "", ""), CAFFEINE));
    }

    @Test
    public void purposesThatAreNotAKindOfMedicineStillReadAsEnglish() {
        assertEquals("It is commonly used for the relief of pain.", purpose("For the relief of pain"));
        assertEquals("Its purpose, according to the label, is: pain relief.", purpose("Pain relief"));
    }

    @Test
    public void warningsKeepTheirWords() {
        assertEquals("However, do not use this product on wounds.",
                warning("Do not use this product on wounds"));
        assertEquals("However, do not use it together with any other drug containing aspirin.",
                warning("Do not use together with any other drug containing aspirin"));
        assertEquals("The medicine you scanned is X. However, the label has this warning. "
                        + "Liver damage may occur.",
                spoken(new Medicine("X", "", "Liver damage may occur")));
    }
}
