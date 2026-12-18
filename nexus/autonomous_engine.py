"""Selection policy for sequential autonomous training."""
def choose_training(enabled, next_sft, checkpoint):
    return 'sft' if enabled and next_sft and checkpoint else 'corpus'
