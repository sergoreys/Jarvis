package ru.nexus.studio;

import androidx.test.ext.junit.runners.AndroidJUnit4;

import java.util.Random;

import org.junit.Test;
import org.junit.runner.RunWith;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.fail;

@RunWith(AndroidJUnit4.class)
public final class LanguageModelDatasetTest {
    @Test
    public void samplesShiftedNextTokenWindowsFromSeparateSplits() {
        int[] tokens = new int[100];
        for (int i = 0; i < tokens.length; i++) tokens[i] = i;
        LanguageModelDataset dataset = new LanguageModelDataset(tokens, 8);

        LanguageModelDataset.Batch train = dataset.sampleTrain(new Random(5));
        LanguageModelDataset.Batch validation = dataset.sampleValidation(new Random(5));

        assertEquals(90, dataset.trainTokenCount());
        assertEquals(10, dataset.validationTokenCount());
        for (int i = 0; i < train.inputs.length; i++) {
            assertEquals(train.inputs[i] + 1, train.targets[i]);
        }
        for (int i = 0; i < validation.inputs.length; i++) {
            assertEquals(validation.inputs[i] + 1, validation.targets[i]);
        }
        for (int token : validation.inputs) {
            if (token < 90) fail("Validation must not sample the training split");
        }
    }

    @Test
    public void rejectsCorpusTooSmallForIndependentValidation() {
        try {
            new LanguageModelDataset(new int[24], 12);
            fail("A corpus shorter than two windows must be rejected");
        } catch (IllegalArgumentException expected) {
            assertEquals("Not enough tokens for independent train and validation sets",
                    expected.getMessage());
        }
    }
}
