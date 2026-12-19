package ru.nexus.studio;

import java.util.Random;

/** Next-token train/validation split matching nexus.train's token-window sampling. */
public final class LanguageModelDataset {
    public static final class Batch {
        public final int[] inputs;
        public final int[] targets;

        private Batch(int[] inputs, int[] targets) {
            this.inputs = inputs;
            this.targets = targets;
        }
    }

    private final int[] train;
    private final int[] validation;
    private final int blockSize;

    public LanguageModelDataset(int[] tokens, int blockSize) {
        if (blockSize < 1) throw new IllegalArgumentException("Block size must be positive");
        if (tokens == null || tokens.length <= blockSize * 2 + 3) {
            throw new IllegalArgumentException("Not enough tokens for independent train and validation sets");
        }
        this.blockSize = blockSize;
        int split = (int) (tokens.length * 0.9);
        if (split <= blockSize || tokens.length - split <= blockSize) {
            int reserve = blockSize + 2;
            if (tokens.length < reserve * 2) {
                throw new IllegalArgumentException("Not enough tokens for independent validation");
            }
            split = tokens.length - reserve;
        }
        train = new int[split];
        validation = new int[tokens.length - split];
        System.arraycopy(tokens, 0, train, 0, train.length);
        System.arraycopy(tokens, split, validation, 0, validation.length);
    }

    public int trainTokenCount() {
        return train.length;
    }

    public int validationTokenCount() {
        return validation.length;
    }

    public Batch sampleTrain(Random random) {
        return sample(train, random);
    }

    public Batch sampleValidation(Random random) {
        return sample(validation, random);
    }

    private Batch sample(int[] source, Random random) {
        if (random == null) throw new IllegalArgumentException("Random source is required");
        int start = random.nextInt(source.length - blockSize);
        int[] inputs = new int[blockSize];
        int[] targets = new int[blockSize];
        System.arraycopy(source, start, inputs, 0, blockSize);
        System.arraycopy(source, start + 1, targets, 0, blockSize);
        return new Batch(inputs, targets);
    }
}
