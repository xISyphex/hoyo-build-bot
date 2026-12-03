# Third-party notices

## fribbels/hsr-optimizer

The Star Rail damage engine in `bot/calc/` is ported from Fribbels' Honkai: Star Rail optimizer
(https://github.com/fribbels/hsr-optimizer, branch main as of 2026-11-16): the damage formulas (`formulas.py`,
`engine.py`), the definitions model and request handling that follow its conditionals (`model.py`, `prepare.py`), and the
character, light cone and relic set definitions under `bot/calc/defs/`. Each ported file names its source file in a
header comment. `bot/calc/relics.py` reads the Kelz v4 relic file that the optimizer's relic scanners export, and the
optimizer website (`bot/web/`, written for this bot) imports it. The ported code is used under the following license
(the project's `LICENSE.md`):

```
MIT License

Copyright (c) 2024 Fribbels

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
