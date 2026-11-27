// The result panel: the six chosen relics, the final stats and the damage, plus the search's progress.

import { clear, h, icon } from "./dom.js";

function relicCard(relic, mainId) {
  const moved = relic.owner !== mainId;
  return h("li", { class: `relic r${relic.rarity}` },
    h("div", { class: "relic-top" },
      icon(relic.icon, relic.set_name, relic.rarity),
      h("div", {},
        h("div", { class: "relic-slot", text: relic.slot }),
        h("div", { class: "relic-main" }, relic.main.name, " ", h("span", { text: relic.main.value })))),
    h("ul", { class: "relic-subs", "aria-label": "Substats" }, relic.subs.map((s) => h("li", {},
      h("span", {}, s.name, s.rolls > 1 ? h("span", { class: "rolls", title: `${s.rolls} rolls`, text: `×${s.rolls}` }) : null),
      h("span", { class: "v", text: s.value })))),
    h("div", { class: `relic-owner${moved ? " moved" : ""}`, title: relic.set_name },
      relic.source === "import" ? h("span", { class: "tag import", text: "Import" }) : null,
      !moved ? "Already theirs" : relic.owner ? `From ${relic.owner_name || "another character"}` : "From inventory",
      " · ", relic.set_name));
}

export function number(value) {
  if (value === null || value === undefined) return "–";
  return Math.abs(value) >= 100 ? Math.round(value).toLocaleString("en-US") : (+value.toFixed(2)).toLocaleString("en-US");
}

// While the search runs: a bar, what it is doing, and a Cancel button.
export function showProgress(body, onCancel) {
  const bar = h("div", { class: "progress-fill" });
  const phase = h("span", { text: "Preparing…" });
  const pct = h("span", { class: "progress-pct", text: "0%" });
  const cancel = h("button", { type: "button", class: "btn small", id: "cancel", text: "Cancel" });
  cancel.addEventListener("click", () => { cancel.disabled = true; cancel.textContent = "Cancelling…"; onCancel(); });
  const track = h("div", { class: "progress", role: "progressbar", "aria-label": "Search progress", "aria-valuemin": "0",
    "aria-valuemax": "100", "aria-valuenow": "0" }, bar);
  clear(body).append(h("div", { class: "busy", role: "status" }, h("div", { class: "spinner", "aria-hidden": "true" }),
    h("div", { class: "busy-text" }, h("div", { class: "busy-line" }, phase, pct), track), cancel));
  return {
    update(p) {
      const value = Math.round(Math.max(0, Math.min(1, p.fraction || 0)) * 100);
      bar.style.width = `${value}%`;
      track.setAttribute("aria-valuenow", String(value));
      pct.textContent = `${value}%`;
      if (p.phase) phase.textContent = `${p.phase}…`;
    },
  };
}

export function showError(body, message, details) {
  const box = h("div", { class: "alert", role: "alert" }, message);
  if (details && details.length) box.append(h("ul", {}, details.map((d) => h("li", {}, `${d.field}: ${d.message}`))));
  clear(body).append(box);
}

export function showNotice(body, message) {
  clear(body).append(h("p", { class: "empty", text: message }));
}

function coneLine(result) {
  const lc = result.light_cone;
  if (!lc) return h("div", { class: "result-cone" }, h("div", {}, h("b", { text: "No light cone" }), h("span", { text: "Scored without one" })));
  const bits = [lc.auto ? "Best owned (auto)" : null, `Lv. ${lc.level}`, `S${lc.rank}`,
    lc.owner_name && lc.owner_name !== result.character.name ? `from ${lc.owner_name}` : null,
    lc.auto && result.light_cones_tried > 1 ? `best of ${result.light_cones_tried} compared` : null].filter(Boolean);
  return h("div", { class: "result-cone" }, h("div", {}, h("b", { text: lc.name }), h("span", { text: bits.join(" · ") })));
}

export function showResult(body, result, character) {
  clear(body);
  const gain = result.gain;
  const gainText = gain === null || gain === undefined ? "Nothing worn now to compare with"
    : Math.abs(gain) < 0.05 ? "The same as what they wear now" : `${gain > 0 ? "+" : ""}${gain.toFixed(1)}% vs. what they wear now`;
  const sets = result.sets.map((s) => `${s.pieces}pc ${s.name}`).join(" · ");
  body.append(
    h("div", { class: "result-head" },
      h("div", { class: "result-who" },
        icon(character && character.icon, result.character.name, character && character.rarity),
        h("div", {},
          h("h3", {}, result.character.name, h("span", { class: "tag", text: `E${result.character.eidolon}` }),
            result.approximate ? h("span", { class: "tag warn", id: "approximate", text: "Approximate" }) : null),
          h("p", { text: sets }))),
      h("div", { class: "score" },
        h("span", { class: "label", text: result.unit === "buff" ? "Buff to the team" : "Damage" }),
        h("span", { class: "num", text: number(result.total) }),
        h("span", { class: `gain ${gain > 0.05 ? "up" : "same"}`, text: gainText }))),
  );
  if (result.approximate) {
    body.append(h("div", { class: "approx" }, h("strong", { text: "Approximate. " }),
      result.approximate_reasons.length ? result.approximate_reasons.join(" ") : "Part of the kit is read from the game's text."));
  }
  body.append(coneLine(result));
  if (result.team.length) {
    body.append(h("p", { class: "result-team" }, h("span", { class: "label", text: "Team" }),
      result.team.map((t) => `${t.name} E${t.eidolon}`).join(" · ")));
  }
  body.append(h("ul", { class: "relics", "aria-label": "Chosen relics" }, result.relics.map((r) => relicCard(r, result.character.id))));
  body.append(h("table", { class: "stats" },
    h("caption", { class: "label", text: "Final stats" }),
    h("tbody", {}, result.stats.map((s) => h("tr", {}, h("th", { scope: "row", text: s.name }), h("td", { text: s.value }))))));
  if (result.abilities.length) {
    body.append(h("table", { class: "stats hits" },
      h("caption", { class: "label", text: "Damage by ability" }),
      h("thead", {}, h("tr", {}, h("th", { scope: "col", text: "Ability" }), h("td", { text: "Per use" }), h("td", { text: "Uses" }),
        h("td", { text: "Total" }))),
      h("tbody", {}, result.abilities.map((a) => h("tr", {}, h("th", { scope: "row", text: a.name }),
        h("td", { text: number(a.per_use) }), h("td", { text: (+a.uses.toFixed(2)).toString() }), h("td", { text: number(a.total) }))))));
  }
  body.append(h("p", { class: "result-note" },
    `${result.combinations.toLocaleString("en-US")} combinations of ${result.candidates} relics in ${(result.elapsed_ms / 1000).toFixed(1)} s · `,
    `${result.enemies} ${result.enemies === 1 ? "enemy" : "enemies"}`,
    result.excluded.length ? ` · ${result.excluded.length} character(s) kept their relics` : ""));
  if (result.notes.length) {
    body.append(h("details", { class: "result-notes" }, h("summary", { text: "How this was scored" }),
      h("ul", {}, result.notes.map((n) => h("li", { text: n })))));
  }
}
