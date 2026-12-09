(() => {
  const state = { data: null, selected: null, filter: "all", q: "" };
  const $ = (sel, el = document) => el.querySelector(sel);
  const esc = (s) => String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const money = (n) => n == null ? "" : n.toLocaleString("en-US");
  const badge = (outcome) => `<span class="badge ${esc(outcome)}">${esc(label(outcome))}</span>`;
  const label = (o) => ({
    approve: "approved", refuse: "refused", escalate: "with a person",
    incomplete: "needs evidence", resume: "resumed",
  }[o] || o);

  function boot() {
    fetch("data/run.json")
      .then((r) => r.json())
      .then((data) => {
        state.data = data;
        state.selected = pickInitial(data);
        renderRail();
        renderList();
        renderDetail();
        renderMemory();
        renderAudit();
        renderMethod();
        bindNav();
      })
      .catch(() => {
        document.body.innerHTML =
          '<pre style="padding:40px;font:14px monospace">Could not load data/run.json.\n' +
          'Run python3 serve.py and open http://127.0.0.1:8100/web/</pre>';
      });
  }

  function pickInitial(data) {
    const order = ["C-0027", "C-0022", "C-0026"];
    for (const id of order) {
      const c = data.cases.find((x) => x.id === id);
      if (c) return c.id;
    }
    return data.cases[0] && data.cases[0].id;
  }

  function renderRail() {
    const d = state.data;
    $("#stat-decided").textContent = d.summary.decided;
    $("#stat-human").textContent = d.summary.human_decisions;
    $("#mem-count").textContent = d.memories.length;
    $("#run-stamp").textContent = "run " + d.generated_at.replace("T", " ");
  }

  function visible() {
    const q = state.q.toLowerCase();
    return state.data.cases.filter((c) => {
      const matchesQ = !q || [c.id, c.product, c.symptom, c.observation, c.clause,
        c.band_label || "", c.why || "", (c.precedent || {}).case || "",
        (c.precedent || {}).text || "", (c.human || {}).note || "", c.outcome]
        .join(" ").toLowerCase().includes(q);
      const f = state.filter;
      const matchesF = f === "all" ||
        (f === "person" ? c.decided_by !== "desk" : f === "band" ? !!c.band : c.outcome === f);
      return matchesQ && matchesF;
    });
  }

  function renderList() {
    const list = $("#claims");
    list.innerHTML = visible().map((c) => {
      const flags = [];
      if (c.band) flags.push(`<span class="tag">band ${esc(c.band)}</span>`);
      if ((c.precedent || {}).kind === "learning") flags.push(`<span class="tag human">learning</span>`);
      else if ((c.precedent || {}).case) flags.push(`<span class="tag prec">${esc(c.precedent.case)}</span>`);
      if (c.decided_by !== "desk") flags.push(`<span class="tag human">person</span>`);
      if (c.resume) flags.push(`<span class="tag">resumed</span>`);
      return `<li data-id="${esc(c.id)}" class="${c.id === state.selected ? "sel" : ""}">
        <div class="row"><span class="id">${esc(c.id)}</span>${badge(c.outcome)}</div>
        <div class="prod">${esc(c.product)}</div>
        <div class="sub">${money(c.price)} KRW · ${esc(c.symptom.slice(0, 58))}</div>
        <div class="sub">${flags.join("")}</div>
      </li>`;
    }).join("");
    list.querySelectorAll("li").forEach((li) => {
      li.addEventListener("click", () => {
        state.selected = li.dataset.id;
        renderList();
        renderDetail();
        $(".detail").scrollTop = 0;
      });
    });
  }

  function get(id) { return state.data.cases.find((c) => c.id === id); }

  function renderDetail() {
    const c = get(state.selected);
    if (!c) return;
    const el = $("#detail");
    const prec = c.precedent || {};
    const human = c.human || {};
    const evidence = (c.turns.find((t) => t.stage === "evidence") || {}).extra || {};
    const chips = [];
    if (c.clause) chips.push(`<span class="tag clause" data-goto="clause">§${esc(c.clause)}</span>`);
    if (prec.case) chips.push(`<span class="tag prec" data-goto="${esc(prec.case)}">${esc(prec.kind)} · ${esc(prec.case)}</span>`);
    if (human.by) chips.push(`<span class="tag human">${esc(human.by)}</span>`);
    if (c.skipped_check) chips.push(`<span class="tag warn">skipped: ${esc(c.skipped_check)}</span>`);
    if (c.resume) chips.push(`<span class="tag">resumed from trace</span>`);

    el.innerHTML = `
      <header class="case-head">
        <div class="eyebrow">Claim ${esc(c.id)}${c.band ? " · band " + esc(c.band) : ""}${c.duplicate_of ? " · repeats " + esc(c.duplicate_of) : ""}</div>
        <h1>${esc(c.product)}</h1>
        <div class="head-facts">${money(c.price)} KRW · delivered ${esc(c.delivered)} · reported ${esc(c.reported)} · ${esc(c.category)}</div>
        <div class="verdict-line">
          <span class="verdict ${esc(c.outcome)}">${esc(label(c.outcome))}</span>
          <span class="meta-pill">confidence ${c.confidence}</span>
          <span class="meta-pill">${c.decided_by === "desk" ? "decided by the desk" : "decided by " + esc(c.decided_by)}</span>
          ${c.remedy ? `<span class="meta-pill">${esc(c.remedy)}${c.excess ? " · excess " + money(c.excess) : ""}</span>` : ""}
        </div>
      </header>

      <section class="block" id="sec-read">
        <h2>§1 The two-minute read</h2>
        <ol class="plain">${c.plain.map((p) => `<li>${esc(p)}</li>`).join("")}</ol>
        <div class="chips">${chips.join("")}</div>
      </section>

      <section class="block">
        <h2>§2 The trace, stage by stage</h2>
        ${c.resume ? resumeBanner(c) : ""}
        <ol class="stages">${c.turns.map(stage).join("")}</ol>
      </section>

      <section class="block">
        <h2>§3 Evidence the desk checked</h2>
        ${evidenceTable(evidence, c)}
      </section>

      <section class="block">
        <h2>§4 The precedent it followed</h2>
        ${precCard(prec, c)}
      </section>

      ${human.by ? `<section class="block"><h2>§5 A person</h2>${humanCard(human, c)}</section>` : ""}
      ${c.resume ? `<section class="block"><h2>§6 Resume from the trace</h2>${resumeCard(c)}</section>` : ""}

      <section class="block">
        <h2>§7 What would have changed this</h2>
        <ul class="plain-list">${(c.what_if || []).map((w) => `<li>${esc(w)}</li>`).join("")}</ul>
      </section>

      <section class="block">
        <h2>§8 What this decision cost</h2>
        <table class="grid">
          <tr><th>This run, with the case file</th><td class="num">${money(c.tokens)} tokens</td></tr>
          <tr><th>Without it (whole policy pasted)</th><td class="num">${money(c.baseline_tokens)} tokens</td></tr>
          <tr><th>What the pasted-policy desk would have done</th><td class="num">${esc(label(c.baseline_outcome))}${c.baseline_outcome === c.outcome ? "" : " (wrong)"}</td></tr>
          <tr><th>Trace turns stored in Meko</th><td class="num">${c.turns.length}</td></tr>
        </table>
      </section>
    `;
    el.querySelectorAll("[data-goto]").forEach((t) => {
      t.addEventListener("click", () => {
        const target = t.dataset.goto;
        if (get(target)) { state.selected = target; renderList(); renderDetail(); }
      });
    });
  }

  function stage(t) {
    const isHuman = t.stage === "human";
    const isDecision = t.stage === "adjudicate";
    const bits = [];
    if (t.citations && t.citations.length) {
      bits.push(t.citations.map((x) => `<span class="tag clause">§${esc(x)}</span>`).join(" "));
    }
    return `<li class="stage ${isHuman ? "human" : ""} ${isDecision ? "decision" : ""}">
      <h3>${esc(t.title)} <span class="agent">${esc(t.agent)} · ${money(t.tokens_in)} tokens</span></h3>
      <p class="reason">${esc(t.reasoning)}</p>
      <p class="out">→ ${esc(t.output)}</p>
      ${bits.length ? `<div class="chips">${bits.join("")}</div>` : ""}
      ${t.retrieved && t.retrieved.length ? `
        <details><summary>retrieved context (${t.retrieved.length})</summary>
          <ul class="retrieved">${t.retrieved.map((h) => `<li><span class="src">${esc(h.ref || (h.meta && h.meta.case) || h.kind || "")}${h.score != null ? " · " + (h.score > 1 ? h.score.toFixed(2) : h.score.toFixed(2)) : ""}</span> ${esc((h.text || h.learning || "").slice(0, 300))}</li>`).join("")}</ul>
        </details>` : ""}
      ${t.plan ? `<details><summary>plan</summary><ul class="retrieved"><li>${t.plan.map(esc).join("</li><li>")}</li></ul></details>` : ""}
    </li>`;
  }

  function evidenceTable(ev, c) {
    const rows = (ev.checks || []).map((x) =>
      `<tr><td>${esc(x.check)}</td><td>${esc(x.value)}</td><td class="num">${x.ok ? "ok" : "gap"}</td></tr>`).join("");
    return `<table class="grid"><thead><tr><th>Check</th><th>What was found</th><th class="num">Result</th></tr></thead>
      <tbody>${rows || '<tr><td colspan="3">No structured checks recorded.</td></tr>'}</tbody></table>
      ${ev.skipped ? `<div class="warnbox" style="margin-top:12px"><b>Skipped check: ${esc(ev.skipped)}.</b>
        ${esc((c.turns.find((t) => t.stage === "evidence") || {}).reasoning || "")}</div>` : ""}
      ${(c.gaps || []).length ? `<div class="warnbox" style="margin-top:12px"><b>Evidence gap.</b> ${esc(c.gaps.join("; "))}</div>` : ""}`;
  }

  function precCard(p, c) {
    if (!p.case) {
      return `<div class="card"><p>No earlier decision covered these facts. That is why the policy, or a person, decided.</p></div>`;
    }
    return `<div class="card">
      <h3>${esc(p.kind)} · ${esc(p.case)}${p.matched_by === "scope" ? " · applied by its scope"
        : p.score != null ? ` · similarity ${p.score}` : ""}</h3>
      <blockquote class="quotebox">${esc(p.text || "")}</blockquote>
      <dl class="kv">
        <dt>Decision carried</dt><dd>${esc(label(p.decision))}</dd>
        <dt>Scope</dt><dd class="scope">${esc(guardWords(p.guard))}</dd>
        <dt>Approved by</dt><dd>${esc(p.by || "")} ${esc(p.at || "")}</dd>
        <dt>Why this one</dt><dd>${esc(p.why || "")}</dd>
        <dt>Matched by</dt><dd>${esc(p.matched_by || "—")}${p.distance != null ? ` (distance ${esc(p.distance)})` : ""}</dd>
      </dl>
      <p style="margin-top:10px"><button class="tag" data-goto="${esc(p.case)}">open ${esc(p.case)}</button></p>
    </div>`;
  }

  function humanCard(h, c) {
    return `<div class="card">
      <h3>${esc(h.by)} · ${esc(h.at)}</h3>
      <p class="scope">${h.override ? "reversed the desk" : "answered the escalation"} · ${esc(h.kind)} recorded</p>
      <blockquote class="quotebox">${esc(h.note)}</blockquote>
      ${h.learning ? `<dl class="kv"><dt>What it taught</dt><dd>${esc(h.learning)}</dd>
        <dt>Scope stored</dt><dd class="scope">${esc(JSON.stringify((c.precedent || {}).guard || {}))}</dd></dl>` : ""}
    </div>`;
  }

  function resumeBanner(c) {
    const f = c.first_attempt || {};
    return `<div class="warnbox" style="margin-bottom:16px">
      <b>This claim stopped once and came back.</b> Attempt 1 ran ${(f.turns || []).length} stages and
      stopped: ${esc((f.gaps || []).join("; ") || "evidence missing")}. The desk then read its own trace and
      continued at stage ${((c.resume || {}).stages_reused || []).length + 1}, instead of starting again.
    </div>`;
  }

  function resumeCard(c) {
    const r = c.resume || {};
    return `<div class="card">
      <h3>Recovered ${(r.stages_reused || []).length} stages from the earlier trace</h3>
      <p>${esc((r.stages_reused || []).join(" → "))} were kept, with their citations and the precedent
      that had been chosen. The desk added ${r.turns_added} turns and closed the claim as
      <b>${esc(label(r.outcome))}</b>.</p>
      <details><summary>the stages it read back</summary>
        <ul class="retrieved">${((c.first_attempt || {}).turns || []).map((t) =>
          `<li><b>${esc(t.title)}</b> — ${esc(t.reasoning || t.output)}</li>`).join("")}</ul>
      </details>
      <dl class="kv"><dt>Reading the trace</dt><dd>${money(r.recovery_cost)} tokens</dd>
      <dt>Starting over would have cost</dt><dd>about ${money((c.baseline_tokens || 0))} tokens</dd></dl>
    </div>`;
  }

  function renderMemory() {
    const mem = state.data.memories;
    $("#memory-list").innerHTML = mem.map((m) => `
      <article class="mem">
        <div class="top">
          <div><span class="case">${esc(m.case)}</span> · ${esc(m.kind)} · ${esc(label(m.decision))}</div>
          <div class="scope">${esc(m.by)} · ${esc(m.at)}</div>
        </div>
        <blockquote>${esc(m.learning)}</blockquote>
        <div class="scope">band ${esc(m.band)} · ${esc(m.guard_words || "no narrower scope")}</div>
        <div class="used">read by:
          ${(m.used_by_detail || []).length ? m.used_by_detail.map((u) =>
            `<button class="tag" data-goto="${esc(u.claim)}">${esc(u.claim)} · ${esc(label(u.outcome))}</button>`).join("")
            : '<span>no later claim of this kind yet</span>'}
        </div>
      </article>`).join("");
    $("#memory-list").querySelectorAll("[data-goto]").forEach((b) => {
      b.addEventListener("click", () => {
        state.selected = b.dataset.goto;
        show("desk");
        renderList(); renderDetail();
      });
    });
  }

  function renderAudit() {
    const d = state.data;
    const arms = d.arms;
    const cons = d.eval.consistency || {};
    const prop = d.eval.propagation || [];
    const maxTok = Math.max(...Object.values(arms).map((a) => a.avg_tokens));
    const bars = Object.entries(arms).map(([k, a]) => `
      <div class="bar"><span>${esc(armName(k))}</span>
        <div class="track"><div class="fill" style="width:${Math.round(a.avg_tokens / maxTok * 100)}%"></div></div>
        <span class="val">${money(a.avg_tokens)}</span></div>`).join("");

    $("#audit-body").innerHTML = `
      <section class="block">
        <h2>§1 The same thirty claims, three ways</h2>
        <table class="grid">
          <thead><tr><th>Measure</th>${Object.keys(arms).map((k) => `<th class="num">${esc(armName(k))}</th>`).join("")}</tr></thead>
          <tbody>
            <tr><td>Claims closed</td>${Object.values(arms).map((a) => `<td class="num">${a.decided}</td>`).join("")}</tr>
            <tr><td>Closed correctly</td>${Object.values(arms).map((a) => `<td class="num">${a.correct}</td>`).join("")}</tr>
            <tr><td>Closed wrongly</td>${Object.values(arms).map((a) => `<td class="num">${a.wrong}</td>`).join("")}</tr>
            <tr><td>Still with a person</td>${Object.values(arms).map((a) => `<td class="num">${a.waiting_for_a_person}</td>`).join("")}</tr>
            <tr><td>Human decisions</td>${Object.values(arms).map((a) => `<td class="num">${a.human_decisions}</td>`).join("")}</tr>
            <tr><td>Repeat claims decided consistently</td>${Object.keys(arms).map((k) => `<td class="num">${(cons[k] || {}).agreed || 0}/${(cons[k] || {}).total || 0}</td>`).join("")}</tr>
            <tr><td>Decisions citing a precedent or learning</td>${Object.values(arms).map((a) => `<td class="num">${(a.reused_precedent || 0) + (a.followed_learning || 0)}</td>`).join("")}</tr>
          </tbody>
        </table>
        <h3 style="margin:22px 0 6px;font:600 14px var(--serif)">Average tokens per claim</h3>
        <div class="bars">${bars}</div>
        <p class="scope">Estimated at about four characters per token, the same estimate in every arm.</p>
      </section>

      <section class="block">
        <h2>§2 Where a person changed the desk</h2>
        <div class="two">
        ${prop.map((p) => `<div class="card">
          <h3>${esc(p.learning_from)} · ${esc(p.band)} → ${esc(label(p.decision))}</h3>
          ${(p.affects || []).length ? `<ul class="plain-list">${p.affects.map((a) =>
            `<li>${esc(a.claim)}: ${esc(label(a.outcome))} — ${a.followed ? "followed the learning" : "did not follow it (guard did not match)"}</li>`).join("")}</ul>`
            : "<p>No later claim of this kind yet.</p>"}
        </div>`).join("")}
        </div>
      </section>

      <section class="block">
        <h2>§3 Checks the desk skipped</h2>
        <p>${(d.skipped || []).length} decisions skipped a check: ${esc((d.skipped || []).join(", "))}.
        Every one skipped the order-status lookup because a precedent already covered proof of purchase for
        that band — and every skip is recorded in the trace. C-0027 shows why that matters: the order had been
        refunded, a person noticed, and the correction became the learning C-0028 then followed.</p>
      </section>

      <section class="block">
        <h2>§4 The report</h2>
        <p>Every decision, its clause, its precedent and its trace turns, in one file.</p>
        <p><a class="tag" href="../data/report.md" target="_blank">data/report.md</a>
           <a class="tag" href="../data/case-files/C-0027.md" target="_blank">case file C-0027</a>
           <a class="tag" href="../data/eval.json" target="_blank">data/eval.json</a></p>
      </section>`;
  }

  const guardWords = (g) => {
    if (!g) return "no narrower scope";
    return Object.entries(g).map(([k, v]) => ({
      repair_by: `repair by ${v}`, order_status: `order ${v}`,
      late_days_max: `reported within ${v} days`, late_days_min: `reported after ${v} days`,
      observation_contains: `the observation says “${v}”`,
      serial_match: v ? "the serial matched" : "the serial did not match",
    }[k] || `${k} = ${v}`)).join(" and ");
  };

  const armName = (k) => ({ baseline: "Whole policy pasted", retrieval: "Retrieved, no memory",
    memory: "Retrieved + collective memory" }[k] || k);

  function renderMethod() {
    const d = state.data;
    $("#method-body").innerHTML = `
      <p><b>Due Process</b> is a warranty claims desk whose decisions carry their own case file.
      Five agents — intake, policy, evidence, precedent, decision — each write one Meko conversation turn
      with their reasoning and plan. The clauses they quote come from Meko's knowledge base; the
      precedents they follow are promoted into its collective memory; the case file itself is a Meko
      artifact.</p>

      <h3>Why the trace is the product</h3>
      <p>A denied claim is a letter a customer reads twice: once for the money, once for the reason.
      The test this build aims at is simple: can someone who has never seen the system explain one
      decision from its trace in two minutes? Everything on the Desk tab is arranged to pass that test.</p>

      <h3>The four hard things</h3>
      <ul>
        <li><b>Bands.</b> Policy 2.6 deliberately sets no outcome between 31 and 45 days. The desk cannot
        answer from the policy, so it follows the closest human-approved decision and cites it.</li>
        <li><b>Reversals.</b> When a person reverses the desk, their sentence is stored with a small scope.
        The next claim with matching facts is decided by that learning, and the trace says which sentence
        and which scope did it.</li>
        <li><b>Repeats.</b> Six claims repeat an earlier fault. The desk should reach the same outcome
        without re-solving anything, and the auditor counts whether it did.</li>
        <li><b>Gaps.</b> One claim stops because the order record lookup times out. It resumes from its own
        trace, keeping the three stages already done — 3 stages reused, not restarted.</li>
      </ul>

      <h3>What runs</h3>
      <p>Python standard library only, against a local Meko server (open source, Apache 2.0, one binary).
      No model key is needed: the agents are deterministic so the run is reproducible, and the trace format
      is model-agnostic. In the recorded run Meko stored
      ${d.eval.meko ? d.eval.meko.context_size.conversations.count : "—"} conversation turns,
      ${d.eval.meko ? d.eval.meko.context_size.knowledge.count : "—"} knowledge items and
      ${d.cases.length} case files in datapack
      <code>${d.eval.meko ? d.eval.meko.datapack_id : ""}</code>.</p>

      <h3>What we do not claim</h3>
      <ul>
        <li>The claims, the policy, the customers and the reviewers are invented. Nothing here has been
        run against a real claims book.</li>
        <li>The expected outcome of each claim was written by the author from the policy and the human
        rulings. The agents never see it; a perfect score means the retrieval and guards reproduced that
        reading, not that the desk generalises.</li>
        <li>The scope attached to a human sentence is compiled by hand today. The page shows the sentence
        and the scope together so a reviewer can check one against the other.</li>
        <li>The desk reads structured intake observations, not photographs. Where a real desk would look
        at an image, this one reads the note and says so.</li>
      </ul>

      <h3>Run it</h3>
      <p><code>curl -fsSL https://mekodata.ai/install.sh | sh &amp;&amp; meko start</code><br>
      <code>python3 -m desk.bench baseline &amp;&amp; python3 -m desk.bench retrieval &amp;&amp; python3 -m desk.bench memory &amp;&amp; python3 -m desk.bench finalize</code><br>
      <code>python3 -m desk.export &amp;&amp; python3 serve.py</code> → <code>http://127.0.0.1:8100/web/</code></p>
    `;
  }

  function show(view) {
    document.querySelectorAll("#nav button").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
    document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === "view-" + view));
  }

  function bindNav() {
    $("#nav").addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (b) show(b.dataset.view);
    });
    $("#filters").addEventListener("click", (e) => {
      const b = e.target.closest(".chip");
      if (!b) return;
      state.filter = b.dataset.filter;
      document.querySelectorAll("#filters .chip").forEach((x) => x.classList.toggle("active", x === b));
      renderList();
    });
    $("#search").addEventListener("input", (e) => {
      state.q = e.target.value.trim();
      renderList();
    });
  }

  boot();
})();
