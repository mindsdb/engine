# MiniMax

Query MiniMax text models from SQL. Create an engine with a MiniMax API key or set `MINIMAX_API_KEY` in the MindsDB environment. Keys from the China platform require `region = 'cn'`. The default region is `global`.

```sql
CREATE ML_ENGINE minimax_engine
FROM minimax
USING minimax_api_key = 'your-minimax-api-key';

CREATE MODEL classify_text
PREDICT sentiment
USING engine = 'minimax_engine',
      model_name = 'MiniMax-M4',
      prompt_template = 'Give the sentiment of {{text}} in one word.';

SELECT sentiment FROM classify_text WHERE text = 'I enjoyed this book.';
```

Omit `model_name` to use `MiniMax-M4`, or set the ID of another MiniMax chat model available to your account. Use `question_column` in place of `prompt_template` to send a column directly. An optional positive `max_tokens` sets the completion token budget, including reasoning tokens. Empty input rows return SQL NULL.

[MiniMax OpenAI-compatible API](https://platform.minimax.io/docs/api-reference/text-openai-api)
