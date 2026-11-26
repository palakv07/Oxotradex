"""Oxotradex: Autonomous Options Alpha Agent - Main Execution Loop."""

import argparse
import os
import sys
import time
from datetime import datetime, timezone
from typing import Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.alpaca_client import AlpacaClient
from src.config import Settings, get_settings
from src.db import Database
from src.execution import ExecutionEngine
from src.llm_decision import LLMDecisionEngine
from src.logger import log_header, log_info, log_success, log_warning, log_error
from src.observability import (
    DAILY_PNL_GAUGE,
    KILL_SWITCH_GAUGE,
    OPEN_POSITIONS_GAUGE,
    PORTFOLIO_EQUITY_GAUGE,
)
from src.position_manager import PositionManager
from src.risk import RiskEngine
from src.security import APIKeyEncryptor
from src.strategy import StrategyEngine


class AutonomousAgent:
    """End-to-End Autonomous Trading Agent powered by Oxotradex."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        dry_run: bool = False,
        user_id: str = "default",
        db: Optional[Database] = None,
    ):
        self.settings = settings or get_settings()
        if dry_run:
            self.settings.DRY_RUN = True
        self.user_id = user_id

        log_header(
            "Oxotradex: Autonomous Options Alpha Agent",
            f"Paper Mode: {self.settings.PAPER} | Dry Run: {self.settings.DRY_RUN} | LLM: {self.settings.LLM_PROVIDER}",
        )

        self.db = db or Database(database_url=self.settings.DATABASE_URL)

        # Resolve per-user encrypted API keys if running for an authenticated user
        alpaca_key = None
        alpaca_secret = None
        if user_id != "default":
            user_cfg = self.db.get_user_config(user_id)
            encryptor = APIKeyEncryptor(settings=self.settings)
            if user_cfg.get("encrypted_alpaca_key"):
                alpaca_key = encryptor.decrypt(user_cfg["encrypted_alpaca_key"])
            if user_cfg.get("encrypted_alpaca_secret"):
                alpaca_secret = encryptor.decrypt(user_cfg["encrypted_alpaca_secret"])

        self.client = AlpacaClient(self.settings, api_key=alpaca_key, secret_key=alpaca_secret)
        self.risk = RiskEngine(self.settings)
        self.strategy = StrategyEngine(self.client, self.settings)
        self.llm = LLMDecisionEngine(self.settings)
        self.pos_manager = PositionManager(self.client, self.db, self.settings)
        self.execution = ExecutionEngine(self.client, self.risk, self.db, self.settings)

    def run_cycle(self) -> bool:
        """Execute one complete autonomous decision and management cycle."""
        cycle_start = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        log_info(f"--- Starting Oxotradex Scan Cycle at {cycle_start} ---")

        kill_active = self.db.is_kill_switch_active()
        KILL_SWITCH_GAUGE.set(1.0 if kill_active else 0.0)
        if kill_active:
            log_warning("EMERGENCY KILL-SWITCH IS ENGAGED. Autonomous loop will not execute trades.")
            return False

        account_info = self.client.get_account_info()
        self.client.get_clock()
        equity = float(account_info["equity"])
        daily_pnl = float(account_info["daily_pnl"])
        daily_pnl_pct = float(account_info["daily_pnl_pct"])

        PORTFOLIO_EQUITY_GAUGE.set(equity)
        DAILY_PNL_GAUGE.set(daily_pnl)

        log_info(
            f"Account Status: Equity: ${equity:,.2f} | Cash: ${account_info['cash']:,.2f} | "
            f"Daily PnL: ${daily_pnl:+,.2f} ({daily_pnl_pct*100:+.2f}%)"
        )

        open_trades = self.db.get_open_trades(user_id=self.user_id if self.user_id != "default" else None)
        open_count = len(open_trades)
        OPEN_POSITIONS_GAUGE.set(open_count)

        target_equity = self.settings.TARGET_STARTING_EQUITY
        max_daily_loss = target_equity * self.settings.DAILY_LOSS_CIRCUIT_BREAKER_PCT
        circuit_tripped = daily_pnl <= -max_daily_loss

        self.db.record_daily_snapshot(
            current_equity=equity,
            starting_equity=target_equity,
            open_positions=open_count,
            circuit_breaker=circuit_tripped,
            user_id=self.user_id,
        )

        if circuit_tripped:
            self.db.set_circuit_breaker_halt(True)
            log_error(
                f"DAILY CIRCUIT BREAKER TRIPPED! Daily loss -${abs(daily_pnl):,.2f} exceeds "
                f"limit of -${max_daily_loss:,.2f} (-2.5%). Halting new entries for today."
            )
            self.pos_manager.evaluate_open_positions()
            return False
        else:
            self.db.set_circuit_breaker_halt(False)

        self.pos_manager.evaluate_open_positions()

        open_trades = self.db.get_open_trades(user_id=self.user_id if self.user_id != "default" else None)
        open_count = len(open_trades)
        OPEN_POSITIONS_GAUGE.set(open_count)

        if open_count >= self.settings.MAX_CONCURRENT_POSITIONS:
            log_info(
                f"Portfolio at maximum capacity ({open_count}/{self.settings.MAX_CONCURRENT_POSITIONS} positions). "
                "Skipping new entry scan."
            )
            return True

        primary_regime = self.strategy.detect_market_regime("SPY")
        log_info(
            f"Market Regime (SPY): {primary_regime['regime']} ({primary_regime['bias']}) | "
            f"EMA20: {primary_regime['ema20']} | EMA50: {primary_regime['ema50']} | RSI: {primary_regime['rsi14']}"
        )

        candidates = self.strategy.generate_candidates()
        if not candidates:
            log_info("No viable spread candidates identified matching filters.")
            return True

        decision = self.llm.decide(
            account_info=account_info,
            regime_info=primary_regime,
            candidates=candidates,
            open_positions=open_trades,
        )

        log_info(f"LLM Macro Analysis: {decision.market_analysis}")
        log_info(f"LLM Risk Assessment: {decision.risk_assessment}")

        candidate_map = {c["id"]: c for c in candidates}
        actions_taken = 0
        for action in decision.recommended_actions:
            if action.action_type == "OPEN_TRADE" and action.candidate_id:
                cand = candidate_map.get(action.candidate_id)
                if not cand:
                    for c in candidates:
                        if c["symbol"] == action.symbol and c["strategy_type"] == action.strategy_type:
                            cand = c
                            break
                if not cand:
                    log_warning(f"Candidate {action.candidate_id} not found in current pool. Skipping.")
                    continue

                cand["contracts"] = action.proposed_contracts
                result = self.execution.execute_candidate_trade(
                    candidate=cand,
                    account_info=account_info,
                    open_positions_count=open_count,
                    user_id=self.user_id,
                )

                self.db.record_decision(
                    regime_summary=f"{primary_regime['regime']} ({primary_regime['bias']})",
                    candidates=[cand],
                    llm_response=decision.raw_response,
                    selected_action=f"{action.action_type} {cand['symbol']} {cand['strategy_type']}",
                    risk_results=result.get("risk_evaluation", {}).get("gate_results", []),
                    risk_verdict="APPROVED" if result.get("approved") else "REJECTED",
                    rejection_reason=result.get("rejection_reason"),
                    user_id=self.user_id,
                )

                if result.get("success"):
                    actions_taken += 1
                    open_count += 1
                    OPEN_POSITIONS_GAUGE.set(open_count)
                    if open_count >= self.settings.MAX_CONCURRENT_POSITIONS:
                        break

        log_success(f"--- Oxotradex Scan Cycle Completed. Executed {actions_taken} new trade(s). ---")
        return True

    def start_loop(self, interval_minutes: Optional[int] = None):
        """Run the autonomous agent continuously (legacy CLI mode; Celery Beat recommended in prod)."""
        interval = interval_minutes or self.settings.SCAN_INTERVAL_MINUTES
        log_info(f"Starting Oxotradex autonomous loop. Polling every {interval} minute(s)...")
        try:
            while True:
                try:
                    self.run_cycle()
                except Exception as e:
                    log_error(f"Unexpected error in autonomous cycle: {e}")
                log_info(f"Sleeping for {interval} minute(s)... (Press Ctrl+C to stop)")
                time.sleep(interval * 60)
        except KeyboardInterrupt:
            log_warning("Oxotradex loop manually interrupted by user. Shutting down gracefully.")
            sys.exit(0)


def main():
    parser = argparse.ArgumentParser(description="Oxotradex: Autonomous Options Alpha Agent")
    parser.add_argument("--once", action="store_true", help="Run a single scan cycle and exit")
    parser.add_argument("--dry-run", action="store_true", help="Force dry-run simulation mode")
    parser.add_argument("--interval", type=int, default=None, help="Scan interval in minutes")
    args = parser.parse_args()

    agent = AutonomousAgent(dry_run=args.dry_run)
    if args.once:
        agent.run_cycle()
    else:
        agent.start_loop(interval_minutes=args.interval)


if __name__ == "__main__":
    main()
