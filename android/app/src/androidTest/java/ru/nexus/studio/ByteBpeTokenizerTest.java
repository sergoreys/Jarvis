package ru.nexus.studio;

import androidx.test.ext.junit.runners.AndroidJUnit4;

import java.util.ArrayList;
import java.util.List;

import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;

@RunWith(AndroidJUnit4.class)
public final class ByteBpeTokenizerTest {
    @Test
    public void preservesUtf8AndAppliesWindowsMergeOrder() {
        List<int[]> merges = new ArrayList<>();
        merges.add(new int[]{'a', 'b'});
        merges.add(new int[]{256, 'a'});
        ByteBpeTokenizer tokenizer = new ByteBpeTokenizer(merges);

        assertEquals("aba Привет 👋", tokenizer.decode(tokenizer.encode("aba Привет 👋")));
        assertEquals(258, tokenizer.vocabularySize());
        assertEquals(257, tokenizer.encode("aba")[0]);
    }

    @Test
    public void buildsTheSameDeterministicCorpusVocabulary() {
        ByteBpeTokenizer tokenizer = ByteBpeTokenizer.fromText("ababab", 258);

        assertEquals("ababab", tokenizer.decode(tokenizer.encode("ababab")));
        assertEquals(258, tokenizer.vocabularySize());
        assertEquals(257, tokenizer.encode("ababab")[0]);
    }

    @Test
    public void tokenizerMergesSurviveCheckpointMetadataRoundTrip() throws Exception {
        ByteBpeTokenizer original = ByteBpeTokenizer.fromText("Привет! Привет!", 280);
        JSONObject metadata = original.toJson();
        ByteBpeTokenizer restored = ByteBpeTokenizer.fromJson(new JSONObject(metadata.toString()));

        assertEquals(original.vocabularySize(), restored.vocabularySize());
        assertEquals("Привет! Привет!", restored.decode(restored.encode("Привет! Привет!")));
        assertArrayEquals(original.encode("Привет!"), restored.encode("Привет!"));
    }
}
