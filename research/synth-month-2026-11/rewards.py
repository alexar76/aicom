"""Five-day counterfactual, with recorded reward timestamps, field, pool and UID tenures."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from reference import ASSETS
from scipy.special import logsumexp
from synth.validator.competition_config import CRYPTO_1H
from synth.validator.miner_data_handler import SCORING_GATE_SECONDS
from synth.validator.moving_average import ASSET_COEFFICIENTS
from synth.validator.reward import compute_prompt_scores
from synth_lib.backtester.config import EMISSION_NORMALIZATION_FACTOR

U = 256
COLS = np.arange(U)
MONTH = pd.Timestamp("2026-11-01T00:00Z")
ROLL = pd.Timestamp("2026-10-28T00:00Z")
LAST = pd.Timestamp("2026-11-27T00:00Z")
HERE = Path(__file__).parent
BETA = CRYPTO_1H.softmax_beta


def seconds(t):
    return pd.DatetimeIndex(t).as_unit("s").asi8


def archive(cache, until=None):
    # Align one 256-UID vector to every published asset prompt. Missing UID rows stay absent.
    data = []
    for a in ASSETS:
        own = pd.concat(
            [pd.read_csv(f, parse_dates=["start"]) for f in sorted((cache / "our-scores" / a).glob("*.csv"))]
        )
        own = own.set_index("start")
        directory = cache / "field" / "miner_scores/crypto-1h" / a
        files = sorted((cache / "extra-field" / a).glob("*.parquet")) + sorted(directory.glob("date=*.parquet"))
        for file in files:
            if until is not None and file.name.split("=")[1][:10] >= str(until.date()):
                continue
            frame = pd.read_parquet(file)
            if frame.empty:
                continue
            assert not frame.duplicated(["scored_time", "miner_uid"]).any()
            wide = frame.pivot(index="scored_time", columns="miner_uid", values="crps").reindex(columns=COLS)
            starts = wide.index - pd.Timedelta(hours=1)
            aligned = own.reindex(starts)
            assert aligned.loc[starts >= ROLL, ["plain", "calendar"]].notna().all().all(), (a, file)
            for i, t in enumerate(wide.index):
                data.append((t, a, wide.iloc[i].to_numpy(dtype=float), aligned.plain.iloc[i], aligned.calendar.iloc[i]))
    order = {pd.Timestamp(t): v for t, v in json.loads((cache / "save-order.json").read_text()).items()}

    def pos(r):
        seq = order.get(r[0], [])
        return (r[0], seq.index(r[1]) if r[1] in seq else len(seq) + ASSETS.index(r[1]))

    data.sort(key=pos)
    times = seconds([x[0] for x in data])
    coefs = np.array([ASSET_COEFFICIENTS[x[1]] for x in data])
    return times, coefs, np.stack([x[2] for x in data]), np.array([x[3:] for x in data])


def load_updates(cache, start, end):
    folder = cache / "field/rewards_history/crypto-1h"
    d = pd.concat([pd.read_parquet(f) for f in sorted(folder.glob("*.parquet"))])
    d = d[(d.updated_at >= start) & (d.updated_at < end)]
    cols = ["smoothed_score", "reward_weight"]
    df = d.pivot(index="updated_at", columns="miner_uid", values=cols).sort_index()
    return (
        df.index,
        df.smoothed_score.reindex(columns=COLS).to_numpy(),
        df.reward_weight.reindex(columns=COLS).to_numpy(),
    )


def prefix(x):
    return np.concatenate([np.zeros((1,) + x.shape[1:]), np.cumsum(x, axis=0)], axis=0)


def replay(inputs, cache, joined, end, variant):
    times, coef, raw, models = inputs
    uid_exists = np.isfinite(raw)
    model = models[:, variant]
    active = (times - 3600 >= joined.timestamp()) & np.isfinite(model)
    normalized = np.zeros((len(times), U + 1))
    den = np.zeros_like(normalized)
    worst = np.empty(len(times))
    for i, (scores, valid) in enumerate(zip(raw, uid_exists, strict=True)):
        members = np.flatnonzero(valid)
        values = scores[valid]
        if active[i]:
            members = np.append(members, U)
            values = np.append(values, model[i])
        norm, p95, low, _ = compute_prompt_scores(values)
        if norm is None:
            raise ValueError(f"No valid score at {times[i]}")
        normalized[i, members] = norm * coef[i]
        den[i, members] = coef[i]
        worst[i] = p95 - low
    # The official late-join fill uses the first saved asset once per distinct score minute.
    first = np.r_[True, times[1:] != times[:-1]]
    fillnum = prefix(np.where(first, worst * coef, 0.0))
    fillden = prefix(np.where(first, coef, 0.0))
    num = prefix(normalized)
    denominator = prefix(den)
    regs = pd.read_csv(cache / "registrations.csv", parse_dates=["created_at"])
    regs_by_uid = {i: np.sort(seconds(g.created_at)) for i, g in regs.groupby("miner_uid")}
    regs_by_uid[U] = np.array([int(joined.timestamp())])
    ticks, recorded, weights = load_updates(cache, joined, end)
    updates = seconds(ticks)
    left = np.searchsorted(times, updates - CRYPTO_1H.window_days * 86400, side="right")
    right = np.searchsorted(times, updates - SCORING_GATE_SECONDS, side="left")
    smooth = np.full((len(ticks), U + 1), np.nan)
    stable = np.zeros((len(ticks), U), dtype=bool)
    for uid in range(U + 1):
        times_reg = regs_by_uid.get(uid, np.array([], dtype=int))
        regimes = np.searchsorted(times_reg, updates, side="right")
        all_present = np.flatnonzero(den[:, uid] > 0)
        if not len(all_present):
            continue
        for regime in np.unique(regimes):
            rows = np.flatnonzero(regimes == regime)
            begin = times_reg[regime - 1] + 3600 if regime else times[0]
            eligible = all_present[times[all_present] >= begin]
            if not len(eligible):
                continue
            # A departed occupant's rows never count toward its replacement.
            first_real = eligible[0]
            rows = rows[right[rows] > first_real]
            if not len(rows):
                continue
            begin_window, stop = left[rows], right[rows]
            cut = np.maximum(begin_window, first_real)
            pre = np.maximum(begin_window, np.searchsorted(times, times[first_real]))
            n = num[stop, uid] - num[cut, uid] + fillnum[pre] - fillnum[begin_window]
            d = denominator[stop, uid] - denominator[cut, uid] + fillden[pre] - fillden[begin_window]
            smooth[rows, uid] = np.divide(n, d, out=np.full(len(n), np.nan), where=d > 0)
            if uid < U:
                stable[rows, uid] = begin_window >= first_real
    live = np.isfinite(recorded) & np.isfinite(weights)
    assert np.all(np.isfinite(smooth[:, :U])[live]), "missing active peer"
    field = np.where(live, smooth[:, :U], np.nan)
    # Forecast ranks and weights with a shadow entrant, conditional on keeping a slot.
    # An entrant adds a row rather than evicting an unknown historical hotkey.
    pred = smooth[:, U]
    observed_mass = np.nansum(weights, axis=1)
    assert np.max(abs(observed_mass - 0.25)) < 1e-6

    def weight(entrant, competition):
        logits = BETA * competition
        z = logsumexp(np.where(live, logits, -np.inf), axis=1)
        candidate = np.where(np.isfinite(entrant), BETA * entrant, -np.inf)
        return observed_mass * np.exp(candidate - np.logaddexp(candidate, z))

    w = np.nan_to_num(weight(pred, field))
    rank = 1 + np.sum(field < pred[:, None], axis=1)
    # Independent sensitivity: hold peer scores at observed values, aligning the rolling
    # score origin on established UIDs (including any common shift caused by the new best).
    offsets = np.where(live & stable, recorded - field, np.nan)
    bias = np.nanmedian(offsets, axis=1)
    anchor = np.nan_to_num(weight(pred + bias, recorded))
    # Verify live softmax against reported weights, independent of hypothetical predictions.
    z = logsumexp(np.where(live, BETA * recorded, -np.inf), axis=1)
    actual = observed_mass[:, None] * np.exp(BETA * recorded - z[:, None])
    assert np.nanmax(abs(actual - weights)) < 1e-7
    validation = np.nanmedian(np.abs(offsets - bias[:, None]), axis=1)
    pool = pd.read_csv(cache / "pool.csv", parse_dates=["date"]).set_index("date").usd
    rounds = pd.DataFrame(
        {
            "start": joined,
            "model": ("plain", "calendar")[variant],
            "updated_at": ticks,
            "score": pred,
            "rank": np.where(np.isfinite(pred), rank, np.nan),
            "weight": w,
            "anchored_weight": anchor,
            "peer_error_median": validation,
            "slot_count": live.sum(axis=1),
        }
    )
    day = ticks.normalize()
    # Full pool is allocated over a complete day. Report the final partial date separately,
    # prorated up to its last observed reward update.
    fraction = np.ones(len(ticks))
    if day[-1] == LAST:
        fraction[day == LAST] = (ticks[-1] - LAST).total_seconds() / 86400
    pool = pool.asfreq("D")
    missing_pool = pool.isna()
    assert set(pool[missing_pool].index.strftime("%F")) == {"2026-11-10", "2026-11-11"}
    rounds["pool_interpolated"] = day.map(missing_pool)
    dollars = (
        day.map(pool.interpolate(method="time")).to_numpy()
        * fraction
        / pd.Series(day).groupby(day).transform("size").to_numpy()
    )
    assert np.isfinite(dollars).all()
    rounds["raw_usd"] = w * dollars
    rounds["adjusted_usd"] = rounds.raw_usd * EMISSION_NORMALIZATION_FACTOR
    rounds["anchored_adjusted_usd"] = anchor * dollars * EMISSION_NORMALIZATION_FACTOR
    return rounds


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", type=Path)
    p = parser.parse_args()
    inputs = archive(p.cache)
    frames = []
    for joined, end in [(ROLL, LAST), (MONTH, pd.Timestamp("2026-12-01T00:00Z"))]:
        for variant in (0, 1):
            frame = replay(inputs, p.cache, joined, end, variant)
            print(joined, variant, len(frame), frame.adjusted_usd.sum(), frame.anchored_adjusted_usd.sum(), flush=True)
            frames.append(frame)
    rounds = pd.concat(frames, ignore_index=True)
    rounds.to_csv(HERE / "reward_rounds.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    daily = rounds.groupby(["start", "model", rounds.updated_at.dt.date]).agg(
        rounds=("weight", "size"),
        median_rank=("rank", "median"),
        raw_usd=("raw_usd", "sum"),
        adjusted_usd=("adjusted_usd", "sum"),
        anchored_adjusted_usd=("anchored_adjusted_usd", "sum"),
        peer_error_median=("peer_error_median", "median"),
    )
    daily.to_csv(HERE / "earnings_daily.csv")


if __name__ == "__main__":
    main()
