package ru.nexus.studio;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Byte-level BPE compatible with nexus.tokenizer.ByteBPE. */
public final class ByteBpeTokenizer {
    private static final int BASE_VOCAB_SIZE = 256;
    private final int[][] merges;
    private final byte[][] tokens;

    public ByteBpeTokenizer(List<int[]> merges) {
        this.merges = new int[merges.size()][2];
        this.tokens = new byte[BASE_VOCAB_SIZE + merges.size()][];
        for (int i = 0; i < BASE_VOCAB_SIZE; i++) {
            tokens[i] = new byte[]{(byte) i};
        }
        for (int i = 0; i < merges.size(); i++) {
            int[] pair = merges.get(i);
            int tokenId = BASE_VOCAB_SIZE + i;
            if (pair == null || pair.length != 2
                    || pair[0] < 0 || pair[1] < 0
                    || pair[0] >= tokenId || pair[1] >= tokenId) {
                throw new IllegalArgumentException("Invalid BPE merge at index " + i);
            }
            this.merges[i][0] = pair[0];
            this.merges[i][1] = pair[1];
            tokens[tokenId] = concatenate(tokens[pair[0]], tokens[pair[1]]);
        }
    }

    public int vocabularySize() {
        return tokens.length;
    }

    public List<int[]> merges() {
        List<int[]> result = new ArrayList<>(merges.length);
        for (int[] pair : merges) result.add(pair.clone());
        return result;
    }

    public JSONObject toJson() throws JSONException {
        JSONObject result = new JSONObject();
        JSONArray serializedMerges = new JSONArray();
        for (int[] pair : merges) {
            JSONArray serializedPair = new JSONArray();
            serializedPair.put(pair[0]);
            serializedPair.put(pair[1]);
            serializedMerges.put(serializedPair);
        }
        result.put("type", "byte_bpe");
        result.put("merges", serializedMerges);
        return result;
    }

    public static ByteBpeTokenizer fromJson(JSONObject value) throws JSONException {
        if (!"byte_bpe".equals(value.optString("type"))) {
            throw new JSONException("Unsupported tokenizer type");
        }
        JSONArray serializedMerges = value.getJSONArray("merges");
        List<int[]> merges = new ArrayList<>(serializedMerges.length());
        for (int i = 0; i < serializedMerges.length(); i++) {
            JSONArray pair = serializedMerges.getJSONArray(i);
            if (pair.length() != 2) throw new JSONException("Invalid BPE merge at index " + i);
            merges.add(new int[]{pair.getInt(0), pair.getInt(1)});
        }
        try {
            return new ByteBpeTokenizer(merges);
        } catch (IllegalArgumentException exception) {
            throw new JSONException("Invalid BPE merge table", exception);
        }
    }

    public static ByteBpeTokenizer fromText(String text, int targetVocabulary) {
        if (targetVocabulary < BASE_VOCAB_SIZE) {
            throw new IllegalArgumentException("Vocabulary must contain all 256 byte tokens");
        }
        int codePoints = text.codePointCount(0, text.length());
        int end = text.offsetByCodePoints(0, Math.min(codePoints, 100000));
        byte[] sample = text.substring(0, end).getBytes(StandardCharsets.UTF_8);
        int[] ids = new int[sample.length];
        for (int i = 0; i < sample.length; i++) ids[i] = sample[i] & 0xff;

        List<int[]> merges = new ArrayList<>();
        for (int tokenId = BASE_VOCAB_SIZE; tokenId < targetVocabulary; tokenId++) {
            Map<Long, Integer> counts = new LinkedHashMap<>();
            for (int i = 0; i + 1 < ids.length; i++) {
                long key = pairKey(ids[i], ids[i + 1]);
                counts.put(key, counts.getOrDefault(key, 0) + 1);
            }
            long bestPair = 0;
            int bestCount = 1;
            for (Map.Entry<Long, Integer> entry : counts.entrySet()) {
                if (entry.getValue() > bestCount) {
                    bestPair = entry.getKey();
                    bestCount = entry.getValue();
                }
            }
            if (bestCount < 2) break;
            int left = (int) (bestPair >>> 32);
            int right = (int) bestPair;
            merges.add(new int[]{left, right});
            ids = applyMerge(ids, left, right, tokenId);
        }
        return new ByteBpeTokenizer(merges);
    }

    public int[] encode(String text) {
        byte[] raw = text.getBytes(StandardCharsets.UTF_8);
        int[] ids = new int[raw.length];
        for (int i = 0; i < raw.length; i++) ids[i] = raw[i] & 0xff;
        for (int i = 0; i < merges.length; i++) {
            ids = applyMerge(ids, merges[i][0], merges[i][1], BASE_VOCAB_SIZE + i);
        }
        return ids;
    }

    public String decode(int[] ids) {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        for (int id : ids) {
            if (id < 0 || id >= tokens.length) {
                throw new IllegalArgumentException("Token id outside vocabulary: " + id);
            }
            bytes.write(tokens[id], 0, tokens[id].length);
        }
        return new String(bytes.toByteArray(), StandardCharsets.UTF_8);
    }

    private static int[] applyMerge(int[] ids, int left, int right, int merged) {
        int[] result = new int[ids.length];
        int size = 0;
        for (int i = 0; i < ids.length; i++) {
            if (i + 1 < ids.length && ids[i] == left && ids[i + 1] == right) {
                result[size++] = merged;
                i++;
            } else {
                result[size++] = ids[i];
            }
        }
        int[] compact = new int[size];
        System.arraycopy(result, 0, compact, 0, size);
        return compact;
    }

    private static long pairKey(int left, int right) {
        return ((long) left << 32) | (right & 0xffffffffL);
    }

    private static byte[] concatenate(byte[] left, byte[] right) {
        byte[] result = new byte[left.length + right.length];
        System.arraycopy(left, 0, result, 0, left.length);
        System.arraycopy(right, 0, result, left.length, right.length);
        return result;
    }
}
