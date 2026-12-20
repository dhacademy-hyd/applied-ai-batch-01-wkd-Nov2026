# Forge X16

## Specifications

- SKU: FORGE-X16-16
- GPU: NVIDIA GeForce RTX 5080 Laptop GPU
- Dedicated VRAM: 16 GB
- System RAM: 64 GB
- Weight: 2.34 kg

## Intended workloads

Built for adapter training, this configuration targets LoRA fine-tuning of small language models, experiments with low-bit weights, and gradient checkpointing exercises. It can also serve a compact model for peers on a classroom network.

## Trade-offs

High sustained power increases fan noise. Use a conservative context length and microbatch size during training to leave headroom for activation memory.
