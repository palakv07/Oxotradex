use pyo3::prelude::*;
use std::f64::consts::PI;

/// Standard normal cumulative distribution function (Abramowitz & Stegun approximation).
fn norm_cdf(x: f64) -> f64 {
    let sign = if x < 0.0 { -1.0 } else { 1.0 };
    let abs_x = x.abs() / std::f64::consts::SQRT_2;
    let t = 1.0 / (1.0 + 0.3275911 * abs_x);
    let y = 1.0
        - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t
            + 0.254829592)
            * t
            * (-abs_x * abs_x).exp();
    0.5 * (1.0 + sign * y)
}

/// Standard normal probability density function.
fn norm_pdf(x: f64) -> f64 {
    (-0.5 * x * x).exp() / (2.0 * PI).sqrt()
}

/// Compute Exponential Moving Average (EMA) for a price series.
#[pyfunction]
pub fn calculate_ema(prices: Vec<f64>, period: usize) -> f64 {
    if prices.is_empty() || period == 0 {
        return 0.0;
    }
    let multiplier = 2.0 / (period as f64 + 1.0);
    let mut ema = prices[0];
    for &p in prices.iter().skip(1) {
        ema = (p - ema) * multiplier + ema;
    }
    ema
}

/// Compute Relative Strength Index (RSI) using Wilder's smoothing.
#[pyfunction]
pub fn calculate_rsi(prices: Vec<f64>, period: usize) -> f64 {
    if prices.len() <= period || period == 0 {
        return 50.0;
    }
    let mut gains = Vec::with_capacity(prices.len() - 1);
    let mut losses = Vec::with_capacity(prices.len() - 1);
    for i in 1..prices.len() {
        let d = prices[i] - prices[i - 1];
        gains.push(if d > 0.0 { d } else { 0.0 });
        losses.push(if d < 0.0 { -d } else { 0.0 });
    }

    let mut avg_gain: f64 = gains[..period].iter().sum::<f64>() / period as f64;
    let mut avg_loss: f64 = losses[..period].iter().sum::<f64>() / period as f64;

    for i in period..gains.len() {
        avg_gain = (avg_gain * (period as f64 - 1.0) + gains[i]) / period as f64;
        avg_loss = (avg_loss * (period as f64 - 1.0) + losses[i]) / period as f64;
    }

    if avg_loss == 0.0 {
        return 100.0;
    }
    let rs = avg_gain / avg_loss;
    100.0 - (100.0 / (1.0 + rs))
}

/// Compute annualized historical volatility from log returns.
#[pyfunction]
pub fn calculate_historical_volatility(prices: Vec<f64>, period: usize) -> f64 {
    if prices.len() <= period || period < 2 {
        return 0.15;
    }
    let start = prices.len() - period;
    let subset = &prices[start..];
    let mut log_returns = Vec::with_capacity(subset.len() - 1);
    for i in 1..subset.len() {
        if subset[i - 1] > 0.0 && subset[i] > 0.0 {
            log_returns.push((subset[i] / subset[i - 1]).ln());
        }
    }
    if log_returns.len() < 2 {
        return 0.15;
    }
    let n = log_returns.len() as f64;
    let mean = log_returns.iter().sum::<f64>() / n;
    let var = log_returns
        .iter()
        .map(|r| (r - mean).powi(2))
        .sum::<f64>()
        / (n - 1.0);
    var.sqrt() * 252.0_f64.sqrt()
}

