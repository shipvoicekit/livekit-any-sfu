# Call stats

Every call keeps a `CallStats`: how the caller's audio arrived from the SFU, whether the
agent's audio left on time, and LiveKit Agents' own per-turn latency. Both transports log it
as JSON when a call ends, for example on Cloudflare:

```
call 3f2a9c1e: ended, stats {"duration_s": 84.2, "inbound": {...}, "outbound": {...}, "turns": {...}}
```

The Cloudflare test page shows the same numbers live, from `GET /api/stats?callId=`.

## What's in it

`CallStats.as_dict()` returns:

| Key | Field | Meaning |
| --- | --- | --- |
| `inbound` | `packets`, `audio_s` | caller audio received |
| | `missing_packets` | packets missing by sequence number |
| | `max_gap_ms`, `jitter_ms` | longest silence between packets, smoothed arrival jitter |
| `outbound` | `frames`, `audio_s` | agent audio sent |
| | `late_frames` | frames sent after the SFU would have run out of audio |
| | `interruptions` | times the caller cut the agent off |
| | `send_p95_ms` | time spent sending a frame, p95 |
| `turns` | `count` | agent turns |
| | `summary` | p50 and p95 of each turn metric below |
| | `turns` | the last 20 turns, with the first 80 characters of each reply |

Turn metrics come from LiveKit Agents (`ChatMessage.metrics`), so they mean the same as on
LiveKit:

| Metric | |
| --- | --- |
| `e2e_latency` | the caller stops talking to the agent's first audio |
| `end_of_turn_delay` | time to decide the caller finished |
| `transcription_delay` | time to the final transcript |
| `llm_node_ttft` | the LLM's time to first token |
| `tts_node_ttfb` | TTS time to first audio |

## Reading them

- High `e2e_latency` with normal `llm_node_ttft` and `tts_node_ttfb`: look at turn detection
  (`end_of_turn_delay`).
- `missing_packets` or a large `max_gap_ms`: the caller's audio is reaching you unevenly.
- `late_frames` above zero: this machine is too busy to send audio on time.
