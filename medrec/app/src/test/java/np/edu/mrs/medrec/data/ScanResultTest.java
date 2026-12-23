package np.edu.mrs.medrec.data;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;

import java.util.List;
import org.json.JSONObject;
import org.junit.Test;

public class ScanResultTest {
    private static List<Medicine> parse(String json) throws Exception {
        return ScanResult.fromJson(new JSONObject(json)).medicines();
    }

    private static Medicine purpose(String text) {
        return new Medicine("X", text, "");
    }

    private static Medicine warning(String text) {
        return new Medicine("X", "", text);
    }

    @Test
    public void splitsJoinedNamesAndTrimsThem() throws Exception {
        assertEquals(
                List.of(
                        new Medicine("Ibuprofen", "Pain reliever", "NSAID allergy"),
                        new Medicine("Aspirin", "Fever reducer", "Stomach ulcers")),
                parse("""
                        {"genericName": "  Ibuprofen ,  Aspirin ",
                         "purpose": ["Pain reliever", "Fever reducer"],
                         "do_not_use": ["NSAID allergy", "Stomach ulcers"]}"""));
    }

    @Test
    public void emptyMissingAndWronglyTypedFieldsGiveNoMedicines() throws Exception {
        for (String json : List.of(
                "{\"genericName\": \"\", \"purpose\": [], \"do_not_use\": []}",
                "{}",
                "{\"genericName\": 42, \"purpose\": \"text\", \"do_not_use\": null}")) {
            assertEquals(json, List.of(), parse(json));
        }
    }

    @Test
    public void fewerPurposesThanNamesLeavesTheSectionBlank() throws Exception {
        List<Medicine> medicines =
                parse("{\"genericName\": \"Ibuprofen, Aspirin\", \"purpose\": [\"Pain\"]}");

        assertEquals(2, medicines.size());
        assertFalse(medicines.get(1).hasPurpose());
    }

    @Test
    public void morePurposesThanNamesStillSurfacesEveryPurpose() throws Exception {
        assertEquals(
                new Medicine("Unnamed medicine", "Fever", ""),
                parse("{\"genericName\": \"Ibuprofen\", \"purpose\": [\"Pain\", \"Fever\"]}").get(1));
    }

    @Test
    public void entriesWithNothingInThemAreDropped() throws Exception {
        assertEquals(1, parse("""
                {"genericName": "Ibuprofen", "purpose": ["Pain", "", ""],
                 "do_not_use": ["", "", ""]}""").size());
    }

    @Test
    public void nullListItemsBecomeBlank() throws Exception {
        assertEquals(
                List.of(new Medicine("Ibuprofen", "", "Ulcers")),
                parse("""
                        {"genericName": "Ibuprofen", "purpose": [null],
                         "do_not_use": ["Ulcers"]}"""));
    }

    @Test
    public void thePurposeDropsItsOwnLabel() {
        assertEquals(
                "Pain reliever/fever reducer",
                purpose("Purpose pain reliever/fever reducer").purposeText());
        assertEquals("Antacid", purpose("Purposes: antacid").purposeText());
        assertEquals("Pain reliever", purpose("Pain reliever").purposeText());
        assertEquals("", purpose("").purposeText());
    }

    @Test
    public void doNotUseMovesFromTheTextToTheTitle() {
        Medicine medicine = warning("Do not use if you have ever had an allergic reaction");

        assertEquals("Do not use", medicine.warningTitle());
        assertEquals("If you have ever had an allergic reaction", medicine.warningText());
    }

    @Test
    public void anyOtherWarningIsUntouched() {
        for (String text : List.of("Liver warning: contains acetaminophen", "Do not use")) {
            assertEquals("Warning", warning(text).warningTitle());
            assertEquals(text, warning(text).warningText());
        }
    }
}
