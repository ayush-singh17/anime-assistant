<!-- uv run uvicorn agent.server:app --port 8000 -->
<!-- cd companion, npm start -->
<!-- uv run python -m mlx_vlm.server --model mlx-community/gemma-4-12B-it-4bit --port 8080 -->
<!-- for gemma 3b model -->

| Measurement | Reading |
| --- | --- |
| Generation speed for the image prompt (100 output tokens) | 77.055 tokens/sec |
| Peak memory reported by MLX | 5.800 GB |
| Activity Monitor memory for `python3.12` | 5.50 GB |

score|28/30|

Measurement	Previous	Current (gemma-4-12B-it-4bit)	Difference
Generation speed	77.055 tokens/sec	34.564 tokens/sec	~2.2× slower
Peak memory (MLX)	5.800 GB	7.370 GB	+1.57 GB (+27%)

score of 12B 30/30