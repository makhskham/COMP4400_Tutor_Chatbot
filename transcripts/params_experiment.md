# Parameter / performance comparison

| question | setting | correct | given | expected | tokens | wall seconds |
|---|---|---|---|---|---|---|
| heap-sequence | temperature 0.0, thinking off | no | [8, 42, 17, 35] | [8, 35, 17, 42] | 256 | 6.27 |
| heap-sequence | temperature 0.8, thinking off | no | [8, 42, 17, 35] | [8, 35, 17, 42] | 231 | 5.79 |
| heap-sequence | temperature 1.5, thinking off | yes | [8, 35, 17, 42] | [8, 35, 17, 42] | 403 | 8.27 |
| heap-sequence | default temperature, thinking on | yes | [8, 35, 17, 42] | [8, 35, 17, 42] | 1302 | 21.68 |
| parent-chain | temperature 0.0, thinking off | yes | 7 | 7 | 117 | 4.30 |
| parent-chain | temperature 0.8, thinking off | yes | 7 | 7 | 118 | 4.02 |
| parent-chain | temperature 1.5, thinking off | yes | 7 | 7 | 78 | 3.41 |
| parent-chain | default temperature, thinking on | yes | 7 | 7 | 299 | 6.67 |
| load-factor | temperature 0.0, thinking off | no | 0.69 | 0.7 | 8 | 2.51 |
| load-factor | temperature 0.8, thinking off | yes | 0.7 | 0.7 | 50 | 3.06 |
| load-factor | temperature 1.5, thinking off | no | 0.69 | 0.7 | 8 | 2.36 |
| load-factor | default temperature, thinking on | yes | 0.7 | 0.7 | 993 | 17.01 |
| tail-call | temperature 0.0, thinking off | yes | no | no | 6 | 2.58 |
| tail-call | temperature 0.8, thinking off | yes | no | no | 6 | 2.37 |
| tail-call | temperature 1.5, thinking off | yes | no | no | 6 | 2.40 |
| tail-call | default temperature, thinking on | yes | no | no | 233 | 5.73 |

## Totals per setting

| setting | correct | total tokens | total wall seconds |
|---|---|---|---|
| temperature 0.0, thinking off | 2/4 | 387 | 15.66 |
| temperature 0.8, thinking off | 3/4 | 405 | 15.24 |
| temperature 1.5, thinking off | 3/4 | 495 | 16.44 |
| default temperature, thinking on | 4/4 | 2827 | 51.09 |