/// Black-Scholes option price and Greeks: (price, delta, gamma, theta_daily, vega_1pct).
#[pyfunction]
pub fn black_scholes_greeks(
    spot: f64,
    strike: f64,
    time_years: f64,
    rate: f64,
    volatility: f64,
    is_call: bool,
) -> (f64, f64, f64, f64, f64) {
    if spot <= 0.0 || strike <= 0.0 || time_years <= 0.0 || volatility <= 0.0 {
        let intrinsic = if is_call {
            (spot - strike).max(0.0)
        } else {
            (strike - spot).max(0.0)
        };
        let delta = if is_call {
            if spot > strike { 1.0 } else { 0.0 }
        } else if spot < strike {
            -1.0
        } else {
            0.0
        };
        return (intrinsic, delta, 0.0, 0.0, 0.0);
    }

    let sqrt_t = time_years.sqrt();
    let d1 = ((spot / strike).ln() + (rate + 0.5 * volatility * volatility) * time_years)
        / (volatility * sqrt_t);
    let d2 = d1 - volatility * sqrt_t;
    let disc = (-rate * time_years).exp();
    let pdf_d1 = norm_pdf(d1);

    let (price, delta, theta_annual) = if is_call {
        let price = spot * norm_cdf(d1) - strike * disc * norm_cdf(d2);
        let delta = norm_cdf(d1);
        let theta = -(spot * pdf_d1 * volatility) / (2.0 * sqrt_t)
            - rate * strike * disc * norm_cdf(d2);
        (price, delta, theta)
    } else {
        let price = strike * disc * norm_cdf(-d2) - spot * norm_cdf(-d1);
        let delta = norm_cdf(d1) - 1.0;
        let theta = -(spot * pdf_d1 * volatility) / (2.0 * sqrt_t)
            + rate * strike * disc * norm_cdf(-d2);
        (price, delta, theta)
    };

    let gamma = pdf_d1 / (spot * volatility * sqrt_t);
    let theta_daily = theta_annual / 365.0;
    let vega_1pct = (spot * pdf_d1 * sqrt_t) / 100.0;
    (price, delta, gamma, theta_daily, vega_1pct)
}

/// Fractional Kelly criterion position sizer capped by deterministic risk limits.
#[pyfunction]
pub fn kelly_position_size(
    win_rate: f64,
    avg_win: f64,
    avg_loss: f64,
    equity: f64,
    max_loss_per_contract: f64,
    kelly_fraction: f64,
    max_equity_risk_pct: f64,
) -> usize {
    if avg_loss <= 0.0 || equity <= 0.0 || max_loss_per_contract <= 0.0 {
        return 0;
    }
    let win_loss_ratio = avg_win / avg_loss.abs();
    if win_loss_ratio <= 0.0 {
        return 0;
    }
    let kelly_pct = (win_rate - ((1.0 - win_rate) / win_loss_ratio)).max(0.0);
    let adjusted_pct = (kelly_pct * kelly_fraction).min(max_equity_risk_pct);
    let risk_budget = equity * adjusted_pct;
    (risk_budget / max_loss_per_contract).floor().max(0.0) as usize
}

#[pymodule]
fn oxotradex_core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(calculate_ema, m)?)?;
    m.add_function(wrap_pyfunction!(calculate_rsi, m)?)?;
    m.add_function(wrap_pyfunction!(calculate_historical_volatility, m)?)?;
    m.add_function(wrap_pyfunction!(black_scholes_greeks, m)?)?;
    m.add_function(wrap_pyfunction!(kelly_position_size, m)?)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_ema_and_rsi_bounds() {
        let prices = vec![100.0, 101.0, 102.0, 101.5, 103.0, 104.0, 105.0];
        let ema = calculate_ema(prices.clone(), 3);
        assert!(ema > 100.0 && ema <= 105.0);
        let rsi = calculate_rsi(prices, 3);
        assert!(rsi >= 0.0 && rsi <= 100.0);
    }

    #[test]
    fn test_black_scholes_put_call_parity() {
        let (c, _, _, _, _) = black_scholes_greeks(100.0, 100.0, 0.25, 0.05, 0.20, true);
        let (p, _, _, _, _) = black_scholes_greeks(100.0, 100.0, 0.25, 0.05, 0.20, false);
        let parity_diff = (c - p) - (100.0 - 100.0 * (-0.05_f64 * 0.25).exp());
        assert!(parity_diff.abs() < 1e-4);
    }
}
