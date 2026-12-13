# __NAME__: in-game checklist

Only report what fails; anything not mentioned passed. Load the map from the Workshop Tools console: `map __NAME__`.

| # | Do | Expect |
|---|---|---|
| 1 | Open the console after the map loads | `[__NAME__] __NAME__ v0.1 ready: button __NAME___button found` (MISSING means the button's name differs) |
| 2 | Press the button | Chat: `<your name> pressed the button (1 this round)`; console: `[__NAME__] press 1 by <your name>` |
| 3 | Press it again, then restart the round (`mp_restartgame 1`) and press it | The count goes 2, then back to 1 |
