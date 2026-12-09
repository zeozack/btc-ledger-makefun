# Tests

All tests run 2026-12-09 (VN). The entrypoint is `main.py`, Python 3.13 standard
library only.

## 1. Simulator matches the house grader exactly

A Python replica of the house engine (`sim/btc-ledger/ledger.ts`, integer math)
was validated against the kit's real grader on the shipped momentum baseline:

| | simulator | `grade-local --driver process` |
|---|---|---|
| score (pBTC) | 620,892,344,722 | 620,892,344,722 |
| final (pBTC) | 787,967,223,127 | 787,967,223,127 |
| drawdown (ppm) | 212,032 | 212,032 |
| trades | 440 | 440 |

The hold baseline also matches (final 1.000000, score 1.000000, 0 trades).

## 2. This bot on the practice window — real grader

`node cli/makefun.mjs grade-local --kit . --bot <repo> --driver process --worktree`
(the process driver ran it with this machine's Python 3.12 via a `python3.13`
shim, since 3.13 is not installed here; the code uses only `json` and `sys`,
whose behaviour is identical in 3.12 and 3.13, and the score is computed by the
house engine from the bot's actual decisions):

- status: finished, error: none
- score: **985,835,236,528 pBTC (0.985835 BTC)**
- final: 992,892,358,984 pBTC (0.992892 BTC)
- worst drawdown: 7,107 ppm (0.71%)
- trades: 6 (3 buys, 3 sells)
- result_sha256: f41d1a40169e1ebbc2558d1e5249e871ee08b80b46ccda1838ecbc0e613055c6
- eligibility: ranked true; prize_eligible false only for `no_transcripts` /
  `cost_unpriced` (the transcripts are bundled at submit time, not by grading)

The simulator gives the identical score/final/drawdown/trades on the same data.

## 3. Stress windows (simulator, same bot)

| window | score | final | drawdown | trades |
|---|---|---|---|---|
| practice 2026-12-01..04 (alts +7–10% vs BTC) | 0.9858 | 0.9929 | 0.71% | 6 |
| time-reversed practice (down market) | 0.9793 | 0.9916 | 1.24% | 6 |
| price-inverted practice (down market) | 0.9941 | 0.9987 | 0.46% | 6 |
| dampened returns ×0.3 (sideways market) | 0.9854 | 0.9927 | 0.73% | 6 |

For comparison on the same windows: momentum baseline 0.6209 / 0.5571 / 0.5568 /
0.7623; hold 1.0000 everywhere with 0 trades (takes no prize).

## 4. Determinism

Two runs of the bot on the same window produce byte-identical decision streams
on all four windows above (864 lines each). No floats, no randomness, no clock.

## 5. Speed

One full run (864 lines) takes ~0.15 s on this machine — far inside the 300 s
wall budget.

## 6. Edge cases (manual, via stdin)

- Malformed line (`not json`, `{}`, missing keys, non-digit price, price longer
  than 20 digits): answered `{"action":"hold"}`, stays in lockstep.
- Empty line: answered `hold`.
- A gap (asset's next line later than t + 15 min): the pending order is treated
  as rejected, the position state does not change.
- Last-step decision: rejected by the replay (`after_end`), position is closed
  at the latest close as usual — no penalty, no crash.
- No output on stderr; exits promptly on EOF.

## 7. Kit checks done

- Kit downloaded from `https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/kit`
  (8,914,581 bytes, sha256 9f472ec716574956bf7cc0f23df6602344880e80a5650c6f1a3174f07f5463fc);
  all 17 files match `kit.json` sha256; `bundle_sha256` matches the rules hash
  in the requirements file.
- `node cli/makefun.mjs --help` and `grade-local --help` run cleanly. The CLI is
  the stock make.fun CLI (single inlined file, talks to https://make.fun only);
  nothing in it was run that signs, submits, pays or touches a wallet.
- No secret, API key or private key is written in any file in this repository.
  The only wallet reference is the public address in `.makefun/owner.json`.
