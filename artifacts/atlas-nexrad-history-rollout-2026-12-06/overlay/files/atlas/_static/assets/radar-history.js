/* NEXRAD archive timeline for the full map's station card. */
(function (global) {
  "use strict";

  const DAY_MS = 24 * 60 * 60 * 1000;
  const STATES = ["operational", "degraded", "unknown", "gap"];

  function utcInputTime(value) {
    if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?$/.test(value)) return NaN;
    return Date.parse(`${value}Z`);
  }

  function mount(host, { tr, locale }) {
    if (!host) return null;
    const custom = host.querySelector(".radar-history-custom");
    const customToggle = custom.querySelector("summary");
    const form = host.querySelector(".radar-history-period");
    const startInput = form.querySelector("#radar-history-start");
    const endInput = form.querySelector("#radar-history-end");
    const presets = [...host.querySelectorAll("[data-days]")];
    const message = host.querySelector(".radar-history-message");
    const visual = host.querySelector(".radar-history-visual");
    const track = host.querySelector(".radar-history-track");
    const axis = host.querySelectorAll(".radar-history-axis time");
    const scrubber = host.querySelector(".radar-history-scrubber");
    const inspection = host.querySelector(".radar-history-inspection");
    const note = host.querySelector(".radar-history-note");
    let station = null;
    let request = null;
    let presetDays = 1;
    let selectedIndex = -1;
    let intervals = [];
    let buttons = [];

    const label = (state) => tr(`radarHistory.${state}`);
    const dateFormat = (withSeconds) => new Intl.DateTimeFormat(locale(), {
      timeZone: "UTC", month: "short", day: "numeric", year: "numeric",
      hour: "2-digit", minute: "2-digit", ...(withSeconds ? { second: "2-digit" } : {}),
    });

    function markPreset(days) {
      presetDays = days;
      for (const button of presets) {
        button.setAttribute("aria-pressed", String(Number(button.dataset.days) === days));
      }
    }

    function setPreset(days) {
      markPreset(days);
      const end = Date.now();
      startInput.value = new Date(end - days * DAY_MS).toISOString().slice(0, 16);
      endInput.value = new Date(end).toISOString().slice(0, 16);
    }

    function showMessage(key) {
      message.textContent = key ? tr(`radarHistory.${key}`) : "";
      message.hidden = !key;
    }

    function describeDuration(milliseconds) {
      let unit = "second";
      let divisor = 1000;
      if (milliseconds >= DAY_MS) {
        unit = "day";
        divisor = DAY_MS;
      } else if (milliseconds >= 3600000) {
        unit = "hour";
        divisor = 3600000;
      } else if (milliseconds >= 60000) {
        unit = "minute";
        divisor = 60000;
      }
      return new Intl.NumberFormat(locale(), {
        style: "unit", unit, unitDisplay: "short", maximumFractionDigits: 1,
      }).format(milliseconds / divisor);
    }

    function select(index, focus = false) {
      const entry = intervals[index];
      if (!entry) return;
      if (selectedIndex >= 0) {
        buttons[selectedIndex].setAttribute("aria-pressed", "false");
        buttons[selectedIndex].tabIndex = -1;
      }
      selectedIndex = index;
      const button = buttons[index];
      button.setAttribute("aria-pressed", "true");
      button.tabIndex = 0;
      if (focus) button.focus();
      scrubber.value = String(index);
      scrubber.setAttribute("aria-valuetext", entry.title);
      inspection.textContent = entry.title;
    }

    function render(data) {
      const aggregate = data.mode === "buckets";
      const source = aggregate ? data.buckets : data.segments;
      const rangeStart = Date.parse(data.start);
      const rangeEnd = Date.parse(data.end);
      const total = rangeEnd - rangeStart;
      if (!Array.isArray(source) || !Number.isFinite(total) || total <= 0) {
        throw new Error("Invalid radar timeline");
      }
      const exactDate = dateFormat(true);
      intervals = source.flatMap((entry) => {
        const from = Date.parse(entry.start);
        const to = Date.parse(entry.end);
        if (!Number.isFinite(to - from) || to <= from) return [];
        const durations = aggregate ? STATES.flatMap((state) => {
          const length = Number(entry.durations_ms?.[state]);
          return Number.isFinite(length) && length > 0 ? [[state, length]] : [];
        }) : [];
        const state = aggregate
          ? (durations.length > 1 ? "mixed" : durations[0]?.[0] || "gap")
          : (STATES.includes(entry.state) ? entry.state : "unknown");
        const range = tr("radarHistory.selectedRange", { start: exactDate.format(from), end: exactDate.format(to) });
        const detail = aggregate
          ? durations.map(([kind, length]) => `${label(kind)} ${describeDuration(length)}`)
          : [...new Set([entry.status, entry.operability].filter((value) => typeof value === "string" && value))];
        const title = [range, label(state), ...detail].join(" · ");
        return [{ state, durations, title, size: (to - from) / total }];
      });
      selectedIndex = -1;
      buttons = intervals.map((entry, index) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "radar-history-segment";
        button.dataset.state = entry.state;
        button.style.setProperty("--span", String(entry.size));
        button.setAttribute("aria-pressed", "false");
        button.setAttribute("aria-label", entry.title);
        button.title = entry.title;
        button.tabIndex = -1;
        button.addEventListener("click", () => select(index));
        if (entry.state === "mixed") {
          for (const [state, duration] of entry.durations) {
            const fill = document.createElement("span");
            fill.className = "radar-history-fill";
            fill.dataset.state = state;
            fill.style.height = `${100 * duration / (entry.size * total)}%`;
            fill.setAttribute("aria-hidden", "true");
            button.append(fill);
            if (state === "gap") button.dataset.hasGap = "true";
            if (state === "degraded") button.dataset.hasDegraded = "true";
          }
        }
        return button;
      });
      if (!buttons.length) throw new Error("Empty radar timeline response");
      track.replaceChildren(...buttons);
      const axisDate = dateFormat(false);
      axis[0].dateTime = data.start;
      axis[0].textContent = axisDate.format(rangeStart);
      axis[1].dateTime = data.end;
      axis[1].textContent = axisDate.format(rangeEnd);
      scrubber.max = String(buttons.length - 1);
      scrubber.hidden = buttons.length <= 24;
      select(0);
      note.textContent = [
        tr("radarHistory.sampleCount", { count: new Intl.NumberFormat(locale()).format(data.sample_count) }),
        tr("radarHistory.threshold", { minutes: new Intl.NumberFormat(locale(), { maximumFractionDigits: 2 }).format(data.gap_after_s / 60) }),
        ...(aggregate ? [tr("radarHistory.bucketNote")] : []),
      ].join(" · ");
      visual.hidden = false;
      showMessage(Number(data.totals_ms?.gap) >= total ? "empty" : null);
    }

    async function load(collapseCustom = false) {
      if (!station) return;
      request?.abort();
      request = null;
      visual.hidden = true;
      const start = utcInputTime(startInput.value);
      const end = utcInputTime(endInput.value);
      if (!Number.isFinite(end - start) || end <= start || end - start > 730 * DAY_MS) {
        visual.removeAttribute("aria-busy");
        showMessage("rangeError");
        return;
      }
      const pending = new AbortController();
      request = pending;
      visual.setAttribute("aria-busy", "true");
      showMessage("loading");
      const params = new URLSearchParams({
        station_id: station,
        start: new Date(start).toISOString(),
        end: new Date(end).toISOString(),
      });
      try {
        const result = await fetch(`/api/v1/radar/status-timeline?${params}`, {
          headers: { accept: "application/json" }, signal: pending.signal,
        });
        if (!result.ok) throw new Error(`Radar history ${result.status}`);
        const timeline = await result.json();
        if (request === pending) {
          render(timeline);
          if (collapseCustom) {
            const restoreFocus = form.contains(document.activeElement);
            custom.open = false;
            if (restoreFocus) customToggle.focus();
          }
        }
      } catch (error) {
        if (request === pending && !pending.signal.aborted) showMessage("error");
      } finally {
        if (request === pending) {
          request = null;
          visual.removeAttribute("aria-busy");
        }
      }
    }

    for (const button of presets) {
      button.addEventListener("click", () => {
        setPreset(Number(button.dataset.days));
        custom.open = false;
        load();
      });
    }
    form.addEventListener("input", () => markPreset(null));
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      load(true);
    });
    scrubber.addEventListener("input", () => select(Number(scrubber.value)));
    track.addEventListener("keydown", (event) => {
      const last = buttons.length - 1;
      const targets = { ArrowLeft: Math.max(0, selectedIndex - 1), ArrowRight: Math.min(last, selectedIndex + 1), Home: 0, End: last };
      if (!Object.hasOwn(targets, event.key)) return;
      event.preventDefault();
      select(targets[event.key], true);
    });

    return {
      open(stationId) {
        if (station === stationId) return;
        station = stationId;
        host.hidden = false;
        if (presetDays) setPreset(presetDays);
        load();
      },
      close() {
        station = null;
        request?.abort();
        request = null;
        visual.removeAttribute("aria-busy");
        custom.open = false;
        host.hidden = true;
      },
    };
  }

  global.AtlasRadarHistory = { mount };
})(window);
