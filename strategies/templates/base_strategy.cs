using System;
using System.Collections.Generic;
using NinjaTrader.Cbi;
using NinjaTrader.NinjaScript;
using NinjaTrader.NinjaScript.Strategies;
using NinjaTrader.NinjaScript.Indicators;

namespace NinjaTrader.NinjaScript.Strategies
{
    public class AutoResearchBase : Strategy
    {
        private EMA _emaFast;
        private EMA _emaSlow;
        private RSI _rsi;
        private ATR _atr;

        [NinjaScriptProperty]
        public int FastLength { get; set; } = 9;

        [NinjaScriptProperty]
        public int SlowLength { get; set; } = 21;

        [NinjaScriptProperty]
        public double RsiOverbought { get; set; } = 70;

        [NinjaScriptProperty]
        public double RsiOversold { get; set; } = 30;

        [NinjaScriptProperty]
        public double AtrStopMult { get; set; } = 2.0;

        protected override void OnStateChange()
        {
            if (State == State.SetDefaults)
            {
                Description = "Auto-research generated strategy";
                Name = "AutoResearchBase";
                Calculate = Calculate.OnBarClose;
                EntriesPerDirection = 1;
                EntryHandling = EntryHandling.AllEntries;
                IsExitOnSessionCloseStrategy = true;
                ExitOnSessionCloseSeconds = 30;
                IsFillLimitOnTouch = false;
                MaximumBarsLookBack = MaximumBarsLookBack.TwoHundredFiftySix;
                OrderFillResolution = OrderFillResolution.Standard;
                StartBehavior = StartBehavior.WaitUntilFlat;
                TraceOrders = false;
                BarsRequiredToTrade = 20;
            }
            else if (State == State.DataLoaded)
            {
                _emaFast = EMA(Close, FastLength);
                _emaSlow = EMA(Close, SlowLength);
                _rsi = RSI(Close, 14, 3);
                _atr = ATR(14);
            }
            else if (State == State.Terminated)
            {
                AddOns.BacktestBridgeReporter.WriteResults(this);
            }
        }

        protected override void OnBarUpdate()
        {
            if (CurrentBar < BarsRequiredToTrade)
                return;

            if (Position.MarketPosition == MarketPosition.Flat)
            {
                if (_rsi[0] < RsiOversold && Close[0] > _emaFast[0])
                {
                    EnterLong("Long Entry");
                }
                else if (_rsi[0] > RsiOverbought && Close[0] < _emaFast[0])
                {
                    EnterShort("Short Entry");
                }
            }
            else if (Position.MarketPosition == MarketPosition.Long)
            {
                if (_rsi[0] > RsiOverbought || Close[0] < Position.AveragePrice - (AtrStopMult * _atr[0]))
                {
                    ExitLong("Long Exit");
                }
            }
            else if (Position.MarketPosition == MarketPosition.Short)
            {
                if (_rsi[0] < RsiOversold || Close[0] > Position.AveragePrice + (AtrStopMult * _atr[0]))
                {
                    ExitShort("Short Exit");
                }
            }
        }
    }
}
