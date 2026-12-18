package ru.nexus.studio;
import java.io.*;import java.util.*;
public class NativeTest {
    public static void main(String[] args) throws Exception {
        NativeModel m = new NativeModel();
        float before = m.w[1][0];
        StringBuilder training = new StringBuilder();
        for (int i = 0; i < 100; i++) training.append("аб");
        m.train(training.toString());
        if (m.steps != 199 || m.w[1][0] == before) throw new AssertionError();
        if (Arrays.equals(m.features(Arrays.asList(1, 2)), m.features(Arrays.asList(3, 2))))
            throw new AssertionError("context");
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        m.save(b);
        NativeModel n = new NativeModel();
        n.load(new ByteArrayInputStream(b.toByteArray()));
        if (n.steps != m.steps || !Arrays.deepEquals(n.w, m.w)) throw new AssertionError();
        if (n.generate("а", 20).length() != 20) throw new AssertionError();
        System.out.println("PASS: training, context, persistence, generation");
    }
}
