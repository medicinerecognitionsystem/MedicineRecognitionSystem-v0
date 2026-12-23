package np.edu.mrs.medrec.ui;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public class ViewfinderViewTest {
    @Test
    public void theWindowFitsInsideAnyPreviewAndIsWiderThanTall() {
        for (float[] size : new float[][] {{390, 844}, {844, 390}, {800, 1280}}) {
            float width = ViewfinderView.windowWidth(size[0], size[1], 28);
            float height = ViewfinderView.windowHeight(width);

            assertTrue(width <= size[0] - 56);
            assertTrue(height < size[1]);
            assertTrue(width > height);
        }
    }

    @Test
    public void theWindowSpansAPortraitPhoneBetweenTheInsets() {
        assertEquals(334, ViewfinderView.windowWidth(390, 844, 28), 0.01f);
    }
}
