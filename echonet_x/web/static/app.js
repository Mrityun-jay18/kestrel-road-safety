(function () {
  const el = (id) => document.getElementById(id);
  let playTimer = null;
  let playing = false;
  let currentEventId = null;
  let linkUp = true;

  const TIER_DESC = {
    NORMAL: "No corroborated crash signature. Continuous RAM-only monitoring.",
    VERIFY: "Single-modality or degraded anomaly — request operator/patrol verification.",
    DISPATCH_108: "Corroborated crash detected — trigger 108 ambulance + 112 local outpost.",
    MULTI_UNIT_CRITICAL: "High-confidence critical crash — dispatch 108 ALS + 112 + NHAI-1033 + Fire.",
  };

  async function api(url, opts) {
    const res = await fetch(url, opts);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }

  function setKV(container, pairs) {
    container.textContent = "";
    pairs.forEach(([label, val]) => {
      const span = document.createElement("span");
      span.textContent = label + ": ";
      const b = document.createElement("b");
      b.textContent = val;
      span.appendChild(b);
      container.appendChild(span);
    });
  }

  function resetScenarioPanels() {
    currentEventId = null;
    el("activeEventTag").textContent = "NO EVENT";
    el("evidenceImg").removeAttribute("src");
    el("evidenceImg").style.display = "none";
    el("evPlaceholder").style.display = "block";
    el("evPurpose").textContent = "EMERGENCY_CRASH_DISPATCH_108_112";
    el("evRegions").textContent = "0";
    el("evPurge").textContent = "—";
    el("evHash").textContent = "—";
    el("blurMethodTag").textContent = "OFFLINE_HEURISTIC";
    el("loraHex").textContent = "NO PACKET SENT YET";
    setKV(el("loraDecoded"), [
      ["CRC-16", "—"],
      ["Band", "IN865 865–868 MHz (500 mW e.r.p. w/ APC)"],
      ["Status", "IDLE"],
    ]);
    el("iradJson").textContent = "{}";
    el("fbStatus").textContent = "";
  }

  function setBar(barId, numId, val01, fmt) {
    const pct = Math.max(0, Math.min(100, val01 * 100));
    el(barId).style.width = pct.toFixed(1) + "%";
    el(numId).textContent = fmt ? fmt(val01) : val01.toFixed(2);
  }

  function drawSpectrogram(bins) {
    const c = el("specCanvas");
    const ctx = c.getContext("2d");
    ctx.fillStyle = "#090e14";
    ctx.fillRect(0, 0, c.width, c.height);
    if (!bins || !bins.length) return;
    const bw = c.width / bins.length;
    for (let i = 0; i < bins.length; i++) {
      const v = Math.max(0, Math.min(1, bins[i]));
      const h = v * (c.height - 14);
      const hue = 170 - v * 155; // teal -> amber -> red
      ctx.fillStyle = `hsl(${hue}, 82%, 52%)`;
      ctx.fillRect(i * bw + 1, c.height - h - 10, Math.max(2, bw - 2), h);
    }
    ctx.fillStyle = "#8b9bb0";
    ctx.font = "9px monospace";
    ctx.fillText("0 Hz", 4, c.height - 1);
    ctx.fillText("2-4 kHz (Screech)", c.width * 0.34, c.height - 1);
    ctx.fillText("8 kHz", c.width - 32, c.height - 1);
  }

  function renderState(s) {
    if (!s || !s.fusion) return;
    if (s.frame_jpeg_b64) {
      el("liveFeed").src = "data:image/jpeg;base64," + s.frame_jpeg_b64;
    }
    el("sourceTag").textContent = (s.frame_meta && s.frame_meta.source_label) || s.scenario || "LIVE";
    el("frameClock").textContent = `t = ${((s.frame_meta && s.frame_meta.timestamp_sec) || 0).toFixed(1)}s`;
    el("ringStatus").textContent = `Ring: ${s.ring_buffer_frames || 0} frames (${(s.ring_buffer_span_sec || 0).toFixed(1)}s)${s.post_event_collecting ? " [CAPTURING POST]" : ""}`;
    el("latencyPill").textContent = `${(s.latency_ms || 0).toFixed(1)} ms/frame`;
    el("dpdpPill").textContent = `RAM-Only: ${s.raw_disk_writes || 0} Raw Disk Writes`;

    // Tier banner
    const tier = s.fusion.tier || "NORMAL";
    el("tierBanner").className = "tier-banner tier-" + tier;
    el("tierText").textContent = tier;
    el("tierDesc").textContent = TIER_DESC[tier] || "";
    el("confVal").textContent = s.fusion.confidence.toFixed(2);
    el("fusionModeVal").textContent = s.fusion.fusion_mode;
    el("dwellVal").textContent = `${(s.vision.stopped_dwell_sec || 0).toFixed(1)}s${s.vision.dwell_confirmed ? " ✓" : ""}`;

    // Flags chips
    const fRow = el("flagsRow");
    fRow.innerHTML = "";
    (s.fusion.event_flags || []).forEach((f) => {
      const span = document.createElement("span");
      span.className = "flag-chip" + (f.includes("CLIPPED") || f.includes("FROZEN") || f.includes("BLACKOUT") ? " bad" : f.includes("GLARE") || f.includes("HAZE") || f.includes("LOW_LIGHT") ? " warn" : "");
      span.textContent = f;
      fRow.appendChild(span);
    });

    // Camera Health Gauge
    const vis = s.camera_health.visibility_score;
    const arcLen = 235.6;
    const arc = el("visArc");
    arc.style.strokeDashoffset = (arcLen * (1 - vis / 100)).toFixed(1);
    arc.style.stroke = vis >= 60 ? "#18c29c" : vis >= 35 ? "#f59e0b" : "#ef4444";
    el("visVal").textContent = Math.round(vis) + "%";
    const cst = el("camStatusTag");
    cst.textContent = s.camera_health.status;
    cst.className = "small-tag " + (s.camera_health.degraded_vision ? "tag-bad" : "tag-good");

    setBar("barBlur", "numBlur", s.camera_health.blur_score / 100, (v) => Math.round(v * 100));
    setBar("barLuma", "numLuma", s.camera_health.luminance_score / 100, (v) => Math.round(v * 100));
    setBar("barHaze", "numHaze", s.camera_health.haze_score / 100, (v) => Math.round(v * 100));
    setBar("barGlare", "numGlare", s.camera_health.glare_score / 100, (v) => Math.round(v * 100));
    el("frozenVal").textContent = s.camera_health.frozen_streak + (s.camera_health.frozen_feed ? " (FROZEN)" : "");
    el("tiltVal").textContent = s.camera_health.pole_tilt_deg.toFixed(1) + "°";

    // Audio
    drawSpectrogram(s.audio.spectrogram_bins);
    el("audioDom").textContent = s.audio.dominant_event;
    el("audioRms").textContent = `${s.audio.rms_db.toFixed(1)} dB`;
    el("audioPeak").textContent = s.audio.peak_abs.toFixed(2);
    el("audioBackend").textContent = s.audio.backend;
    const cb = el("clipBadge");
    if (s.audio.clipped) {
      cb.textContent = `CLIPPED (${(s.audio.clipped_fraction * 100).toFixed(1)}%)`;
      cb.className = "small-tag tag-bad";
    } else {
      cb.textContent = "OK (<120 dB AOP)";
      cb.className = "small-tag tag-good";
    }
    const p = s.audio.class_probs || {};
    setBar("apScreech", "anScreech", p.tire_screech || 0);
    setBar("apImpact", "anImpact", p.impact_thud || 0);
    setBar("apGlass", "anGlass", p.glass_shatter || 0);
    setBar("apHorn", "anHorn", p.air_horn || 0);
    setBar("apSilence", "anSilence", p.silence_drop || 0);
    setBar("apRain", "anRain", p.ambient_rain || 0);

    // Fusion component scores & weights
    setBar("csVis", "cnVis", s.fusion.component_scores.vision || 0);
    setBar("csAud", "cnAud", s.fusion.component_scores.audio || 0);
    setBar("csImu", "cnImu", s.fusion.component_scores.imu || 0);
    if (s.fusion.fusion_mode !== "MANUAL_OVERRIDE") {
      el("wvOut").textContent = s.fusion.effective_weights.vision.toFixed(2);
      el("waOut").textContent = s.fusion.effective_weights.audio.toFixed(2);
      el("wiOut").textContent = s.fusion.effective_weights.imu.toFixed(2);
    }
    el("suppressNote").textContent = "Suppression: " + (s.fusion.suppress_reason || "none");

    // Trauma Readiness Card
    const tc = s.trauma_card;
    if (tc && tc.primary_recommendation) {
      const pr = tc.primary_recommendation;
      const primary = el("traumaPrimary");
      primary.textContent = "";
      const b1 = document.createElement("b");
      b1.textContent = "Recommended: ";
      primary.appendChild(b1);
      primary.appendChild(document.createTextNode(`${pr.name} (${pr.type})`));
      primary.appendChild(document.createElement("br"));
      primary.appendChild(document.createTextNode(`Est. Road: `));
      const b2 = document.createElement("b");
      b2.textContent = `${pr.est_road_km} km`;
      primary.appendChild(b2);
      primary.appendChild(document.createTextNode(` • ETA (${tc.weather_condition}): `));
      const b3 = document.createElement("b");
      b3.textContent = `${pr.est_ambulance_eta_min} min`;
      primary.appendChild(b3);
      primary.appendChild(document.createTextNode(` • Golden Hour Left: `));
      const b4 = document.createElement("b");
      b4.textContent = `${pr.golden_hour_remaining_min} min`;
      primary.appendChild(b4);

      const tbody = el("traumaTable").querySelector("tbody");
      tbody.textContent = "";
      (tc.candidates || []).forEach((c) => {
        const tr = document.createElement("tr");
        [
          c.name,
          c.is_trauma_capable ? "Trauma L1/2" : "PHC/CHC",
          `${c.est_ambulance_eta_min}m`,
          `${c.within_golden_hour ? "✓" : "⚠"} ${c.golden_hour_remaining_min}m`,
        ].forEach((txt) => {
          const td = document.createElement("td");
          td.textContent = txt;
          tr.appendChild(td);
        });
        tbody.appendChild(tr);
      });
    }

    // Active event tag
    currentEventId = s.event_id || (s.irad_payload && s.irad_payload.event_id) || null;
    el("activeEventTag").textContent = currentEventId || "NO EVENT";

    // Privacy evidence artifact
    if (s.privacy_artifact && s.privacy_artifact.preview_jpeg_b64) {
      el("evidenceImg").src = "data:image/jpeg;base64," + s.privacy_artifact.preview_jpeg_b64;
      el("evidenceImg").style.display = "block";
      el("evPlaceholder").style.display = "none";
      el("evPurpose").textContent = s.privacy_artifact.purpose_code;
      el("evRegions").textContent = s.privacy_artifact.blurred_regions_count;
      el("evPurge").textContent = s.privacy_artifact.auto_purge_after_iso;
      el("evHash").textContent = s.privacy_artifact.sha256_hash;
      el("blurMethodTag").textContent = s.privacy_artifact.blur_method;
    }

    // LoRa Packet & iRAD JSON
    el("loraPending").textContent = s.lora_pending_count || 0;
    linkUp = s.lora_link_up !== false;
    el("toggleLinkBtn").textContent = linkUp ? "Link: UP" : "Link: DOWN (Queue)";
    if (s.lora_packet && s.lora_packet.packet) {
      const pk = s.lora_packet.packet;
      const grouped = pk.hex.match(/.{1,2}/g).join(" ");
      el("loraHex").textContent = grouped;
      setKV(el("loraDecoded"), [
        ["CRC-16", `${pk.crc_valid ? "VALID" : "FAIL"} (${pk.crc_rx})`],
        ["Tier", pk.tier],
        ["Node", `#${pk.node_id}`],
        ["Vis", `${pk.visibility_score}%`],
        ["IMU", `${pk.imu_peak_g}g`],
        ["Status", s.lora_packet.transport_status],
      ]);
    }
    if (s.irad_payload) {
      el("iradJson").textContent = JSON.stringify(s.irad_payload, null, 2);
    }

    if (s.scenario_finished) {
      stopPlay();
    }
  }

  async function refreshAudit() {
    const data = await api("/api/audit?limit=12");
    const tag = el("auditChainTag");
    if (data.integrity.valid) {
      tag.textContent = `CHAIN OK (${data.integrity.entries_checked})`;
      tag.className = "small-tag tag-good";
    } else {
      tag.textContent = `TAMPERED: ${data.integrity.error}`;
      tag.className = "small-tag tag-bad";
    }
    const tbody = el("auditTable").querySelector("tbody");
    tbody.textContent = "";
    (data.entries || []).forEach((e) => {
      const tr = document.createElement("tr");
      const hPrev = (e.prev_hash || "").slice(0, 8);
      const hCur = (e.entry_hash || "").slice(0, 12);
      [
        String(e.seq ?? ""),
        e.timestamp_utc || "",
        e.action || "",
        e.event_id || "—",
      ].forEach((txt) => {
        const td = document.createElement("td");
        td.textContent = txt;
        tr.appendChild(td);
      });
      const hashTd = document.createElement("td");
      const code = document.createElement("code");
      code.textContent = `${hPrev}… → ${hCur}…`;
      hashTd.appendChild(code);
      tr.appendChild(hashTd);
      tbody.appendChild(tr);
    });
  }

  function stopPlay() {
    playing = false;
    if (playTimer) {
      clearTimeout(playTimer);
      playTimer = null;
    }
    el("playBtn").disabled = false;
    el("pauseBtn").disabled = true;
  }

  function startPlay() {
    if (playing) return;
    playing = true;
    el("playBtn").disabled = true;
    el("pauseBtn").disabled = false;
    const tick = async () => {
      if (!playing) return;
      try {
        const s = await api("/api/step?n=1", { method: "POST" });
        if (!playing) return;
        renderState(s);
        if (s.alert_emitted || s.scenario_finished) {
          refreshAudit().catch(() => {});
        }
        if (playing && !s.scenario_finished) {
          playTimer = setTimeout(tick, 140);
        }
      } catch (e) {
        el("fbStatus").textContent = "Stream error: " + e.message;
        stopPlay();
      }
    };
    tick();
  }

  async function init() {
    const list = await api("/api/scenarios");
    const sel = el("scenarioSelect");
    list.scenarios.forEach((sc) => {
      const opt = document.createElement("option");
      opt.value = sc.name;
      opt.textContent = sc.title;
      if (sc.name === list.current) opt.selected = true;
      sel.appendChild(opt);
    });

    el("loadBtn").addEventListener("click", async () => {
      stopPlay();
      resetScenarioPanels();
      try {
        const s = await api("/api/scenario", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ scenario: sel.value, seed: 42 }),
        });
        renderState(s);
        await refreshAudit();
      } catch (e) {
        el("fbStatus").textContent = "Load error: " + e.message;
      }
    });
    el("playBtn").addEventListener("click", startPlay);
    el("pauseBtn").addEventListener("click", stopPlay);
    el("stepBtn").addEventListener("click", async () => {
      try {
        const s = await api("/api/step?n=1", { method: "POST" });
        renderState(s);
        if (s.alert_emitted || s.scenario_finished) await refreshAudit();
      } catch (e) {
        el("fbStatus").textContent = "Step error: " + e.message;
      }
    });
    el("step5Btn").addEventListener("click", async () => {
      try {
        const s = await api("/api/step?n=5", { method: "POST" });
        renderState(s);
        await refreshAudit();
      } catch (e) {
        el("fbStatus").textContent = "Step error: " + e.message;
      }
    });

    ["wv", "wa", "wi"].forEach((k) => {
      el(k + "Slider").addEventListener("input", () => {
        el(k + "Out").textContent = parseFloat(el(k + "Slider").value).toFixed(2);
      });
    });
    el("applyFusionBtn").addEventListener("click", async () => {
      try {
        const res = await api("/api/fusion", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            mode: el("fusionModeSelect").value,
            vision: parseFloat(el("wvSlider").value),
            audio: parseFloat(el("waSlider").value),
            imu: parseFloat(el("wiSlider").value),
          }),
        });
        const mw = res.manual_weights || {};
        el("wvSlider").value = (mw.vision ?? 0.48).toFixed(2);
        el("waSlider").value = (mw.audio ?? 0.34).toFixed(2);
        el("wiSlider").value = (mw.imu ?? 0.18).toFixed(2);
        el("wvOut").textContent = (mw.vision ?? 0.48).toFixed(2);
        el("waOut").textContent = (mw.audio ?? 0.34).toFixed(2);
        el("wiOut").textContent = (mw.imu ?? 0.18).toFixed(2);
        el("suppressNote").textContent = `Applied ${res.mode} weights (V=${(mw.vision ?? 0).toFixed(2)}, A=${(mw.audio ?? 0).toFixed(2)}, I=${(mw.imu ?? 0).toFixed(2)})`;
      } catch (e) {
        el("suppressNote").textContent = "Fusion update failed: " + e.message;
      }
    });

    async function sendFeedback(verdict) {
      try {
        const eid = currentEventId || "MANUAL_FRAME_REVIEW";
        const res = await api("/api/feedback", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ event_id: eid, verdict, reason: el("fbReason").value }),
        });
        el("fbStatus").textContent = `Saved ${res.saved.verdict} for ${eid} (total labels: ${res.recent_count}).`;
        await refreshAudit();
      } catch (e) {
        el("fbStatus").textContent = "Feedback error: " + e.message;
      }
    }
    el("confirmBtn").addEventListener("click", () => sendFeedback("CONFIRM_CRASH"));
    el("falseAlarmBtn").addEventListener("click", () => sendFeedback("FALSE_ALARM"));

    el("verifyAuditBtn").addEventListener("click", () => refreshAudit().catch((e) => {
      el("fbStatus").textContent = "Audit verify error: " + e.message;
    }));
    el("toggleLinkBtn").addEventListener("click", async () => {
      try {
        const res = await api("/api/lora/link", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ link_up: !linkUp }),
        });
        linkUp = res.link_up;
        el("toggleLinkBtn").textContent = linkUp ? "Link: UP" : "Link: DOWN (Queue)";
      } catch (e) {
        el("fbStatus").textContent = "Link toggle error: " + e.message;
      }
    });
    el("flushLoraBtn").addEventListener("click", async () => {
      try {
        const res = await api("/api/lora/flush", { method: "POST" });
        el("loraPending").textContent = res.remaining;
        el("fbStatus").textContent = `LoRa queue flush: flushed ${res.flushed}, remaining ${res.remaining} (link ${res.link_up ? "UP" : "DOWN"}).`;
      } catch (e) {
        el("fbStatus").textContent = "Flush error: " + e.message;
      }
    });

    const initial = await api("/api/state");
    renderState(initial);
    refreshAudit();
  }

  init().catch((err) => console.error("EchoNet-X UI init error:", err));
})();
