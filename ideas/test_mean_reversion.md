# Test Mean Reversion Idea

## Concept
Enter when RSI < 30 on 5-minute ES futures, exit when RSI > 70 or 2x ATR stop hit.

## Entry
- RSI(14) crosses below 30
- Price must be above 200 EMA (trend filter)

## Exit
- RSI(14) crosses above 70
- OR 2x ATR trailing stop
- OR 5 bar time stop

## Instrument
ES (E-mini S&P 500)

## Timeframe
5-minute bars
