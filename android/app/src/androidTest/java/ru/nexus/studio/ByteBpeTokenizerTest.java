package ru.nexus.studio;

import androidx.test.ext.junit.runners.AndroidJUnit4;

import java.util.ArrayList;
import java.util.List;

import org.junit.Test;
import org.junit.runner.RunWith;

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
}
